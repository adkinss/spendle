"""Net worth: `ACC-R17`, with `ACC-R11` and `D8`.

Net worth is the sum of the current balances of the accounts the viewer may see, and the answer
names how many accounts it covers. The two halves are one rule: `ACC-R17` asks for the count so that
a hidden account is never silently counted or silently missing, and `ACC-R11` forbids the answer
saying anything about one — so what arrives here is one balance per account the viewer may see, and
the sentence stops at their number.

A balance that is not known yet — a linked account no sync has reported on — is passed in as
nothing, and it is counted while adding nothing to the total. `SPD-R25` is what that is for: a
figure that is short by one account's money says so, rather than being a smaller number presented as
complete.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from spendle.accounts.domain.balances import AccountBalance
from spendle.shared.domain.money import Money, sum_money


@dataclass(frozen=True)
class NetWorth:
    """`ACC-R17`: a total, the accounts it covers, and how many of those have no balance yet."""

    total: Money
    account_count: int
    without_a_balance: int


def net_worth_of(balances: Iterable[AccountBalance | None]) -> NetWorth:
    """`ACC-R17`: the total over one balance per visible account, as `SPD-R01` adds them.

    The iteration is walked once into a list, because the count of what is missing is as much an
    answer as the sum: `None` is an account the viewer may see whose balance is not known, and it is
    named rather than dropped (`SPD-R25`, `ACC-R11`).
    """
    held = list(balances)
    known = [one.amount for one in held if one is not None]
    return NetWorth(
        total=sum_money(known),
        account_count=len(held),
        without_a_balance=len(held) - len(known),
    )
