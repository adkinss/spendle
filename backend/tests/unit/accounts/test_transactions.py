"""The rules that make and change a transaction: `ACC-R19` to `ACC-R26`.

Everything here is decided from the row and the fields a request sends, so the rules are pure and
each refusal has an edge to test. `ACC-R19` names what a manual transaction needs — an account, a
date, a non-zero amount, and a description of 1 to 200 characters — and the account is a required
keyword of `new_transaction`, so that half of the rule is the signature's rather than a check.
`ACC-R21` protects what a source gave on a `SYNC` or `IMPORT` row; `ACC-R22` keeps what a member set
on a row of any origin; `ACC-R20`'s delete is a mark and its undo clears it; `ACC-R24` and `ACC-R25`
are the fingerprint two spellings of one merchant share; and `ACC-R26` refuses an amount that parses
to zero.

One thing here is a decision rather than a quotation, and it is in the slice's note: what a member
types is stored as it was typed. `ACC-R24` says a description is stored exactly as the source gave
it, so manual entry does not trim, case-fold or tidy one either; the checks measure the text as it
stands and the row keeps it. `ACC-R21`'s source id is the same kind of decision from the other side:
it is not among the fields an edit can name at all, so the rule holds because the shape cannot
express the change rather than because a check refuses it.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.accounts.domain.acts import archived
from spendle.accounts.domain.errors import (
    AccountArchived,
    InvalidTransactionDescription,
    SourceFieldsNotEditable,
    UnknownTransactionField,
    ZeroTransactionAmount,
)
from spendle.accounts.domain.transactions import (
    Origin,
    Transaction,
    TransactionChanges,
    check_amount,
    check_description,
    deleted,
    edited,
    fingerprint_of,
    new_transaction,
    parse_posted_date,
    require_entry_allowed,
    restored,
)
from spendle.shared.domain.errors import InvalidDate
from spendle.shared.domain.money import Money
from tests.support.accounts import CREATED_AT, HOUSEHOLD_ID, account, transaction

#: `ACC-S22`'s two spellings of one merchant, and what `ACC-R24` makes of them.
ONE_MERCHANT = "SQ *COFFEE CO."
ANOTHER_SPELLING = "Sq Coffee Co"
#: The amount this file's transactions carry unless a test says otherwise.
A_ROW = Money.from_minor(-1299)


def made(
    *,
    amount: Money = A_ROW,
    description: str = "NORTHFIELD ONLINE PMT",
    origin: Origin = Origin.MANUAL,
) -> Transaction:
    """A transaction made through `new_transaction`, with this file's defaults."""
    return new_transaction(
        id="transaction-1",
        household_id=HOUSEHOLD_ID,
        account_id="account-1",
        posted_date=date(2026, 11, 20),
        amount=amount,
        description=description,
        origin=origin,
        now=CREATED_AT,
    )


def test_ACC_R18_a_manual_transaction_is_made_with_the_facts_the_requirement_lists() -> None:
    """`ACC-R18` with `ACC-R19`: every fact is there, the origin is `MANUAL`, and no other is."""
    held = new_transaction(
        id="transaction-1",
        household_id=HOUSEHOLD_ID,
        account_id="account-1",
        posted_date=date(2026, 11, 20),
        amount=Money.from_minor(-1299),
        description="NORTHFIELD ONLINE PMT",
        origin=Origin.MANUAL,
        now=CREATED_AT,
        payee="Northfield",
        note="the card",
        category_id="category-1",
        excluded_from_reports=True,
    )

    assert held.id == "transaction-1"
    assert held.household_id == HOUSEHOLD_ID
    assert held.account_id == "account-1"
    assert held.posted_date == date(2026, 11, 20)
    assert held.amount == Money.from_minor(-1299)
    assert held.description == "NORTHFIELD ONLINE PMT"
    assert held.payee == "Northfield"
    assert held.note == "the card"
    assert held.category_id == "category-1"
    assert held.origin is Origin.MANUAL
    assert held.excluded_from_reports is True
    assert held.created_at == CREATED_AT
    assert held.deleted_at is None
    assert not held.is_deleted
    # `ACC-R25`: a manual row carries neither identity, because no source gave it one.
    assert (held.source_id, held.fingerprint) == (None, None)


def test_ACC_R19_an_amount_that_is_zero_is_refused() -> None:
    """`ACC-R19`, `ACC-S18`: a transaction of nothing is not a transaction."""
    with pytest.raises(ZeroTransactionAmount) as refused:
        check_amount(Money.parse("0.00"))

    assert refused.value.code == "zero_transaction_amount"
    assert refused.value.field == "amount"
    with pytest.raises(ZeroTransactionAmount):
        made(amount=Money.from_minor(0))


def test_ACC_R19_an_amount_of_one_minor_unit_is_accepted() -> None:
    """`ACC-S17`'s neighbour: the smallest amount there is is not nothing."""
    assert check_amount(Money.from_minor(-1)) == Money.from_minor(-1)
    assert made(amount=Money.from_minor(-1)).amount == Money.from_minor(-1)


def test_ACC_R19_a_description_of_201_characters_is_refused_and_one_of_200_is_kept() -> None:
    """`ACC-R19`, `ACC-S18`: the cap is a count of characters, and both edges are the rule's."""
    too_long = "x" * 201
    just_fits = "x" * 200

    with pytest.raises(InvalidTransactionDescription) as refused:
        check_description(too_long, manual=True)

    assert refused.value.code == "invalid_transaction_description"
    assert refused.value.field == "description"
    assert check_description(just_fits, manual=True) == just_fits
    with pytest.raises(InvalidTransactionDescription):
        made(description=too_long)


def test_ACC_R18_a_description_of_nothing_but_whitespace_is_refused() -> None:
    """`ACC-R18`, `ACC-R43`: a space is not a description, whatever the row's origin.

    The schema refuses it for every row (`description_is_not_blank`), so the rule refuses it before
    a write rather than letting PostgreSQL answer a request with a 500.
    """
    for blank in ("", " ", "\t", " \n "):
        with pytest.raises(InvalidTransactionDescription):
            check_description(blank, manual=True)
        with pytest.raises(InvalidTransactionDescription):
            check_description(blank, manual=False)


def test_ACC_R24_a_description_is_stored_exactly_as_it_was_given() -> None:
    """`ACC-R24`: no tidying on the way in, for a manual row or a source's."""
    given = "  Sq Coffee Co  "

    assert check_description(given, manual=True) == given
    assert made(description=given).description == given


def test_ACC_R19_a_date_that_is_not_a_date_is_refused() -> None:
    """`SPD-R04`: a posted date is a calendar date, and text that is not one is refused as such."""
    assert parse_posted_date("2026-11-20") == date(2026, 11, 20)
    with pytest.raises(InvalidDate):
        parse_posted_date("20/11/2026")


def test_ACC_R06_an_archived_account_takes_no_new_entry() -> None:
    """`ACC-R06`, `ACC-S05`: archiving hides an account from new entries, not only from the list."""
    assert require_entry_allowed(account()) == account()
    with pytest.raises(AccountArchived) as refused:
        require_entry_allowed(archived(account()))

    assert refused.value.code == "account_archived"


def test_ACC_R21_a_source_field_of_a_synced_row_is_refused_a_change() -> None:
    """`ACC-R21`, `ACC-S20`: a synced row's date, amount and description are not ours."""
    synced = transaction(origin=Origin.SYNC, source_id="fitid-1")

    for name, change in (
        ("amount", TransactionChanges(sent=frozenset({"amount"}), amount=Money.from_minor(-1))),
        (
            "description",
            TransactionChanges(sent=frozenset({"description"}), description="Something else"),
        ),
        (
            "posted_date",
            TransactionChanges(sent=frozenset({"posted_date"}), posted_date=date(2026, 12, 1)),
        ),
    ):
        with pytest.raises(SourceFieldsNotEditable) as refused:
            edited(synced, changes=change)

        assert refused.value.code == "source_fields_not_editable"
        assert refused.value.field == name


def test_ACC_R21_sending_a_source_field_unchanged_is_not_a_change() -> None:
    """`ACC-R21`: what is refused is a *change*; a request that repeats the value does not make one.

    A whole-form submission sends the three fields a screen shows, and on a synced row it sends them
    as they are. Refusing that would make the form unusable for the rows it is most needed on.
    """
    synced = transaction(origin=Origin.SYNC, source_id="fitid-1", amount=Money.from_minor(-1299))

    same = TransactionChanges(
        sent=frozenset({"posted_date", "amount", "description"}),
        posted_date=synced.posted_date,
        amount=synced.amount,
        description=synced.description,
    )
    assert edited(synced, changes=same) == synced


def test_ACC_R21_a_source_id_is_nothing_an_edit_can_name() -> None:
    """`ACC-R21`: the source id is not a field a route may change, and the shape has no room."""
    named = TransactionChanges(sent=frozenset({"source_id"}))

    with pytest.raises(UnknownTransactionField) as refused:
        edited(transaction(origin=Origin.SYNC), changes=named)

    assert refused.value.code == "unknown_transaction_field"
    assert refused.value.field == "source_id"


def test_ACC_R19_a_manual_rows_date_amount_and_description_do_change() -> None:
    """`ACC-R19` with `ACC-R21`: on a manual row the three are the member's, and the rules run."""
    held = transaction()

    changed = edited(
        held,
        changes=TransactionChanges(
            sent=frozenset({"posted_date", "amount", "description"}),
            posted_date=date(2026, 12, 24),
            amount=Money.from_minor(-2599),
            description="Christmas dinner",
        ),
    )

    assert changed.posted_date == date(2026, 12, 24)
    assert changed.amount == Money.from_minor(-2599)
    assert changed.description == "Christmas dinner"
    assert changed.origin is Origin.MANUAL
    with pytest.raises(ZeroTransactionAmount):
        edited(
            held,
            changes=TransactionChanges(sent=frozenset({"amount"}), amount=Money.from_minor(0)),
        )
    with pytest.raises(InvalidTransactionDescription):
        edited(
            held,
            changes=TransactionChanges(sent=frozenset({"description"}), description=""),
        )


def test_ACC_R22_the_member_fields_change_on_a_row_of_any_origin() -> None:
    """`ACC-R22`, `ACC-S20`: the category, the payee, the note and the flag are the member's."""
    for origin in (Origin.MANUAL, Origin.IMPORT, Origin.SYNC):
        held = transaction(origin=origin, source_id=None if origin is Origin.MANUAL else "fitid-1")

        changed = edited(
            held,
            changes=TransactionChanges(
                sent=frozenset({"category_id", "payee", "note", "excluded_from_reports"}),
                category_id="category-1",
                payee="Northfield",
                note="the card",
                excluded_from_reports=True,
            ),
        )

        assert changed.origin is origin
        assert changed.category_id == "category-1"
        assert changed.payee == "Northfield"
        assert changed.note == "the card"
        assert changed.excluded_from_reports is True
        # The source's own facts are untouched, which is what `ACC-R22` protects them from.
        assert changed.description == held.description
        assert changed.amount == held.amount
        assert changed.source_id == held.source_id
        assert changed.fingerprint == held.fingerprint


def test_ACC_R22_a_member_field_sent_as_nothing_is_cleared() -> None:
    """`ACC-R22`: a member may take a payee, a note or a category away again."""
    held = transaction(payee="Cafe", note="with Sam", category_id="category-1")

    cleared = edited(
        held,
        changes=TransactionChanges(
            sent=frozenset({"payee", "note", "category_id"}),
            payee=None,
            note=None,
            category_id=None,
        ),
    )

    assert (cleared.payee, cleared.note, cleared.category_id) == (None, None, None)


def test_ACC_R22_a_payee_or_note_of_only_whitespace_is_stored_as_nothing() -> None:
    """`ACC-R22`: a payee of spaces is no payee, where a description of spaces is refused.

    The difference is what the two are: `ACC-R18` makes a description a fact every row has, and the
    schema refuses a blank one; a payee and a note are optional, so nothing is how an empty one is
    held rather than a row that says nothing in a way every reader has to trim.
    """
    held = transaction(payee="Cafe", note="with Sam")

    blanked = edited(
        held,
        changes=TransactionChanges(sent=frozenset({"payee", "note"}), payee="   ", note="\t\n"),
    )

    assert (blanked.payee, blanked.note) == (None, None)


def test_ACC_R24_two_spellings_of_one_merchant_share_a_fingerprint() -> None:
    """`ACC-R24`, `ACC-S22`: case, punctuation and spacing are one merchant to the check."""
    plain = fingerprint_of(
        account_id="account-1",
        posted_date=date(2026, 11, 20),
        amount=Money.from_minor(-450),
        description=ONE_MERCHANT,
    )
    other = fingerprint_of(
        account_id="account-1",
        posted_date=date(2026, 11, 20),
        amount=Money.from_minor(-450),
        description=ANOTHER_SPELLING,
    )
    spaced = fingerprint_of(
        account_id="account-1",
        posted_date=date(2026, 11, 20),
        amount=Money.from_minor(-450),
        description="SQ  COFFEE   Co",
    )

    assert ONE_MERCHANT != ANOTHER_SPELLING
    assert plain == other
    assert plain == spaced


def test_ACC_R25_a_fingerprint_covers_the_account_the_day_the_amount_and_the_merchant() -> None:
    """`SPD-R17`'s definition with `ACC-R25`: what makes two rows one row is all four facts.

    The identity of a row with no source id is its account and its fingerprint, so a day's second
    coffee of the same price must not be the first one's duplicate: the fingerprint carries the
    account, the date, the amount and the normalized description, and a difference in any of them is
    a different row.
    """
    day = date(2026, 11, 20)
    amount = Money.from_minor(-450)
    plain = fingerprint_of(
        account_id="account-1", posted_date=day, amount=amount, description=ONE_MERCHANT
    )

    assert plain != fingerprint_of(
        account_id="account-2", posted_date=day, amount=amount, description=ONE_MERCHANT
    )
    assert plain != fingerprint_of(
        account_id="account-1",
        posted_date=date(2026, 11, 21),
        amount=amount,
        description=ONE_MERCHANT,
    )
    assert plain != fingerprint_of(
        account_id="account-1",
        posted_date=day,
        amount=Money.from_minor(-500),
        description=ONE_MERCHANT,
    )
    assert plain != fingerprint_of(
        account_id="account-1", posted_date=day, amount=amount, description="Other Merchant"
    )


def test_ACC_R24_a_source_row_carries_the_fingerprint_and_a_manual_row_carries_neither() -> None:
    """`ACC-R24`, `ACC-R25`: the fingerprint is a source's row's, and the source id comes first."""
    imported = made(origin=Origin.IMPORT, description=ONE_MERCHANT)

    assert imported.fingerprint == fingerprint_of(
        account_id=imported.account_id,
        posted_date=imported.posted_date,
        amount=imported.amount,
        description=imported.description,
    )
    assert imported.source_id is None
    assert made(origin=Origin.MANUAL).fingerprint is None


def test_ACC_R20_a_delete_marks_the_row_and_the_undo_clears_the_mark() -> None:
    """`ACC-R20`, `ACC-S19`: the row stays, the mark takes it out, and the undo is the mark gone."""
    held = transaction(payee="Cafe", note="with Sam", category_id="category-1", deleted_at=None)

    gone = deleted(held, now=CREATED_AT)
    assert gone.is_deleted
    assert gone.deleted_at == CREATED_AT
    assert restored(gone) == held
    assert not restored(gone).is_deleted
