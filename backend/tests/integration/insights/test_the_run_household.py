"""The household a run is for, crossed from the identity area: `INS-R07`, `SPD-R05`.

`INS-R07` has the engine compute every rule over *the household's* stored data, and which household
that is — with the zone its days are its own — is the identity area's row (`IDN-R01`, `SPD-R05`). So
the insights area declares a port and the identity area answers it
(`spendle.identity.adapters.insights.TheHouseholdForTheInsights`), and what crosses is
`(the household's id, the zone its days are its own)`.

**Why a run needs this rather than being told.** `INS-R19`'s 60 days and `INS-R20`'s 90 are counted
back from `Survey.read_on`, a day in the household's own zone, and the survey is read for one
household — so a run that did not know which household it was for could not count either window, and
one that assumed UTC would appear a day early for everyone west of Greenwich. The conversion of the
run's instant into that day is the insights area's own (`to_local` over the household's zone, in the
read that assembles the survey); what is another area's, and crosses here, is which zone that is.

**An instance still to be set up has no run.** `IDN-R01` makes the household a singleton that may
not exist yet, and `IDN-R10` has the application answer with setup rather than with findings, so the
crossing answers nothing rather than a made-up household.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
import sqlalchemy as sa

from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.identity.adapters import tables
from spendle.identity.adapters.database import create_database
from spendle.identity.adapters.exporting import SqlTheHouseholdFiles
from spendle.identity.adapters.insights import TheHouseholdForTheInsights
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `SPD-R05`: a zone that is not the one the instant is stored in, so a read that forgot the
#: household would answer `UTC` here and fail.
BERLIN = "Europe/Berlin"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@asynccontextmanager
async def the_read(database: TestDatabase) -> AsyncIterator[TheHouseholdForTheInsights]:
    """`INS-R07`: the identity area's own read, over this file's real database (`PLAN.md` §3).

    The database is the identity area's own, made by the real migrations, with the categories
    area's writer of `CAT-R03`'s set handed in exactly as the composition root hands it — a
    transaction here constructs it, and this lookup never uses it.
    """
    made = create_database(
        database.url,
        starting=lambda connection: SqlStartingCategories(connection, clock=FixedClock(NOW)),
        exporting=SqlTheHouseholdFiles,
    )
    try:
        yield TheHouseholdForTheInsights(database=made)
    finally:
        await made.dispose()


async def add_household(database: TestDatabase, **overrides: Any) -> str:
    """The one household of this instance, as the database holds it."""
    values: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "name": "The Smiths",
        "currency": "USD",
        "time_zone": BERLIN,
        "created_at": NOW,
    }
    values.update(overrides)
    async with database.connect() as connection, connection.begin():
        await connection.execute(sa.insert(tables.households).values(**values))
    return str(values["id"])


@pytest.mark.anyio
async def test_INS_R07_and_SPD_R05_a_run_knows_the_household_and_the_zone_its_days_are_its_own(
    database: TestDatabase,
) -> None:
    """`INS-R07`, `SPD-R05`: the id the run scopes to, and the zone its windows are counted in.

    The household here keeps Berlin's days, and the instant every run is made at is stored in UTC —
    so a read that answered the zone it was written in rather than the household's own fails here,
    which is the whole point of the crossing.
    """
    household_id = await add_household(database)

    async with the_read(database) as read:
        found = await read.the_one()

    assert found == (household_id, BERLIN)


@pytest.mark.anyio
async def test_INS_R07_an_instance_still_to_be_set_up_has_no_run(
    database: TestDatabase,
) -> None:
    """`INS-R07`, `IDN-R01`, `IDN-R10`: no household is nothing to read, not a made-up one.

    `IDN-R01` makes the household the one row an instance may hold and lets it be absent, and
    `IDN-R10` has the screens answer with setup in that state. A run for a household invented by the
    read would read another area's rows for a household that does not exist.
    """
    async with the_read(database) as read:
        found = await read.the_one()

    assert found is None
