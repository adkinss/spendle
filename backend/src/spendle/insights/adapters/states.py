"""The members' acts on this household's findings: `INS-R22` to `INS-R24`.

One row per member per finding, and the write is an upsert for the reason `SqlDismissals.record` is
one: `INS-R22` makes a state one member's *view* of one finding, so a member who dismisses what they
dismissed before — or who changes a snooze's window — writes that row rather than a second one. The
row keeps its id and takes the new word, reason, instant, window and fingerprint, so what the table
holds is the member's latest answer and nothing about the answers before it (`IDN-R52`'s trail is
where the acts themselves are kept).


The id a brand new row gets is minted from the clock, as every id here is (`SPD-R05`): the domain's
`Act` carries the member, the state and the facts, and a row needs an id of its own for the table.

"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.insights.adapters import tables
from spendle.insights.domain.states import Act, State
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id


class SqlInsightStates:
    """`INS-R22`: this area's `insight_states`, as one member's answer per finding."""

    def __init__(self, connection: AsyncConnection, *, clock: Clock) -> None:
        self._connection = connection
        self._clock = clock

    async def the_act_of(self, *, insight_id: str, member_id: str) -> Act | None:
        """`INS-R22`: this member's act on this finding, or nothing when they have not acted."""
        found = await self._connection.execute(
            sa.select(tables.insight_states).where(
                tables.insight_states.c.insight_id == insight_id,
                tables.insight_states.c.member_id == member_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _act(row)

    async def the_acts_of(self, *, household_id: str, member_id: str) -> dict[str, Act]:
        """`INS-R26`, `INS-R27`: every act this member has on this household's findings, by id.

        One query joined to the household's insights rather than one read per finding: the list of
        7.4c counts and orders a whole household's findings, and a member's states are rows of this
        table like any others — the join is what says which household's findings they are about.
        """
        found = await self._connection.execute(
            sa.select(tables.insight_states)
            .join(tables.insights, tables.insights.c.id == tables.insight_states.c.insight_id)
            .where(
                tables.insights.c.household_id == household_id,
                tables.insight_states.c.member_id == member_id,
            )
        )
        return {str(row["insight_id"]): _act(row) for row in found.mappings()}

    async def set_the_act(self, *, insight_id: str, act: Act) -> None:
        """`INS-R22`: the member's answer, written over their own row for this finding."""
        await self._connection.execute(
            pg_insert(tables.insight_states)
            .values(
                id=new_id(self._clock),
                insight_id=insight_id,
                member_id=act.member_id,
                state=act.state.value,
                reason=act.reason,
                set_at=act.set_at,
                snoozed_until=act.snoozed_until,
                evidence_fingerprint=act.evidence_fingerprint,
            )
            .on_conflict_do_update(
                constraint="uq_insight_states_one_state_per_member",
                set_={
                    "state": act.state.value,
                    "reason": act.reason,
                    "set_at": act.set_at,
                    "snoozed_until": act.snoozed_until,
                    "evidence_fingerprint": act.evidence_fingerprint,
                },
            )
        )


def _act(row: RowMapping) -> Act:
    """One member's act, from the row the database keeps (`INS-R22`)."""
    until = row["snoozed_until"]
    reason = row["reason"]
    return Act(
        member_id=str(row["member_id"]),
        state=State(str(row["state"])),
        reason=None if reason is None else str(reason),
        set_at=row["set_at"],
        snoozed_until=until,
        evidence_fingerprint=str(row["evidence_fingerprint"]),
    )
