"""The pure rules of a Plaid sync: `PLD-R12`, `PLD-R14`, `PLD-R17` (slice 27.5).

These are the rules a row and a balance are read by before anything is stored. The scenarios that
store them through the real database and the fake are in
`tests/integration/sync/test_plaid_sync.py`; this file pins the boundaries of each rule, where a
mistake of one character changes money.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from spendle.shared.domain.money import Money
from spendle.sync.domain.errors import ReportedAccountIsNotMappable
from spendle.sync.domain.mapping import (
    ReportedAccount,
    ReportedAccountState,
    require_a_kind_that_maps,
    why_not_mappable,
)
from spendle.sync.domain.plaid import (
    NO_CURRENCY,
    PlaidAccount,
    PlaidChanges,
    PlaidTransaction,
    balance_as_owed_or_held,
    money_out_is_negative,
    reported_set_of,
)

AT = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("plaid", "spendle_minor"),
    [
        ("12.34", -1234),
        ("-500.00", 50000),
        ("0.005", -1),
        ("-0.005", 1),
        ("1000", -100000),
    ],
)
def test_PLD_R14_money_out_is_negative_and_the_rounding_is_the_one_rule(
    plaid: str, spendle_minor: int
) -> None:
    """`PLD-R14`, `SPD-R02`: the turn is made on the text, and `Money.parse` rounds it."""
    assert Money.parse(money_out_is_negative(plaid)).minor_units == spendle_minor


@pytest.mark.parametrize(
    ("kind", "current", "minor"),
    [
        ("credit", "250.00", -25000),
        ("loan", "1200.50", -120050),
        ("depository", "1000.00", 100000),
        ("depository", "-20.00", -2000),
        ("credit", "-15.00", 1500),
    ],
)
def test_PLD_R17_a_balance_is_money_owed_for_a_card_or_a_loan_and_held_otherwise(
    kind: str, current: str, minor: int
) -> None:
    """`PLD-R17`, `ACC-R02`: only a card or a loan turns the sign; an overdrawn account stays so."""
    assert Money.parse(balance_as_owed_or_held(current, kind=kind)).minor_units == minor


def _a_reported(kind: str) -> ReportedAccount:
    return ReportedAccount(
        id="r",
        connection_id="c",
        source_account_id="a",
        conn_id="item",
        name="Name",
        currency="USD",
        state=ReportedAccountState.UNMAPPED,
        reported_at=AT,
        kind=kind,
    )


@pytest.mark.parametrize("kind", ["investment", "Investment", " INVESTMENT "])
def test_PLD_R12_an_investment_account_cannot_be_mapped_and_says_why(kind: str) -> None:
    """`PLD-R12`: the refusal is the form's own sentence, in whatever case Plaid wrote the type."""
    reported = _a_reported(kind)
    assert why_not_mappable(reported) == (
        "Spendle reads bank and card accounts. It does not read investment accounts."
    )
    with pytest.raises(ReportedAccountIsNotMappable):
        require_a_kind_that_maps(reported)


@pytest.mark.parametrize("kind", ["depository", "credit", "loan", "other", ""])
def test_PLD_R12_every_other_type_may_be_mapped(kind: str) -> None:
    """`PLD-R12`: only the one type is refused, and an account with no type is not."""
    assert why_not_mappable(_a_reported(kind)) is None
    require_a_kind_that_maps(_a_reported(kind))


def test_PLD_R13_a_pending_row_is_not_reported_and_a_row_goes_to_its_own_account() -> None:
    """`PLD-R13`, `PLD-R14`: pending is left out, the date stays as written, the amount turns."""
    accounts = (
        PlaidAccount(account_id="a", name="One", currency="USD", kind="depository", current="5.00"),
        PlaidAccount(account_id="b", name="Two", currency="", kind="credit", current="9.00"),
    )
    changes = PlaidChanges(
        added=(
            PlaidTransaction("T1", "a", "1.50", date(2026, 11, 5), "N", "M", False, "USD"),
            PlaidTransaction("T2", "a", "2.00", date(2026, 11, 5), "N", None, True, "USD"),
            PlaidTransaction("T3", "b", "3.00", date(2026, 11, 6), "N", None, False, "USD"),
            PlaidTransaction("T4", "gone", "4.00", date(2026, 11, 6), "N", None, False, "USD"),
        ),
        modified=(),
        removed=(),
        cursor="c",
    )
    reported = reported_set_of(accounts, changes, item_id="item", at=AT)
    first, second = reported.accounts
    assert [one.id for one in first.transactions] == ["T1"]
    assert [one.id for one in second.transactions] == ["T3"]
    only = first.transactions[0]
    assert (only.amount, only.on, only.payee) == ("-1.50", date(2026, 11, 5), "M")
    assert only.currency == "USD"
    assert (first.balance, second.balance) == ("5.00", "-9.00")
    assert second.currency == NO_CURRENCY, "an account that names no currency is read as none"
    assert first.conn_id == "item"


def test_PLD_R11_an_account_with_no_balance_is_reported_with_none() -> None:
    """`PLD-R11`: nothing is invented for a balance Plaid did not state."""
    accounts = (PlaidAccount(account_id="a", name="One", currency="USD", kind="depository"),)
    assert reported_set_of(accounts, None, item_id="item", at=AT).accounts[0].balance == ""
