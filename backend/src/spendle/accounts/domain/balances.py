"""A manual account's balance, and the balance a reader is shown: `ACC-R14` to `ACC-R16`.

The balance is computed, never kept. `ACC-R15` says an account's current balance is recomputed from
the rows it still holds rather than stored as a running total, so there is no total to drift away
from the transactions behind it, and an edit or a deletion needs no arithmetic to undo. The rows
arrive as amounts, because which rows count — a deleted one, one left out of reports — is a
question about transactions (`ACC-R19`, `ACC-R23`) and not about this sum.

`SPD-R01`: the arithmetic is over minor units as integers, so a cent is one unit, nothing lost.

`AccountBalance` is that number with the times `ACC-R16` asks for. A manual account's balance is
taken at the instant it is computed and has never been synced; a linked account's is the latest
snapshot by *balance date* (`ACC-R14`), which carries its own time and the time of the newest sync
among its snapshots. The two are one value here because every reader shows them the same way, and
two shapes for one answer is how a screen comes to show one and a total the other.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from spendle.accounts.domain.snapshots import BalanceSnapshot, current_linked_balance
from spendle.shared.domain.money import Money, sum_money


def current_balance(opening_balance: Money, amounts: Iterable[Money]) -> Money:
    """`ACC-R15`: the opening balance plus the amounts of the transactions the account still holds.

    A linked account's balance is not this: `ACC-R14` takes it from the dated balance snapshots its
    connection reports, and `AccountBalance.of_snapshots` is that rule.
    """
    return sum_money([opening_balance, *amounts])


@dataclass(frozen=True)
class AccountBalance:
    """`ACC-R16`: an amount with the time it was taken, and a linked account's last sync."""

    amount: Money
    taken_at: datetime
    as_of: date | None = None
    last_synced_at: datetime | None = None

    @classmethod
    def computed(
        cls, opening_balance: Money, amounts: Iterable[Money], *, now: datetime
    ) -> AccountBalance:
        """`ACC-R15` with `ACC-R16`: a manual account's balance, taken at the instant it is read.

        There is no snapshot behind it, so the time it carries is the read's own and there is no
        sync to name: a manual account has never been synced, and inventing a time would be the
        screen saying something the account never did.
        """
        return cls(amount=current_balance(opening_balance, amounts), taken_at=now)

    @classmethod
    def of_snapshots(cls, snapshots: Iterable[BalanceSnapshot]) -> AccountBalance | None:
        """`ACC-R14` with `ACC-R16`: a linked account's balance, or nothing when none was reported.

        The rule that picks the snapshot is `spendle.accounts.domain.snapshots`; this is that answer
        in the shape every reader shows. Nothing is returned for an account with no snapshot at all,
        because there is no balance to show and a zero would be a figure no source ever reported.
        """
        latest = current_linked_balance(snapshots)
        if latest is None:
            return None
        return cls(
            amount=latest.balance,
            taken_at=latest.taken_at,
            as_of=latest.as_of,
            last_synced_at=latest.last_synced_at,
        )
