"""The household's rows, and the one place `IDN-R04` is really settled."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.errors import AlreadySetUp, HouseholdNotFound
from spendle.identity.domain.households import Household

EXISTS_QUERY: sa.Select[tuple[int]] = (
    sa.select(sa.literal_column("1")).select_from(tables.households).limit(1)
)


class SqlHouseholds:
    """`IDN-R01`, `IDN-R04`: whether a household exists, and admitting only one."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def any_exists(self) -> bool:
        """Whether the single row is there. One row is the most the index admits."""
        result = await self._connection.execute(EXISTS_QUERY)
        return result.first() is not None

    async def the_one(self) -> Household | None:
        """The household, for the use cases that need the one there is (`IDN-R02`, `IDN-R34`)."""
        found = await self._connection.execute(sa.select(tables.households))
        row = found.mappings().first()
        if row is None:
            return None
        return Household(
            id=str(row["id"]),
            name=str(row["name"]),
            currency=str(row["currency"]),
            time_zone=str(row["time_zone"]),
            created_at=row["created_at"],
            sync_hour=int(row["sync_hour"]),
            backup_hour=int(row["backup_hour"]),
            detailed_logging=bool(row["detailed_logging"]),
        )

    async def add(self, household: Household) -> None:
        """Write the household, and refuse a second one.

        Two setups submitted at the same instant are settled by the index rather than by a
        read-then-write: both insert, the loser meets `uq_households_one_household` and is refused
        here, so `IDN-R04` holds even though neither request could see the other.
        """
        try:
            await self._connection.execute(
                sa.insert(tables.households).values(
                    id=household.id,
                    name=household.name,
                    currency=household.currency,
                    time_zone=household.time_zone,
                    created_at=household.created_at,
                    sync_hour=household.sync_hour,
                    backup_hour=household.backup_hour,
                    detailed_logging=household.detailed_logging,
                )
            )
        except IntegrityError as refusal:
            if tables.ONE_HOUSEHOLD_INDEX in str(refusal.orig):
                raise AlreadySetUp() from refusal
            raise

    async def change_settings(
        self,
        household_id: str,
        *,
        name: str,
        time_zone: str,
        sync_hour: int,
        backup_hour: int,
        detailed_logging: bool,
    ) -> None:
        """`IDN-R11`, `OPS-R32`: all five settings, which is everything an Owner may change.

        The currency is not among the columns written: `IDN-R03` fixes it at USD for this version,
        and the schema refuses anything else, so there is no path here that could change it.
        """
        await self._connection.execute(
            sa.update(tables.households)
            .where(tables.households.c.id == household_id)
            .values(
                name=name,
                time_zone=time_zone,
                sync_hour=sync_hour,
                backup_hour=backup_hour,
                detailed_logging=detailed_logging,
            )
        )

    async def time_zone_of(self, household_id: str) -> str:
        """`SPD-R06`, `SYN-R23`: one household's own zone, which is where its dates are read.

        A read of one column, and it exists for the areas whose dates are the household's rather
        than a member's: the sync asks for a window at this zone's midnight and stores every synced
        date in it (`SYN-R35`), and `IDN-R13` lets a member set a display zone of their own that the
        household does not live in. A household id that names no row is the refusal below, because a
        reader that answered with a zone nobody declared would be inventing one.
        """
        found = await self._connection.execute(
            sa.select(tables.households.c.time_zone).where(tables.households.c.id == household_id)
        )
        row = found.first()
        if row is None:
            raise HouseholdNotFound()
        return str(row[0])

    async def currency_of(self, household_id: str) -> str:
        """`VNM-R09`, `SPD-R07`: one household's own currency, which a statement has to be in.

        The sibling of `time_zone_of`, and a read of one column for the same reason: a statement
        carries no currency at all — Venmo writes one in US dollars and nothing else — so the only
        place the household's money is written down is its own row. Setup offers no choice of
        another (`IDN-R03`), so this answers `USD` for every household a route can make; it is read
        from the row rather than answered from the constant, because the rule is about the
        household's money rather than about what this version happens to offer.
        """
        found = await self._connection.execute(
            sa.select(tables.households.c.currency).where(tables.households.c.id == household_id)
        )
        row = found.first()
        if row is None:
            raise HouseholdNotFound()
        return str(row[0])

    async def sync_hour_of(self, household_id: str) -> int:
        """`SYN-R21`: one household's own sync hour, which the day's job runs at.

        The sibling of `time_zone_of`, and a read of one column for the same reason: the hour is a
        fact about the household's day, and the job that runs at it has no viewer to read it with.
        """
        found = await self._connection.execute(
            sa.select(tables.households.c.sync_hour).where(tables.households.c.id == household_id)
        )
        row = found.first()
        if row is None:
            raise HouseholdNotFound()
        return int(row[0])
