"""The record each call leaves, as an Owner reads it: `LLM-S19`, `S20` (slice 10.5).

The panel under the settings on Settings → Narration is the Owner's (`calls.html`), and this is the
read behind it: the calls this household made, each with the six facts `LLM-R24` records and with
neither the payload nor the narration, and the two outcomes that are easy to get wrong — a discard
is a row marked `DISCARDED` with its reason (`LLM-R20`), and a reuse is **no row at all**
(`LLM-R25`).

**Three of this file's own decisions, each said out loud.**

- **The reply is this file's own, not `FakeModel.REPLY`.** `LLM-R19` throws away an answer that
  names an amount the body does not hold, and the fake's default reply names amounts this file's
  household does not have — so the knob is set to a reply whose amount this file's body holds, and
  the scenario that needs an invented amount sets one with exactly one.
- **A Member and a Viewer are refused the read.** `LLM-S19` and `S20` say nothing about who reads,
  and `LLM-R20` makes the record how a provider that invents figures becomes visible *to the
  Owner*; the approved `calls.html` says the list is the Owner's. That decision is held here as the
  refusal it is.
- **The window and the cap are `calls.html`'s.** The panel draws *Last 30 days* and a list rather
  than a pager, so the read answers the newest calls of the last thirty days (`CALLS_WINDOW`) up to
  `THE_MOST_ROWS` of them, and a call older than the window is not in the answer.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.narration.domain.calls import CALLS_WINDOW, THE_MOST_ROWS
from spendle.shared.domain.viewer import Role
from tests.support import accounts, api, categories, identity, narration
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.llm_fake import FakeModel
from tests.support.llm_fake.server import MODEL_NAME

#: 15 Nov 2026, 20:00 UTC — the mocks' own clock, which is 15:00 in the household's zone.
NOW = datetime(2026, 11, 15, 20, 0, tzinfo=UTC)
CHECKING = "Everyday Checking"
GROCERIES = "Groceries"
#: `ACC-R55`: the month's spending, written as the body carries it. `LLM-R19` compares by magnitude,
#: so the reply below names the same figure as a person writes money.
SPENT = "-80.00"
#: `LLM-R19`: a reply that names only an amount this file's body holds, so it is kept as it stands.
THE_REPLY = "November has cost $80.00 so far."
#: `LLM-R19`, `LLM-S20`: the same reply with one amount the body does not hold.
THE_INVENTED_AMOUNT_REPLY = (
    "November has cost $80.00 so far, and $9,999.00 on something else entirely."
)
#: `LLM-R24`: the six facts a row holds, and the one it holds only where there is something to say.
THE_FACTS_A_ROW_HOLDS = frozenset(
    {
        "at",
        "member",
        "model",
        "prompt_tokens",
        "completion_tokens",
        "outcome",
        "reason",
        "payload_fingerprint",
    }
)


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


async def a_month_of_spending(
    database: TestDatabase, browser: httpx.AsyncClient, *, token: str
) -> str:
    """One household with a month's spending, through the areas that own it.

    A call record is about a call rather than about the figures, so this file needs one figure and
    no more: the account is the accounts area's own row and the transaction is the accounts area's
    own act, which is what makes the body a narration is judged against a real one.
    """
    shared = await accounts.create_account(browser, token=token, name=CHECKING)
    assert shared.status_code == 201, shared.text
    account_id = str(shared.json()["account"]["id"])
    held = (await categories.read_categories(browser)).json()["categories"]
    groceries = str(categories.of_name(held, name=GROCERIES)["id"])
    written = await accounts.create_transaction(
        browser,
        token=token,
        account_id=account_id,
        posted_date="2026-11-05",
        amount=SPENT,
        description="WHOLE FOODS",
        category_id=groceries,
    )
    assert written.status_code == 201, written.text
    return account_id


async def narration_is_on(
    client: httpx.AsyncClient, *, token: str, provider: FakeModel, daily_limit: int = 20
) -> None:
    """The settings screen's own order (`LLM-R04`, `D34`): the address, the model, then the body."""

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


async def the_household_id(database: TestDatabase) -> str:
    """The household's own id, which a record is scoped by."""
    return str((await identity.the_household(database))["id"])


async def the_member_id(database: TestDatabase, login_name: str) -> str:
    """One member's id, which is what a record names the member who asked by."""
    return str((await identity.member_row(database, login_name))["id"])


@pytest.mark.anyio
async def test_LLM_S19_a_call_is_read_with_the_six_facts_and_nothing_it_may_not_hold(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S19`, `LLM-R24`: the six facts a row holds, and the two texts it never holds.

    The time, the member, the model, the token counts, the outcome and a fingerprint of the payload.
    And, as hard as the six facts are: neither the body that was sent nor the narration that came
    back. The row's own shape is what makes that true — there is no field for either — so the shape
    is what is asserted, beside a search of the answer for the two texts themselves.
    """
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_spending(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            asked = await api.ask_for_a_narration(sam, token=sam_token)
            assert asked.status_code == 200, asked.text
            shown = (await api.read_narration_preview(sam)).json()
            read = await api.read_the_call_records(sam)

    assert read.status_code == 200, read.text
    rows = read.json()["calls"]
    assert len(rows) == 1, "one call was made, so one row is what the record holds"
    row = rows[0]
    assert set(row) == THE_FACTS_A_ROW_HOLDS, "a row holds a fact it should not, or has lost one"
    # `LLM-R24`: the time, the member, the model, the tokens, the outcome and the fingerprint.
    assert row["at"] == NOW.isoformat()
    assert row["member"]["id"] == await the_member_id(database, "sam")
    assert row["member"]["name"] == "Sam"
    assert row["member"]["role"] == Role.OWNER.value
    assert row["model"] == MODEL_NAME
    assert row["prompt_tokens"] == provider.prompt_tokens
    assert row["completion_tokens"] == provider.completion_tokens
    assert row["outcome"] == "SUCCEEDED"
    assert row["reason"] is None
    # `LLM-R15`, `LLM-R24`: the fingerprint is of the body the preview would send, so the body can
    # be reproduced without being kept.
    assert row["payload_fingerprint"] == shown["fingerprint"] != ""
    # `LLM-R24`: neither the narration's words nor the body's own figure are anywhere in the answer.
    assert THE_REPLY not in read.text, "the narration was recorded"
    assert SPENT not in read.text, "the payload's own figure reached the record"
    assert read.json()["since"] == (NOW - CALLS_WINDOW).isoformat()


@pytest.mark.anyio
async def test_LLM_S20_a_reuse_leaves_no_record_and_a_discard_leaves_one_marked_discarded(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S20`, `LLM-R18`, `LLM-R20`, `LLM-R25`: the two outcomes that are easy to get wrong.

    One member asks twice for the same figures on the same day, so the second ask is answered from
    what is stored and leaves nothing; another member asks, with the provider inventing an amount,
    so that call is a row marked `DISCARDED` with the reason it was thrown away for.
    """
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_spending(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            await identity.add_member(database, login_name="alex", created_at=NOW)
            made = await api.ask_for_a_narration(sam, token=sam_token)
            reused = await api.ask_for_a_narration(sam, token=sam_token)
            provider.reply = THE_INVENTED_AMOUNT_REPLY
            async with api.joined(app, login_name="alex") as (alex, alex_token):
                thrown_away = await api.ask_for_a_narration(alex, token=alex_token)
            read = await api.read_the_call_records(sam)

    assert made.status_code == 200, made.text
    assert reused.status_code == 200, reused.text
    assert thrown_away.status_code == 200, thrown_away.text
    assert thrown_away.json()["outcome"] == "DISCARDED"
    # `LLM-R25`: the reuse made no call, so the provider saw one request from sam and one from alex.
    assert len(provider.requests) == 2
    rows = read.json()["calls"]
    assert len(rows) == 2, "the reuse left a row"
    # Both calls were made at the clock's own instant, so which of the two comes first is the
    # tie-break's business rather than the panel's: what is held here is who each row belongs to and
    # what each one came to. The order itself is held in the test below, where the instants differ.
    by_member = {row["member"]["name"]: row for row in rows}
    assert set(by_member) == {"Sam", "Alex"}
    assert by_member["Sam"]["outcome"] == "SUCCEEDED"
    assert by_member["Sam"]["reason"] is None
    assert by_member["Alex"]["outcome"] == "DISCARDED"
    # `LLM-R20`: the discard says why, which is what makes an inventing provider visible.
    assert "$9,999.00" in by_member["Alex"]["reason"]
    assert by_member["Alex"]["payload_fingerprint"] == by_member["Sam"]["payload_fingerprint"], (
        "the two members asked about the same figures, so the same body was sent"
    )


@pytest.mark.anyio
async def test_a_member_and_a_viewer_are_refused_the_call_records(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-R20`: the record is the Owner's, because it is how an inventing provider is seen.

    Nothing is sent by reading it either: the record is a table, so a read of it makes no call and
    cannot move the day's limit.
    """
    with FakeModel() as provider:
        provider.reply = THE_REPLY
        async with api.signed_in(app) as (sam, sam_token):
            await a_month_of_spending(database, sam, token=sam_token)
            await narration_is_on(sam, token=sam_token, provider=provider)
            await identity.add_member(database, login_name="alex", created_at=NOW)
            await identity.add_member(
                database, login_name="priya", created_at=NOW, role=Role.VIEWER
            )
            asked = await api.ask_for_a_narration(sam, token=sam_token)
            mine = await api.read_the_call_records(sam)
            async with api.joined(app, login_name="alex") as (alex, _):
                theirs = await api.read_the_call_records(alex)
            async with api.joined(app, login_name="priya") as (priya, _):
                viewers = await api.read_the_call_records(priya)

    assert asked.status_code == 200, asked.text
    assert mine.status_code == 200, mine.text
    assert len(mine.json()["calls"]) == 1
    for response, role in ((theirs, Role.MEMBER), (viewers, Role.VIEWER)):
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "forbidden"
        # `LLM-R02`, `IDN-R50`: the role that may read is named, and no caller's code is in it.
        assert "Only an Owner can read these requests." in response.json()["error"]["message"]
        assert role.value not in response.json()["error"]["message"]
    assert len(provider.requests) == 1, "reading the record asked a provider something"


@pytest.mark.anyio
async def test_the_record_is_the_last_thirty_days_newest_first(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`calls.html`: a recent list rather than an archive — the window, and the newest first.

    No provider is needed here: a read of the record asks nothing, which is what makes the two tests
    that do reach one the whole of this file's use of the fake.
    """
    async with api.signed_in(app) as (sam, _):
        household_id = await the_household_id(database)
        member_id = await the_member_id(database, "sam")
        for made_at in (NOW - timedelta(days=1), NOW - timedelta(hours=1), NOW):
            await narration.add_call(
                database, household_id=household_id, member_id=member_id, at=made_at
            )
        # One call just outside the window, which the panel does not draw.
        await narration.add_call(
            database,
            household_id=household_id,
            member_id=member_id,
            at=NOW - CALLS_WINDOW - timedelta(minutes=1),
        )
        read = await api.read_the_call_records(sam)

    assert read.status_code == 200, read.text
    assert read.json()["since"] == (NOW - CALLS_WINDOW).isoformat()
    assert [row["at"] for row in read.json()["calls"]] == [
        NOW.isoformat(),
        (NOW - timedelta(hours=1)).isoformat(),
        (NOW - timedelta(days=1)).isoformat(),
    ]


@pytest.mark.anyio
async def test_the_panel_draws_the_newest_rows_and_no_more(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`calls.html`: a month at the daily limit is more rows than a panel draws, so the newest win.

    The cap is this read's own constant rather than a requirement's, which is why it is held here:
    the panel is a panel, and a household that asked twenty times a day for a month would otherwise
    be answered with six hundred rows nobody reads.
    """
    async with api.signed_in(app) as (sam, _):
        household_id = await the_household_id(database)
        member_id = await the_member_id(database, "sam")
        for minutes_ago in range(THE_MOST_ROWS + 1):
            await narration.add_call(
                database,
                household_id=household_id,
                member_id=member_id,
                at=NOW - timedelta(minutes=minutes_ago),
            )
        read = await api.read_the_call_records(sam)

    rows = read.json()["calls"]
    assert len(rows) == THE_MOST_ROWS
    assert rows[0]["at"] == NOW.isoformat()
    assert rows[-1]["at"] == (NOW - timedelta(minutes=THE_MOST_ROWS - 1)).isoformat()
    assert (NOW - timedelta(minutes=THE_MOST_ROWS)).isoformat() not in [
        row["at"] for row in rows
    ], "the oldest call of the window is in the answer, so the cap is not the newest rows"
