"""The identity area's side of the narration's call records: `LLM-R24`, `IDN-R48`.

The narration area declares the port
(`spendle.narration.application.ports.TheHouseholdMembers`) and the members are this area's rows, so
this is where the two are joined — the same arrangement as `spendle.identity.adapters.insights`, and
for the same reason: no area reaches into another's layers (`PLAN.md` section 3), so a crossing is a
small adapter in the area that owns the reading.

What crosses is two plain things both areas already name — the name a member reads as, and `Role`,
which is `shared/domain`'s — so nothing here hands the narration area a record of this area's
domain, and nothing in this area imports the area that asks.

**Why the record needs a name at all.** `LLM-R24` records each call with the member who asked, by id
and never as a copy of a name, which is what keeps a row a fact about a call rather than about a
person. The name is read here, at the moment somebody reads the record, so a member who renames
themselves reads by their new name and the row they left is untouched.
"""

from __future__ import annotations

from collections.abc import Mapping

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.shared.domain.viewer import Role


class TheMembersForTheNarration:
    """`LLM-R24`, `IDN-R48`: the household's members, by the name and role a reader sees them by."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def named_in(self, household_id: str) -> Mapping[str, tuple[str, Role]]:
        """`IDN-R49`: every member of one household, keyed by the id a record names the asker by.

        A deactivated member is read like any other, because `IDN-R44` deactivates rather than
        deletes: the calls they asked for are still theirs, and a record that stopped naming who
        asked it would be a record that changed after the fact.
        """
        found = await self._connection.execute(
            sa.select(
                tables.members.c.id,
                tables.members.c.display_name,
                tables.members.c.role,
            )
            .where(tables.members.c.household_id == household_id)
            .order_by(tables.members.c.created_at, tables.members.c.login_key)
        )
        return {
            str(row["id"]): (str(row["display_name"]), Role(str(row["role"])))
            for row in found.mappings()
        }
