"""The linked balance and its two times: `ACC-R14` and `ACC-R16` (PLAN.md slice 2.2).
 These rules are pure: they take the snapshots as the repository reads them, so which one counts
and which times are named are decided without a database. `ACC-S14` is named in
`tests/integration/accounts/test_schema.py` as well, because the rule only answers when the rows
it reads are the ones a sync really wrote — an account's snapshots, one per balance date
(`ACC-R14`).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from spendle.accounts.domain.snapshots import (
    BalanceSnapshot,
    current_linked_balance,
    last_synced_at,
    latest_snapshot,
)
from spendle.shared.domain.money import Money

ACCOUNT_ID = "account-1"
LATER_DATE = date(2026, 11, 20)
EARLIER_DATE = date(2026, 11, 10)


def snapshot(
    *,
    day: date,
    minor: int,
    taken_at: datetime,
    synced_at: datetime,
    account_id: str = ACCOUNT_ID,
) -> BalanceSnapshot:
    """One dated snapshot, as the repository hands it to these rules."""
    return BalanceSnapshot(
        id=f"snapshot-{day.isoformat()}",
        account_id=account_id,
        balance=Money.from_minor(minor),
        balance_date=day,
        taken_at=taken_at,
        synced_at=synced_at,
    )


def the_two_of_s14() -> list[BalanceSnapshot]:
    """`ACC-S14`'s pair, written newest-balance-date-first with the older sync second."""
    return [
        snapshot(
            day=LATER_DATE,
            minor=400_00,
            taken_at=datetime(2026, 11, 20, 9, 0, tzinfo=UTC),
            synced_at=datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
        ),
        snapshot(
            day=EARLIER_DATE,
            minor=250_00,
            taken_at=datetime(2026, 11, 10, 9, 0, tzinfo=UTC),
            synced_at=datetime(2026, 11, 29, 12, 0, tzinfo=UTC),
        ),
    ]


def test_ACC_R14_the_snapshot_with_the_latest_balance_date_is_the_one_that_counts() -> None:
    """`ACC-R14`: the latest balance date, not the latest row written or the latest sync.
    The input is deliberately written in the other order, and read in both orders, because a
    rule that took the last row it was handed would answer the older balance.
    """
    snapshots = the_two_of_s14()

    latest = latest_snapshot(snapshots)
    assert latest is not None
    assert latest.balance == Money.from_minor(400_00)
    assert latest.balance_date == LATER_DATE
    assert latest_snapshot(list(reversed(snapshots))) == latest
    # A snapshot for a linked account, and only those: an account with none has no balance to show.
    assert latest_snapshot([]) is None


def test_ACC_R16_the_answer_names_when_the_balance_was_taken_and_when_it_last_synced() -> None:
    """`ACC-R16`: the balance's own time, and the account's last sync, which may be another
    row's."""
    snapshots = the_two_of_s14()

    answer = current_linked_balance(snapshots)

    assert answer is not None
    assert answer.balance == Money.from_minor(400_00)
    assert answer.as_of == LATER_DATE
    assert answer.taken_at == datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
    # The newest sync is the older balance's row, and that is the fact the screen shows.
    assert answer.last_synced_at == datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
    assert answer.last_synced_at == last_synced_at(snapshots)
    assert current_linked_balance([]) is None
    assert last_synced_at([]) is None


def test_ACC_R14_a_single_snapshot_is_the_balance_whatever_its_date() -> None:
    """`ACC-R14`: one snapshot is the answer, which is what a first sync of a new account writes."""
    only = snapshot(
        day=EARLIER_DATE,
        minor=-12_99,
        taken_at=datetime(2026, 11, 10, 9, 0, tzinfo=UTC),
        synced_at=datetime(2026, 11, 10, 9, 1, tzinfo=UTC),
    )

    answer = current_linked_balance([only])

    assert answer is not None
    assert answer.balance == Money.from_minor(-12_99)
    assert answer.as_of == EARLIER_DATE
