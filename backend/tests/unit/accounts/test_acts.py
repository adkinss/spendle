"""The two ways an account goes, and the two things that stop it: `ACC-R06`, `ACC-R07`, `ACC-R08`.

Three rules, all decided from counts the repository hands in, so they are pure and their refusals
are tested at their edges. `ACC-R06` says an account is archived and never deleted once it holds a
transaction; `ACC-R07` says a manual account with none is deletable and that the deletion is
recorded; `ACC-R08` says neither act happens while the account is an end of a transfer link, and
that the refusal names how many links block it.

One thing here is a decision rather than a quotation, and it is in the slice's note: `ACC-R07` is
written for a manual account, and a linked account is refused the delete as well. A linked account
is one a connection feeds (`003`), so deleting the row would leave the connection's mapping
pointing at nothing; what the spec gives a linked account is the archive of `ACC-R06`.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from spendle.accounts.domain.accounts import AccountStatus, LinkedSource
from spendle.accounts.domain.acts import archived, require_archivable, require_deletable
from spendle.accounts.domain.errors import (
    AccountHasTransactions,
    AccountHasTransferLinks,
    LinkedAccountNotDeletable,
)
from tests.support.accounts import account


def test_ACC_R06_an_account_with_a_transaction_is_archived_and_never_deleted() -> None:
    """`ACC-R06` with `ACC-S07`: one transaction takes the delete away and leaves the archive."""
    with_transaction = account()

    require_archivable(with_transaction, transfer_link_count=0)
    with pytest.raises(AccountHasTransactions):
        require_deletable(with_transaction, transaction_count=1, transfer_link_count=0)


def test_ACC_R06_archiving_keeps_the_account_and_changes_only_its_status() -> None:
    """`ACC-R06`, `ACC-S05`: what an archive is — the same account, kept, with one fact changed."""
    held = account(name="Everyday Checking")
    kept = archived(held)

    assert kept == replace(held, status=AccountStatus.ARCHIVED)
    assert kept.status is AccountStatus.ARCHIVED
    assert (kept.id, kept.name) == (held.id, held.name)
    assert kept.opening_balance == held.opening_balance


def test_ACC_R07_a_manual_account_with_no_transactions_is_deletable() -> None:
    """`ACC-S06`, `ACC-R07`: with nothing behind it, the account goes."""
    empty = account()

    require_deletable(empty, transaction_count=0, transfer_link_count=0)
    with pytest.raises(AccountHasTransactions):
        require_deletable(empty, transaction_count=2, transfer_link_count=0)


def test_ACC_R08_a_transfer_link_refuses_both_acts_and_names_the_count() -> None:
    """`ACC-S08`, `ACC-R08`: neither the archive nor the delete happens, and the count is named."""
    linked = account(name="Everyday Checking")

    with pytest.raises(AccountHasTransferLinks) as archived_refusal:
        require_archivable(linked, transfer_link_count=1)
    with pytest.raises(AccountHasTransferLinks) as deleted_refusal:
        require_deletable(linked, transaction_count=0, transfer_link_count=1)

    assert "1" in str(archived_refusal.value)
    assert "1" in str(deleted_refusal.value)
    # Two links are named as two, which is what "names the count" means (`ACC-R08`).
    with pytest.raises(AccountHasTransferLinks) as two:
        require_archivable(linked, transfer_link_count=2)
    assert "2" in str(two.value)
    assert "1" not in str(two.value)


def test_a_linked_account_is_disconnected_rather_than_deleted() -> None:
    """`ACC-R07` read with `ACC-R06` and `003`: what a connection feeds is archived, not removed.

    This is the slice's decision, confirmed by the user on 2026-11-29: `ACC-R07` speaks of a manual
    account, and the spec settles no more than that. A linked account's row is what a connection's
    mapping points at, so the delete is refused and the archive `ACC-R06` gives is the way an
    account that is fed by a bank stops being used.
    """
    linked = account(
        name="Everyday Checking",
        linked_to=LinkedSource(connection_id="connection-1", source_account_id="src-42"),
    )

    require_archivable(linked, transfer_link_count=0)
    with pytest.raises(LinkedAccountNotDeletable):
        require_deletable(linked, transaction_count=0, transfer_link_count=0)
