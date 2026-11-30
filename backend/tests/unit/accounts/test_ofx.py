"""What a statement's own elements become: `ACC-R49` to `ACC-R53`.

The rules a database cannot decide are here: which element is the account, the currency and the
transactions (`ACC-R49`), what one transaction's tags become — its date, its amount, its description
and its note — and what a transaction that cannot be read is refused with, so that a report can
name it (`ACC-R47`). A `FITID` is the row's source id (`ACC-R49`), which is the identity `ACC-R50`
counts a second import by, and a transaction whose source gave no id keeps the fingerprint identity
every other row has (`ACC-R25`).

The elements are built here rather than read from a file: what the reader does is
`test_ofx_file.py`'s, and what a rule does with what the reader hands over is this file's. The
samples of both versions are in `tests/support/ofx/`.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.accounts.domain.errors import FileCurrencyIsNotTheHouseholds, OfxFileCannotBeRead
from spendle.accounts.domain.importing import MappedRow, Rejection
from spendle.accounts.domain.ofx import (
    OfxElement,
    OfxStatement,
    map_transactions,
    require_the_households_currency,
    the_statement_of,
)
from spendle.shared.domain.money import Money


def a_transaction_element(
    *,
    line: int = 41,
    fit_id: str | None = "202611020001",
    posted_date: str = "20261102120000[-5:EST]",
    amount: str = "-89.00",
    name: str | None = "SQ *HARBOUR CYCLE",
    memo: str | None = "Card purchase 11/02",
) -> OfxElement:
    """One `<STMTTRN>` as the reader hands one over, with the tags a test left out not there."""
    children = [
        OfxElement(name="TRNTYPE", value="DEBIT", line=line + 1),
        OfxElement(name="DTPOSTED", value=posted_date, line=line + 2),
        OfxElement(name="TRNAMT", value=amount, line=line + 3),
    ]
    if fit_id is not None:
        children.append(OfxElement(name="FITID", value=fit_id, line=line + 4))
    if name is not None:
        children.append(OfxElement(name="NAME", value=name, line=line + 5))
    if memo is not None:
        children.append(OfxElement(name="MEMO", value=memo, line=line + 6))
    return OfxElement(name="STMTTRN", value="", line=line, children=tuple(children))


def an_account_block(
    *transactions: OfxElement, currency: str = "USD", account_id: str = "1234567890"
) -> OfxElement:
    """The `<STMTRS>` the reader hands over: a currency, an account block and its transactions."""
    return OfxElement(
        name="STMTRS",
        value="",
        line=30,
        children=(
            OfxElement(name="CURDEF", value=currency, line=31),
            OfxElement(
                name="BANKACCTFROM",
                value="",
                line=32,
                children=(OfxElement(name="ACCTID", value=account_id, line=33),),
            ),
            OfxElement(name="BANKTRANLIST", value="", line=34, children=transactions),
        ),
    )


def the_statement_holding(*elements: OfxElement) -> OfxStatement:
    """The statement of a file whose root holds `elements`, which is what a rule is handed."""
    return the_statement_of((OfxElement(name="OFX", value="", line=1, children=tuple(elements)),))


def the_rows_of(statement: OfxStatement) -> list[MappedRow | Rejection]:
    """Every transaction of the statement, mapped or refused, in the file's own order."""
    return list(map_transactions(statement).rows)


def test_ACC_R49_the_statement_names_its_account_its_currency_and_its_transactions() -> None:
    """`ACC-R49`: the file is read for its account, its currency and its transactions."""
    statement = the_statement_holding(an_account_block(a_transaction_element()))
    assert statement.account_id == "1234567890"
    assert statement.currency == "USD"
    assert [one.fit_id for one in statement.transactions] == ["202611020001"]


def test_ACC_R49_a_fitid_becomes_the_source_id_of_the_row_it_belongs_to() -> None:
    """`ACC-R49` with `SPD-R16`: what the source gave the row is what the row is identified by."""
    rows = the_rows_of(the_statement_holding(an_account_block(a_transaction_element())))
    assert len(rows) == 1
    row = rows[0]
    assert isinstance(row, MappedRow)
    assert row.line == 41
    assert row.source_id == "202611020001"
    assert row.posted_date == date(2026, 11, 2)
    assert row.amount == Money.from_minor(-8900)
    assert row.description == "SQ *HARBOUR CYCLE"
    assert row.note == "Card purchase 11/02"
    assert row.payee is None


def test_ACC_R49_a_memo_with_no_name_is_the_description_and_leaves_no_note() -> None:
    """`ACC-R49` with `ACC-R24`: a statement that writes only a memo has written the description."""
    rows = the_rows_of(
        the_statement_holding(
            an_account_block(a_transaction_element(name=None, memo="Direct deposit"))
        )
    )
    assert isinstance(rows[0], MappedRow)
    assert rows[0].description == "Direct deposit"
    assert rows[0].note is None


def test_ACC_R49_the_posted_date_is_the_day_the_stamp_states() -> None:
    """`ACC-R49` with `SPD-R04`: a stamp's first eight digits are the day, time and offset aside."""
    for stamp in ("20261102120000[-5:EST]", "20261102", "20261102120000.000[-5:EST]"):
        rows = the_rows_of(
            the_statement_holding(an_account_block(a_transaction_element(posted_date=stamp)))
        )
        assert isinstance(rows[0], MappedRow), stamp
        assert rows[0].posted_date == date(2026, 11, 2), stamp


def test_ACC_R49_a_stamp_that_is_not_a_day_is_rejected_with_its_line() -> None:
    """`ACC-R49`: a date that is not one is never guessed, and the row is refused by its line."""
    rows = the_rows_of(
        the_statement_holding(an_account_block(a_transaction_element(posted_date="20261302")))
    )
    assert isinstance(rows[0], Rejection)
    assert rows[0].line == 41
    assert "20261302" in rows[0].reason


def test_ACC_R42_an_amount_is_read_by_the_one_rule_that_rounds_half_away_from_zero() -> None:
    """`ACC-R42`: the one amount rule, and a value that is not a number refuses its row."""
    rounded = the_rows_of(
        the_statement_holding(an_account_block(a_transaction_element(amount="12.345")))
    )
    assert isinstance(rounded[0], MappedRow)
    assert rounded[0].amount == Money.from_minor(1235)

    refused = the_rows_of(
        the_statement_holding(an_account_block(a_transaction_element(amount="abc")))
    )
    assert isinstance(refused[0], Rejection)
    assert "abc" in refused[0].reason


def test_ACC_R43_a_transaction_with_no_description_is_rejected_and_the_rest_is_read() -> None:
    """`ACC-R43` with `ACC-R53`: one unreadable transaction may not cost the others."""
    rows = the_rows_of(
        the_statement_holding(
            an_account_block(
                a_transaction_element(line=41, name=None, memo=None),
                a_transaction_element(line=49, fit_id="202611050001", amount="1250.00"),
            )
        )
    )
    assert isinstance(rows[0], Rejection)
    assert "description" in rows[0].reason
    assert isinstance(rows[1], MappedRow)
    assert rows[1].source_id == "202611050001"


def test_ACC_R51_a_file_in_another_currency_is_refused_naming_it() -> None:
    """`ACC-R51` with `SPD-R07`: amounts that would compare wrongly are not stored at all."""
    statement = the_statement_holding(an_account_block(currency="EUR"))
    with pytest.raises(FileCurrencyIsNotTheHouseholds) as refusal:
        require_the_households_currency(statement)
    assert refusal.value.currency == "EUR"
    assert "EUR" in refusal.value.message
    assert "USD" in refusal.value.message


def test_ACC_R51_the_households_own_currency_is_what_the_file_has_to_be_in() -> None:
    """`ACC-R51`: a file in the household's currency is the file this import is for."""
    statement = the_statement_holding(an_account_block(currency="usd"))
    assert require_the_households_currency(statement) is statement


def test_ACC_R52_a_file_with_no_account_block_is_refused() -> None:
    """`ACC-R52`: a file with no account block says nothing to import, and stores nothing."""
    with pytest.raises(OfxFileCannotBeRead) as refusal:
        the_statement_holding(OfxElement(name="SIGNONMSGSRSV1", value="", line=2))
    assert "account block" in refusal.value.message


def test_ACC_R52_an_account_block_with_no_account_or_no_currency_is_refused() -> None:
    """`ACC-R52`: a block that names no account, or no currency, is a file that cannot be read."""
    with pytest.raises(OfxFileCannotBeRead) as no_account:
        the_statement_holding(an_account_block(account_id="  "))
    assert "account" in no_account.value.message

    without_a_currency = OfxElement(
        name="STMTRS",
        value="",
        line=30,
        children=(
            OfxElement(
                name="BANKACCTFROM",
                value="",
                line=32,
                children=(OfxElement(name="ACCTID", value="1234567890", line=33),),
            ),
        ),
    )
    with pytest.raises(OfxFileCannotBeRead) as no_currency:
        the_statement_holding(without_a_currency)
    assert "currency" in no_currency.value.message


def test_ACC_R49_a_file_that_states_two_statements_is_read_as_the_first() -> None:
    """`ACC-R49`: one import is one account's, and the first account block is the one it names."""
    statement = the_statement_holding(
        an_account_block(a_transaction_element(), account_id="1234567890"),
        an_account_block(a_transaction_element(fit_id="999999990001"), account_id="9999999999"),
    )
    assert statement.account_id == "1234567890"
    assert [one.fit_id for one in statement.transactions] == ["202611020001"]


def test_ACC_R53_a_statement_with_no_transactions_reads_nothing_and_refuses_nothing() -> None:
    """`ACC-R53`: a statement of no transactions is a file that stores nothing, not a refusal."""
    mapped = map_transactions(the_statement_holding(an_account_block()))
    assert mapped.rows == ()
    assert mapped.rows_in_the_file == 0
    assert mapped.accepted == ()
    assert mapped.rejected == ()


def test_a_rejection_names_the_line_and_the_row_as_the_file_reads_it() -> None:
    """`ACC-R47`: a report names the line, the reason, and the transaction as the file wrote it."""
    rows = the_rows_of(the_statement_holding(an_account_block(a_transaction_element(amount="abc"))))
    assert isinstance(rows[0], Rejection)
    assert rows[0].line == 41
    assert rows[0].as_the_file_reads == (
        "TRNTYPE=DEBIT DTPOSTED=20261102120000[-5:EST] TRNAMT=abc FITID=202611020001"
        " NAME=SQ *HARBOUR CYCLE MEMO=Card purchase 11/02"
    )
