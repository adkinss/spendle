"""The OFX and QFX import: the file's own statement, and what each transaction becomes
(`ACC-R49`-`R53`).

An OFX file is not a table of columns to be mapped: it states an account, a currency and a list of
transactions (`ACC-R49`), so what this module reads is the *meaning* of the elements the reader of
`adapters/ofx_file.py` hands over. `the_statement_of` is that read — the first account block a file
states, its account id, its currency and its transactions — and it is the only place the file's
shape is interpreted, so a preview and the import that follows it cannot read one file two ways.

`map_transactions` turns each transaction into a `MappedRow` or a `Rejection` with the line it came
from, which is what `ACC-R47`'s report names. A transaction's `FITID` is its source id (`ACC-R49`),
and a transaction no source gave an id keeps the fingerprint identity of `ACC-R25`, so the same file
twice is a duplicate either way (`ACC-R50`). An amount is parsed by the one rule of `SPD-R02`
(`ACC-R42`), and a description by `ACC-R24`'s rule, as a source's rather than a member's.

Three decisions are the slice's rather than the spec's, and each is in its note. A transaction's
`NAME` is its description and its `MEMO` the note — a memo with no name *is* the description, and
one with neither is refused with a reason, which is `ACC-R43`'s shape. A stamp's first eight digits
are the posted day, and the time and the offset after them are read and do not move it. And the
currency the file states has to be the one `SPD-R07` fixes for a household, which is `ACC-R51`'s
refusal."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from spendle.accounts.domain.errors import FileCurrencyIsNotTheHouseholds, OfxFileCannotBeRead
from spendle.accounts.domain.importing import (
    NOTHING_READ,
    MappedFile,
    MappedRow,
    Rejection,
)
from spendle.accounts.domain.transactions import check_amount, check_description
from spendle.shared.domain.errors import InvalidDate, SpendleError
from spendle.shared.domain.money import Currency, Money

#: `ACC-R49`: the account blocks a file can state a statement with, a bank's and a card's.
THE_STATEMENT_ELEMENTS = ("STMTRS", "CCSTMTTRS")
#: `ACC-R49` with `SPD-R04`: how many digits of a `DTPOSTED` stamp are the day.
THE_DAY_LENGTH = 8
#: `ACC-R49`: how a stamp that is not one is described, in the refusal a row is reported by.
STAMP_FORM = "YYYYMMDD"
#: `SPD-R07` with `IDN-R03`: the one currency a household uses, which a file has to agree with.
THE_HOUSEHOLDS_CURRENCY = Currency.USD


@dataclass(frozen=True)
class OfxElement:
    """One element of an OFX file: its tag, the text it holds, its line, and what it holds inside.

    This is the shape the reader answers with and the rules read (`ACC-R49`), and it is deliberately
    the file's own: an element holds either text or children, and which tags *mean* an account, a
    currency or a transaction is a rule of this module rather than of the reader's.
    """

    name: str
    value: str
    line: int
    children: tuple[OfxElement, ...] = ()


@dataclass(frozen=True)
class OfxTransaction:
    """`ACC-R49`: one `<STMTTRN>`, as the file wrote it, with the line it starts at.

    The tags are held as the file wrote them rather than as they mean: `FITID` may be missing,
    `NAME` and `MEMO` may be either the description or the note, and `as_the_file_reads` is the
    transaction's own tags in their own order, which is what `ACC-R47`'s report names a refused row
    by."""

    line: int
    fit_id: str | None
    posted_date: str
    amount: str
    name: str | None
    memo: str | None
    as_the_file_reads: str


@dataclass(frozen=True)
class OfxStatement:
    """`ACC-R49`: the account block one file states, and the transactions under it.

    The account id is the file's own word for the account it is a statement of — a bank's number,
    not a Spendle id — and it is read and reported rather than compared with the account the import
    targets (the slice's decision, in its note).
    """

    account_id: str
    currency: str
    transactions: tuple[OfxTransaction, ...]


def the_statement_of(elements: Sequence[OfxElement]) -> OfxStatement:
    """`ACC-R49` with `ACC-R52`: the account block a file states, or the refusal it states none.

    The first account block is the one read, because one import is one account's (`ACC-R48`): a file
    that states two statements is a file whose second one no member asked for, and reading the first
    is what makes `ACC-R52`'s refusal of a missing block mean something. A block that names no
    account or no currency is refused here rather than later, because neither can be filled in: the
    account is what a report names the file by, and the currency is what `ACC-R51` checks.
    """
    statement = _the_first_named(elements, THE_STATEMENT_ELEMENTS)
    if statement is None:
        raise OfxFileCannotBeRead("the file states no account block")
    return OfxStatement(
        account_id=_the_block_names(statement, "ACCTID", what="account"),
        currency=_the_block_names(statement, "CURDEF", what="currency"),
        transactions=tuple(
            OfxTransaction(
                line=one.line,
                fit_id=_or_nothing(_the_text_of(one, "FITID")),
                posted_date=_the_text_of(one, "DTPOSTED"),
                amount=_the_text_of(one, "TRNAMT"),
                name=_or_nothing(_the_text_of(one, "NAME")),
                memo=_or_nothing(_the_text_of(one, "MEMO")),
                as_the_file_reads=_as_read(one),
            )
            for one in _the_elements_named(statement.children, "STMTTRN")
        ),
    )


def require_the_households_currency(statement: OfxStatement) -> OfxStatement:
    """`ACC-R51` with `SPD-R07`: the currency the file is in, refused unless it is the household's.

    The file's own word is read as the code it is, so `usd` is `USD`, and nothing is converted: an
    amount in another currency compared with this household's would be a figure that is wrong rather
    than one that is missing, which is what `ACC-R51` refuses to store at all.
    """
    if statement.currency.strip().upper() != THE_HOUSEHOLDS_CURRENCY.value:
        raise FileCurrencyIsNotTheHouseholds(
            currency=statement.currency, household_currency=THE_HOUSEHOLDS_CURRENCY.value
        )
    return statement


def map_transactions(statement: OfxStatement) -> MappedFile:
    """`ACC-R49` to `ACC-R53`: every transaction, mapped or refused with the line it came from.

    Nothing here raises for a transaction: one that cannot be read is a `Rejection`, because
    `ACC-R43` keeps the rest of the file importing and `ACC-R53` hands a report the same way it
    hands a CSV's. What can raise has raised already — the statement and its currency are read
    before a transaction of it is.
    """
    return MappedFile(rows=tuple(_the_row(one) for one in statement.transactions))


def _the_row(one: OfxTransaction) -> MappedRow | Rejection:
    """One transaction: the facts it carries, or the reason it carries none (`ACC-R49`, `R42`,
    `R43`).

    Every fact is read even after an earlier one has been refused, because a preview shows a refused
    transaction in place with whatever it could read (`ACC-R41`), and the first problem in the
    statement's own order is the one reported, so one transaction is answered the same way twice.
    """
    posted_date, date_problem = _the_date_it_reads(one)
    amount, amount_problem = _the_amount_it_reads(one)
    description, description_problem = _the_description_it_reads(one)
    problem = date_problem or amount_problem or description_problem
    if (
        problem is None
        and posted_date is not None
        and amount is not None
        and description is not None
    ):
        return MappedRow(
            line=one.line,
            posted_date=posted_date,
            amount=amount,
            description=description,
            payee=None,
            note=_the_note_of(one, description=description),
            as_the_file_reads=one.as_the_file_reads,
            source_id=one.fit_id,
        )
    return Rejection(
        line=one.line,
        reason=problem or NOTHING_READ,
        as_the_file_reads=one.as_the_file_reads,
        posted_date=posted_date,
        amount=amount,
        description=description,
    )


def _the_date_it_reads(one: OfxTransaction) -> tuple[date | None, str | None]:
    """`ACC-R49` with `SPD-R04`: the day the stamp states, or the reason it states none."""
    try:
        return _the_date_of(one.posted_date), None
    except SpendleError as refusal:
        return None, refusal.message


def _the_amount_it_reads(one: OfxTransaction) -> tuple[Money | None, str | None]:
    """`ACC-R42` with `ACC-R26`: the amount in minor units, or the reason it has none."""
    try:
        return check_amount(Money.parse(one.amount)), None
    except SpendleError as refusal:
        return None, refusal.message


def _the_description_it_reads(one: OfxTransaction) -> tuple[str | None, str | None]:
    """`ACC-R43` with `ACC-R24`: what the transaction says, or the reason it says nothing.

    A statement names the merchant in `NAME` and what the purchase was in `MEMO`, so the name is the
    description where there is one and the memo is where there is not. A transaction with neither
    has nothing to say, which is the one fact `ACC-R43` refuses a row for.
    """
    said = one.name if one.name is not None else one.memo
    if said is None:
        return None, "that transaction has neither a name nor a memo to read a description from"
    try:
        return check_description(said, manual=False), None
    except SpendleError as refusal:
        return None, refusal.message


def _the_note_of(one: OfxTransaction, *, description: str) -> str | None:
    """`ACC-R49` with `ACC-R22`: the memo as the note, unless the memo is the row's own words.

    A statement that writes only a memo has written the description (`ACC-R24`), and the same text
    twice — once as what the row says and once as a note beside it — is not two facts.
    """
    if one.memo is None or one.memo == description:
        return None
    return one.memo


def _the_date_of(stamp: str) -> date:
    """`ACC-R49` with `SPD-R04`: the first eight digits of a stamp, which are the day it was posted.

    A stamp is `YYYYMMDD` with an optional time, an optional fraction and an optional offset after
    it, and only the day is a fact this record holds: the rest is the institution's own clock, and
    moving the day by it would make the imported row disagree with the statement a member is
    reconciling against (the slice's decision, in its note).
    """
    text = stamp.strip()
    day = text[:THE_DAY_LENGTH]
    if len(day) != THE_DAY_LENGTH or not day.isdigit():
        raise InvalidDate(f"{text!r} is not a date written as {STAMP_FORM}")
    try:
        return date(int(day[:4]), int(day[4:6]), int(day[6:8]))
    except ValueError as exc:
        raise InvalidDate(f"{text!r} is not a date written as {STAMP_FORM}") from exc


def _the_first_named(elements: Sequence[OfxElement], names: Sequence[str]) -> OfxElement | None:
    """`ACC-R49`: the first element of any of these names, at any depth, in order."""
    for element in elements:
        if element.name in names:
            return element
        found = _the_first_named(element.children, names)
        if found is not None:
            return found
    return None


def _the_elements_named(elements: Sequence[OfxElement], name: str) -> list[OfxElement]:
    """Every element of that name under these, in the file's own order (`ACC-R49`)."""
    found: list[OfxElement] = []
    for element in elements:
        if element.name == name:
            found.append(element)
        found.extend(_the_elements_named(element.children, name))
    return found


def _the_text_of(element: OfxElement, name: str) -> str:
    """What the first element of that name under this one holds, or nothing when there is none.

    A tag the file did not write and a tag it wrote empty are the same thing here: both are a fact
    the transaction does not carry, and what to do about a missing one is a rule of the row's.
    """
    found = _the_first_named(element.children, (name,))
    return "" if found is None else found.value


def _the_block_names(element: OfxElement, name: str, *, what: str) -> str:
    """`ACC-R52`: what the account block says, or the refusal that it names no such thing."""
    said = _the_text_of(element, name).strip()
    if not said:
        raise OfxFileCannotBeRead(f"the account block names no {what}")
    return said


def _or_nothing(value: str) -> str | None:
    """`ACC-R22`, `ACC-R25`: a tag of nothing but space is a tag the file did not really write."""
    if not value.strip():
        return None
    return value.strip()


def _as_read(one: OfxElement) -> str:
    """`ACC-R47` with the mock: the transaction as the file reads, its own tags in order."""
    return " ".join(f"{child.name}={child.value}" for child in one.children)
