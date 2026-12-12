"""The bills area's three files: `OPS-R27`'s bills, occurrences and price history.

Three of the twelve files are this area's, and the scope is this area's own rule: `BIL-R36` says a
bill whose account is `PRIVATE` is readable only by the members who may read that account, and
`BIL-R37` says a bill on a shared account is every member's. So the rows are read through this
area's own domain (`the_bills_a_member_may_read`), which is the same function its lists are
filtered by — a second statement of the rule here would be a second chance to disagree about who
may see a bill.

**Only a readable bill's dates and prices go in.** An occurrence names a bill and a price change
names one, so a bill this member may not read contributes no row to any of the three files: a
date or a price of a bill they cannot see would say the bill exists (`OPS-R28`, read as the
accounts area reads its own rule — "no row of an account they may not read").

**The reads are this area's own.** The bills come from `SqlBills.all_of_household`, the dates from
`SqlOccurrences.all_of_bill` per bill and the prices from `SqlPriceHistory.all_of_bill` per bill, so
each file's rows are the rows a screen would show, in the order that read gives them — which is what
makes two exports of one household comparable (`OPS-R31`).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters.bills import SqlBills
from spendle.bills.adapters.occurrences import SqlOccurrences
from spendle.bills.adapters.prices import SqlPriceHistory
from spendle.bills.application.ports import Database, ReadableAccounts
from spendle.bills.domain.bills import Bill
from spendle.bills.domain.occurrences import Occurrence
from spendle.bills.domain.prices import PriceChange
from spendle.bills.domain.visibility import the_bills_a_member_may_read
from spendle.shared.domain.exporting import AFile, the_row_of
from spendle.shared.domain.viewer import Viewer

#: `OPS-R27`: the columns of `bills.csv`.
BILLS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the bill's own id"),
    ("description", "what it is for, as the member wrote it"),
    ("kind", "BILL for a bill, SUBSCRIPTION for a subscription"),
    ("expected_amount_minor", "what it is expected to be, in minor units, signed"),
    ("cadence", "how often it repeats, and empty for a one-off"),
    ("next_due_date", "the next date it falls due on"),
    ("account_id", "the account it is paid from, where the member named one"),
    ("category_id", "the category it counts as (see categories.csv), where one is set"),
    ("match_text", "the text a transaction is matched against (`BIL-R22`)"),
    ("amount_tolerance_percent", "how far a payment may be from the expectation, in per cent"),
    ("state", "CONFIRMED, PAUSED or DISMISSED"),
    ("candidate_id", "the proposal it was confirmed from, where a member confirmed one"),
    ("created_at", "when it was made, as an instant with its offset in UTC"),
    ("created_by_member_id", "the member who made it"),
)
#: `OPS-R27`: the columns of `bill-occurrences.csv`.
OCCURRENCES_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the date's own id"),
    ("bill_id", "the bill it is a date of (see bills.csv)"),
    ("due_date", "the calendar date it falls due on"),
    ("expected_amount_minor", "what was expected of it, in minor units, signed"),
    ("paid_transaction_id", "the transaction that paid it, where one did (see transactions.csv)"),
    ("skipped_at", "when a member skipped it, where one did"),
    ("skipped_by_member_id", "the member who skipped it, where one did"),
    ("created_at", "when the date was written, as an instant with its offset in UTC"),
)
#: `OPS-R27`: the columns of `price-history.csv`.
PRICE_HISTORY_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the record's own id"),
    ("bill_id", "the bill whose amount changed (see bills.csv)"),
    ("previous_amount_minor", "what it expected before, in minor units, signed"),
    ("new_amount_minor", "what the payment was, in minor units, signed"),
    ("changed_on", "the day the new price was paid on"),
    ("transaction_id", "the payment it was found in (see transactions.csv)"),
    ("recorded_at", "when it was recorded, as an instant with its offset in UTC"),
    ("accepted_at", "when a member made it the bill's expectation, where one did"),
    ("accepted_by_member_id", "the member who accepted it, where one did"),
)


class SqlTheBillFiles:
    """`OPS-R27`, `BIL-R36`: this area's three files, over one transaction's own connection."""

    name = "bills"

    def __init__(self, connection: AsyncConnection, readable_accounts: ReadableAccounts) -> None:
        self._connection = connection
        self._readable_accounts = readable_accounts

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`: the bills this member may read, their dates and their price history.

        The bills are read first and filtered by this area's own rule (`BIL-R36`, `BIL-R37`), and
        the dates and the prices are then read *per bill*, so a bill the member may not read
        contributes no row to any of the three files rather than only to the first.
        """
        readable = await self._readable_accounts.ids_of_the_accounts_the_member_may_read(
            household_id=viewer.household_id, member_id=viewer.member_id
        )
        bills = the_bills_a_member_may_read(
            await SqlBills(self._connection).all_of_household(viewer.household_id),
            readable_account_ids=readable,
        )
        occurrences = SqlOccurrences(self._connection)
        prices = SqlPriceHistory(self._connection)
        dated: list[Occurrence] = []
        repriced: list[PriceChange] = []
        for bill in bills:
            dated.extend(await occurrences.all_of_bill(bill.id))
            repriced.extend(await prices.all_of_bill(bill.id))
        return (
            AFile(
                file_name="bills.csv",
                columns=BILLS_COLUMNS,
                rows=tuple(_a_bill_row(one) for one in bills),
            ),
            AFile(
                file_name="bill-occurrences.csv",
                columns=OCCURRENCES_COLUMNS,
                rows=tuple(_an_occurrence_row(one) for one in dated),
            ),
            AFile(
                file_name="price-history.csv",
                columns=PRICE_HISTORY_COLUMNS,
                rows=tuple(_a_price_row(one) for one in repriced),
            ),
        )


class TheBillsAnExportHolds:
    """`OPS-R27`: this area's three files, as the operations area's port asks for them."""

    name = "bills"

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def files_for(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`, `OPS-R28`: the bills this member may read, with their dates and prices."""
        async with self._database.repositories() as repositories:
            return await repositories.exporting.the_files(viewer=viewer)


def _a_bill_row(one: Bill) -> tuple[str, ...]:
    """One bill's fields, in `BILLS_COLUMNS`' order."""
    return the_row_of(
        [
            one.id,
            one.description,
            one.kind.value,
            one.expected_amount_minor,
            None if one.cadence is None else one.cadence.value,
            one.next_due_date,
            one.account_id,
            one.category_id,
            one.match_text,
            one.amount_tolerance_percent,
            one.state.value,
            one.candidate_id,
            one.created_at,
            one.created_by_member_id,
        ]
    )


def _an_occurrence_row(one: Occurrence) -> tuple[str, ...]:
    """One date's fields, in `OCCURRENCES_COLUMNS`' order."""
    return the_row_of(
        [
            one.id,
            one.bill_id,
            one.due_date,
            one.expected_amount_minor,
            one.paid_transaction_id,
            one.skipped_at,
            one.skipped_by_member_id,
            one.created_at,
        ]
    )


def _a_price_row(one: PriceChange) -> tuple[str, ...]:
    """One price change's fields, in `PRICE_HISTORY_COLUMNS`' order."""
    return the_row_of(
        [
            one.id,
            one.bill_id,
            one.previous_amount_minor,
            one.new_amount_minor,
            one.changed_on,
            one.transaction_id,
            one.recorded_at,
            one.accepted_at,
            one.accepted_by_member_id,
        ]
    )
