"""What the source reported, as the schema holds it (`SYN-R14` to `SYN-R20`). One table, and the
whole of the mapping: `record` writes down the four facts of `SYN-R14` as a successful call answered
them, and the three acts beside it change the one decision the row carries. **A re-report is an
upsert, and it never touches the decision.** The pair `(connection_id, source_account_id)` is unique
— that is `SYN-R18`'s "one reported account is one source account on one connection" — so the second
answer for an account updates the name, the `conn_id`, the currency and the time it was last
reported, and leaves `state` and `spendle_account_id` exactly as the Owner left them. Writing the
decision again from the answer would silently unmap accounts every time the bank was read. **The row
id is minted by the act that reports, not here.** Every id in this application is a version 7 UUID
and the clock that makes one is the application's seam (`SPD-R05`, `FCT-R03`), so the records arrive
with their ids and this module writes them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.sync.adapters import tables
from spendle.sync.domain.mapping import ReportedAccount, ReportedAccountState


class SqlReportedAccounts:
    """The reported accounts, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def record(self, connection_id: str, *, accounts: Sequence[ReportedAccount]) -> None:
        """`SYN-R14`: what a successful call reported, written down as the source stated it. An
        answer that reported nothing writes nothing at all rather than an empty statement, and an
        account the connection already knows is updated in place: the four facts of the source's own
        answer move, and the decision about the row does not.
        """
        if not accounts:
            return
        statement = pg_insert(tables.connection_accounts).values(
            [
                {
                    "id": one.id,
                    "connection_id": connection_id,
                    "source_account_id": one.source_account_id,
                    "conn_id": one.conn_id,
                    "name": one.name,
                    "currency": one.currency,
                    "state": one.state.value,
                    "spendle_account_id": one.spendle_account_id,
                    "reported_at": one.reported_at,
                    "institution": one.institution,
                    "mask": one.mask,
                    "kind": one.kind,
                    "subtype": one.subtype,
                    "switch_over_date": one.switch_over_date,
                    "switched_from_connection_id": one.switched_from_connection_id,
                }
                for one in accounts
            ]
        )
        await self._connection.execute(
            statement.on_conflict_do_update(
                # The pair `SYN-R18` makes unique, by its columns rather than by the constraint's
                # name: that name is 64 characters, and PostgreSQL truncates an identifier at 63, so
                # nothing refers to it by name.
                index_elements=[
                    tables.connection_accounts.c.connection_id,
                    tables.connection_accounts.c.source_account_id,
                ],
                set_={
                    "conn_id": statement.excluded.conn_id,
                    "name": statement.excluded.name,
                    "currency": statement.excluded.currency,
                    "reported_at": statement.excluded.reported_at,
                    # `PLD-R12`: a report that says nothing of a fact keeps what is held.
                    "institution": sa.func.coalesce(
                        statement.excluded.institution, tables.connection_accounts.c.institution
                    ),
                    "mask": sa.func.coalesce(
                        statement.excluded.mask, tables.connection_accounts.c.mask
                    ),
                    "kind": sa.func.coalesce(
                        statement.excluded.kind, tables.connection_accounts.c.kind
                    ),
                    "subtype": sa.func.coalesce(
                        statement.excluded.subtype, tables.connection_accounts.c.subtype
                    ),
                },
            )
        )

    async def all_for(self, connection_id: str) -> list[ReportedAccount]:
        """Every account one connection's bank reported, as the source's own order is read back."""
        found = await self._connection.execute(
            sa.select(tables.connection_accounts)
            .where(tables.connection_accounts.c.connection_id == connection_id)
            .order_by(
                tables.connection_accounts.c.name, tables.connection_accounts.c.source_account_id
            )
        )
        return [_reported_account(row) for row in found.mappings()]

    async def find_by_id(
        self, reported_account_id: str, *, connection_id: str
    ) -> ReportedAccount | None:
        """One reported account of one connection, or nothing (`SYN-R18`). The connection is part of
        the lookup rather than a check afterwards, so a row reached through another connection is
        never loaded: a row that was read and then refused is a row a later rule could still reach.
        """
        found = await self._connection.execute(
            sa.select(tables.connection_accounts).where(
                tables.connection_accounts.c.id == reported_account_id,
                tables.connection_accounts.c.connection_id == connection_id,
            )
        )
        row = found.mappings().one_or_none()
        return None if row is None else _reported_account(row)

    async def mappings_by_source_account(self, household_id: str) -> Mapping[str, str]:
        """`SYN-R19`: the household's mappings, keyed by source account id, valued by connection.
        The join to `connections` is what scopes it: another household's mappings are never in the
        answer, which is a fact about the query rather than about the caller.
        """
        found = await self._connection.execute(
            sa.select(
                tables.connection_accounts.c.source_account_id,
                tables.connection_accounts.c.connection_id,
            )
            .select_from(
                tables.connection_accounts.join(
                    tables.connections,
                    tables.connections.c.id == tables.connection_accounts.c.connection_id,
                )
            )
            .where(
                tables.connections.c.household_id == household_id,
                tables.connection_accounts.c.state == ReportedAccountState.MAPPED.value,
                # `SYN-R19`: the same source id is a duplicate only for a service whose ids are
                # the same across connections. Two logins give a Plaid account two ids, so a Plaid
                # account is read by the twin rule instead (`PLD-R12`).
                tables.connections.c.service != "PLAID",
            )
        )
        return {
            str(row["source_account_id"]): str(row["connection_id"]) for row in found.mappings()
        }

    async def map_to(
        self,
        reported_account_id: str,
        *,
        spendle_account_id: str,
        switch_over_date: date | None = None,
        switched_from_connection_id: str | None = None,
    ) -> None:
        """`SYN-R15`, `SYN-R62`: the decision, the account it names, and the switch-over facts.

        One statement, because the row's own checks make them one fact: a mapped account that
        names no Spendle account is not a state the database will hold, and a switch-over date
        belongs to a mapping. A second mapping onto an account that already has a feed is refused
        by the unique index whatever the caller sent (`SYN-R59`).
        """
        await self._decide(
            reported_account_id,
            state=ReportedAccountState.MAPPED,
            spendle_account_id=spendle_account_id,
            switch_over_date=switch_over_date,
            switched_from_connection_id=switched_from_connection_id,
        )

    async def mapped_in(self, household_id: str) -> list[ReportedAccount]:
        """`SYN-R19`, `SYN-R59`: every mapped reported account of the household's live connections.

        A disconnect ends its mappings (`unmap_all_for`), so a mapped row is a live feed. The join
        to `connections` scopes it to the household, as `mappings_by_source_account` is.
        """
        found = await self._connection.execute(
            sa.select(tables.connection_accounts)
            .select_from(
                tables.connection_accounts.join(
                    tables.connections,
                    tables.connections.c.id == tables.connection_accounts.c.connection_id,
                )
            )
            .where(
                tables.connections.c.household_id == household_id,
                tables.connection_accounts.c.state == ReportedAccountState.MAPPED.value,
            )
            .order_by(tables.connection_accounts.c.name, tables.connection_accounts.c.id)
        )
        return [_reported_account(row) for row in found.mappings()]

    async def unmap_all_for(self, connection_id: str) -> None:
        """`SYN-R12`, `SYN-R13`: every mapping a disconnected connection holds ends.

        The row goes back to `UNMAPPED`, as `SYN-R20` leaves one, so the account it fed is an
        account with no feed. The account, its rows and its link columns are not touched.
        """
        await self._connection.execute(
            sa.update(tables.connection_accounts)
            .where(
                tables.connection_accounts.c.connection_id == connection_id,
                tables.connection_accounts.c.state == ReportedAccountState.MAPPED.value,
            )
            .values(
                state=ReportedAccountState.UNMAPPED.value,
                spendle_account_id=None,
                switch_over_date=None,
                switched_from_connection_id=None,
            )
        )

    async def ignore(self, reported_account_id: str) -> None:
        """`SYN-R16`: the decision to track nothing, which names no account at all."""
        await self._decide(
            reported_account_id, state=ReportedAccountState.IGNORED, spendle_account_id=None
        )

    async def unmap(self, reported_account_id: str) -> None:
        """`SYN-R20`: the mapping goes, and the reported account is open to another one. The linked
        account is not touched, and neither is anything it holds: what makes it no longer syncing is
        that no mapping names it (`SYN-R15`, `SYN-R13`).
        """
        await self._decide(
            reported_account_id, state=ReportedAccountState.UNMAPPED, spendle_account_id=None
        )

    async def _decide(
        self,
        reported_account_id: str,
        *,
        state: ReportedAccountState,
        spendle_account_id: str | None,
        switch_over_date: date | None = None,
        switched_from_connection_id: str | None = None,
    ) -> None:
        """One row's decision, the account it names and its switch-over facts, as one write.

        A decision that is not a mapping carries no switch-over facts (`SYN-R62`), so an unmap or
        an ignore clears them with the account.
        """
        await self._connection.execute(
            sa.update(tables.connection_accounts)
            .where(tables.connection_accounts.c.id == reported_account_id)
            .values(
                state=state.value,
                spendle_account_id=spendle_account_id,
                switch_over_date=switch_over_date,
                switched_from_connection_id=switched_from_connection_id,
            )
        )

    async def remove_all_for(self, connection_id: str) -> None:
        """`SYN-R08`: every row this connection reported, gone with it. The delete is by the
        connection and nothing else, so it can only ever take rows that belong to the connection
        being abandoned — and the key from `accounts` to `connections` is what refuses the whole act
        when an Owner has mapped one of them (`SYN-R15`).
        """
        await self._connection.execute(
            sa.delete(tables.connection_accounts).where(
                tables.connection_accounts.c.connection_id == connection_id
            )
        )


def _reported_account(row: RowMapping) -> ReportedAccount:
    """A reported account as the domain holds one, from the row the database keeps."""
    spendle_account_id = row["spendle_account_id"]
    return ReportedAccount(
        id=str(row["id"]),
        connection_id=str(row["connection_id"]),
        source_account_id=str(row["source_account_id"]),
        conn_id=str(row["conn_id"]),
        name=str(row["name"]),
        currency=str(row["currency"]),
        state=ReportedAccountState(str(row["state"])),
        reported_at=row["reported_at"],
        spendle_account_id=(None if spendle_account_id is None else str(spendle_account_id)),
        institution=None if row["institution"] is None else str(row["institution"]),
        mask=None if row["mask"] is None else str(row["mask"]),
        kind=None if row["kind"] is None else str(row["kind"]),
        subtype=None if row["subtype"] is None else str(row["subtype"]),
        switch_over_date=row["switch_over_date"],
        switched_from_connection_id=(
            None
            if row["switched_from_connection_id"] is None
            else str(row["switched_from_connection_id"])
        ),
    )


class SqlReportedNames:
    """`ACC-R64`, `SYN-R14`: the name the source reported, read for the accounts area's own page.

    Satisfies the accounts area's `ReportedNames` port (`spendle.accounts.application.ports`),
    handed in by the composition root over the caller's own connection — exactly as
    `SqlRuleCategories` and `SqlBillMatching` are handed to the accounts area, and for the same
    reason: these are this area's rows (`003`) and no other area may read them. Nothing here decides
    anything. What the source calls an account is `SYN-R14`'s own word, kept beside the name the
    member gave it (`ACC-R63`); this read hands that word over and nothing more.
    """

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def reported_names(
        self, links: Sequence[tuple[str, str]]
    ) -> Mapping[tuple[str, str], str]:
        """The reported name of each `(connection_id, source_account_id)`, for the ones reported.

        One read for the whole set (`SPD-R33`): the pairs are matched in a single statement rather
        than one per link, so a list of twenty linked accounts is one query. A link the source has
        never reported is absent from the answer, which is what tells a caller there is no reported
        name to show.
        """
        if not links:
            return {}
        wanted = [(pair[0], pair[1]) for pair in links]
        found = await self._connection.execute(
            sa.select(
                tables.connection_accounts.c.connection_id,
                tables.connection_accounts.c.source_account_id,
                tables.connection_accounts.c.name,
            ).where(
                sa.tuple_(
                    tables.connection_accounts.c.connection_id,
                    tables.connection_accounts.c.source_account_id,
                ).in_(wanted)
            )
        )
        return {
            (str(connection_id), str(source_account_id)): str(name)
            for connection_id, source_account_id, name in found
        }
