"""The accounts' rows, written and read as the domain's own record (`PLAN.md` section 3)."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.accounts import (
    Account,
    AccountStatus,
    AccountType,
    LinkedSource,
    Visibility,
)
from spendle.shared.domain.money import Money


class SqlAccounts:
    """Accounts, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, account: Account) -> None:
        """Write an account.

        `name_key` is not passed: the column is generated from the name, and that is what makes
        `ACC-R03`'s case-insensitive uniqueness a property of the row rather than of a caller. The
        amount is written in minor units (`SPD-R01`), and the two linked columns are written
        together or not at all, as `accounts.a_linked_account_carries_both` requires.
        """
        linked = account.linked_to
        await self._connection.execute(
            sa.insert(tables.accounts).values(
                id=account.id,
                household_id=account.household_id,
                name=account.name,
                type=account.type.value,
                institution_name=account.institution_name,
                owner_member_id=account.owner_member_id,
                visibility=account.visibility.value,
                status=account.status.value,
                opening_balance_minor=account.opening_balance.minor_units,
                created_at=account.created_at,
                connection_id=None if linked is None else linked.connection_id,
                source_account_id=None if linked is None else linked.source_account_id,
            )
        )

    async def find_by_id(self, account_id: str, *, household_id: str) -> Account | None:
        """One account of this household, or nothing (`ACC-R12`).

        The household is part of the lookup rather than a check afterwards, so another household's
        account is never loaded: a row that was read and then refused is a row a later rule could
        still reach.
        """
        found = await self._connection.execute(
            sa.select(tables.accounts).where(
                tables.accounts.c.id == account_id,
                tables.accounts.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _account(row)

    async def all_in(
        self, household_id: str, *, status: AccountStatus | None = None
    ) -> list[Account]:
        """The household's accounts, one status or both, by name.

        Ordered by the generated name key and then by creation, so a list read twice holds the same
        order both times and two accounts cannot swap places between two reads.
        """
        found = await self._connection.execute(
            sa.select(tables.accounts)
            .where(
                tables.accounts.c.household_id == household_id,
                *([] if status is None else [tables.accounts.c.status == status.value]),
            )
            .order_by(tables.accounts.c.name_key, tables.accounts.c.created_at)
        )
        return [_account(row) for row in found.mappings()]

    async def active_names(self, household_id: str) -> list[str]:
        """`ACC-R03`: the names only the *active* accounts hold, which a name is compared to."""
        found = await self._connection.execute(
            sa.select(tables.accounts.c.name).where(
                tables.accounts.c.household_id == household_id,
                tables.accounts.c.status == AccountStatus.ACTIVE.value,
            )
        )
        return [str(name) for name in found.scalars()]

    async def archive(self, account_id: str) -> None:
        """`ACC-R06`: the status, and nothing else about the account."""
        await self._update(account_id, status=AccountStatus.ARCHIVED.value)

    async def save_visibility(self, account_id: str, visibility: Visibility) -> None:
        """`ACC-R04`: the visibility, and nothing else about the account."""
        await self._update(account_id, visibility=Visibility(visibility).value)

    async def save_name(self, account_id: str, name: str) -> None:
        """`ACC-R63`: the name, and nothing else about the account.

        `name_key` is not passed and is not a column a caller could write: the schema generates it
        from the name, so writing the name is what moves the key that `ACC-R03`'s uniqueness is held
        by — at the write as well as in the domain check.
        """
        await self._update(account_id, name=name)

    async def remove(self, account_id: str) -> None:
        """`ACC-R07`: the row itself. Only an account with nothing behind it is ever passed here."""
        await self._connection.execute(
            sa.delete(tables.accounts).where(tables.accounts.c.id == account_id)
        )

    async def count_transactions(self, account_id: str) -> int:
        """How many transactions the account holds, deleted ones included (`ACC-R06`)."""
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.transactions)
            .where(tables.transactions.c.account_id == account_id)
        )
        return int(found.scalar_one())

    async def count_links(self, account_id: str) -> int:
        """How many links the account is an end of, of either kind, by either end (`ACC-R08`).

        A link holds two transactions and the account is a property of the transaction, so each
        table's two ends are joined to the transactions table and counted when either side is this
        account. Both tables are read, because `ACC-R08` counts a transfer's link and a paid-through
        pair together, and each table's two end columns are named where it is read so neither is
        guessed from a name.
        """
        return await self._count_links_in(
            tables.transfer_links,
            ends=("transaction_a_id", "transaction_b_id"),
            account_id=account_id,
        ) + await self._count_links_in(
            tables.paid_through_links,
            ends=("purchase_transaction_id", "funding_transaction_id"),
            account_id=account_id,
        )

    async def _count_links_in(
        self, link: sa.Table, *, ends: tuple[str, str], account_id: str
    ) -> int:
        """One link table's links for this account, by either of the two ends it was named with."""
        near = tables.transactions.alias("near")
        far = tables.transactions.alias("far")
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(
                link.join(near, near.c.id == link.c[ends[0]]).join(far, far.c.id == link.c[ends[1]])
            )
            .where(sa.or_(near.c.account_id == account_id, far.c.account_id == account_id))
        )
        return int(found.scalar_one())

    async def _update(self, account_id: str, **changes: object) -> None:
        """One account's row, with the columns a use case decided have changed."""
        await self._connection.execute(
            sa.update(tables.accounts).where(tables.accounts.c.id == account_id).values(**changes)
        )


def _account(row: RowMapping) -> Account:
    """An account as the domain holds one, from the row the database keeps."""
    connection_id = row["connection_id"]
    return Account(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        name=str(row["name"]),
        type=AccountType(str(row["type"])),
        owner_member_id=str(row["owner_member_id"]),
        visibility=Visibility(str(row["visibility"])),
        status=AccountStatus(str(row["status"])),
        opening_balance=Money.from_minor(int(row["opening_balance_minor"])),
        created_at=row["created_at"],
        institution_name=(
            None if row["institution_name"] is None else str(row["institution_name"])
        ),
        linked_to=(
            None
            if connection_id is None
            else LinkedSource(
                connection_id=str(connection_id),
                source_account_id=str(row["source_account_id"]),
            )
        ),
    )
