"""The insights schema and the rules it makes impossible to break: slice 7.2 of `PLAN.md`.

The database is the real one — these tests are handed a database the real migrations built — and
every row is written through the area's own metadata, which is what a repository of slice 7.3 will
use. A migration that drifts from `spendle.insights.adapters.tables` fails this file.

Six of `007`'s rules belong to the schema rather than to a function in Python, and they are held
here where no later code can write around them:

- `INS-R01` with `SPD-R19`: one insight per household per deduplication key, which is what makes a
  run that reaches the same finding again write *that row* rather than a second one;
- `INS-R02`: an evidence row is one per insight and reference, names one of three kinds, carries a
  reference and a label a person can read, and a transaction's row carries its date while a bill's
  and a month's do not;
- `INS-R04`: an estimate is a positive rate with the period it is for, never one without the other,
  so a screen can never present a figure as money already saved (`SPD-R23`);
- `INS-R11`, `INS-R12`: the row keeps its deduplication key and the fingerprint of the evidence it
  was raised against, and a withdrawal is a time written on the row rather than a deletion;
- `INS-R22` with `INS-R24`: one state per member per insight, recording the time it was set, the
  evidence it was set against, and — for a snooze — the window, which is at most ninety days;
- `INS-R10` with `INS-R06`: the engine's own run is recorded one row per rule, under a name that is
  one of the six, and a rule that failed carries the words it failed with rather than a blank —
  which is a rule's silence told apart from its having had nothing to say, and `INS-R09`'s "once a
  day" read back out of the row the run wrote.

**The keys that leave this area are the migration's.** `insights` points at `households` and
`members` (the identity area): a `ForeignKey` to another area's metadata cannot be resolved without
importing that area, which `PLAN.md` section 3 forbids (`tests/unit/test_layering.py`). Those
columns are declared without a key and `FOREIGN_KEYS` is the list the migration creates; this file
reads the database's own catalogue back against it, so a missing or a stray key fails here rather
than in a read.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables as identity_tables
from spendle.insights.adapters import tables
from spendle.shared.domain.viewer import Role
from tests.support import identity
from tests.support.database import TestDatabase

#: The mock household's clock, two hours after its last successful sync (`INS-R30`).
NOW = datetime(2026, 12, 16, 8, 0, tzinfo=UTC)
# The three tables by name, so a helper can count or read one without building SQL from a string.
TABLES: dict[str, sa.Table] = {
    "insights": tables.insights,
    "insight_evidence": tables.insight_evidence,
    "insight_states": tables.insight_states,
    # Slice 7.4g3's: the engine's own runs, one row per rule per run (`INS-R10`), which is what the
    # day's job reads to know whether today's run has happened (`INS-R09`).
    "insight_runs": tables.insight_runs,
}
# `TRUNCATE` and not `DELETE`, because it fires no row trigger — and the identity rows every
# insight points at are cleared with it, because each test makes its own household (`IDN-R01`).
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}, households, members CASCADE")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    """Clear this area's tables and the rows of other areas' that they point at."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends, so a key or a check can fire."""
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows a table holds, counted by the database."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(TABLES[table]))
        return int(found.scalar_one())


async def columns_of(database: TestDatabase, table: str) -> set[str]:
    """The column names a table really has, read from PostgreSQL rather than from our metadata."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name = :table AND table_schema = current_schema()"
            ),
            {"table": table},
        )
        return {str(row[0]) for row in found}


async def foreign_keys_of(database: TestDatabase) -> set[tuple[str, str, str, str]]:
    """Every foreign key these tables really carry, read from PostgreSQL's own catalogue."""
    statement = sa.text(
        "SELECT c.conrelid::regclass::text AS held_by,"
        "       a.attname AS on_column,"
        "       c.confrelid::regclass::text || '.' || f.attname AS points_at,"
        "       CASE c.confdeltype"
        "         WHEN 'r' THEN 'RESTRICT' WHEN 'c' THEN 'CASCADE' WHEN 'n' THEN 'SET NULL'"
        "         WHEN 'd' THEN 'SET DEFAULT' ELSE 'NO ACTION' END AS on_delete"
        "  FROM pg_constraint c"
        "  JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]"
        "  JOIN pg_attribute f ON f.attrelid = c.confrelid AND f.attnum = c.confkey[1]"
        " WHERE c.contype = 'f' AND c.conrelid::regclass::text IN :tables"
    ).bindparams(sa.bindparam("tables", expanding=True))
    async with database.connect() as connection:
        found = await connection.execute(statement, {"tables": sorted(TABLES)})
        return {(str(row[0]), str(row[1]), str(row[2]), str(row[3])) for row in found}


@dataclass(frozen=True)
class Arranged:
    """The rows of other areas that an insight points at, each made by its own area's support."""

    household_id: str
    member_id: str


async def arranged(database: TestDatabase) -> Arranged:
    """A household and an Owner for its insights and states to point at.

    The household is written here because it is nobody's row to make but the identity area's, and
    the member through `tests.support.identity` for the same reason: what a key is held against is a
    row that area made rather than one this file built to suit it.
    """
    household_id = new_id()
    async with committed(database) as connection:
        await connection.execute(
            sa.insert(identity_tables.households).values(
                id=household_id,
                name="The Smiths",
                currency="USD",
                time_zone="America/New_York",
                created_at=NOW,
            )
        )
    member_id = await identity.add_member(
        database, login_name="sam", created_at=NOW, role=Role.OWNER
    )
    return Arranged(household_id=household_id, member_id=member_id)


#: The fingerprint the mock's `CATEGORY_ABOVE_USUAL` finding was raised against (`INS-R11`).
FINGERPRINT = "MONTH|2026-09|-32000|None MONTH|2026-10|-28000|None MONTH|2026-11|-30000|None"


def insight_values(held: Arranged, **overrides: Any) -> dict[str, Any]:
    """What an insight row is made of (`INS-R01`), so a test names only what it changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": held.household_id,
        "rule": "CATEGORY_ABOVE_USUAL",
        "severity": "ALERT",
        "confidence": "MEDIUM",
        "confidence_measure": "3 months averaged",
        "explanation": (
            "Shopping is $400.00 in December's first 16 days, $100.00 above its 3-month baseline."
        ),
        "estimate_minor": 10000,
        "estimate_period": "MONTH",
        "dedup_key": "CATEGORY_ABOVE_USUAL:2026-12",
        "evidence_fingerprint": FINGERPRINT,
        "raised_at": NOW,
        "updated_at": NOW,
        "withdrawn_at": None,
    }
    values.update(overrides)
    return values


async def add_insight(database: TestDatabase, held: Arranged, **overrides: Any) -> str:
    """One insight, through this area's own metadata."""
    values = insight_values(held, **overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.insights).values(**values))
    return str(values["id"])


def evidence_values(insight_id: str, **overrides: Any) -> dict[str, Any]:
    """What an evidence row is made of (`INS-R02`), so a test names only what it changes.

    The default is the mock household's December Shopping transaction: a row of the kind that
    carries a date, which is the one shape `INS-R02` draws from section 2's own definition.
    """
    values: dict[str, Any] = {
        "id": new_id(),
        "insight_id": insight_id,
        "kind": "TRANSACTION",
        "reference": new_id(),
        "label": "SHOPWELL 12 December",
        "amount_minor": -40000,
        "on_date": date(2026, 12, 12),
    }
    values.update(overrides)
    return values


async def add_evidence(database: TestDatabase, insight_id: str, **overrides: Any) -> str:
    """One row of evidence, through this area's own metadata."""
    values = evidence_values(insight_id, **overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.insight_evidence).values(**values))
    return str(values["id"])


def state_values(insight_id: str, held: Arranged, **overrides: Any) -> dict[str, Any]:
    """What a member's state is made of (`INS-R22`), so a test names only what it changes.

    The default is Sam dismissing the finding, with the reason the mock draws on
    `dismissed.html`, and the fingerprint of the evidence he acted against (`INS-R23`).
    """
    values: dict[str, Any] = {
        "id": new_id(),
        "insight_id": insight_id,
        "member_id": held.member_id,
        "state": "DISMISSED",
        "reason": "The broadband bill is paid twice on purpose.",
        "set_at": NOW,
        "snoozed_until": None,
        "evidence_fingerprint": FINGERPRINT,
    }
    values.update(overrides)
    return values


async def add_state(
    database: TestDatabase, insight_id: str, held: Arranged, **overrides: Any
) -> str:
    """One member's state for one insight, through this area's own metadata."""
    values = state_values(insight_id, held, **overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.insight_states).values(**values))
    return str(values["id"])


def run_values(held: Arranged, **overrides: Any) -> dict[str, Any]:
    """What one row of the engine's own record is made of (`INS-R10`), so a test names what changes.

    The default is `BANK_FEES` reporting over the household, at this file's own instant: a rule that
    ran and had nothing to say, which is the row `INS-R09`'s "once a day" is read back out of.
    """
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": held.household_id,
        "rule": "BANK_FEES",
        "ran_at": NOW,
        "failure": None,
    }
    values.update(overrides)
    return values


async def add_run(database: TestDatabase, held: Arranged, **overrides: Any) -> str:
    """One rule's report of one run, through this area's own metadata."""
    values = run_values(held, **overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.insight_runs).values(**values))
    return str(values["id"])


@pytest.mark.anyio
async def test_the_tables_hold_the_columns_the_application_declares(
    database: TestDatabase,
) -> None:
    """`INS-R01`, `INS-R02`, `INS-R10`, `INS-R22`: the migration's columns, and the metadata's.

    The migration is the schema's history and `spendle.insights.adapters.tables` is the
    application's view of it, so every table is written twice; this is where the two are held
    together, and a column added to one and not the other fails here rather than in a read.
    """
    for name, table in TABLES.items():
        assert await columns_of(database, name) == {column.name for column in table.columns}, name


@pytest.mark.anyio
async def test_the_keys_that_leave_this_area_are_the_ones_the_migration_wrote(
    database: TestDatabase,
) -> None:
    """`INS-R01`, `INS-R10`, `INS-R22`: every key the migration wrote, and no other.

    The four tables point at `households` and `members` (the identity area) and at each other, and
    `FOREIGN_KEYS` in `spendle.insights.adapters.tables` is the list the migration creates; this
    reads PostgreSQL's own catalogue back, so a missing key or a stray one fails here rather than in
    a read that trusted it.
    """
    assert await foreign_keys_of(database) == set(tables.FOREIGN_KEYS)


@pytest.mark.anyio
async def test_INS_R01_one_insight_per_household_and_deduplication_key(
    database: TestDatabase,
) -> None:
    """`INS-R01` with `SPD-R19`: a run reaching a finding it has already stored writes that row.

    The key is the household's and the deduplication key's together, so the same key in another
    household would be a row of its own — which is what makes one household's run unable to reach
    another's findings, and what makes a repeated run leave one row rather than two.
    """
    held = await arranged(database)
    await add_insight(database, held)
    with pytest.raises(IntegrityError):
        await add_insight(database, held)
    await add_insight(
        database,
        held,
        rule="BANK_FEES",
        severity="INFO",
        dedup_key="BANK_FEES:2026-12",
    )
    assert await count_of(database, "insights") == 2, "a second finding is a second row"


@pytest.mark.anyio
async def test_INS_R06_the_rule_is_one_of_the_six_the_spec_names(database: TestDatabase) -> None:
    """`INS-R06`: the six rules of `007` section 3.3, and nothing a later slice invents.

    A seventh name is refused, so a rule cannot be added to the engine without a requirement
    naming it and a migration allowing it (`SPD-R23`).
    """
    held = await arranged(database)
    for rule in (
        "PRICE_INCREASED",
        "DUPLICATE_SUBSCRIPTION",
        "CATEGORY_ABOVE_USUAL",
        "BILL_EARLIER_OR_EXTRA",
        "NEW_REPEATING_CHARGE",
        "BANK_FEES",
    ):
        await add_insight(database, held, rule=rule, dedup_key=f"{rule}:2026-12")
    with pytest.raises(IntegrityError):
        await add_insight(database, held, rule="SPENDING_SPIKE", dedup_key="SPENDING_SPIKE:2026-12")
    assert await count_of(database, "insights") == 6


@pytest.mark.anyio
async def test_INS_R01_the_severity_and_the_confidence_are_the_specs_own_words(
    database: TestDatabase,
) -> None:
    """`INS-R01`: three severities and three confidences, and no fourth word of either.

    `INS-R31` reads a severity as words, so the words are the spec's own and a read never has to
    translate one it has not been told about.
    """
    held = await arranged(database)
    for severity in ("INFO", "WARNING", "ALERT"):
        await add_insight(database, held, severity=severity, dedup_key=f"severity:{severity}")
    for confidence in ("LOW", "MEDIUM", "HIGH"):
        await add_insight(
            database, held, confidence=confidence, dedup_key=f"confidence:{confidence}"
        )
    with pytest.raises(IntegrityError):
        await add_insight(database, held, severity="CRITICAL", dedup_key="severity:CRITICAL")
    with pytest.raises(IntegrityError):
        await add_insight(database, held, confidence="CERTAIN", dedup_key="confidence:CERTAIN")
    assert await count_of(database, "insights") == 6


@pytest.mark.anyio
async def test_INS_R01_a_finding_carries_its_sentence_its_measure_and_its_keys(
    database: TestDatabase,
) -> None:
    """`INS-R01`, `INS-R05`, `INS-R11`: nothing a member reads or the next run leans on is blank.

    The explanation, the measure the confidence came from, the deduplication key and the
    fingerprint of the evidence are all text with something in them; a blank one is a row that
    cannot be read or compared, so it is refused rather than stored.
    """
    held = await arranged(database)
    for blank in ("explanation", "confidence_measure", "dedup_key", "evidence_fingerprint"):
        with pytest.raises(IntegrityError):
            await add_insight(database, held, **{blank: "   "})
    assert await count_of(database, "insights") == 0


@pytest.mark.anyio
async def test_INS_R04_an_estimate_is_a_positive_rate_and_travels_with_its_period(
    database: TestDatabase,
) -> None:
    """`INS-R04`, `INS-R18`: a saving is a positive figure with the period it is for.

    A finding with no estimate is a finding with neither column; a figure with no period, a period
    with no figure, a nought and a cost are all refused, because an estimate is money a member has
    not spent (`SPD-R23`) and never a minus (`SPD-R03`).
    """
    held = await arranged(database)
    await add_insight(database, held, estimate_minor=None, estimate_period=None, dedup_key="none")
    await add_insight(
        database,
        held,
        rule="BILL_EARLIER_OR_EXTRA",
        estimate_minor=6450,
        estimate_period="ONE_PAYMENT",
        dedup_key="one-off",
    )
    with pytest.raises(IntegrityError):
        await add_insight(database, held, estimate_period=None, dedup_key="amount-only")
    with pytest.raises(IntegrityError):
        await add_insight(database, held, estimate_minor=None, dedup_key="period-only")
    with pytest.raises(IntegrityError):
        await add_insight(database, held, estimate_minor=0, dedup_key="nought")
    with pytest.raises(IntegrityError):
        await add_insight(database, held, estimate_minor=-100, dedup_key="a-cost")
    with pytest.raises(IntegrityError):
        await add_insight(database, held, estimate_period="YEAR", dedup_key="a-year")
    assert await count_of(database, "insights") == 2, (
        "only the estimate and the one-off were stored"
    )


@pytest.mark.anyio
async def test_INS_R12_a_withdrawal_is_recorded_and_never_before_the_row_was_raised(
    database: TestDatabase,
) -> None:
    """`INS-R12`, `SPD-R28`: the withdrawal is a time on the row, and it comes after the raising.

    The row is kept rather than deleted, and a time before the finding was raised is not a
    withdrawal at all — nor is the row updated before it was first raised.
    """
    held = await arranged(database)
    await add_insight(
        database,
        held,
        updated_at=NOW + timedelta(hours=1),
        withdrawn_at=NOW + timedelta(hours=1),
    )
    with pytest.raises(IntegrityError):
        await add_insight(database, held, withdrawn_at=NOW - timedelta(days=1), dedup_key="early")
    with pytest.raises(IntegrityError):
        await add_insight(
            database, held, updated_at=NOW - timedelta(seconds=1), dedup_key="backwards"
        )
    assert await count_of(database, "insights") == 1


@pytest.mark.anyio
async def test_INS_R12_an_insight_keeps_its_evidence_and_its_states(
    database: TestDatabase,
) -> None:
    """`INS-R12`, `SPD-R28`: what an insight rests on and what a member said of it stay put.

    The evidence and the states point at the insight with a key that refuses a delete, so the row
    a withdrawal is recorded on cannot be taken out from under the record of what a member decided.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    await add_evidence(database, insight_id)
    await add_state(database, insight_id, held)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(tables.insights).where(tables.insights.c.id == insight_id)
            )
    assert await count_of(database, "insights") == 1, "the row is still there"


@pytest.mark.anyio
async def test_INS_R02_evidence_is_one_row_per_insight_and_reference(
    database: TestDatabase,
) -> None:
    """`INS-R02`: a rule that hands the same row over twice is one evidence row.

    The unique key is the insight, the kind and the reference together, so a run that re-reads the
    same transaction leaves one row per finding rather than a list of copies — while the same
    reference of another kind, or under another insight, is a row of its own.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    await add_evidence(database, insight_id, reference="4f1c")
    with pytest.raises(IntegrityError):
        await add_evidence(database, insight_id, reference="4f1c", on_date=date(2026, 12, 13))
    await add_evidence(database, insight_id, kind="BILL", reference="4f1c", on_date=None)
    await add_evidence(database, insight_id, reference="9a2e")
    assert await count_of(database, "insight_evidence") == 3


@pytest.mark.anyio
async def test_INS_R02_a_transactions_evidence_carries_its_date_and_a_bills_does_not(
    database: TestDatabase,
) -> None:
    """`INS-R02`: a transaction's row carries its date, and a bill's or a month's does not.

    Section 2 makes evidence a transaction's id with its date and amount, a bill's id with its
    amount, or the months an average covers: a month's own reference is the period, so a date on
    either of the other two is a column that would mean nothing.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    with pytest.raises(IntegrityError):
        await add_evidence(database, insight_id, on_date=None)
    with pytest.raises(IntegrityError):
        await add_evidence(
            database, insight_id, kind="BILL", reference="b1", on_date=date(2026, 12, 1)
        )
    with pytest.raises(IntegrityError):
        await add_evidence(
            database, insight_id, kind="MONTH", reference="2026-09", on_date=date(2026, 9, 1)
        )
    await add_evidence(database, insight_id, kind="MONTH", reference="2026-09", on_date=None)
    assert await count_of(database, "insight_evidence") == 1


@pytest.mark.anyio
async def test_INS_R02_the_kind_is_one_of_three_and_a_reference_and_a_label_are_not_blank(
    database: TestDatabase,
) -> None:
    """`INS-R02`: three kinds, each row resolvable, and a label a person can read.

    A fourth kind is refused, and neither the reference that resolves the row nor the label a
    member sees can be whitespace.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    for kind, reference, label in (
        ("TRANSACTION", "4f1c", "SHOPWELL 12 December"),
        ("BILL", "b1", "NETFLIX"),
        ("MONTH", "2026-09", "September 2026"),
    ):
        await add_evidence(
            database,
            insight_id,
            kind=kind,
            reference=reference,
            label=label,
            on_date=date(2026, 12, 12) if kind == "TRANSACTION" else None,
        )
    with pytest.raises(IntegrityError):
        await add_evidence(database, insight_id, kind="ACCOUNT", reference="a1")
    with pytest.raises(IntegrityError):
        await add_evidence(database, insight_id, reference="  ")
    with pytest.raises(IntegrityError):
        await add_evidence(database, insight_id, label="  ")
    assert await count_of(database, "insight_evidence") == 3


@pytest.mark.anyio
async def test_INS_R22_a_state_is_one_per_member_and_insight(database: TestDatabase) -> None:
    """`INS-R22`, `INS-R25`: one state per member per insight, and another member's is their own.

    A member who dismisses an insight twice has one row rather than two, and a second member's
    snooze of the same insight is a row of its own — which is what makes either act a preference
    about one person's view rather than a change to the finding.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    await add_state(database, insight_id, held)
    with pytest.raises(IntegrityError):
        await add_state(database, insight_id, held)
    robin = await identity.add_member(
        database, login_name="robin", created_at=NOW, role=Role.VIEWER
    )
    await add_state(
        database,
        insight_id,
        held,
        member_id=robin,
        state="SNOOZED",
        reason=None,
        snoozed_until=NOW + timedelta(days=30),
    )
    assert await count_of(database, "insight_states") == 2


@pytest.mark.anyio
async def test_INS_R22_a_state_is_one_of_two_and_names_the_time_it_was_set(
    database: TestDatabase,
) -> None:
    """`INS-R22`: the two acts a member may take, each with the time it was taken at.

    Open is the absence of a row rather than a third word: `INS-R23` and `INS-R24` return an
    insight to open by moving that row or by letting its window pass, and the mock's four-way
    filter counts the open ones as the insights no member has acted on. A third word is refused,
    and so is a state with no time on it or a reason of whitespace.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    await add_state(database, insight_id, held)
    with pytest.raises(IntegrityError):
        await add_state(database, insight_id, held, state="READ")
    with pytest.raises(IntegrityError):
        await add_state(database, insight_id, held, set_at=None)
    with pytest.raises(IntegrityError):
        await add_state(database, insight_id, held, reason="  ")
    assert await count_of(database, "insight_states") == 1


@pytest.mark.anyio
async def test_INS_R24_a_snooze_carries_its_window_and_is_at_most_ninety_days(
    database: TestDatabase,
) -> None:
    """`INS-R24`: a snooze hides an insight until its window expires, and never for over 90 days.

    The window travels with the state and only with a snooze: a dismissal carrying one, or a snooze
    without one, is refused, as is a window that has already passed when the member set it and one
    beyond `INS-R24`'s ninety days.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    await add_state(
        database,
        insight_id,
        held,
        state="SNOOZED",
        reason=None,
        snoozed_until=NOW + timedelta(days=90),
    )
    with pytest.raises(IntegrityError):
        await add_state(database, insight_id, held, state="SNOOZED", reason=None)
    with pytest.raises(IntegrityError):
        await add_state(database, insight_id, held, snoozed_until=NOW + timedelta(days=1))
    with pytest.raises(IntegrityError):
        await add_state(
            database,
            insight_id,
            held,
            state="SNOOZED",
            reason=None,
            snoozed_until=NOW + timedelta(days=91),
        )
    with pytest.raises(IntegrityError):
        await add_state(
            database,
            insight_id,
            held,
            state="SNOOZED",
            reason=None,
            snoozed_until=NOW - timedelta(days=1),
        )
    assert await count_of(database, "insight_states") == 1


@pytest.mark.anyio
async def test_INS_R23_a_state_remembers_the_evidence_it_was_set_against(
    database: TestDatabase,
) -> None:
    """`INS-R23`: the row carries the fingerprint of the evidence the member acted against.

    A dismissal stays a dismissal while the finding's evidence is unchanged, and one read against
    a fingerprint the insight has moved past is a finding that is open again — which is how changed
    evidence brings one back with nobody doing anything (`INS-R11`, `INS-R12`). A blank
    fingerprint would compare equal to nothing, so it is refused.
    """
    held = await arranged(database)
    insight_id = await add_insight(database, held)
    await add_state(database, insight_id, held)
    with pytest.raises(IntegrityError):
        await add_state(database, insight_id, held, evidence_fingerprint="  ")
    assert await count_of(database, "insight_states") == 1


@pytest.mark.anyio
async def test_INS_R10_a_run_is_recorded_once_per_rule_and_a_failure_carries_its_words(
    database: TestDatabase,
) -> None:
    """`INS-R06`, `INS-R10`: the six rule names, and a failure that says what it failed with.

    A rule's silence must never be read as having nothing to say, so a run records a row for every
    rule it asked, whether the rule found anything or not — and where a rule failed, the words it
    failed with. A seventh name is refused here as it is on an insight, and a failure of whitespace
    is not a record of anything.
    """
    held = await arranged(database)
    for rule in (
        "PRICE_INCREASED",
        "DUPLICATE_SUBSCRIPTION",
        "CATEGORY_ABOVE_USUAL",
        "BILL_EARLIER_OR_EXTRA",
        "NEW_REPEATING_CHARGE",
        "BANK_FEES",
    ):
        await add_run(database, held, rule=rule)
    await add_run(database, held, failure="ValueError: a rule that broke (INS-R10)")
    with pytest.raises(IntegrityError):
        await add_run(database, held, rule="SPENDING_SPIKE")
    with pytest.raises(IntegrityError):
        await add_run(database, held, failure="  ")
    assert await count_of(database, "insight_runs") == 7


@pytest.mark.anyio
async def test_INS_R09_a_run_belongs_to_a_household_that_is_there(database: TestDatabase) -> None:
    """`IDN-R01`, `INS-R09`: the record points at a household, and one that is not there is refused.

    One household is what this instance holds and the day's run is *its* day, so a row recorded for
    a household nobody made would be a run of nothing; the key is what refuses it, and a row that
    names a household that is there is written.
    """
    held = await arranged(database)

    await add_run(database, held)
    with pytest.raises(IntegrityError):
        await add_run(database, held, household_id=str(uuid.uuid4()))

    assert await count_of(database, "insight_runs") == 1
