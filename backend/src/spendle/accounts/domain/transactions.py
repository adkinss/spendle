"""A transaction and the rules that make and change one: `ACC-R18` to `ACC-R26`.

`ACC-R18` lists every fact a transaction has, and `ACC-R19` says what a *manual* one needs: an
account, a date, a non-zero amount, and a description of 1 to 200 characters. The account is a
required keyword of `new_transaction`, so that half of the rule is the signature's; the other
three are checked here, in an order a refusal can be read from.

Which facts are whose is the rest of it. `ACC-R21` protects what a source gave — the date, the
amount, the description and the source id, the last of which is not a field of
`TransactionChanges` at all, so the rule holds because the shape cannot express the change — and
`ACC-R22` keeps what a member set, on a row of any origin. `ACC-R24` and `ACC-R25` are the
fingerprint: two spellings of one merchant on one day for one amount are one row to the duplicate
check and two raw descriptions in the record. `ACC-R26` refuses an amount that comes to zero, and
`ACC-R20`'s delete is a mark rather than a removal, so its undo is the mark gone and nothing else.

Nothing here reads a table or a clock: the caller passes the instant, the row, and what a request
asked to change.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from spendle.accounts.domain.accounts import Account, AccountStatus
from spendle.accounts.domain.errors import (
    AccountArchived,
    InvalidTransactionDescription,
    LinkedAccountTakesNoManualEntry,
    SourceFieldsNotEditable,
    UnknownTransactionField,
    ZeroTransactionAmount,
)
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import parse_calendar_date

if TYPE_CHECKING:
    # `ACC-R72`: what a paid-through link hands a row — the link, and which of its two ends this row
    # is. Imported for the type alone, because the module that defines it reads a transaction to do
    # its work, and a runtime import here would close a cycle between the two.
    from spendle.accounts.domain.paid_through import PaidThroughEnd

#: `ACC-R19`: a manual transaction's description is 1 to 200 characters.
DESCRIPTION_MIN_LENGTH = 1
DESCRIPTION_MAX_LENGTH = 200
#: `ACC-R21`: the facts a source gave, which only a manual row may have changed.
SOURCE_FIELDS: frozenset[str] = frozenset({"posted_date", "amount", "description"})
#: `ACC-R22`: the facts the member owns, on a row of any origin.
MEMBER_FIELDS: frozenset[str] = frozenset({"category_id", "payee", "note", "excluded_from_reports"})
#: Every field a request may name, and so every field an edit may carry (`ACC-R21`, `ACC-R22`).
EDITABLE_FIELDS: frozenset[str] = SOURCE_FIELDS | MEMBER_FIELDS


class Origin(StrEnum):
    """`ACC-R18`, `SPD-R16`: how a transaction came to exist, which is what its edits turn on.

    `ACC-R21` protects a `SYNC` or `IMPORT` row's date, amount, description and source id, so this
    is also the fact that decides which changes are refused.
    """

    MANUAL = "MANUAL"
    IMPORT = "IMPORT"
    SYNC = "SYNC"


@dataclass(frozen=True)
class Transaction:
    """`ACC-R18`: a transaction, with exactly the facts the requirement lists.

    The deleted marker is on the record rather than a separate list because `ACC-R20`'s delete is
    reversible: the row stays, the marker is what takes it out of the list and out of the balance,
    and setting it back is the undo. It is not the same as `ACC-R23`'s flag, which leaves the row
    in both the list and the balance and takes it out of the figures for income and spending.
    """

    id: str
    household_id: str
    account_id: str
    posted_date: date
    amount: Money
    description: str
    origin: Origin
    created_at: datetime
    payee: str | None = None
    note: str | None = None
    category_id: str | None = None
    #: `CAT-R36`: how the category above came to be set, or nothing while nothing has set one. The
    #: accounts area owns the column (`ACC-R22` is the act that sets a member's own) and the
    #: categories area reads it to decide what a rule may change (`CAT-R17`, `CAT-R22`).
    category_source: CategorySource | None = None
    source_id: str | None = None
    fingerprint: str | None = None
    excluded_from_reports: bool = False
    deleted_at: datetime | None = None
    transfer_link_id: str | None = None
    #: `ACC-R72`, `ACC-R74`: the paid-through link this row is an end of, and which end it is. A
    #: read hands it over beside `transfer_link_id`, because a row is an end of one link at most of
    #: either kind (`ACC-R73`) and because the two ends of *this* link are not equal halves: the
    #: funding is what `ACC-R74` leaves out of a figure, while the purchase counts with its own
    #: category.
    paid_through: PaidThroughEnd | None = None
    #: `ACC-R48`, `SPD-R16`: the file an imported row came in through, and the member who imported
    #: it. Both are facts of an `IMPORT` row and of no other, and neither is a member's to change.
    import_file_name: str | None = None
    imported_by_member_id: str | None = None
    #: `ACC-R18`, `ACC-R80`: the bank's later word about a synced row, `CHANGED` or `WITHDRAWN`, and
    #: when a sync saw it. Only a sync sets either, and neither is a member's to change.
    bank_mark: str | None = None
    bank_marked_at: datetime | None = None

    @property
    def is_deleted(self) -> bool:
        """`ACC-R20`, `ACC-R28`: whether this row's delete is still in force."""
        return self.deleted_at is not None

    @property
    def is_in_transfer(self) -> bool:
        """`ACC-R27`, `ACC-R28`: whether this row is an end of a transfer link.

        The link itself is a row of its own (`transfer_links`), because it is about two
        transactions rather than about one; what a read hands over with a transaction is the link
        it is an end of, and that is what this is. A read that does not join the links — one that
        wants only the amounts a balance is made of — leaves it as nothing, which is the honest
        answer for a row nobody asked the question about.
        """
        return self.transfer_link_id is not None

    @property
    def is_in_paid_through_pair(self) -> bool:
        """`ACC-R72`: whether this row is an end of a paid-through link, either end of it."""
        return self.paid_through is not None

    @property
    def is_the_funding(self) -> bool:
        """`ACC-R74`: whether this row is the funding of a paid-through pair.

        The other end is the purchase, which counts as ordinary spending or income with its own
        category, so the two ends are asked about separately and no reader has to work out which is
        which from the link's id.
        """
        return self.paid_through is not None and self.paid_through.is_funding

    @property
    def is_linked(self) -> bool:
        """`ACC-R73`: whether this row is an end of a link of either kind.

        One fact for one rule: a row takes an end of one link at most, whether a transfer
        (`ACC-R27`) or a paid-through pair (`ACC-R72`), so every reader of the rule asks this rather
        than one of the two above.
        """
        return self.is_in_transfer or self.is_in_paid_through_pair


@dataclass(frozen=True)
class TransactionChanges:
    """`ACC-R21`, `ACC-R22`: what one request asks to change, and which fields it named.

    `sent` is the fields the request carried, so a field left out is a field the row keeps and a
    member's field sent as nothing is the member clearing it. The three a source owns are read
    only when they carry a value, because a null in one of them is a request saying nothing about
    it rather than a request setting it to nothing — a date and an amount have no nothing to be
    set to.
    """

    sent: frozenset[str] = frozenset()
    posted_date: date | None = None
    amount: Money | None = None
    description: str | None = None
    payee: str | None = None
    note: str | None = None
    category_id: str | None = None
    excluded_from_reports: bool | None = None


def check_amount(amount: Money) -> Money:
    """`ACC-R19`, `ACC-R26`: a transaction's amount is not zero, whether typed or parsed."""
    if amount.is_zero:
        raise ZeroTransactionAmount()
    return amount


def check_description(description: str, *, manual: bool) -> str:
    """`ACC-R18`, `ACC-R19`, `ACC-R43`, `ACC-R24`: the description as the row keeps it.

    Nothing but whitespace is no description at all, whatever the origin: the schema refuses one
    for every row (`description_is_not_blank`, which `ACC-R43` also leans on), so the rule refuses
    it before a write rather than letting PostgreSQL answer a request with a 500. The 1-to-200 cap
    is `ACC-R19`'s and it is manual entry's alone: a source's description is stored exactly as it
    came (`ACC-R24`) and is not re-measured here.
    """
    if not description.strip():
        raise InvalidTransactionDescription("A transaction needs a description.")
    if manual and not DESCRIPTION_MIN_LENGTH <= len(description) <= DESCRIPTION_MAX_LENGTH:
        raise InvalidTransactionDescription(
            f"A description needs {DESCRIPTION_MIN_LENGTH} to {DESCRIPTION_MAX_LENGTH} characters."
        )
    return description


def parse_posted_date(value: str) -> date:
    """`SPD-R04`: a calendar date as a request carries one, or a refusal naming what was not one.

    The rule's one implementation is the shared layer's
    (`spendle.shared.domain.timezone.parse_calendar_date`), because D39 gave the review queue the
    same range of dates to read (`CAT-R39`); this name stays here as the way this area's own modules
    reach for it.
    """
    return parse_calendar_date(value)


def check_source_id(source_id: str | None) -> str | None:
    """`ACC-R25`: the id a source gave, or nothing when what it gave cannot be one.

    `ACC-R25` identifies a row by its connection and source id *when the source provides one*, and
    the schema refuses a blank id (`source_id_is_not_blank`). A blank or space-only id is
    therefore not an id: it is held as none, and the row falls back to the fingerprint identity,
    which is exactly what `ACC-R25`'s "otherwise" is for.
    """
    if source_id is None or not source_id.strip():
        return None
    return source_id


def merchant_of(description: str) -> str:
    """`ACC-R24`: the merchant a description names, uppercased with punctuation stripped.

    One reading of the rule, written once: the duplicate check hashes this form of a description
    (`fingerprint_of`) and the detection of a repeating payment groups by it (`BIL-R01`), so `SQ
    *COFFEE CO.` and `Sq Coffee Co` are one merchant to both rather than two answers that agree by
    hand. Whitespace is collapsed as well, so a description that differs only in its spacing is
    one merchant too.
    """
    letters = "".join(char if char.isalnum() else " " for char in description.upper())
    return " ".join(letters.split())


def fingerprint_of(*, account_id: str, posted_date: date, amount: Money, description: str) -> str:
    """`SPD-R17`, `ACC-R24`: the duplicate key of a row whose source gave it no id.

    `SPD-R17` defines it as a hash of the account, the posted date, the amount and the description
    normalized by `ACC-R24` — uppercased, with punctuation stripped and whitespace collapsed — so
    `SQ *COFFEE CO.` and `Sq Coffee Co` are one merchant to the duplicate check and two raw
    descriptions in the record.

    All four facts are in it on purpose. The identity `ACC-R25` gives such a row is *its account
    and its fingerprint*, so a fingerprint made of the merchant alone would make a day's second
    coffee of the same price a duplicate of the first.
    """
    merchant = merchant_of(description)
    return hashlib.sha256(
        f"{account_id}\0{posted_date.isoformat()}\0{amount.minor_units}\0{merchant}".encode()
    ).hexdigest()


def require_entry_allowed(account: Account) -> Account:
    """`ACC-R06`, `ACC-R19`: whether a new transaction may be entered on this account at all.

    Two states are refused, and the order is the one a member can act on: an account a connection
    feeds takes no manual entry at all (the slice's decision, in its note), and an archived
    account is kept and hidden from new entries (`ACC-R06`) even though it still reads back.
    """
    if account.is_linked:
        raise LinkedAccountTakesNoManualEntry()
    if account.status is not AccountStatus.ACTIVE:
        raise AccountArchived()
    return account


def new_transaction(
    *,
    id: str,
    household_id: str,
    account_id: str,
    posted_date: date,
    amount: Money,
    description: str,
    origin: Origin = Origin.MANUAL,
    now: datetime,
    payee: str | None = None,
    note: str | None = None,
    category_id: str | None = None,
    category_source: CategorySource | None = None,
    source_id: str | None = None,
    excluded_from_reports: bool = False,
    import_file_name: str | None = None,
    imported_by_member_id: str | None = None,
) -> Transaction:
    """Make a transaction: `ACC-R18`'s record, with the checks a row must pass to exist.

    The amount and the description are checked first (`ACC-R19`, `ACC-R26`), then the identity the
    row carries: a manual row has neither a source id nor a fingerprint (`ACC-R25` — no source
    gave it one), and a row a source gave gets the fingerprint of `ACC-R24`, which is what a file
    whose rows carry no ids is deduplicated by.

    The file a row was imported from and the member who imported it (`ACC-R48`) are kept for an
    imported row and for no other: they are what a report names and what a row's screen shows, and
    a manual row and a synced one came from no file at all.

    `CAT-R36` is written from what the caller says, and defaults to a member's own act: the member
    entering a row is who set its category (`ACC-R22`), and the one caller that is not a member —
    the rule seam of `CAT-R16` — says so by handing in `RULE`. A row with no category has no
    source, whatever the caller said, because the source describes the category.
    """
    checked_amount = check_amount(amount)
    manual = origin is Origin.MANUAL
    imported = origin is Origin.IMPORT
    return Transaction(
        id=id,
        household_id=household_id,
        account_id=account_id,
        posted_date=posted_date,
        amount=checked_amount,
        description=check_description(description, manual=manual),
        origin=origin,
        created_at=now,
        payee=_or_nothing(payee),
        note=_or_nothing(note),
        category_id=category_id,
        category_source=_source_of(category_id, said=category_source),
        source_id=None if manual else check_source_id(source_id),
        fingerprint=(
            None
            if manual
            else fingerprint_of(
                account_id=account_id,
                posted_date=posted_date,
                amount=checked_amount,
                description=description,
            )
        ),
        excluded_from_reports=excluded_from_reports,
        import_file_name=_or_nothing(import_file_name) if imported else None,
        imported_by_member_id=imported_by_member_id if imported else None,
    )


def edited(row: Transaction, *, changes: TransactionChanges) -> Transaction:
    """`ACC-R19`, `ACC-R21`, `ACC-R22`: this row with what the request asked to change.

    A field the request did not name is a field the row keeps. The member's fields are applied
    first and the source's second, and the source's change only on a manual row — which is
    `ACC-R21`: a `SYNC` or `IMPORT` row's date, amount and description are refused a change, and
    repeating one of them is not a change.
    """
    unknown = sorted(changes.sent - EDITABLE_FIELDS)
    if unknown:
        raise UnknownTransactionField(unknown[0])
    return _with_source_fields(_with_member_fields(row, changes), changes)


def _source_of(category_id: str | None, *, said: CategorySource | None) -> CategorySource | None:
    """`CAT-R36`: how a category came to be set, from the category and what the caller said.

    No category means no source, whatever the caller said: the value describes a category, and the
    schema refuses a `MEMBER` or a `RULE` without one (`0012`). A category the caller named
    without saying where it came from is a member's own act, which is the act that reaches this
    most often — a member entering or editing a transaction (`ACC-R22`) — and the one caller that
    is not a member says `RULE` for itself (`CAT-R16`).
    """
    if category_id is None:
        return None
    return CategorySource.MEMBER if said is None else said


def deleted(row: Transaction, *, now: datetime) -> Transaction:
    """`ACC-R20` with `SPD-R28`: the row's delete, which is a mark rather than a removal."""
    return replace(row, deleted_at=now)


def restored(row: Transaction) -> Transaction:
    """`ACC-R20`: the undo, which is the mark gone and every other value as it was."""
    return replace(row, deleted_at=None)


def _with_member_fields(row: Transaction, changes: TransactionChanges) -> Transaction:
    """`ACC-R22`: the category, the payee, the note and the flag, on a row of any origin.

    A named field is set to what the request sent, nothing included: `ACC-R22` lets a member take
    a payee, a note or a category away again. A payee or a note of only whitespace is held as
    nothing, because neither is a fact a row has to have — the difference from a description,
    which the schema refuses to see blank.
    """
    if "payee" in changes.sent:
        row = replace(row, payee=_or_nothing(changes.payee))
    if "note" in changes.sent:
        row = replace(row, note=_or_nothing(changes.note))
    if "category_id" in changes.sent:
        # `ACC-R22` with `CAT-R36`: what the member set is theirs, and a member who clears a
        # category clears the source with it — the value describes the category, not the act that
        # once ran.
        row = replace(
            row,
            category_id=changes.category_id,
            category_source=_source_of(changes.category_id, said=None),
        )
    if "excluded_from_reports" in changes.sent and changes.excluded_from_reports is not None:
        row = replace(row, excluded_from_reports=changes.excluded_from_reports)
    return row


def _with_source_fields(row: Transaction, changes: TransactionChanges) -> Transaction:
    """`ACC-R19`, `ACC-R21`: the date, the amount and the description of a row, in one place.

    A source's three are refused a change on a row that is not manual, and only when the request
    actually asks for a different value; on a manual row they are the member's, and the checks of
    `ACC-R19` run over what was sent.
    """
    if row.origin is not Origin.MANUAL:
        for name, given, held in (
            ("posted_date", changes.posted_date, row.posted_date),
            ("amount", changes.amount, row.amount),
            ("description", changes.description, row.description),
        ):
            if given is not None and given != held:
                raise SourceFieldsNotEditable(name)
    return replace(
        row,
        posted_date=row.posted_date if changes.posted_date is None else changes.posted_date,
        amount=row.amount if changes.amount is None else check_amount(changes.amount),
        description=(
            row.description
            if changes.description is None
            else check_description(changes.description, manual=True)
        ),
    )


def _or_nothing(value: str | None) -> str | None:
    """`ACC-R18`, `ACC-R22`: a payee or a note of nothing but space is held as nothing."""
    if value is None or not value.strip():
        return None
    return value
