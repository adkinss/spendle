"""The insights over real HTTP — slice 7.4g1's half, and the four routes a screen reaches.

`INS-S29` to `S34` over the wire, and `INS-S28`'s first half: the list, one finding, the dismiss and
the snooze, over the application `entrypoints/api.py` builds. Until this slice the area had no HTTP
layer at all and no place in the composition root — `entrypoints/api.py` built five areas'
databases and not this one's — so what these tests can say that seven sub-slices could not is that a
screen is served at all, and that what it is served is what the acts answer.


**The one computation, read twice.** `SPD-R36` asks an answer to be the same one however it is
reached, so the first test is the forecast's own shape: the same household's findings are read
through the route a screen calls and through `ReadTheList`, which is the act, and every figure the
answer carries — the page, the totals, the savings, each rule's line, every row's state and severity
and its freshness — is one answer. What `INS-R31` adds is asserted by name, because it is this
phase's last requirement: each row carries the severity *in words*, and the two severities the
approved sheet draws in one colour do not read as one word.


**A viewer may act, and no route asks a role.** `INS-R25` makes both acts open to a `VIEWER`, and
`INS-S28` has one dismissing a finding and every other member still seeing it. `writes=True` is on
both `POST`s because a write carries the session's own token (`IDN-R41`), which is a fact about the
token and not about the role.


**What is not here.** No trigger runs the engine (`INS-R09` is 7.4g2's), so the findings these tests
read are ones `store_findings` wrote through the real store — the arrangement 7.4c to 7.4f already
use. `INS-S24` is 7.4h's.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest
from starlette.types import ASGIApp

from spendle.insights.application.states import INSIGHT_DISMISSED_KIND, DismissTheInsight
from spendle.insights.application.the_list import ReadTheList
from spendle.insights.domain.insight import Estimate, RuleName, Severity
from spendle.insights.domain.states import State
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.insights import (
    NOW,
    a_finding,
    dismiss_the_finding,
    our_database,
    read_the_finding,
    read_the_list,
    snooze_the_finding,
    store_findings,
    the_acts_of_kind,
)

#: `INS-R27`: the window a test reads a page with, and the one it reads one row of it with.
A_PAGE = 10
#: `INS-R24`: the window a snooze is set for, which is inside the ninety days the rule allows.
A_WEEK = 7


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The whole application, built as the entrypoint builds it (`PLAN.md` section 3).

    The clock is the phase's own fixed instant, so the state a finding is in and the instant every
    row names are facts about how this area reads rather than about the day the suite ran
    (`FCT-R03`, `SPD-R05`).
    """
    return api.app_on(database, clock=FixedClock(NOW))


async def the_household_id(database: TestDatabase) -> str:
    """The one household setup made, which the findings a test arranges belong to (`IDN-R01`)."""
    return str((await identity.the_household(database))["id"])


async def the_member(
    database: TestDatabase, *, login_name: str = "sam", role: Role = Role.OWNER
) -> Viewer:
    """The member behind a request, as the identity area resolves one (`IDN-R48`, `SPD-R10`)."""
    household = await identity.the_household(database)
    member = await identity.member_row(database, login_name)
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=role,
        time_zone=str(household["time_zone"]),
    )


def the_rows(facts: dict[str, Any]) -> list[dict[str, Any]]:
    """The list's rows, which is the part of an answer most of these assertions are about."""
    return list(facts["insights"])


def the_hidden(facts: dict[str, Any]) -> dict[str, int]:
    """`INS-R26`: how many are hidden from this member, by the state they are hidden under."""
    return {str(one["state"]): int(one["count"]) for one in facts["hidden"]}


def the_per_rule(facts: dict[str, Any]) -> list[tuple[str, int, int]]:
    """`INS-R28`: each rule's own line, as the route carries it."""
    return [
        (str(one["rule"]), int(one["raised"]), int(one["withheld"])) for one in facts["per_rule"]
    ]


def the_estimate(held: dict[str, Any] | None) -> tuple[int, str, str] | None:
    """`INS-R04`: an estimate as the route carries it — its amount, its period and its words."""
    if held is None:
        return None
    return (int(held["amount_minor"]), str(held["period"]), str(held["in_words"]))


@pytest.mark.anyio
async def test_INS_S29_to_S34_the_route_answers_what_the_read_answers(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-S29` to `S34`, `INS-R26` to `R31`, `SPD-R36`: the screen and the act, one answer.

    Three findings of three severities and three estimates, one dismissed with a reason, are read
    twice: through `GET /api/insights`, which is what a screen calls, and through `ReadTheList`,
    which is the act. The page, the window, the open total, every reason a finding is hidden, the
    savings figure with its period, each rule's own line, every row's state and every row's
    severity in words are the same on both sides — which is what "one computation" means rather
    than two answers that happen to agree today. The figures are asserted beside that too, so the
    test reads as the answer rather than as a comparison of two things that might both be wrong.
    """
    async with api.signed_in(app) as (browser, _token):
        household_id = await the_household_id(database)
        findings = [
            a_finding(
                household_id,
                severity=Severity.ALERT,
                reference="the alert",
                estimate=Estimate(amount=Money.from_minor(9000)),
            ),
            a_finding(
                household_id,
                severity=Severity.WARNING,
                reference="the warning",
                estimate=Estimate(amount=Money.from_minor(1599)),
            ),
            a_finding(
                household_id,
                severity=Severity.INFO,
                reference="the info",
                raised_at=NOW - timedelta(hours=3),
                estimate=Estimate(amount=Money.from_minor(300)),
            ),
        ]
        await store_findings(database, household_id, findings)
        sam = await the_member(database)
        async with our_database(database) as (mine, clock):
            dismissed = await DismissTheInsight(database=mine, clock=clock)(
                viewer=sam, insight_id=findings[1].id, reason="not our sort of thing"
            )
            assert dismissed.state is State.DISMISSED
            read = await ReadTheList(database=mine, clock=clock)(viewer=sam, limit=A_PAGE, offset=0)

        answered = await read_the_list(browser, limit=A_PAGE)
        alone = await read_the_finding(browser, findings[0].id)

    assert answered.status_code == 200, answered.text
    facts: dict[str, Any] = answered.json()

    # The page and the window it came from (`INS-R27`), against the act that answered the same read.
    assert [one["insight"]["id"] for one in the_rows(facts)] == [
        one.insight.id for one in read.page.items
    ]
    assert (facts["limit"], facts["offset"]) == (read.page.limit, read.page.offset) == (A_PAGE, 0)
    assert facts["total"] == read.page.total == 3
    assert facts["has_more"] is read.page.has_more is False

    # What the list counts and what it says is hidden (`INS-R26`), every reason named.
    assert facts["open_total"] == read.totals.open == 2
    assert the_hidden(facts) == {one.state.value: one.count for one in read.totals.hidden}
    assert the_hidden(facts) == {"DISMISSED": 1, "SNOOZED": 0}

    # What the findings are worth a month, as an estimate and never money saved (`INS-R29`).
    assert (facts["savings"]["amount_minor"], facts["savings"]["period"]) == (
        read.savings.amount.minor_units,
        read.savings.period.value,
    )
    assert (facts["savings"]["amount_minor"], facts["savings"]["period"]) == (10899, "MONTH")
    # `INS-R04`: the label carries the word that marks it a guess, which is now "about".
    assert "about" in facts["savings"]["in_words"]

    # Each rule's own line (`INS-R28`), all six of them, noughts and all.
    assert the_per_rule(facts) == [
        (one.rule.value, one.raised, one.withheld) for one in read.per_rule
    ]
    assert [one[0] for one in the_per_rule(facts)] == [rule.value for rule in RuleName]

    # The order `INS-R27` asks for, and the words `INS-R31` asks for: alerts first, and words that
    # differ between the two severities the approved sheet draws in one colour.
    assert [one["insight"]["severity"] for one in the_rows(facts)] == ["ALERT", "WARNING", "INFO"]
    assert [one["insight"]["severity_text"] for one in the_rows(facts)] == [
        "Alert",
        "Warning",
        "Info",
    ]

    # One row, read as the card draws it: its own sentence and the rows that sentence rests on
    # (`INS-R02`, `INS-R03`), the state the member set and the words they gave (`INS-R22`), and the
    # data behind it (`INS-R30`). The row is found by id rather than by rule, because the three
    # arranged findings are three findings of one rule.
    the_alert = next(one for one in the_rows(facts) if one["insight"]["id"] == findings[0].id)
    assert the_alert["insight"]["explanation"] == findings[0].explanation
    assert the_alert["insight"]["evidence"] == [
        {
            "kind": row.kind.value,
            "reference": row.reference,
            "label": row.label,
            "amount_minor": row.amount.minor_units,
            "on": None if row.on is None else row.on.isoformat(),
        }
        for row in findings[0].evidence
    ]
    assert the_estimate(the_alert["insight"]["estimate"]) == (
        9000,
        "MONTH",
        "about $90.00 a month",
    )
    assert the_alert["insight"]["raised_at"] == findings[0].raised_at.isoformat()
    assert the_alert["state"] == "OPEN"
    assert the_alert["reason"] is None
    assert the_alert["last_successful_sync_at"] is None

    dismissed_row = next(one for one in the_rows(facts) if one["state"] == "DISMISSED")
    assert dismissed_row["insight"]["id"] == findings[1].id
    assert dismissed_row["reason"] == "not our sort of thing"
    assert dismissed_row["set_at"] == NOW.isoformat()

    # And the same finding read on its own is the same record, which is `INS-S33`'s read of one.
    assert alone.status_code == 200, alone.text
    assert alone.json() == the_alert


@pytest.mark.anyio
async def test_INS_S28_S25_S27_a_viewer_acts_over_the_route_and_another_member_still_sees_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-S28`, `INS-S25`, `INS-S27`, `INS-R22` to `INS-R25`: a Viewer's own view, over HTTP.

    A member who may only read dismisses one finding and snoozes another, and both acts are granted:
    `INS-R25` makes a state a preference about their own view rather than a change to the money
    data, and no route here asks a role. What the Owner then reads is both findings still open,
    because `INS-R22` keeps one member's choice out of another's view — and the trail names the
    member who dismissed, because `IDN-R51` keeps what was done. A window that cannot mean anything
    is refused in the rule's own words, with the field a form marks (`INS-R24`).
    """
    async with api.signed_in(app) as (_sam_browser, _sam_token):
        household_id = await the_household_id(database)
        findings = [
            a_finding(household_id, reference="the first"),
            a_finding(household_id, reference="the second"),
        ]
        await store_findings(database, household_id, findings)

    vic_id = await identity.add_member(database, login_name="vic", created_at=NOW, role=Role.VIEWER)
    async with api.joined(app, login_name="vic") as (vic_browser, vic_token):
        # What the Viewer may read first: both findings, each naming the data behind it (`INS-R30`).
        before = await read_the_list(vic_browser, limit=A_PAGE)
        assert before.status_code == 200, before.text
        assert before.json()["open_total"] == 2
        assert {one["state"] for one in the_rows(before.json())} == {"OPEN"}

        refused = await snooze_the_finding(vic_browser, findings[1].id, token=vic_token, days=0)
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "invalid_snooze_window"
        assert refused.json()["error"]["field"] == "days"

        glued = await snooze_the_finding(vic_browser, findings[1].id, token=vic_token, days=A_WEEK)
        assert glued.status_code == 200, glued.text
        assert glued.json()["state"] == "SNOOZED"
        assert glued.json()["snoozed_until"] == (NOW + timedelta(days=A_WEEK)).isoformat()

        theirs = await dismiss_the_finding(
            vic_browser, findings[0].id, token=vic_token, reason="not for me"
        )
        assert theirs.status_code == 200, theirs.text
        assert theirs.json()["state"] == "DISMISSED"
        assert theirs.json()["reason"] == "not for me"
        assert theirs.json()["insight"]["id"] == findings[0].id

        after = await read_the_list(vic_browser, limit=A_PAGE)
        assert after.status_code == 200, after.text
        assert after.json()["open_total"] == 0
        assert the_hidden(after.json()) == {"DISMISSED": 1, "SNOOZED": 1}

    # The record of the act names the member who made it (`IDN-R51`, `INS-R22`).
    trail = await the_acts_of_kind(database, INSIGHT_DISMISSED_KIND)
    assert [one["acting_member_id"] for one in trail] == [vic_id]
    assert [str(one["details"]["insight_id"]) for one in trail] == [findings[0].id]

    # And the Owner's own view is untouched: `INS-R22` keeps one member's choice their own.
    async with api.joined(app, login_name="sam") as (owner, _token):
        mine = await read_the_list(owner, limit=A_PAGE)
    assert mine.status_code == 200, mine.text
    assert mine.json()["open_total"] == 2
    assert the_hidden(mine.json()) == {"DISMISSED": 0, "SNOOZED": 0}


@pytest.mark.anyio
async def test_INS_R28_the_two_filters_narrow_the_answer_and_a_word_outside_them_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-R28`, `INS-S31`: the state and the rule, and a word that is neither.

    The two filters combine, so each narrows the page and the total while the open total and each
    rule's own line are read over the whole list (`INS-R26`, `INS-R28`). A word outside the three
    states or the six rules is refused with a code and the field a form marks rather than quietly
    ignored: a client that asked to narrow the list and was handed all of it could not tell.
    """
    async with api.signed_in(app) as (browser, _token):
        household_id = await the_household_id(database)
        findings = [
            a_finding(household_id, rule=RuleName.BANK_FEES, reference="the fees"),
            a_finding(household_id, rule=RuleName.BANK_FEES, reference="other fees"),
            a_finding(household_id, rule=RuleName.PRICE_INCREASED, reference="the price"),
            a_finding(household_id, rule=RuleName.PRICE_INCREASED, reference="the other price"),
        ]
        await store_findings(database, household_id, findings)
        sam = await the_member(database)
        async with our_database(database) as (mine, clock):
            await DismissTheInsight(database=mine, clock=clock)(
                viewer=sam, insight_id=findings[1].id, reason=None
            )

        by_rule = await read_the_list(browser, limit=A_PAGE, rule="BANK_FEES")
        by_state = await read_the_list(browser, limit=A_PAGE, state="DISMISSED")
        both = await read_the_list(browser, limit=A_PAGE, state="DISMISSED", rule="PRICE_INCREASED")
        unknown = await read_the_list(browser, limit=A_PAGE, state="PONDERING")
        not_a_rule = await read_the_list(browser, limit=A_PAGE, rule="PONDERING")

    assert by_rule.status_code == 200, by_rule.text
    assert {one["insight"]["id"] for one in the_rows(by_rule.json())} == {
        findings[0].id,
        findings[1].id,
    }
    assert by_rule.json()["total"] == 2
    assert by_rule.json()["open_total"] == 3, "the open total is over the whole list"
    assert the_hidden(by_rule.json()) == {"DISMISSED": 1, "SNOOZED": 0}

    assert by_state.status_code == 200, by_state.text
    assert [one["insight"]["id"] for one in the_rows(by_state.json())] == [findings[1].id]
    assert by_state.json()["total"] == 1

    assert both.status_code == 200, both.text
    assert the_rows(both.json()) == [], "two filters combine, and this pair matches nothing"
    assert both.json()["total"] == 0

    assert unknown.status_code == 422, unknown.text
    assert unknown.json()["error"]["code"] == "unknown_insight_filter"
    assert unknown.json()["error"]["field"] == "state"
    assert not_a_rule.status_code == 422, not_a_rule.text
    assert not_a_rule.json()["error"]["field"] == "rule"


@pytest.mark.anyio
async def test_INS_R27_the_window_a_request_names_is_the_window_it_gets(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-R27`, `SPD-R36`: the page a request asks for, and a window that cannot mean anything.

    Three findings are read as three pages of one: each page holds one row, each says there is more
    to come except the last, and the three put back together are the whole list, each finding once —
    which is the "stable order" `INS-R27` asks for, and it is why the order is settled by the id
    before the instant. A window outside what a page can be is refused by the rule that pages
    (`spendle.shared.domain.pagination`) in this application's own words rather than by the
    framework's own idea of a bad parameter.
    """
    async with api.signed_in(app) as (browser, _token):
        household_id = await the_household_id(database)
        findings = [a_finding(household_id, reference=f"the {index}") for index in range(3)]
        await store_findings(database, household_id, findings)

        pages = [await read_the_list(browser, limit=1, offset=offset) for offset in range(3)]
        too_small = await read_the_list(browser, limit=0)
        backwards = await read_the_list(browser, limit=A_PAGE, offset=-1)
        past_the_end = await read_the_list(browser, limit=1, offset=3)

    assert [one.status_code for one in pages] == [200, 200, 200]
    assert [one.json()["has_more"] for one in pages] == [True, True, False], "the last page is last"
    assert [one.json()["total"] for one in pages] == [3, 3, 3], "the total is the whole list's"
    paged = [row["insight"]["id"] for one in pages for row in the_rows(one.json())]
    assert sorted(paged) == sorted(one.id for one in findings)
    assert len(set(paged)) == 3, "each finding appears on one page and one page only"

    assert too_small.status_code == 422, too_small.text
    assert too_small.json()["error"]["code"] == "validation_failed"
    assert "limit must be at least 1" in too_small.json()["error"]["message"]
    assert backwards.status_code == 422, backwards.text
    assert "offset must not be negative" in backwards.json()["error"]["message"]

    assert past_the_end.status_code == 200, past_the_end.text
    assert the_rows(past_the_end.json()) == []
    assert past_the_end.json()["has_more"] is False


@pytest.mark.anyio
async def test_the_routes_refuse_a_request_with_no_identity_behind_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R40`, `IDN-R48`: findings are money data, so nobody is answered with nobody asking."""
    async with api.signed_in(app) as (browser, _token):
        household_id = await the_household_id(database)
        findings = [a_finding(household_id, reference="the one")]
        await store_findings(database, household_id, findings)
        assert (await read_the_list(browser, limit=A_PAGE)).status_code == 200

    async with api.client(app) as stranger:
        listed = await read_the_list(stranger, limit=A_PAGE)
        one = await read_the_finding(stranger, findings[0].id)
        dismissed = await dismiss_the_finding(stranger, findings[0].id, token=None)

    for refused in (listed, one, dismissed):
        assert refused.status_code == 401, refused.text
        assert refused.json()["error"]["code"] == "session_expired", "the identity area's refusal"
