"""The grants on a private account: `ACC-R10` with `ACC-R09`.

The pair of ids *is* the record — `account_grants` is keyed by `(account_id, member_id)` — so this
adapter writes and removes one row and never revises one: a grant that is already there is left as
it is, and the access a member has is the same access whatever gave it to them.

The key to `members` is the migration's (an area's metadata holds no key into another area's table,
`PLAN.md` section 3), so a member id nobody holds fails the insert rather than being checked first.
That failure is translated here into the refusal a route answers with: a database fault is not a
500 a caller can do anything about, and `ACC-R10`'s rule is about members this household has.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.errors import MemberNotFound


class SqlGrants:
    """Grants, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, *, account_id: str, member_id: str, at: datetime) -> None:
        """Write one grant, or refuse a member id that names nobody (`ACC-R10`).

        A member who already holds access is left alone: the pair is the record, and writing it
        twice is not a second grant.
        """
        if member_id in await self.members_with_access(account_id):
            return
        try:
            await self._connection.execute(
                sa.insert(tables.account_grants).values(
                    account_id=account_id,
                    member_id=member_id,
                    created_at=at,
                )
            )
        except IntegrityError as exc:
            raise MemberNotFound() from exc

    async def remove(self, *, account_id: str, member_id: str) -> bool:
        """Take one grant away, and say whether there was one (`ACC-R10`)."""
        removed = await self._connection.execute(
            sa.delete(tables.account_grants).where(
                tables.account_grants.c.account_id == account_id,
                tables.account_grants.c.member_id == member_id,
            )
        )
        return bool(removed.rowcount)

    async def members_with_access(self, account_id: str) -> list[str]:
        """The members this account has been granted to (`ACC-R09`)."""
        found = await self._connection.execute(
            sa.select(tables.account_grants.c.member_id).where(
                tables.account_grants.c.account_id == account_id
            )
        )
        return [str(member) for member in found.scalars()]

    async def by_account(self, household_id: str) -> dict[str, list[str]]:
        """Every grant of one household, keyed by account, so a list is filtered in one read.

        The join to `accounts` is what scopes it: grants of another household's accounts are never
        in the answer (`ACC-R12`), which is a fact about the query rather than about the caller.
        """
        found = await self._connection.execute(
            sa.select(
                tables.account_grants.c.account_id,
                tables.account_grants.c.member_id,
            )
            .select_from(
                tables.account_grants.join(
                    tables.accounts, tables.accounts.c.id == tables.account_grants.c.account_id
                )
            )
            .where(tables.accounts.c.household_id == household_id)
        )
        held: dict[str, list[str]] = {}
        for row in found.mappings():
            held.setdefault(str(row["account_id"]), []).append(str(row["member_id"]))
        return held
