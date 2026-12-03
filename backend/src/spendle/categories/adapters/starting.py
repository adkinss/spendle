"""`CAT-R03`: the categories a household starts with, written with the household itself.

The identity area's setup declares the port
(`spendle.identity.application.ports.StartingCategories`) and this is what the composition root
hands it, exactly as `SqlSyncedRows` is handed to a sync and
`SqlLinkedAccounts` to a mapping: the rows are this area's own, and the writer is built on setup's
own transaction — so the household, its Founder, its session and its fourteen categories commit
together or not at all (`SPD-R26`), and a household cannot be left behind without a set.

Nothing here imports the identity area, and the identity area names no category: what crosses the
port is a household id and an instant. The names, the kinds and the colours are
`default_categories`' — written from the spec's own list — so this writer decides nothing about the
set it makes.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters.categories import SqlCategories
from spendle.categories.domain.categories import default_categories
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id


class SqlStartingCategories:
    """`CAT-R03`: the fourteen categories setup makes, on setup's own transaction."""

    def __init__(self, connection: AsyncConnection, *, clock: Clock) -> None:
        self._categories = SqlCategories(connection)
        self._clock = clock

    async def add_the_default_set(self, *, household_id: str, at: datetime) -> None:
        """Write the two income and the twelve expense categories, as ordinary rows.

        Each is made by `default_categories` and stored by the same writer every other category goes
        through, so `CAT-R03`'s "renameable, recolorable and deletable like any other" is a fact
        about the rows rather than a promise about them. The ids come from the clock, as they do
        everywhere (`SPD-R05`), so a test can pin the instant the set was made.

        Each row also records the name setup gave it (`CAT-R37`), which is the one thing about these
        rows that a rename does not move and the one thing a rule of `007` looks one of them up by.
        """
        made = default_categories(
            household_id=household_id, make_id=lambda: new_id(self._clock), now=at
        )
        for category in made:
            await self._categories.add(category, default_name=category.name)
