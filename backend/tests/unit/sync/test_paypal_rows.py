"""What one PayPal row comes to when a sync stores it: `PPL-R13` to `R15` (slice 23.4).

No route, no socket and no database: what a test holds is one row as PayPal reported it, and the
records the three rules make of it — the description chosen from the three the rule names, the fee
row `PPL-R14` adds, and the funding credit `PPL-R15` leaves out of reports. The same rules as the
database holds them are `tests/integration/sync/test_paypal_sync.py`'s, because a stored row has to
be written to exist.
"""

from __future__ import annotations

from datetime import UTC, datetime

from spendle.shared.domain.money import Money
from spendle.sync.domain.paypal import (
    FEE_SUFFIX,
    THE_FEE_DESCRIPTION,
    leaves_out_of_reports,
    the_description_of,
    the_fee_row_of,
    the_words_of_a_t_code,
)
from spendle.sync.domain.reported import ReportedTransaction

#: `PPL-S14`'s own instant: 03:30 UTC on 6 November is the evening of 5 November in New York.
POSTED = datetime(2026, 11, 6, 3, 30, tzinfo=UTC)


def reported(**fields: object) -> ReportedTransaction:
    """One transaction as PayPal reported it, with the fields a test changes."""
    given: dict[str, object] = {
        "id": "TX-1",
        "posted": POSTED,
        "amount": "100.00",
        "description": "Ada Lovelace",
        "payee": "Ada Lovelace",
        "status": "S",
        "event_code": "T0006",
        "fee": "-3.20",
    }
    return ReportedTransaction(**{**given, **fields})  # type: ignore[arg-type]


# --- the description: the other party's name, the subject, the T-code's words (`PPL-R13`) --------


def test_PPL_R13_the_description_is_the_first_of_the_three_that_is_not_blank() -> None:
    """`PPL-R13`: the other party's name, the subject, or the T-code's words.

    The three arrive as the source gave them, and what a row's description is is the first that is
    not blank — so a row with a name is named by it, a row with only a subject is described by it,
    and a row with neither falls back to PayPal's own words for the code.
    """
    words = the_words_of_a_t_code("T0006")

    assert the_description_of("Ada Lovelace", "Invoice 42", words) == "Ada Lovelace"
    assert the_description_of("", "Invoice 42", words) == "Invoice 42"
    assert the_description_of("", "", words) == words
    assert the_description_of("   ", "", words) == words, "whitespace is not a description"


def test_PPL_R13_no_name_a_subject_or_a_code_leaves_the_description_blank() -> None:
    """`PPL-R13`: three blanks are a blank, which the schema refuses and the run counts.

    `description_is_not_blank` is a rule about every stored row, so a PayPal row with nothing to be
    called is refused with a reason rather than stored with an empty description.
    """
    assert the_description_of("", "", "") == ""
    assert the_description_of("   ", "\t", " ") == ""


def test_PPL_R13_a_t_code_is_named_by_its_own_words_or_its_group_s() -> None:
    """`PPL-R13`: PayPal's words for the code, and the group's words for a code it does not name.

    A code is `T` and a two-digit group and a two-digit type, and PayPal's reference gives a name to
    the group and to the codes it documents. A code this application has no words for is named by
    its group, so a row is described by something a member can read rather than by `T9999`.
    """
    assert the_words_of_a_t_code("T0006") == "Express Checkout"
    assert the_words_of_a_t_code("T0700") == "General credit card deposit"
    assert the_words_of_a_t_code("T0399") == "Deposits: bank funding", "the group's words"
    assert the_words_of_a_t_code("T0001") == "Payments received and sent", "the group's words"
    assert the_words_of_a_t_code("T9900") == "Other"
    assert the_words_of_a_t_code("") == ""
    assert the_words_of_a_t_code("nonsense") == "", "a code no group names has no words"


# --- the fee row (`PPL-R14`) ----------------------------------------------------------------------


def test_PPL_R14_a_row_with_a_fee_is_stored_with_a_fee_row_beside_it() -> None:
    """`PPL-R14`: the same account, the id with `:fee` added, the same date, the fee's own amount.

    The two rows together are the net amount PayPal moved, which is what the rule asks for: the
    amount PayPal reported and the fee it took, each its own row, so a household's figures can read
    either the gross or the net.
    """
    row = reported()
    fee_row = the_fee_row_of(row)

    assert fee_row is not None
    assert fee_row.id == f"TX-1{FEE_SUFFIX}"
    assert fee_row.id == "TX-1:fee"
    assert fee_row.posted == row.posted
    assert fee_row.amount == "-3.20"
    assert fee_row.description == THE_FEE_DESCRIPTION
    assert fee_row.description == "PayPal fee"
    assert fee_row.payee is None, "a fee was paid to PayPal, which is not the other party"
    # `PPL-R14`: the row and its fee row together equal the net PayPal moved.
    assert Money.parse(row.amount).minor_units + Money.parse(fee_row.amount).minor_units == 9680


def test_PPL_R14_a_fee_of_zero_is_no_fee_row_at_all() -> None:
    """`PPL-R14`: "a row whose `fee_amount` is not zero" — a zero fee adds no second row.

    The fixture's own fee is `0.00` for most rows, and a row stored beside a `-0.00` of its own
    would double the ledger's row count for nothing.
    """
    assert the_fee_row_of(reported(fee="0.00")) is None
    assert the_fee_row_of(reported(fee="0")) is None
    assert the_fee_row_of(reported(fee=None)) is None


def test_PPL_R14_a_fee_row_is_a_row_a_sync_can_store() -> None:
    """`PPL-R14`, `PPL-R12`: the fee row keeps its parent's status, so the filter treats it alike.

    A fee row is made only for a row the status filter kept, and it carries that row's own status,
    so nothing about the pair is decided twice.
    """
    fee_row = the_fee_row_of(reported(status="V"))

    assert fee_row is not None
    assert fee_row.status == "V"
    assert fee_row.event_code == "T0006", "the fee belongs to the same transaction"


# --- the funding credit (`PPL-R15`) --------------------------------------------------------------


def test_PPL_R15_a_bank_or_card_funding_credit_is_left_out_of_reports() -> None:
    """`PPL-R15`: a `T03` or `T07` credit is the funding of a purchase, not income.

    A purchase paid from a linked card or bank shows as a debit and a funding credit of the same
    size, so the wallet's balance does not move. Counting the credit would show every such purchase
    as income of its own size, which is why the flag is set.
    """
    assert leaves_out_of_reports(reported(event_code="T0700", amount="42.00"))
    assert leaves_out_of_reports(reported(event_code="T0300", amount="42.00"))


def test_PPL_R15_only_a_credit_of_a_funding_group_is_left_out_of_reports() -> None:
    """`PPL-R15`: the group *and* the direction. A funding group's debit is a purchase, not income.

    A `T07xx` row that is negative is the purchase itself and is counted as spending; a credit of
    any other group is money that arrived; and a row PayPal gave no code for is not judged at all.
    """
    assert not leaves_out_of_reports(reported(event_code="T0700", amount="-42.00"))
    assert not leaves_out_of_reports(reported(event_code="T0300", amount="-0.01"))
    assert not leaves_out_of_reports(reported(event_code="T0006", amount="42.00"))
    assert not leaves_out_of_reports(reported(event_code="T1106", amount="42.00"))
    assert not leaves_out_of_reports(reported(event_code=None, amount="42.00"))
    assert not leaves_out_of_reports(reported(event_code="T0700", amount="0.00"))
