"""The narration a member asks for, and the record it leaves: `LLM-S07`, `S13` to `S18` (10.4).

The route is called and the local fake of `LLM-R27` is what answers it, so every fact here is about
a real HTTP exchange: what left the machine is the request the fake received, what came back is the
answer the route rendered, and what was kept is read out of the tables. The household is a real one
— two accounts written through the accounts area's own routes, a bill through the bills area's, a
finding through the insights area's store — so a narration describes figures other areas computed.

**Three of this file's own decisions, each said out loud.**

- **The reply is this file's own, not `FakeModel.REPLY`.** `LLM-R19` throws away an answer that
  names an amount the body does not hold, and the fake's default reply names amounts that belong to
  no household of this file — so the knob is set to a reply whose amounts this file's body holds,
  and the scenario that needs an invented amount sets one with exactly one.
- **The deadline is the seam of `D32`, not the client's own constant.** The client's thirty seconds
  and its one retry are held by a unit test; here the application is built with a deadline short
  enough to wait for, and the fake answers just after it, which is what the scenario's "31 seconds"
  means.
- **`LLM-S16` is half here and half in the UI.** What an API can hold is that the words come back as
  they were written and that nothing beside them moved — the seven panels, the insights and the
  forecast, before and after. The label "AI-generated summary" is drawn by the card, which is slice
  10.6's work, exactly as `LLM-S04`'s and `LLM-S07`'s page halves are.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.insights.domain.insight import (
    Confidence,
    Insight,
    RuleName,
    Severity,
    month_evidence,
    the_dedup_key,
    the_evidence_fingerprint,
)
from spendle.narration.domain.narrations import REUSE_WINDOW
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role
from tests.support import (
    accounts,
    api,
    bills,
    categories,
    dashboard,
    forecast,
    identity,
    insights,
    narration,
)
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.llm_fake import FakeModel, Received
from tests.support.llm_fake.server import MODEL_NAME

#: 15 Nov 2026, 20:00 UTC — the mocks' own clock, which is 15:00 in the household's zone, so the
#: month is November 2026 and the reference date is the 15th.
NOW = datetime(2026, 11, 15, 20, 0, tzinfo=UTC)
#: `LLM-S14`, `LLM-S17`: 09:00 and 10:00 in New York on the same day, which is 14:00 and 15:00 UTC.
NINE_IN_THE_MORNING = datetime(2026, 11, 15, 14, 0, tzinfo=UTC)
TEN_IN_THE_MORNING = datetime(2026, 11, 15, 15, 0, tzinfo=UTC)
#: `SPD-R06`: 16 Nov 2026, 00:00 in New York, which is 05:00 UTC — when the day's limit resets.
THE_RESET = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)
CHECKING = "Everyday Checking"
RAINY_DAY = "Rainy Day"
GROCERIES = "Groceries"
SHOPPING = "Shopping"
UTILITIES = "Utilities"
#: `ACC-R04`, `ACC-R09`: the two accounts' own spending, of which only sam may see the second.
SHARED_SPENT = "-80.00"
PRIVATE_SPENT = "-777.77"
#: `BIL-R13`: a bill due inside `BIL-R33`'s thirty days.
THE_BILL_DUE = "2026-11-19"
THE_BILL_AMOUNT = "-64.50"
#: `INS-R20`: the sentence of the finding this file stores, whose words `LLM-R13` keeps out of the
#: body and whose two amounts the body carries.
THE_SENTENCE = "Fees has cost $90.00 over 90 days — $30.00 a month in fees."
#: `LLM-R19`: a reply that names only amounts this file's body holds, so it is kept as it stands.
THE_REPLY = "November has cost $80.00 so far, and one bill of $64.50 is due on 19 November 2026."
#: `LLM-R19`, `LLM-S15`: the same reply, with one amount the body does not hold.
THE_INVENTED_AMOUNT_REPLY = (
    "November has cost $80.00 so far, and $9,999.00 on something else entirely."
)
#: `LLM-R18`: an answer stored before this file's household asked, so a test can tell a reused
#: stored answer from a call of its own.
AN_ANSWER_ALREADY_STORED = "a summary this household was already given"
#: `D32`: a deadline short enough for a test to wait for, and a delay just beyond it.
A_SHORT_DEADLINE = 0.05
JUST_PAST_IT = 0.4


@dataclass(frozen=True)
class TheHousehold:
    """What `a_month_of_figures` made: the account every member sees, and sam's own private one."""

    shared: str
    private: str


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The mocks' own clock (`PLAN.md` section 7, phase 10)."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


async def a_month_of_figures(
    database: TestDatabase, browser: httpx.AsyncClient, *, token: str, private: bool = True
) -> TheHousehold:
    """One household with a month's spending, a bill due soon and an open finding.

    Every figure arrives through the area that owns it, so the body a narration is built from is a
    description of this household rather than of the narration area's idea of one. The second
    account is sam's own private one (`ACC-R04`), which `LLM-R17` is about: a narration is built
    from the figures of the member asking, so another member's body must not hold its spending.
    """
    shared = await accounts.create_account(browser, token=token, name=CHECKING)
    assert shared.status_code == 201, shared.text
    shared_id = str(shared.json()["account"]["id"])
    held = (await categories.read_categories(browser)).json()["categories"]
    groceries = str(categories.of_name(held, name=GROCERIES)["id"])
    utilities = str(categories.of_name(held, name=UTILITIES)["id"])

    written = await accounts.create_transaction(
        browser,
        token=token,
        account_id=shared_id,
        posted_date="2026-11-05",
        amount=SHARED_SPENT,
        description="WHOLE FOODS",
        category_id=groceries,
    )
    assert written.status_code == 201, written.text

    added = await bills.add_bill(
        browser,
        token=token,
        description="Broadband",
        expected_amount=THE_BILL_AMOUNT,
        cadence="MONTHLY",
        next_due_date=THE_BILL_DUE,
        category_id=utilities,
    )
    assert added.status_code == 201, added.text

    household_id = str((await identity.the_household(database))["id"])
    await insights.store_findings(database, household_id, [the_finding(household_id)])

    if not private:
        # `LLM-R17`, `LLM-R18`: two members whose figures are the same are two bodies, and this is
        # how a test makes that so — the private account is what would otherwise tell them apart.
        return TheHousehold(shared=shared_id, private="")

    shopping = str(categories.of_name(held, name=SHOPPING)["id"])
    rainy = await accounts.create_account(
        browser, token=token, name=RAINY_DAY, visibility="PRIVATE"
    )
    assert rainy.status_code == 201, rainy.text
    private_id = str(rainy.json()["account"]["id"])
    written = await accounts.create_transaction(
        browser,
        token=token,
        account_id=private_id,
        posted_date="2026-11-06",
        amount=PRIVATE_SPENT,
        description="A PRIVATE PURCHASE",
        category_id=shopping,
    )
    assert written.status_code == 201, written.text
    return TheHousehold(shared=shared_id, private=private_id)


def the_finding(household_id: str) -> Insight:
    """`INS-R01`, `INS-R20`: one open finding, whose sentence names the two amounts it rests on.

    Its evidence is a month row, which is the one kind of row `INS-R13` never has to judge — a month
    is in no account — so the finding is in every member's reach and the body's insight list is
    about the finding rather than about who may read it.
    """
    evidence = (month_evidence(month=YearMonth(2026, 11), amount=Money.from_minor(-9000)),)
    return Insight(
        id=str(uuid.uuid4()),
        household_id=household_id,
        rule=RuleName.BANK_FEES,
        severity=Severity.INFO,
        confidence=Confidence.HIGH,
        confidence_measure="three months of one fee, under $50.00 a month",
        explanation=THE_SENTENCE,
        evidence=evidence,
        estimate=None,
        dedup_key=the_dedup_key(rule=RuleName.BANK_FEES, identifies=["the fees"]),
        evidence_fingerprint=the_evidence_fingerprint(evidence),
        raised_at=datetime(2026, 11, 10, 12, 0, tzinfo=UTC),
        updated_at=datetime(2026, 11, 10, 12, 0, tzinfo=UTC),
    )


async def narration_is_on(
    client: httpx.AsyncClient, *, token: str, provider: FakeModel, daily_limit: int = 20
) -> None:
    """The settings screen's own order (`LLM-R04`, `D34`): the address and the model, then the body.

    The switch is the last step and it carries the fingerprint of the payload the Owner was shown,
    so what is turned on here is narration pointed at the local fake and confirmed against a body
    this household really has.
    """
    configured = await api.change_narration_settings(
        client,
        token=token,
        base_url=provider.base_url,
        model=MODEL_NAME,
        daily_limit=daily_limit,
    )
    assert configured.status_code == 200, configured.text
    shown = (await api.read_narration_preview(client)).json()
    turned_on = await api.change_narration_settings(
        client, token=token, enabled=True, previewed_fingerprint=shown["fingerprint"]
    )
    assert turned_on.status_code == 200, turned_on.text


def the_payload_of(request: Received) -> str:
    """`LLM-R28`: the body the fake was sent, which is the second of the two messages."""
    return str(request.body["messages"][1]["content"])


async def the_household_id(database: TestDatabase) -> str:
    """The household's own id, which a stored answer is keyed by."""
    return str((await identity.the_household(database))["id"])


async def the_member_id(database: TestDatabase, login_name: str) -> str:
    """One member's id, which a stored answer is keyed by."""
    return str((await identity.member_row(database, login_name))["id"])


@pytest.mark.anyio
async def test_LLM_S13_a_narration_is_built_from_the_figures_of_the_member_asking(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S13`, `LLM-R17`: sam's private account is in sam's body and in no other member's."""
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            await identity.add_member(database, login_name="alex", created_at=NOW)

            async with api.joined(app, login_name="alex") as (alex, alex_token):
                asked = await api.ask_for_a_narration(alex, token=alex_token)
                assert asked.status_code == 200, asked.text
                assert asked.json()["outcome"] == "SUCCEEDED"
                theirs = the_payload_of(provider.requests[-1])

            mine = await api.ask_for_a_narration(sam, token=sam_token)
            assert mine.status_code == 200, mine.text
            mine_body = the_payload_of(provider.requests[-1])

    # `ACC-R09`, `ACC-R12`, `LLM-R17`: the private account's spending is in one member's body only.
    assert PRIVATE_SPENT not in theirs
    assert SHARED_SPENT in theirs
    assert PRIVATE_SPENT in mine_body


@pytest.mark.anyio
async def test_LLM_S14_the_same_figures_on_the_same_day_reuse_the_stored_answer(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`LLM-S14`, `LLM-R18`, `LLM-R25`: the stored answer comes back and no second call is made."""
    clock.set(NINE_IN_THE_MORNING)
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)

            made = await api.ask_for_a_narration(sam, token=sam_token)
            assert made.status_code == 200, made.text
            clock.set(TEN_IN_THE_MORNING)
            again = await api.ask_for_a_narration(sam, token=sam_token)

    assert again.status_code == 200, again.text
    assert again.json()["text"] == made.json()["text"]
    # `LLM-R18`, `LLM-R22`: what comes back is the answer made at 09:00, so it names that time.
    assert again.json()["made_at"] == made.json()["made_at"] == NINE_IN_THE_MORNING.isoformat()
    # `LLM-R18`, `LLM-R25`: one call reached the provider, one answer was stored, one call recorded.
    assert len(provider.requests) == 1
    assert len(await narration.answer_rows(database)) == 1
    assert len(await narration.call_rows(database)) == 1


@pytest.mark.anyio
async def test_LLM_S15_an_answer_that_names_an_amount_of_its_own_is_discarded_whole(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S15`, `LLM-R19`, `LLM-R20`: thrown away whole, the insights left, the record says so."""
    with FakeModel() as provider:
        provider.reply = THE_INVENTED_AMOUNT_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            before = (await insights.read_the_list(sam, limit=20)).json()

            asked = await api.ask_for_a_narration(sam, token=sam_token)

            assert asked.status_code == 200, asked.text
            assert asked.json()["outcome"] == "DISCARDED"
            assert asked.json()["text"] is None
            assert "$9,999.00" in asked.json()["reason"]
            # `LLM-R21`: what is left is `007`'s own findings, exactly as they were.
            assert [one["insight"]["rule"] for one in before["insights"]] == ["BANK_FEES"]
            assert (await insights.read_the_list(sam, limit=20)).json() == before

    # `LLM-R20`, `LLM-R25`: the answer was thrown away rather than stored, and the call says so.
    assert await narration.answer_rows(database) == []
    recorded = await narration.call_rows(database)
    assert len(recorded) == 1
    assert recorded[0]["outcome"] == "DISCARDED"
    assert "$9,999.00" in str(recorded[0]["reason"])


@pytest.mark.anyio
async def test_LLM_S16_a_narration_arrives_as_text_and_changes_no_figure_beside_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S16`, `LLM-R21`: the words as they were written, and every figure beside them unchanged.

    The label "AI-generated summary" is the card's, which slice 10.6 draws; what is held here is the
    other half of the scenario — that a narration replaces nothing: the seven panels, the insights
    and the forecast answer exactly what they answered before it was asked for.
    """
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            panels = await dashboard.read_every_panel(sam)
            the_insights = (await insights.read_the_list(sam, limit=20)).json()
            the_forecast = (await forecast.read_forecast(sam)).json()

            asked = await api.ask_for_a_narration(sam, token=sam_token)

            assert asked.status_code == 200, asked.text
            assert asked.json()["text"] == THE_REPLY
            assert "<" not in str(asked.json()["text"])
            assert await dashboard.read_every_panel(sam) == panels
            assert (await insights.read_the_list(sam, limit=20)).json() == the_insights
            assert (await forecast.read_forecast(sam)).json() == the_forecast


@pytest.mark.anyio
async def test_LLM_S17_a_narration_names_the_model_that_made_it_and_when_it_was_made(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`LLM-S17`, `LLM-R22`: read back an hour later, it still names the model and that time."""
    clock.set(NINE_IN_THE_MORNING)
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            made = await api.ask_for_a_narration(sam, token=sam_token)
            clock.set(TEN_IN_THE_MORNING)
            read = await api.read_the_narration(sam)

    assert made.status_code == 200, made.text
    assert read.status_code == 200, read.text
    assert read.json() == made.json()
    assert read.json()["model"] == MODEL_NAME
    assert read.json()["made_at"] == NINE_IN_THE_MORNING.isoformat()
    assert read.json()["prompt_tokens"] == provider.prompt_tokens
    assert read.json()["completion_tokens"] == provider.completion_tokens


@pytest.mark.anyio
async def test_LLM_S18_a_viewer_asks_for_their_own_narration_and_changes_no_figure(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S18`, `LLM-R23`: a Viewer is answered; every write behind the screen refuses them."""
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            made = await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            await identity.add_member(
                database, login_name="priya", created_at=NOW, role=Role.VIEWER
            )
            rows_before = await accounts.transaction_rows(database)

            async with api.joined(app, login_name="priya") as (priya, priya_token):
                asked = await api.ask_for_a_narration(priya, token=priya_token)
                refused = (
                    await api.change_narration_settings(priya, token=priya_token, daily_limit=5),
                    await accounts.create_transaction(
                        priya,
                        token=priya_token,
                        account_id=made.shared,
                        amount="-1.00",
                        description="A VIEWER'S OWN PURCHASE",
                    ),
                )
                their_body = the_payload_of(provider.requests[-1])

    assert asked.status_code == 200, asked.text
    assert asked.json()["text"] == THE_REPLY
    refused_settings, refused_write = refused
    assert refused_settings.status_code == 403
    assert refused_settings.json()["error"]["code"] == "forbidden"
    # `LLM-R02`, `IDN-R50`, section 6: the refusal names the role that may act, and the caller's own
    # code is not in it.
    assert "Only an Owner can change these." in refused_settings.json()["error"]["message"]
    assert Role.VIEWER.value not in refused_settings.json()["error"]["message"]
    # And the write behind the screen is refused by the accounts area, whose words this pass
    # does not change.
    assert refused_write.status_code == 403
    assert refused_write.json()["error"]["code"] == "forbidden"
    # `LLM-R17`, `LLM-R23`: a Viewer's own narration is their own figures, and nothing moved.
    assert PRIVATE_SPENT not in their_body
    assert await accounts.transaction_rows(database) == rows_before


@pytest.mark.anyio
async def test_LLM_S07_the_provider_that_does_not_answer_leaves_a_failed_call_and_the_page_working(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`LLM-S07`, `LLM-R09`, `LLM-R24`: the deadline, the one retry, the refusal and the record."""
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        provider.delay = JUST_PAST_IT
        app = api.app_on(database, clock=clock, narration_deadline=A_SHORT_DEADLINE)
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            panels = await dashboard.read_every_panel(sam)

            asked = await api.ask_for_a_narration(sam, token=sam_token)

            assert asked.status_code == 502
            assert asked.json()["error"]["code"] == "narration_provider_unreachable"
            assert "did not answer" in asked.json()["error"]["message"]
            # `LLM-R09`: every other panel on the page still works.
            assert await dashboard.read_every_panel(sam) == panels

    # `LLM-R09`: the deadline was met once and the call retried once, so two attempts were made.
    assert len(provider.requests) == 2
    # `LLM-R24`, `LLM-R25`: the failure is recorded with its reason and the payload's fingerprint.
    recorded = await narration.call_rows(database)
    assert len(recorded) == 1
    assert recorded[0]["outcome"] == "FAILED"
    assert recorded[0]["model"] == MODEL_NAME
    assert recorded[0]["prompt_tokens"] is None
    assert recorded[0]["completion_tokens"] is None
    assert "did not answer" in str(recorded[0]["reason"])
    assert recorded[0]["payload_fingerprint"] != ""
    assert await narration.answer_rows(database) == []


@pytest.mark.anyio
async def test_narration_off_is_refused_and_nothing_is_sent(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-R01`: while the switch is off there is no narration, and no request leaves."""
    with FakeModel() as provider:
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            asked = await api.ask_for_a_narration(sam, token=sam_token)
            read = await api.read_the_narration(sam)

    for response in (asked, read):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "narration_is_off"
    assert provider.requests == ()
    assert await narration.call_rows(database) == []


@pytest.mark.anyio
async def test_the_daily_limit_refuses_before_the_provider_is_reached(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-R10`, `LLM-S03`: the household's own day, refused with when it resets, nothing sent."""
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider, daily_limit=2)
            for _ in range(2):
                await narration.add_call(
                    database,
                    household_id=await the_household_id(database),
                    member_id=await the_member_id(database, "sam"),
                    at=NOW,
                )

            asked = await api.ask_for_a_narration(sam, token=sam_token)

    assert asked.status_code == 409
    assert asked.json()["error"]["code"] == "daily_limit_reached"
    assert asked.json()["error"]["resets_at"] == THE_RESET.isoformat()
    assert provider.requests == ()


@pytest.mark.anyio
async def test_a_stored_answer_older_than_the_window_is_asked_for_again(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-R18`: the window is twenty-four hours, so an answer older than that is not reused."""
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            await narration.add_answer(
                database,
                household_id=await the_household_id(database),
                member_id=await the_member_id(database, "sam"),
                made_at=NOW - REUSE_WINDOW - timedelta(minutes=1),
                payload_fingerprint=(await api.read_narration_preview(sam)).json()["fingerprint"],
                text=AN_ANSWER_ALREADY_STORED,
            )

            asked = await api.ask_for_a_narration(sam, token=sam_token)

    assert asked.status_code == 200, asked.text
    assert asked.json()["text"] == THE_REPLY
    assert len(provider.requests) == 1
    assert len(await narration.answer_rows(database)) == 2


@pytest.mark.anyio
async def test_a_reused_answer_is_answered_even_when_the_days_limit_is_reached(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-R18` with `LLM-R10`: a reuse makes no call, so the limit is not what answers it."""
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider, daily_limit=1)
            household_id = await the_household_id(database)
            member_id = await the_member_id(database, "sam")
            await narration.add_answer(
                database,
                household_id=household_id,
                member_id=member_id,
                made_at=NOW,
                payload_fingerprint=(await api.read_narration_preview(sam)).json()["fingerprint"],
                text=AN_ANSWER_ALREADY_STORED,
            )
            await narration.add_call(
                database, household_id=household_id, member_id=member_id, at=NOW
            )

            asked = await api.ask_for_a_narration(sam, token=sam_token)

    assert asked.status_code == 200, asked.text
    assert asked.json()["text"] == AN_ANSWER_ALREADY_STORED
    assert provider.requests == ()
    assert len(await narration.call_rows(database)) == 1


@pytest.mark.anyio
async def test_a_stored_answer_belongs_to_the_member_it_was_made_for(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-R17`, `LLM-R18`: two members with the same figures are two narrations, not one."""
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_figures(database, sam, token=sam_token, private=False)
            await narration_is_on(sam, token=sam_token, provider=provider)
            await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.OWNER)

            mine = await api.ask_for_a_narration(sam, token=sam_token)
            assert mine.status_code == 200, mine.text

            async with api.joined(app, login_name="pat") as (pat, pat_token):
                theirs = await api.ask_for_a_narration(pat, token=pat_token)

    assert theirs.status_code == 200, theirs.text
    # The two bodies are the same body — the same figures and the same date — and still two calls,
    # because a narration is the narration of the member who asked for it.
    assert the_payload_of(provider.requests[0]) == the_payload_of(provider.requests[1])
    assert len(provider.requests) == 2
    assert len(await narration.answer_rows(database)) == 2
