"""A manual account's balance: `ACC-R15`.

The balance is computed, never kept. `ACC-R15` says an account's current balance is recomputed from
the rows it still holds rather than stored as a running total, so there is no total to drift away
from the transactions behind it, and an edit or a deletion needs no arithmetic to undo. The rows
arrive as amounts, because which rows count — a deleted one, one left out of reports — is a
question about transactions (`ACC-R19`, `ACC-R23`) and not about this sum.

`SPD-R01`: the arithmetic is over minor units as integers, so a cent is one unit, nothing lost.
"""

from __future__ import annotations

from collections.abc import Iterable

from spendle.shared.domain.money import Money, sum_money


def current_balance(opening_balance: Money, amounts: Iterable[Money]) -> Money:
    """`ACC-R15`: the opening balance plus the amounts of the transactions the account still holds.

    A linked account's balance is not this: `ACC-R14` takes it from the dated balance snapshots its
    connection reports, and that rule arrives with the snapshots in slice 2.2.
    """
    return sum_money([opening_balance, *amounts])
