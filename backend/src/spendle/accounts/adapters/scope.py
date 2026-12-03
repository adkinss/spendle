"""Which accounts a member may read, as SQL: `ACC-R09`, `ACC-R11` — one place, and why.

Two of this area's adapters select transactions by the accounts a member may read: the rows an
application of a rule runs over (`CAT-R23`) and the rows the review queue holds (`CAT-R24`). The
condition is the same in both, and it is the rule `ACC-R11` states — a shared account, a private
account of the member's own, and a private account somebody granted them access to, and no exception
for an Owner — so it is written once here rather than twice: two copies of a visibility rule are two
chances to disagree about who may see what.

**And once more for the bills area's own reads.** `BIL-R36` scopes every bill list and every
bill read to the accounts a member may read, and the answer is this area's rule about this area's
table, so `SqlReadableAccounts` is the adapter the composition root hands the bills area
(`spendle.bills.application.ports.ReadableAccounts`) — over the caller's own connection, exactly as
`SqlMatchableTransactions` is handed to the same area, and read here through the same
`the_accounts_a_member_may_read` the two adapters above select with.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.accounts import Visibility


def the_accounts_a_member_may_read(
    *, household_id: str, member_id: str
) -> tuple[sa.ColumnElement[bool], ...]:
    """`ACC-R09`, `ACC-R11`: the accounts of this household that this member may read.

    An Owner is not an exception (`ACC-R11`): a private account that is not theirs and was not
    granted to them is not among these, so a rule's application counts and changes nothing of it
    (`CAT-R23`) and the review queue holds no row of it (`CAT-R24`).
    """
    grants = tables.account_grants
    return (
        tables.accounts.c.household_id == household_id,
        sa.or_(
            tables.accounts.c.visibility == Visibility.SHARED.value,
            tables.accounts.c.owner_member_id == member_id,
            sa.exists(
                sa.select(grants.c.account_id).where(
                    grants.c.account_id == tables.accounts.c.id,
                    grants.c.member_id == member_id,
                )
            ),
        ),
    )


class SqlReadableAccounts:
    """`BIL-R36`: the accounts a member may read, answered for the bills area's own reads.

    Two questions are asked through it, and both are `ACC-R09` with `ACC-R11`: the *set* of ids a
    list of bills is filtered against, which is one query for one read, and whether one account is
    among them, which is what the scope of a single row — a transaction a hand link names
    (`BIL-R26`) — is decided by.
    """

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def ids_of_the_accounts_the_member_may_read(
        self, *, household_id: str, member_id: str
    ) -> frozenset[str]:
        """`ACC-R09`, `ACC-R11`: the ids of this household's accounts this member may read.

        No role is an exception (`ACC-R11`): a private account that is not the member's and was not
        granted to them is not among these, an Owner's included.
        """
        found = await self._connection.execute(
            sa.select(tables.accounts.c.id).where(
                *the_accounts_a_member_may_read(household_id=household_id, member_id=member_id)
            )
        )
        return frozenset(str(one) for one in found.scalars())

    async def may_read_account(self, account_id: str, *, household_id: str, member_id: str) -> bool:
        """`ACC-R09`, `ACC-R11`: whether this one account is among the ones the member may read."""
        found = await self._connection.execute(
            sa.select(tables.accounts.c.id).where(
                tables.accounts.c.id == account_id,
                *the_accounts_a_member_may_read(household_id=household_id, member_id=member_id),
            )
        )
        return found.first() is not None
