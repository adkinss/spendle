"""The store: the household's insights, read and written through the real three tables.

Slice 7.2 of `PLAN.md` continued. Slice 7.1 left the engine a function of records — it reads no row
and writes no row — and the three tables of `0015_insights.py` had no repository, so nothing yet
turned a run into a fact about a database. That is what this file is. What it drives is real: the
real schema, the real engine of slice 7.1 and the store in `spendle.insights.adapters.store`, and
what it arranges is a household holding rows of the other areas.

**The scenarios this file makes facts about rows.** `INS-S07` — three runs leave two insights and
no third row — is about what the tables hold, which a unit test of the engine could not show.
`INS-S11` and `INS-S12` are `INS-R11` and `INS-R12` seen in the database: an insight whose evidence
moved keeps its id and one row, and an insight whose evidence is gone is withdrawn with the
withdrawal *on the row*, which is still there to be read. `INS-S01` is the round trip — every fact
`INS-R01` names comes back out of the row it was written to. And `INS-S14` is the promise that a
run writes nothing outside its own three tables: the other areas' rows are read before the run and
after it and compared.

**The rule here is spec-shaped, and the subject is the store.** `INS-S16` is written about two
confirmed subscriptions in one category within 25 per cent of each other, so the rule below is that
rule with `007`'s own threshold, driven by the bills this file stores; every assertion is about a
row the store did or did not write, and none is about the rule's arithmetic (`INS-S06`). The
amounts are chosen so a pair is a duplicate under *either* reading of `INS-R16`'s 25 per cent —
against the larger or against the smaller amount — because which one it is is one of the two
questions slice 7.3 still awaits an answer on.

The household is the approved mock folder's: Sam Rivera's, at the folder's own clock, Wednesday 16
December 2026 at 08:00 in `America/New_York`.
"""

from __future__ import annotations

import asyncio
import itertools
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables as accounts_tables
from spendle.bills.adapters import tables as bills_tables
from spendle.categories.adapters import tables as categories_tables
from spendle.identity.adapters import tables as identity_tables
from spendle.insights.adapters import tables
from spendle.insights.adapters.store import SqlInsights
from spendle.insights.application.ports import Insights
from spendle.insights.domain.engine import RunOutcome, run_the_engine
from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    EvidenceKind,
    Finding,
    Insight,
    RuleName,
    Severity,
    bill_evidence,
    the_dedup_key,
    the_sentence,
)
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import categories as categories_api
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: The folder's clock: 16 December 2026, 08:00 where the household is (`SPD-R05`).
NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `INS-R16`'s threshold, read by the pair rule below.
WITHIN_PERCENT = 25
# `TRUNCATE` and not `DELETE`, because it fires no row trigger: every test starts on an empty
# schema, and the rows of the other areas an insight or a bill points at go with it.
TRUNCATE_ALL = sa.text(
    "TRUNCATE TABLE insights, insight_evidence, insight_states, insight_runs, accounts,"
    " balance_snapshots, transactions, categories, bills, households, members CASCADE"
)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    """Clear this area's tables and the rows of other areas' that a run reads."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends, which is the store's own shape."""
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


# --- the survey a run is computed over, and the one rule this file drives ----------------------


@dataclass(frozen=True)
class Subscription:
    """One confirmed subscription: its bill, its label, its category and its monthly rate."""

    bill_id: str
    label: str
    category: str | None
    monthly_minor: int


@dataclass(frozen=True)
class Survey:
    """`INS-R07`: the rows one run is computed over.

    The engine never reads this: a rule does, and what a rule reads is the rules' own business —
    which is why the real survey arrives with the six rules in slice 7.3 and this file reads the
    smallest one its own rule needs out of the tables the household holds. Every bill below is
    monthly, so its expected amount *is* its monthly amount; `INS-R15`'s scaling from a cadence is
    not this file's subject.
    """

    subscriptions: tuple[Subscription, ...]


class DuplicateSubscriptions:
    """`INS-R16`, in the shape of a rule: `INS-R06`'s named, separately tested computation.

    Two confirmed subscriptions in one category whose amounts are within 25 per cent of each other,
    which is `007`'s own threshold. What this file proves is the store around it: the finding's key
    is the pair's two bills, so a pair whose amount moves is one insight updated rather than two,
    and a pair that stops matching is one insight withdrawn rather than deleted.
    """

    name = RuleName.DUPLICATE_SUBSCRIPTION

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R16`: one finding per pair of the household's subscriptions that match."""
        return [
            _the_pair(first, second)
            for first, second in itertools.combinations(survey.subscriptions, 2)
            if _they_match(first, second)
        ]


def _they_match(first: Subscription, second: Subscription) -> bool:
    """`INS-R16`: one category, and two amounts within 25 per cent of each other."""
    if first.category is None or first.category != second.category:
        return False
    larger = max(abs(first.monthly_minor), abs(second.monthly_minor))
    gap = abs(abs(first.monthly_minor) - abs(second.monthly_minor))
    return gap * 100 <= larger * WITHIN_PERCENT


def _the_pair(first: Subscription, second: Subscription) -> Finding:
    """`INS-R16`: the finding for one matching pair, built from the two bills it rests on."""
    rows = (
        bill_evidence(
            bill_id=first.bill_id, label=first.label, amount=Money.from_minor(first.monthly_minor)
        ),
        bill_evidence(
            bill_id=second.bill_id,
            label=second.label,
            amount=Money.from_minor(second.monthly_minor),
        ),
    )
    smaller = min(abs(first.monthly_minor), abs(second.monthly_minor))
    return Finding(
        rule=RuleName.DUPLICATE_SUBSCRIPTION,
        severity=Severity.WARNING,
        confidence=Confidence.MEDIUM,
        confidence_measure="two amounts within 25 per cent of each other",
        explanation=the_sentence(
            f"{first.label} and {second.label} are both in {first.category}, at ",
            rows[0],
            " and ",
            rows[1],
            " a month, and the two are within 25 per cent of each other.",
        ),
        evidence=rows,
        dedup_key=the_dedup_key(
            rule=RuleName.DUPLICATE_SUBSCRIPTION, identifies=[first.bill_id, second.bill_id]
        ),
        estimate=Estimate(amount=Money.from_minor(smaller), period=EstimatePeriod.MONTH),
    )


# --- the household a run reads, in the rows of the areas that own them --------------------------


@dataclass(frozen=True)
class Arranged:
    """The rows a run reads: the household, its Owner, an account, and the bills to compare."""

    household_id: str
    member_id: str
    account_id: str


async def arranged(database: TestDatabase) -> Arranged:
    """A household with rows of its own in the other areas a run reads and must not change.

    The household is written here because it is nobody's row to make but the identity area's, and
    the member through `tests.support.identity` for the same reason; the account, its snapshot, its
    categories, its transactions and its bills go through those areas' own support, so `INS-S14`
    compares rows those areas made rather than ones this file built to suit it.
    """
    household_id = new_id()
    async with committed(database) as connection:
        await connection.execute(
            sa.insert(identity_tables.households).values(
                id=household_id,
                name="The Riveras",
                currency="USD",
                time_zone="America/New_York",
                created_at=NOW,
            )
        )
    member_id = await identity.add_member(
        database, login_name="sam", created_at=NOW, role=Role.OWNER, time_zone="America/New_York"
    )
    account_id = await accounts_api.add_account(
        database, household_id=household_id, owner_member_id=member_id, name="Everyday Checking"
    )
    await accounts_api.add_snapshot(
        database, account_id=account_id, balance_minor=214_500, balance_date=date(2026, 12, 16)
    )
    entertainment = await categories_api.add_category(
        database, household_id=household_id, name="Entertainment"
    )
    utilities = await categories_api.add_category(
        database, household_id=household_id, name="Utilities"
    )
    music = await categories_api.add_category(database, household_id=household_id, name="Music")
    await accounts_api.add_transaction(
        database,
        account_id=account_id,
        amount_minor=-1799,
        description="DISNEY PLUS 5 December",
        posted_date=date(2026, 12, 5),
        category_id=entertainment,
    )
    await accounts_api.add_transaction(
        database,
        account_id=account_id,
        amount_minor=-4200,
        description="CITY MOBILE 5 December",
        posted_date=date(2026, 12, 5),
        category_id=utilities,
    )
    # `INS-S16`'s pair, and `INS-S17`'s non-pair: the two Entertainment rows are within 25 per cent
    # of each other under either reading of `INS-R16`, the two Utilities rows are far inside it, and
    # the Music row has no one to compare with. So the data holds two findings, which is what
    # `INS-S07` counts and `INS-S12` narrows to one.
    for description, amount_minor, category_id in (
        ("DISNEY PLUS", -1799, entertainment),
        ("NETFLIX", -1599, entertainment),
        ("BROADBAND", -4000, utilities),
        ("CITY MOBILE", -4200, utilities),
        ("SPOTIFY", -1099, music),
    ):
        await add_subscription(
            database,
            household_id=household_id,
            member_id=member_id,
            description=description,
            amount_minor=amount_minor,
            category_id=category_id,
        )
    return Arranged(household_id=household_id, member_id=member_id, account_id=account_id)


async def add_subscription(
    database: TestDatabase,
    *,
    household_id: str,
    member_id: str,
    description: str,
    amount_minor: int,
    category_id: str | None,
) -> str:
    """One confirmed monthly subscription, written through the bills area's own metadata."""
    bill_id = new_id()
    async with committed(database) as connection:
        await connection.execute(
            sa.insert(bills_tables.bills).values(
                id=bill_id,
                household_id=household_id,
                description=description,
                kind="SUBSCRIPTION",
                expected_amount_minor=amount_minor,
                cadence="MONTHLY",
                next_due_date=date(2027, 1, 5),
                account_id=None,
                category_id=category_id,
                match_text=description,
                amount_tolerance_percent=0,
                state="CONFIRMED",
                candidate_id=None,
                created_at=NOW,
                created_by_member_id=member_id,
            )
        )
    return bill_id


async def change_subscription(
    database: TestDatabase, *, description: str, amount_minor: int
) -> None:
    """Move one stored bill's expected amount, which is what a price change does (`INS-R11`)."""
    async with committed(database) as connection:
        await connection.execute(
            sa.update(bills_tables.bills)
            .where(bills_tables.bills.c.description == description)
            .values(expected_amount_minor=amount_minor)
        )


async def survey_of(database: TestDatabase, held: Arranged) -> Survey:
    """`INS-R07`: the rows one run is computed over, read out of the tables the household holds.

    The subscriptions are the household's own confirmed bills with the category each sits in, so a
    run really is computed over stored data — `INS-R14`'s "read only stored data" — and moving a
    stored bill's amount is all it takes to move a finding's evidence (`INS-R11`).
    """
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(
                bills_tables.bills.c.id,
                bills_tables.bills.c.description,
                bills_tables.bills.c.expected_amount_minor,
                categories_tables.categories.c.name,
            )
            .select_from(
                bills_tables.bills.outerjoin(
                    categories_tables.categories,
                    categories_tables.categories.c.id == bills_tables.bills.c.category_id,
                )
            )
            .where(
                bills_tables.bills.c.household_id == held.household_id,
                bills_tables.bills.c.kind == "SUBSCRIPTION",
                bills_tables.bills.c.state == "CONFIRMED",
            )
            .order_by(bills_tables.bills.c.description)
        )
        rows = found.mappings().all()
    return Survey(
        subscriptions=tuple(
            Subscription(
                bill_id=str(row["id"]),
                label=str(row["description"]),
                category=None if row["name"] is None else str(row["name"]),
                monthly_minor=int(row["expected_amount_minor"]),
            )
            for row in rows
        )
    )


async def one_run(database: TestDatabase, held: Arranged, *, clock: FixedClock) -> RunOutcome:
    """`INS-R07` to `INS-R12`: one whole run — the rows read, the rules asked, the store written.

    The known insights are read back out of the store on every run, which is what the next run of a
    real application does (`INS-R09`): nothing is carried in memory between runs, so `INS-S07`'s
    "no third row appears" is about three separate runs over the same household.
    """
    survey = await survey_of(database, held)
    async with committed(database) as connection:
        store = SqlInsights(connection, clock=clock)
        known = await store.known_of_household(held.household_id)
        outcome = run_the_engine(
            household_id=held.household_id,
            rules=[DuplicateSubscriptions()],
            survey=survey,
            known=known,
            clock=clock,
        )
        await store.save(outcome)
    return outcome


async def known_of(database: TestDatabase, held: Arranged, *, clock: FixedClock) -> list[Insight]:
    """Every insight the household holds, read out of the three tables as the store reads them."""
    async with database.connect() as connection:
        return await SqlInsights(connection, clock=clock).known_of_household(held.household_id)


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows one of this area's tables holds, counted by the database."""
    held: dict[str, sa.Table] = {
        "insights": tables.insights,
        "insight_evidence": tables.insight_evidence,
        "insight_states": tables.insight_states,
    }
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(held[table]))
        return int(found.scalar_one())


#: `INS-S14`: the rows of the other areas a run reads and may not change, by name.
OTHER_AREAS: dict[str, sa.Table] = {
    "accounts": accounts_tables.accounts,
    "balance_snapshots": accounts_tables.balance_snapshots,
    "transactions": accounts_tables.transactions,
    "categories": categories_tables.categories,
    "bills": bills_tables.bills,
}


async def snapshot_of(database: TestDatabase) -> dict[str, list[dict[str, Any]]]:
    """What the other areas' tables hold, row for row, which `INS-S14` compares across a run."""
    held: dict[str, list[dict[str, Any]]] = {}
    async with database.connect() as connection:
        for name, table in OTHER_AREAS.items():
            found = await connection.execute(sa.select(table).order_by(table.c.id))
            held[name] = [dict(row) for row in found.mappings()]
    return held


def the_insight_naming(outcome: RunOutcome, *, label: str) -> Insight:
    """The one insight among the run's rows whose evidence names `label`."""
    found = [
        insight
        for insight in outcome.insights
        if any(row.label == label for row in insight.evidence)
    ]
    assert len(found) == 1, f"{len(found)} insights rest on {label}, not one"
    return found[0]


# --- the scenarios this file makes facts about rows ---------------------------------------------


def the_clock() -> FixedClock:
    """The folder's clock, fresh for each test so one run's instants never leak into another's."""
    return FixedClock.at(2026, 12, 16, 8, 0, time_zone="America/New_York")


@pytest.mark.anyio
async def test_INS_S01_the_stored_row_gives_back_every_fact_the_insight_carries(
    database: TestDatabase,
) -> None:
    """`INS-R01`, `INS-R02`, `INS-R04`: what the engine found, read back field for field.

    The engine answers with records; the store writes them into the three tables and reads them out
    again. This is where the two are held together. Every fact `INS-R01` names — the rule, the two
    words, the measure its confidence came from, the sentence, the estimate with the period it is
    for, the key, the fingerprint and the instants — and every row of `INS-R02`'s evidence with its
    kind, its reference, its label, its amount and its date comes back out of the row it went into,
    so a column the store forgot is a failure here rather than a blank field on a screen.

    The evidence's *order* is the one thing the store answers for itself: the schema gives a row no
    position, so a read settles them by kind and reference, and that settled order is checked beside
    the row's own content (`INS-R08`).
    """
    held = await arranged(database)
    clock = the_clock()
    outcome = await one_run(database, held, clock=clock)
    written = the_insight_naming(outcome, label="NETFLIX")

    read_back = await known_of(database, held, clock=clock)
    found = [one for one in read_back if one.id == written.id]
    assert len(found) == 1, f"{len(found)} stored insights carry the id {written.id}"
    stored = found[0]

    assert replace(stored, evidence=written.evidence) == written
    expected = tuple(sorted(written.evidence, key=lambda row: (row.kind.value, row.reference)))
    assert stored.evidence == expected
    assert [row.kind for row in stored.evidence] == [EvidenceKind.BILL, EvidenceKind.BILL]
    assert stored.estimate is not None
    assert stored.estimate.period is EstimatePeriod.MONTH

    # `INS-R08`: two reads of the same rows answer with the same order, so a list is stable.
    assert await known_of(database, held, clock=clock) == read_back


@pytest.mark.anyio
async def test_INS_S07_three_runs_leave_two_insights_and_no_third_row(
    database: TestDatabase,
) -> None:
    """`INS-R07` with `SPD-R19`: two findings, three runs, two rows — and never a third.

    Every run reads the household's insights out of the store rather than carrying them in memory,
    so this is three runs of the application (`INS-R09`) over one household. The second and the
    third raise nothing at all and leave both rows as they are, and the ids the first run minted are
    the ids the third run holds — which is what "one insight with one deduplication key, however
    often the rules run" means where a member can see it.
    """
    held = await arranged(database)
    clock = the_clock()
    first = await one_run(database, held, clock=clock)
    assert len(first.raised) == 2, first.reports

    first_ids = {one.id for one in await known_of(database, held, clock=clock)}
    assert len(first_ids) == 2

    for _ in range(2):
        clock.advance(timedelta(hours=1))
        again = await one_run(database, held, clock=clock)
        assert again.raised == (), "a repeated run raised a third insight"
        assert len(again.unchanged) == 2
        assert await count_of(database, "insights") == 2
        assert {one.id for one in await known_of(database, held, clock=clock)} == first_ids

    # `INS-R02`: the two rows each rest on, stored beside them, one row per bill.
    assert await count_of(database, "insight_evidence") == 4


@pytest.mark.anyio
async def test_INS_S11_a_pair_whose_amount_moved_is_one_row_with_its_identity_kept(
    database: TestDatabase,
) -> None:
    """`INS-R11`: the pair is still a pair, at a new amount, and still one insight.

    `INS-S11`'s two bills are changed so that they still match — DISNEY PLUS comes down from 17.99
    to 16.99, well inside `INS-R16`'s 25 per cent either way — so the finding is the same finding
    with different evidence. The store writes *that* row: the id and the instant it was raised stay,
    the sentence, the figures and the fingerprint are the rule's new ones, no second row appears,
    and the row the database holds is the one the read gives back.
    """
    held = await arranged(database)
    clock = the_clock()
    first = await one_run(database, held, clock=clock)
    before = the_insight_naming(first, label="DISNEY PLUS")

    await change_subscription(database, description="DISNEY PLUS", amount_minor=-1699)
    clock.advance(timedelta(hours=1))
    second = await one_run(database, held, clock=clock)
    after = the_insight_naming(second, label="DISNEY PLUS")

    assert after.id == before.id
    assert after.raised_at == before.raised_at
    assert after.updated_at > before.updated_at
    assert after.evidence_fingerprint != before.evidence_fingerprint
    assert [row.amount.minor_units for row in after.evidence] == [-1699, -1599]
    assert await count_of(database, "insights") == 2
    assert await count_of(database, "insight_evidence") == 4

    stored = [one for one in await known_of(database, held, clock=clock) if one.id == before.id]
    assert len(stored) == 1, f"{len(stored)} stored insights carry the id {before.id}"
    assert stored[0].evidence_fingerprint == after.evidence_fingerprint
    # The sentence names the two bills in the rule's own order; the rows come back in the read's
    # settled order, which is by kind and then by reference, so the amounts are compared as a set.
    assert sorted(row.amount.minor_units for row in stored[0].evidence) == [-1699, -1599]


@pytest.mark.anyio
async def test_INS_S12_a_pair_that_no_longer_matches_is_withdrawn_and_the_row_stays(
    database: TestDatabase,
) -> None:
    """`INS-R12` with `SPD-R28`: the withdrawal is a time on a row that is still there.

    The pair is broken — DISNEY PLUS rises to 90.00 a month, far outside the 25 per cent — so the
    rule finds nothing about it. The row is not deleted: it keeps its id, its key and the evidence
    it was raised against, and it gains the instant it was withdrawn. A third run leaves that
    instant where it is rather than restamping it, and the household's other pair is untouched.
    """
    held = await arranged(database)
    clock = the_clock()
    first = await one_run(database, held, clock=clock)
    before = the_insight_naming(first, label="DISNEY PLUS")

    await change_subscription(database, description="DISNEY PLUS", amount_minor=-9000)
    clock.advance(timedelta(hours=1))
    second = await one_run(database, held, clock=clock)
    withdrawn = the_insight_naming(second, label="DISNEY PLUS")

    assert len(second.withdrawn) == 1
    assert withdrawn.is_withdrawn
    assert withdrawn.id == before.id
    assert withdrawn.withdrawn_at == clock.now()
    assert await count_of(database, "insights") == 2
    assert await count_of(database, "insight_evidence") == 4

    clock.advance(timedelta(hours=1))
    third = await one_run(database, held, clock=clock)
    again = the_insight_naming(third, label="DISNEY PLUS")
    assert again.withdrawn_at == withdrawn.withdrawn_at, "a withdrawn row was restamped"


@pytest.mark.anyio
async def test_INS_S14_a_run_changes_no_transaction_a_bill_a_category_or_a_balance(
    database: TestDatabase,
) -> None:
    """`INS-R14` with `SPD-R21`: a run writes nothing but its own three tables.

    The household's rows in the other areas are read before the run and after it and compared row
    for row: the account and its balance, the transactions, the categories and the bills are the
    same rows, unchanged. The run really did happen — it raised its two insights — because comparing
    two snapshots across a run that found nothing would prove nothing at all.
    """
    held = await arranged(database)
    clock = the_clock()
    before = await snapshot_of(database)

    outcome = await one_run(database, held, clock=clock)

    assert len(outcome.raised) == 2, "the run raised nothing, so this proves nothing about a run"
    assert await snapshot_of(database) == before


@pytest.mark.anyio
async def test_INS_R09_a_run_reads_and_writes_its_household_through_the_insights_port(
    database: TestDatabase,
) -> None:
    """`INS-R09`, `INS-R11`, `INS-R12`: the store a run is handed, as its port and not its class.

    `INS-R09` has the engine run after a sync, after an import, once a day and on demand, and every
    one of those runs does the same two things to this area's tables: it reads the household's
    insights before the rules are asked, and it writes the run's answer after them. Those two are
    what `Insights` declares, and this is a real run doing both through that port rather than
    through the adapter's class — a run that carried the class would be a run wired to an adapter,
    and `tests/unit/test_layering.py` fails the build over it.
    """
    held = await arranged(database)
    clock = the_clock()
    survey = await survey_of(database, held)

    async with committed(database) as connection:
        store: Insights = SqlInsights(connection, clock=clock)
        known = await store.known_of_household(held.household_id)
        outcome = run_the_engine(
            household_id=held.household_id,
            rules=[DuplicateSubscriptions()],
            survey=survey,
            known=known,
            clock=clock,
        )
        await store.save(outcome)

    assert known == [], "a household that has never had a run holds no insight"
    stored = await known_of(database, held, clock=clock)
    assert len(stored) == len(outcome.insights), "the port stored a different number of rows"
    assert {one.id for one in stored} == {one.id for one in outcome.insights}
