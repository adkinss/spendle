"""Net worth: `ACC-R17` read with `ACC-R11` and `D8` (`PLAN.md` slice 2.3).

Net worth is the sum of the current balances of the accounts the viewer may see, and the answer
names how many accounts it covers. The two halves are one rule: `ACC-R17` asks for the count so that
a hidden account is never silently counted or silently missing, and `ACC-R11` forbids the answer
saying anything about one — so the count is the accounts the viewer may see, and the sentence stops
there.

What arrives here is one balance per account the viewer may see, `None` for an account whose balance
is not known yet (a linked account no sync has reported on): a figure the answer is short by is
named rather than left in the total, which is `SPD-R25` in a sum.
"""

from __future__ import annotations

from datetime import UTC, datetime

from spendle.accounts.domain.balances import AccountBalance
from spendle.accounts.domain.net_worth import net_worth_of
from spendle.shared.domain.money import Money

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def balance(minor_units: int) -> AccountBalance:
    """One account's current balance, as the repository hands it to the rule."""
    return AccountBalance(amount=Money.from_minor(minor_units), taken_at=NOW)


def test_ACC_R17_the_total_is_the_visible_balances_and_the_count_names_the_accounts() -> None:
    """`ACC-S16`, `ACC-R17`: two accounts the viewer may see, and the sum of those two."""
    held = net_worth_of([balance(150_000), balance(-4_000)])

    assert held.total == Money.from_minor(146_000)
    assert held.account_count == 2
    assert held.without_a_balance == 0


def test_ACC_R17_the_sum_is_of_minor_units_and_keeps_a_cent() -> None:
    """`SPD-R01`, `ACC-R17`: the total is integer arithmetic, so no cent is lost on the way."""
    held = net_worth_of([balance(1), balance(-1), balance(10)])

    assert held.total == Money.from_minor(10)
    assert held.total.minor_units == 10


def test_a_visible_account_with_no_balance_yet_is_counted_and_named() -> None:
    """`SPD-R25` with `ACC-R17`: an account with nothing to add is named rather than dropped."""
    held = net_worth_of([balance(5_000), None])

    assert held.total == Money.from_minor(5_000)
    assert held.account_count == 2
    assert held.without_a_balance == 1


def test_nothing_visible_is_a_total_of_zero_over_no_accounts() -> None:
    """`ACC-R11`: a viewer may see nothing at all, and the answer says nothing about any other."""
    held = net_worth_of([])

    assert held.total == Money.from_minor(0)
    assert held.account_count == 0
    assert held.without_a_balance == 0
