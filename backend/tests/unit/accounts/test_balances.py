"""The money boundary of a balance: `ACC-R15` and `ACC-S17` (PLAN.md slice 2.1).

A manual account's balance is its opening balance plus the rows it still holds, computed in minor
units as integers, from the rows every time (`ACC-R15`, `SPD-R01`). `ACC-S17` is the edge that
says so in the smallest amount there is: one cent.

`ACC-S15` is its neighbour in the spec and is not here, because the deletion it asserts cannot be
reconciled with its own first figure; the arithmetic and the proposed correction are written up in
`docs/amendments/002-accounts-transactions-S15.md`, and the scenario waits there rather than being
bent into a test that agrees with itself.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta

from spendle.accounts.domain.balances import AccountBalance, current_balance
from spendle.accounts.domain.snapshots import BalanceSnapshot
from spendle.shared.domain.money import Money


def test_ACC_S17_a_transaction_of_minus_one_cent_moves_a_balance_by_exactly_one_minor_unit() -> (
    None
):
    """`ACC-S17`, `ACC-R15`: the amount is minor units, so a cent moves a balance by exactly one."""
    opening = Money.from_minor(0)
    cent = Money.parse("-0.01")

    assert cent.minor_units == -1
    assert isinstance(cent.minor_units, int)

    balance = current_balance(opening, [cent])
    assert balance.minor_units == -1
    assert (balance - opening).minor_units == -1
    assert balance.format() == "-$0.01"

    # Out of a balance that is not zero, the same cent moves it by the same single unit.
    richer = current_balance(Money.from_minor(10000), [cent])
    assert richer.minor_units == 9999
    assert (richer - Money.from_minor(10000)).minor_units == -1

    # However many rows are summed, the value stays an integer and never a float.
    summed = current_balance(opening, [cent] * 10)
    assert isinstance(summed.minor_units, int)
    assert summed.minor_units == -10


def test_ACC_R15_a_manual_balance_is_its_opening_balance_plus_the_rows_it_holds() -> None:
    """`ACC-R15`: recomputed from the rows, so a row that is gone is a row that is not counted."""
    opening = Money.from_minor(10000)
    rows = [Money.from_minor(-2500), Money.from_minor(-1500), Money.from_minor(3000)]

    assert current_balance(opening, rows).minor_units == 9000
    assert current_balance(opening, []).minor_units == 10000
    assert current_balance(opening, [Money.from_minor(2500)]).minor_units == 12500

    # A row no longer among the ones it holds leaves the balance: there is no running total to undo,
    # the answer is recomputed from what is still there.
    assert current_balance(opening, rows[:2]).minor_units == 6000
    assert current_balance(opening, rows[1:]).minor_units == 11500


def test_ACC_R15_the_balance_is_the_same_however_the_rows_are_handed_over() -> None:
    """`ACC-R15`: the sum is over an iterable, so a cursor's rows and a list give one answer."""
    opening = Money.from_minor(10000)
    amounts = [Money.from_minor(-2500), Money.from_minor(-1500), Money.from_minor(3000)]

    def from_a_cursor() -> Iterator[Money]:
        yield from amounts

    assert current_balance(opening, from_a_cursor()) == current_balance(opening, amounts)
    assert current_balance(opening, amounts) == current_balance(opening, list(amounts))


# --- the balance a reader sees (`PLAN.md` slice 2.3) ---------------------------------------------

#: The instant a read happens at, which is what a computed balance is taken at (`ACC-R16`).
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
A_DAY = timedelta(days=1)


def test_ACC_R16_a_computed_balance_carries_the_time_it_was_computed() -> None:
    """`ACC-R16` with `ACC-R15`: a manual balance is taken at the instant it is computed.

    There is no snapshot behind it, so the time it is shown with is the read's own, and nothing
    pretends to be a sync: a manual account has never been synced (`ACC-R14`).
    """
    held = AccountBalance.computed(
        Money.from_minor(10000), [Money.from_minor(-2500), Money.from_minor(-1500)], now=NOW
    )

    assert held.amount == Money.from_minor(6000)
    assert held.taken_at == NOW
    assert held.as_of is None
    assert held.last_synced_at is None


def test_ACC_R14_a_linked_balance_is_the_latest_snapshot_with_both_of_its_times() -> None:
    """`ACC-S14`, `ACC-R14`, `ACC-R16`: the latest *balance date* wins, with both times named.

    The snapshot written second carries the earlier date, so "the latest one written" and "the
    latest one dated" are different answers here; the balance that counts is the dated one, its own
    time is when it was taken, and the last sync is the newest sync among the account's snapshots —
    which is the later-written row's, the one that re-reported an older day.
    """
    latest = BalanceSnapshot(
        id="snapshot-1",
        account_id="account-1",
        balance=Money.from_minor(150_000),
        balance_date=date(2026, 11, 20),
        taken_at=NOW - 2 * A_DAY,
        synced_at=NOW - 2 * A_DAY,
    )
    written_later = BalanceSnapshot(
        id="snapshot-2",
        account_id="account-1",
        balance=Money.from_minor(140_000),
        balance_date=date(2026, 11, 10),
        taken_at=NOW - A_DAY,
        synced_at=NOW - A_DAY,
    )

    held = AccountBalance.of_snapshots([latest, written_later])

    assert held is not None
    assert held.amount == Money.from_minor(150_000)
    assert held.as_of == date(2026, 11, 20)
    assert held.taken_at == NOW - 2 * A_DAY
    assert held.last_synced_at == NOW - A_DAY


def test_ACC_R14_a_linked_account_no_sync_has_reported_has_no_balance() -> None:
    """`ACC-R14` with `SPD-R25`: nothing reported means no balance, rather than a made-up zero."""
    assert AccountBalance.of_snapshots([]) is None
