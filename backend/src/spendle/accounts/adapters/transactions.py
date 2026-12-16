"""A transaction's rows: read as the domain's own record, and written by the acts that change one.

The two reads of slice 2.3 are here — the amounts a balance is computed from (`ACC-R15`) and the
rows one account's list holds (`ACC-R35`) — and slice 2.4 adds the three writes: the row an edit,
a delete or an undo changes, and the row a file or a sync hands over. Slice 2.7 adds the list: the
count over every match (`ACC-R36`), one page of them (`ACC-R35`) and the month's rows for the
figures (`ACC-R38`), and they share one `_matching` clause so a count and a page cannot disagree
about what matches.

Every read leaves out a row whose delete is still in force and none of them leaves out one flagged
out of reports: `ACC-R20` and `ACC-R28` say a deleted row leaves the list and the balance, while
`ACC-R23` keeps an excluded row in both and takes it out of the figures for income and spending —
which are a different reader's sum (`spendle.accounts.domain.reporting`).

`store` is where `ACC-R25` bites. It asks first, so a second sighting of one source row is a quiet
"no" rather than an error a caller has to interpret, and it wraps the insert in a savepoint so
that a race which still reaches the unique index is answered the same way and leaves the
surrounding transaction able to carry on — an import stores many rows in one transaction, and
losing the rest of them to one duplicate would be the worst possible reading of `SPD-R17`.

Slice 2.9 adds the second half of that read: `stored_by_source_id` is the same one query for the
rows a source gave an id, which is what an OFX file's rows are identified by (`ACC-R49`,
`ACC-R50`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.searching import mentions
from spendle.accounts.domain.listing import TransactionFilters, the_days_it_covers
from spendle.accounts.domain.paid_through import PaidThroughEnd
from spendle.accounts.domain.transactions import Origin, Transaction
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth


class SqlTransactions:
    """Transactions, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def amounts_for(self, account_id: str) -> list[Money]:
        """`ACC-R15` with `ACC-R20`: the amounts of the account's live rows, in minor units."""
        found = await self._connection.execute(
            sa.select(tables.transactions.c.amount_minor).where(
                tables.transactions.c.account_id == account_id,
                tables.transactions.c.deleted_at.is_(None),
            )
        )
        return [Money.from_minor(int(amount)) for amount in found.scalars()]

    async def all_for(self, account_id: str) -> list[Transaction]:
        """`ACC-R35`, `ACC-R20`, `ACC-R27`: the account's live rows, newest first, with their link.

        The order is the posted date and then the creation time, both descending, with the id as
        the last word. `ACC-R35` asks for the first two so that paging never repeats or skips a
        row; the id settles two rows that share both, which is what a stable order means. Each row
        also carries the link it is an end of, because a transfer (`ACC-R27`) is a fact about a
        row that a reader — of the figures (`ACC-R28`) or of a link to remove (`ACC-R29`) — needs
        with it.
        """
        return await self._read(account_id=account_id)

    async def find_by_id(
        self, transaction_id: str, *, household_id: str, deleted: bool = False
    ) -> Transaction | None:
        """`ACC-R12`, `ACC-R20`: one row of this household, deleted or not, as the caller asks.

        The two conditions are part of the lookup rather than checks afterwards, like every other
        read of money data: a row that was read and then refused is a row a later rule could
        reach.
        """
        marker = (
            tables.transactions.c.deleted_at.is_not(None)
            if deleted
            else tables.transactions.c.deleted_at.is_(None)
        )
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=[
                    tables.transactions.c.id == transaction_id,
                    tables.transactions.c.household_id == household_id,
                    marker,
                ]
            )
        )
        row = found.mappings().first()
        return None if row is None else _transaction(row)

    async def _read(self, *, account_id: str) -> list[Transaction]:
        """`ACC-R35`, `ACC-R27`: one account's live rows, each with the link it is an end of."""
        found = await self._connection.execute(
            _the_rows_with_their_link(matching=_one_account(account_id)).order_by(
                tables.transactions.c.posted_date.desc(),
                tables.transactions.c.created_at.desc(),
                tables.transactions.c.id.desc(),
            )
        )
        return [_transaction(row) for row in found.mappings()]

    async def count(
        self,
        *,
        household_id: str,
        account_ids: Sequence[str],
        filters: TransactionFilters,
        carrying: Sequence[str] | None = None,
    ) -> int:
        """`ACC-R36`, `ACC-R37`: how many rows match, which is the count over every page.

        The count and the page are the same `_matching` clause, so what a client is told matches
        and what it can page through are one answer rather than two that agree by hand.
        """
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.transactions)
            .where(
                *_matching(
                    household_id=household_id,
                    account_ids=account_ids,
                    filters=filters,
                    carrying=carrying,
                )
            )
        )
        return int(found.scalar_one())

    async def a_page(
        self,
        *,
        household_id: str,
        account_ids: Sequence[str],
        filters: TransactionFilters,
        carrying: Sequence[str] | None = None,
        limit: int,
        offset: int,
    ) -> list[Transaction]:
        """`ACC-R35`: one page of the matches, in the list's one order, with each row's link.

        The order is the posted date and then the creation time, both descending, with the id as
        the last word. `ACC-R35` asks for the first two so that paging never repeats or skips a
        row; the id settles two rows that share both — a file's rows on one day, which is exactly
        the state `ACC-S32` pages through — so the three pages are the same three every time they
        are read.
        """
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=_matching(
                    household_id=household_id,
                    account_ids=account_ids,
                    filters=filters,
                    carrying=carrying,
                )
            )
            .order_by(
                tables.transactions.c.posted_date.desc(),
                tables.transactions.c.created_at.desc(),
                tables.transactions.c.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return [_transaction(row) for row in found.mappings()]

    async def all_matching(
        self,
        *,
        household_id: str,
        account_ids: Sequence[str],
        filters: TransactionFilters,
        carrying: Sequence[str] | None = None,
    ) -> list[Transaction]:
        """`ACC-R54`: every row the filters match, in the list's own order, each with its link.

        `_matching` is the same clause the count and the page are read with, so what a file holds
        and what the list counted are one answer rather than two that agree by hand. There is no
        limit and no offset: an export is the whole match (`ACC-R54`), and the order is
        `ACC-R35`'s, so a file is the list a member is reading, all of it.
        """
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=_matching(
                    household_id=household_id,
                    account_ids=account_ids,
                    filters=filters,
                    carrying=carrying,
                )
            ).order_by(
                tables.transactions.c.posted_date.desc(),
                tables.transactions.c.created_at.desc(),
                tables.transactions.c.id.desc(),
            )
        )
        return [_transaction(row) for row in found.mappings()]

    async def all_in_month(
        self, *, household_id: str, account_ids: Sequence[str], month: YearMonth
    ) -> list[Transaction]:
        """`ACC-R38`: the month's live rows, with their links, for the figures to be made of.

        No order is promised and none is needed: the reader is a sum (`ACC-R23`, `ACC-R28` decide
        which rows are in it), and the link each row carries is what tells the sum that a row is
        one half of a transfer.
        """
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=_matching(
                    household_id=household_id,
                    account_ids=account_ids,
                    filters=TransactionFilters(month=month),
                )
            )
        )
        return [_transaction(row) for row in found.mappings()]

    async def live_expenses_of_household(self, household_id: str) -> list[Transaction]:
        """`BIL-R01`: the household's live expense rows, oldest first, each with its link.

        The read the detection of a repeating payment is made of, and it is this area's own for
        the same reason every other read here is: a row's link (`ACC-R27`), its "leave out of
        reports" flag (`ACC-R23`) and the merchant `ACC-R24` normalizes are read by this
        repository rather than by a query written in another area. The household is the scope, not
        a member: detection is one computation over what is stored (`BIL-R07`), so two members'
        runs cannot disagree about a group.

        A row is an expense when its amount is negative — the sign `BIL-R01` looks at. Nought
        never reaches a transaction at all (`ACC-R19`, `ACC-R26`), so there is no third case
        between them.
        """
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=[
                    tables.transactions.c.household_id == household_id,
                    tables.transactions.c.deleted_at.is_(None),
                    tables.transactions.c.amount_minor < 0,
                ]
            ).order_by(tables.transactions.c.posted_date, tables.transactions.c.id)
        )
        return [_transaction(row) for row in found.mappings()]

    async def live_deposits_of_household(self, household_id: str) -> list[Transaction]:
        """`FCT-R32`: the household's live rows of money arriving, oldest first, each with its link.

        The read a pay schedule is made of, and the mirror of `live_expenses_of_household`: a row is
        a deposit when its amount is positive, which is the sign `FCT-R32` reads a pay by — nought
        never reaches a transaction at all (`ACC-R19`, `ACC-R26`), so there is no third case between
        them. The household is the scope rather than a member for the same reason as above: which
        rows a member may read is `ACC-R09`'s and `ACC-R11`'s rule, applied where the read is served
        (`FCT-R37`).
        """
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=[
                    tables.transactions.c.household_id == household_id,
                    tables.transactions.c.deleted_at.is_(None),
                    tables.transactions.c.amount_minor > 0,
                ]
            ).order_by(tables.transactions.c.posted_date, tables.transactions.c.id)
        )
        return [_transaction(row) for row in found.mappings()]

    async def live_rows_between(
        self, household_id: str, *, since: date, until: date
    ) -> list[Transaction]:
        """`BIL-R22`, `BIL-R25`: the household's live rows posted inside these two days, either in.

        The read matching is made of when a bill's dates are recomputed: the window is the one
        condition of `BIL-R22` that is about a day, so the rows worth reading are the ones inside
        the span the caller worked out, and the household's whole history need not be. The two
        days and the household are the caller's rules; what is this repository's is that a row
        whose delete is still in force is not one of them (`ACC-R20`), and that the link of
        `ACC-R27` comes back with each row the way every other read here gives it.
        """
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=[
                    tables.transactions.c.household_id == household_id,
                    tables.transactions.c.deleted_at.is_(None),
                    tables.transactions.c.posted_date >= since,
                    tables.transactions.c.posted_date <= until,
                ]
            ).order_by(tables.transactions.c.posted_date, tables.transactions.c.id)
        )
        return [_transaction(row) for row in found.mappings()]

    async def stored_by_fingerprint(
        self, *, account_id: str, fingerprints: Sequence[str]
    ) -> Mapping[str, Transaction]:
        """`ACC-R25`, `ACC-R46`: the account's own rows for these fingerprints, keyed by them.

        One read rather than a query per row, because a file's rows are read as a set: an import
        of twenty thousand rows asks this once, and the answer names which of them are already
        stored. `_the_rows_with_their_link` is what the rows are read through, so a row handed to
        a report is the same record every other read hands over.
        """
        asked = list(fingerprints)
        if not asked:
            return {}
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=[
                    tables.transactions.c.account_id == account_id,
                    tables.transactions.c.fingerprint.in_(asked),
                ]
            )
        )
        return {
            str(row["fingerprint"]): _transaction(row)
            for row in found.mappings()
            if row["fingerprint"] is not None
        }

    async def stored_by_source_id(
        self, *, account_id: str, source_ids: Sequence[str]
    ) -> Mapping[str, Transaction]:
        """`ACC-R25`, `ACC-R50`: the account's own rows for these source ids, keyed by them.

        The same one read as the fingerprint one, for the other identity: an OFX file's rows are
        identified by their account and their `FITID` (`ACC-R49`), so a row whose source id the
        account already holds is a duplicate whether or not its fingerprint is one (`ACC-R46`).
        """
        asked = list(source_ids)
        if not asked:
            return {}
        found = await self._connection.execute(
            _the_rows_with_their_link(
                matching=[
                    tables.transactions.c.account_id == account_id,
                    tables.transactions.c.source_id.in_(asked),
                ]
            )
        )
        return {
            str(row["source_id"]): _transaction(row)
            for row in found.mappings()
            if row["source_id"] is not None
        }

    async def store(self, row: Transaction) -> bool:
        """`ACC-R25`: store the row, or say that one of its identity is already there.

        The unique indexes of the schema are what make this true rather than a check: the lookup
        below answers the ordinary case, and a duplicate that still reaches the insert — two
        writers at once — is caught and answered `False` too, inside a savepoint so that the
        transaction around it survives.
        """
        if await self._already_stored(row):
            return False
        try:
            async with self._connection.begin_nested():
                await self._insert(row)
        except IntegrityError:
            return False
        return True

    async def save(self, row: Transaction) -> None:
        """`ACC-R20` to `ACC-R22`: the columns an edit, a delete or an undo changes.

        The origin, the source id and the fingerprint are not among them: they are what a source
        gave, and `ACC-R21` protects them from every route.
        """
        await self._connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.id == row.id)
            .values(
                posted_date=row.posted_date,
                amount_minor=row.amount.minor_units,
                description=row.description,
                payee=row.payee,
                note=row.note,
                category_id=row.category_id,
                # `CAT-R36`: the source moves with the category it describes — an edit that sets
                # one sets `MEMBER`, and `CAT-R20`'s application sets `RULE`.
                category_source=None if row.category_source is None else row.category_source.value,
                excluded_from_reports=row.excluded_from_reports,
                deleted_at=row.deleted_at,
            )
        )

    async def _already_stored(self, row: Transaction) -> bool:
        """`ACC-R25`: whether this row's identity is held already, by either pair.

        A manual row carries no identity at all, so this is `False` for it without a query: there
        is nothing about it that could be somebody else's row.
        """
        identities = []
        if row.source_id is not None:
            identities.append(tables.transactions.c.source_id == row.source_id)
        if row.fingerprint is not None:
            identities.append(tables.transactions.c.fingerprint == row.fingerprint)
        if not identities:
            return False
        found = await self._connection.execute(
            sa.select(sa.literal(1))
            .select_from(tables.transactions)
            .where(
                tables.transactions.c.account_id == row.account_id,
                sa.or_(*identities),
            )
            .limit(1)
        )
        return found.first() is not None

    async def _insert(self, row: Transaction) -> None:
        """One row, with every column `ACC-R18` gives it."""
        await self._connection.execute(
            sa.insert(tables.transactions).values(
                id=row.id,
                household_id=row.household_id,
                account_id=row.account_id,
                posted_date=row.posted_date,
                amount_minor=row.amount.minor_units,
                description=row.description,
                payee=row.payee,
                note=row.note,
                category_id=row.category_id,
                category_source=None if row.category_source is None else row.category_source.value,
                origin=row.origin.value,
                source_id=row.source_id,
                fingerprint=row.fingerprint,
                excluded_from_reports=row.excluded_from_reports,
                created_at=row.created_at,
                deleted_at=row.deleted_at,
                import_file_name=row.import_file_name,
                imported_by_member_id=row.imported_by_member_id,
            )
        )


def _the_link_of(transaction_id: sa.ColumnElement[str]) -> sa.ColumnElement[bool]:
    """`ACC-R27`: the join condition that hands a row the link it is an end of, by either end.

    A link names two transactions and nothing says which of the two a reader is holding, so the
    condition is an `or` over the two ends. The join is an outer one, because a transaction that
    is in no transfer is an ordinary row rather than a row that is missing.
    """
    return sa.or_(
        tables.transfer_links.c.transaction_a_id == transaction_id,
        tables.transfer_links.c.transaction_b_id == transaction_id,
    )


def _the_paid_through_link_of(transaction_id: sa.ColumnElement[str]) -> sa.ColumnElement[bool]:
    """`ACC-R72`: the same join for the other kind of link, by either of its two ends.

    An outer join, for the reason the transfer's is one, and the two columns it hands over are the
    link's id and its purchase, so `_transaction` can say which of the two ends the row is — which
    is what `ACC-R74` reads to leave the funding out of a figure.
    """
    return sa.or_(
        tables.paid_through_links.c.purchase_transaction_id == transaction_id,
        tables.paid_through_links.c.funding_transaction_id == transaction_id,
    )


def _the_rows_with_their_link(*, matching: Sequence[sa.ColumnElement[bool]]) -> sa.Select[Any]:
    """The rows a reader is after, each with the links it is an end of (`ACC-R27`, `ACC-R72`).

    One query shape for the account's list, the transaction list's page and the month's rows, so
    every read hands a caller the same kind of record: a row with the links it is an end of, which
    is what the figures (`ACC-R28`, `ACC-R74`) and the acts that reach a linked row need (`ACC-R29`,
    `ACC-R75`). A row is an end of one link at most, of either kind (`ACC-R73`), so the two joins
    can never both find one.
    """
    return (
        sa.select(
            tables.transactions,
            tables.transfer_links.c.id.label("transfer_link_id"),
            tables.paid_through_links.c.id.label("paid_through_link_id"),
            tables.paid_through_links.c.purchase_transaction_id.label("paid_through_purchase_id"),
        )
        .select_from(tables.transactions)
        .outerjoin(tables.transfer_links, _the_link_of(tables.transactions.c.id))
        .outerjoin(tables.paid_through_links, _the_paid_through_link_of(tables.transactions.c.id))
        .where(*matching)
    )


def _one_account(account_id: str) -> list[sa.ColumnElement[bool]]:
    """`ACC-R20`, `ACC-R35`: one account's live rows, which is the account's own list."""
    return [
        tables.transactions.c.account_id == account_id,
        tables.transactions.c.deleted_at.is_(None),
    ]


def _matching(
    *,
    household_id: str,
    account_ids: Sequence[str],
    filters: TransactionFilters,
    carrying: Sequence[str] | None = None,
) -> list[sa.ColumnElement[bool]]:
    """`ACC-R35` to `ACC-R38`: the rows a list may hold — this household's, this viewer's, filtered.

    One clause, used by the count and by the page, so `ACC-R36`'s count of matches and `ACC-R35`'s
    page can never be about two different sets. The scope is three facts and the filters are seven,
    and each is a condition rather than a check afterwards: a row that was read and then refused
    would be a row a later rule could reach (`ACC-R12`).

    `carrying` is the tag filter (`TAG-R22`) already resolved to the rows that carry the tag,
    because a tag is the tags area's row and this area may not name `transaction_tags`
    (`PLAN.md` section 3). Nothing is narrowed when it is nothing, which is a request that named no
    tag rather than a tag no row carries.
    """
    first, last = the_days_it_covers(filters)
    conditions = [
        tables.transactions.c.household_id == household_id,
        tables.transactions.c.account_id.in_(list(account_ids)),
        # `ACC-R20`: a row whose delete is still in force is in no list, and in no figure either.
        tables.transactions.c.deleted_at.is_(None),
    ]
    if first is not None:
        conditions.append(tables.transactions.c.posted_date >= first)
    if last is not None:
        conditions.append(tables.transactions.c.posted_date <= last)
    if filters.category_id is not None:
        conditions.append(tables.transactions.c.category_id == filters.category_id)
    if filters.without_a_category:
        conditions.append(tables.transactions.c.category_id.is_(None))
    if carrying is not None:
        conditions.append(tables.transactions.c.id.in_(list(carrying)))
    if filters.text is not None:
        conditions.append(mentions(filters.text))
    if filters.amount_from is not None:
        conditions.append(tables.transactions.c.amount_minor >= filters.amount_from.minor_units)
    if filters.amount_to is not None:
        conditions.append(tables.transactions.c.amount_minor <= filters.amount_to.minor_units)
    if filters.origin is not None:
        conditions.append(tables.transactions.c.origin == filters.origin.value)
    return conditions


def _transaction(row: RowMapping) -> Transaction:
    """A transaction as the domain holds one, from the row the database keeps."""
    return Transaction(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        account_id=str(row["account_id"]),
        posted_date=row["posted_date"],
        amount=Money.from_minor(int(row["amount_minor"])),
        description=str(row["description"]),
        origin=Origin(str(row["origin"])),
        created_at=row["created_at"],
        payee=None if row["payee"] is None else str(row["payee"]),
        note=None if row["note"] is None else str(row["note"]),
        category_id=None if row["category_id"] is None else str(row["category_id"]),
        category_source=(
            None if row["category_source"] is None else CategorySource(str(row["category_source"]))
        ),
        source_id=None if row["source_id"] is None else str(row["source_id"]),
        fingerprint=None if row["fingerprint"] is None else str(row["fingerprint"]),
        excluded_from_reports=bool(row["excluded_from_reports"]),
        deleted_at=row["deleted_at"],
        transfer_link_id=(
            None if row["transfer_link_id"] is None else str(row["transfer_link_id"])
        ),
        paid_through=(
            None
            if row["paid_through_link_id"] is None
            else PaidThroughEnd(
                link_id=str(row["paid_through_link_id"]),
                # The wallet's row is the purchase (`ACC-R72`), so a row that is not the purchase
                # the link names is the funding — and `ACC-R74` leaves that one out of a figure.
                is_funding=str(row["paid_through_purchase_id"]) != str(row["id"]),
            )
        ),
        import_file_name=(
            None if row["import_file_name"] is None else str(row["import_file_name"])
        ),
        imported_by_member_id=(
            None if row["imported_by_member_id"] is None else str(row["imported_by_member_id"])
        ),
        bank_mark=None if row["bank_mark"] is None else str(row["bank_mark"]),
        bank_marked_at=row["bank_marked_at"],
    )
