"""The payload preview over real HTTP: `LLM-S09`, `S10` (slice 10.3).

The route is called, and the body it answers with is read back as JSON and searched — because
`LLM-R14` makes the preview *the exact body that would be sent* and `LLM-S10` makes what is not in
it a fact to be checked rather than promised. The household is a real one: an account and a month of
its own spending written through the accounts area's own route, a bill added through the bills
area's, and a finding written through the insights area's own store — so every figure in the body is
one another area computed, and the narration area contributes the shape and nothing else.

**The clock is the approved mocks' own** (`PLAN.md` section 7, phase 10): 15 Nov 2026, 15:00 where
the household is, which is 20:00 UTC — so the month is November 2026 and the reference date is the
15th, the day the folder's payload is drawn at.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime

import httpx
import pytest
import sqlalchemy as sa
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
from spendle.narration.domain.payload import THE_INSTRUCTION
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from tests.support import accounts, api, bills, categories, identity, insights
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: 15 Nov 2026, 20:00 UTC — the mocks' own clock, which is 15:00 in the household's zone.
NOW = datetime(2026, 11, 15, 20, 0, tzinfo=UTC)
CHECKING = "Everyday Checking"
UTILITIES = "Utilities"
GROCERIES = "Groceries"
#: `BIL-R13`: the bill's own facts, and the date it falls due on — inside `BIL-R33`'s thirty days.
THE_BILL_DUE = "2026-11-19"
THE_BILL_AMOUNT = "-64.50"
#: `INS-R20`: the sentence the engine wrote for the finding this file stores, whose two amounts are
#: the figures the payload has to carry (`LLM-R12`) and whose words it must not (`LLM-R13`).
THE_SENTENCE = "Fees has cost $90.00 over 90 days — $30.00 a month in fees."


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
    database: TestDatabase, browser: httpx.AsyncClient, *, token: str
) -> None:
    """One household with a month's spending, a bill due soon and an open finding.

    Every figure arrives through the area that owns it: two transactions by the accounts area's own
    route, a bill by the bills area's, and a finding through the insights area's own store — which
    is what makes the body the preview answers with a description of this household rather than of
    the narration area's idea of one.
    """
    made = await accounts.create_account(browser, token=token, name=CHECKING)
    assert made.status_code == 201, made.text
    account_id = str(made.json()["account"]["id"])
    held = (await categories.read_categories(browser)).json()["categories"]
    groceries = str(categories.of_name(held, name=GROCERIES)["id"])
    utilities = str(categories.of_name(held, name=UTILITIES)["id"])

    for amount, description, category_id in (
        ("-80.00", "WHOLE FOODS", groceries),
        ("-20.00", "A COFFEE", None),
    ):
        written = await accounts.create_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-11-05",
            amount=amount,
            description=description,
            payee="a payee nobody may send",
            note="a note nobody may send",
            category_id=category_id,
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


def the_finding(household_id: str) -> Insight:
    """`INS-R01`, `INS-R20`: one open finding, whose sentence names the two amounts it rests on.

    Its evidence is a month row, which is the one kind of row `INS-R13` never has to judge — a month
    is in no account — so the finding is in every member's reach and the payload's insight list is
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


@pytest.mark.anyio
async def test_LLM_S09_the_payload_holds_the_households_own_figures(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S09`, `LLM-R12`, `LLM-R14`: the four lists of figures, and the request they make up.

    The body the route answers with is the request's own body (`spendle.narration.domain.exchange`),
    so what is asserted here is what a provider would receive in slice 10.4: the month's category
    totals, the forecast's figures with their labels, the bill's category, amount and due date, and
    the insight's rule with the amounts its sentence prints. The instruction sent beside it is
    `LLM-R16`'s, and the same body comes back twice (`LLM-R15`).
    """
    async with api.signed_in(app) as (browser, token):
        await a_month_of_figures(database, browser, token=token)
        answered = await api.read_narration_preview(browser)

    assert answered.status_code == 200, answered.text
    shown = answered.json()
    assert shown["month"] == "2026-11"
    assert shown["as_of"] == "2026-11-15"
    assert shown["instruction"] == THE_INSTRUCTION
    body = json.loads(shown["payload"])

    # `LLM-R12`: the month's category totals, each with the category's own name, and the money no
    # category holds as a row of its own (`CAT-R33`).
    assert {"name": "Groceries", "spent": "-80.00"} in body["categories"]
    assert {"name": "Uncategorized", "spent": "-20.00"} in body["categories"]
    assert all(set(one) == {"name", "spent"} for one in body["categories"])

    # `LLM-R12`: the forecast's period figures, each with its label, and the pay period's low point.
    labels = [one["label"] for one in body["forecast"]]
    assert "November 2026, actual" in labels
    assert "November 2026, committed" in labels
    assert "November 2026, projected" in labels
    assert all("amount" in one for one in body["forecast"])

    # `LLM-R12`, `D30`: the bill's category, its amount and its due date — and no name.
    assert {"category": "Utilities", "amount": THE_BILL_AMOUNT, "due": THE_BILL_DUE} in body[
        "bills"
    ]

    # `LLM-R12`: the insight's rule, its severity, and the amounts its own sentence prints — the
    # sentence's words are not sent (`LLM-R13`), and its two amounts are.
    assert body["insights"] == [
        {"rule": "BANK_FEES", "severity": "INFO", "figures": ["90.00", "30.00"]}
    ]

    # `LLM-R15`: the same figures and the same reference date are the same body, twice over.
    async with api.joined(app) as (again, _token):
        second = await api.read_narration_preview(again)

    assert second.json()["payload"] == shown["payload"]
    assert second.json()["fingerprint"] == shown["fingerprint"]


@pytest.mark.anyio
async def test_LLM_S10_the_payload_holds_no_description_payee_name_or_id(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S10`, `LLM-R13`, `D30`: the body searched for every kind of text that may not leave.

    The household's rows carry a description, a payee, a note, an account name, a member's name, a
    bill's name and a sentence, and its ids are all real — so each of them is something this body
    would carry if it were built from the rows rather than from their summary figures.
    """
    async with api.signed_in(app) as (browser, token):
        await a_month_of_figures(database, browser, token=token)
        shown = (await api.read_narration_preview(browser)).json()

    household = await identity.the_household(database)
    member = await identity.member_row(database, "sam")
    held = await narration_identifiers(database)
    body = shown["payload"]

    for forbidden in (
        "WHOLE FOODS",
        "A COFFEE",
        "a payee nobody may send",
        "a note nobody may send",
        CHECKING,
        "Broadband",
        "has cost",
        "Sam",
        str(household["id"]),
        str(member["id"]),
        *held,
    ):
        assert forbidden not in body, f"the body carries {forbidden!r}"


async def narration_identifiers(database: TestDatabase) -> tuple[str, ...]:
    """Every id the body's rows are keyed by, which `LLM-R13` keeps out of it.

    A category, a bill, an account and a finding are each named in the body by something a person
    reads — a name, an amount, a date — and never by the id the row carries, so each id is searched
    for as well as each name.
    """
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "SELECT id FROM categories UNION ALL SELECT id FROM bills"
                " UNION ALL SELECT id FROM accounts UNION ALL SELECT id FROM insights"
            )
        )
        return tuple(str(row[0]) for row in found)
