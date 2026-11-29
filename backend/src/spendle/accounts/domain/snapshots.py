"""A linked account's balance and its times: `ACC-R14` and `ACC-R16`.
 A manual account's balance is computed from its rows (`ACC-R15`,
`spendle.accounts.domain.balances`). A linked account's is not: the connection reports a balance
on a date, and `ACC-R14` says the one that counts is the snapshot with the *latest balance
date*, not the latest row written. A sync may report a day it has already reported, and may
report an older day's balance after a newer one, so the order the rows arrive in says nothing
about which balance is current.
 `ACC-R16` asks for two times on the answer: when the balance was taken, and when the account
last synced. They are two facts and are kept as two (`taken_at`, `synced_at` on each snapshot):
the balance that counts carries its own time, while the last sync is the newest sync among the
account's snapshots, which may be another row's — the one that re-reported an older day.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from spendle.shared.domain.money import Money


@dataclass(frozen=True)
class BalanceSnapshot:
    """`ACC-R14` with `ACC-R16`: one dated balance, and the two times that go with it."""

    id: str
    account_id: str
    balance: Money
    balance_date: date
    taken_at: datetime
    synced_at: datetime


@dataclass(frozen=True)
class LinkedBalance:
    """`ACC-R16`: what is shown for a linked account's balance — the amount and both times."""

    balance: Money
    as_of: date
    taken_at: datetime
    last_synced_at: datetime


def latest_snapshot(snapshots: Iterable[BalanceSnapshot]) -> BalanceSnapshot | None:
    """`ACC-R14`: the snapshot with the latest balance date, not the latest one written.
    Written in the order the database hands the rows over, whatever that order is, because the
    rule is about the dates the snapshots carry and not about how they arrived. An account with
    no snapshot has no balance to show, which `None` says.
    """
    return max(snapshots, key=lambda snapshot: snapshot.balance_date, default=None)


def last_synced_at(snapshots: Iterable[BalanceSnapshot]) -> datetime | None:
    """`ACC-R16`: when the account last synced, from the newest sync among its snapshots."""
    return max((snapshot.synced_at for snapshot in snapshots), default=None)


def current_linked_balance(snapshots: Iterable[BalanceSnapshot]) -> LinkedBalance | None:
    """`ACC-R14` with `ACC-R16`: the current balance, and both times that go with it.
    `None` when the account has no snapshot at all: there is no balance to show and no sync to
    name, and inventing a zero would be a figure no source ever reported (`SPD-R01`).
    """
    held = list(snapshots)
    latest = latest_snapshot(held)
    synced = last_synced_at(held)
    if latest is None or synced is None:
        return None
    return LinkedBalance(
        balance=latest.balance,
        as_of=latest.balance_date,
        taken_at=latest.taken_at,
        last_synced_at=synced,
    )
