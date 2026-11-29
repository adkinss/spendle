"""`IDN-R01`'s question, asked of the database: has this instance been set up?

It is a use case of its own because two places ask it and neither should reach for a repository: the
gate that refuses every route while no household exists, and setup's own page, which refuses itself
once one does.

One query per request, with no cache behind it. The answer changes exactly once in an instance's
life,
and a cached "not set up" that outlived the setup it raced would send a signed-in household back to
the setup page, which is the one failure worth a query to avoid.
"""

from __future__ import annotations

from spendle.identity.application.ports import Database


class InstanceState:
    """The question `IDN-R01` turns on."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def is_set_up(self) -> bool:
        """Whether a household exists, which is what makes setup closed and everything else open."""
        async with self._database.repositories() as repositories:
            return await repositories.households.any_exists()
