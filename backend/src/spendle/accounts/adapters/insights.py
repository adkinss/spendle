"""The accounts area's side of the insights read: `INS-R13`, `INS-R17`, `INS-R20`, `INS-R21`.

The insights area declares the port
(`spendle.insights.application.ports.SiftedTransactionsReader`) and the rows are this area's,
so this is where the two are joined — the same arrangement as
`spendle.accounts.adapters.totals`, and for the same reason: no area reaches into another's
layers (`PLAN.md` section 3), so a crossing is a small adapter in the area that owns the
reading, and what passes between them is a record both can name
(`spendle.shared.domain.categorisation`).


This adds nothing to the read it stands in front of: `ReadSiftedTransactions` is this area's
own use case over this area's own database. It is a named class and not a bare callable
because the composition root hands over one thing with one name, which is what `PLAN.md`
section 3 asks an adapter to be.

"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.scope import the_accounts_a_member_may_read
from spendle.accounts.application.insights import ReadSiftedTransactions
from spendle.shared.domain.categorisation import SiftedTransaction


class SiftedTransactionsForTheInsights:
    """`INS-R17`, `INS-R20`: the household's rows a figure is made of, over a span of days."""

    def __init__(self, *, sifted: ReadSiftedTransactions) -> None:
        self._sifted = sifted

    async def __call__(
        self,
        *,
        household_id: str,
        since: date,
        until: date,
        member_id: str | None = None,
    ) -> list[SiftedTransaction]:
        """`INS-R17`, `INS-R21`: every row posted inside these two days a rule may count.

        A member crosses unchanged: what they may read is `ACC-R09`'s rule, applied inside this
        area's own use case (`spendle.accounts.application.insights`), so nothing about who may see
        what is decided here.
        """
        return await self._sifted(
            household_id=household_id, since=since, until=until, member_id=member_id
        )


class ReadableTransactionsForTheInsights:
    """`INS-R13`: which of the rows a finding cites this member may read (`ACC-R09`, `ACC-R11`).

    The port is the insights area's and the rule is this one's, so this is where the two are joined
    — and the rule is read through `the_accounts_a_member_may_read`, the same function this area's
    own reads select by, rather than written again here: two copies of a visibility rule are two
    chances to disagree about who may see what (`spendle.accounts.adapters.scope` says the same of
    the four readers it already serves).


    One query, because the question is one: of these rows, which sit in an account this member may
    read. A row that is not there at all is in no account and is simply not among the answer, which
    is the single silence `INS-R13` asks for.
    """

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def among(
        self, references: Sequence[str], *, household_id: str, member_id: str
    ) -> frozenset[str]:
        """`INS-R13`: these references, keeping the rows in the member's own accounts."""
        if not references:
            return frozenset()
        found = await self._connection.execute(
            sa.select(tables.transactions.c.id).where(
                tables.transactions.c.household_id == household_id,
                tables.transactions.c.id.in_(references),
                tables.transactions.c.account_id.in_(
                    sa.select(tables.accounts.c.id).where(
                        *the_accounts_a_member_may_read(
                            household_id=household_id, member_id=member_id
                        )
                    )
                ),
            )
        )
        return frozenset(str(one) for one in found.scalars())
