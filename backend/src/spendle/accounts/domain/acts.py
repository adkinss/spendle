"""The two ways an account stops being used, and the two things that stop them: `ACC-R06` to `R08`.

`ACC-R06` says an account is archived, never deleted, once it holds a transaction, and that
archiving keeps its whole history. `ACC-R07` says a manual account with no transactions is
deletable and that the deletion is recorded. `ACC-R08` says neither act happens while the account
is an end of a transfer link, and that the refusal names how many links block it.

All three are decided from counts the repository hands in, so the rules are pure: what a test passes
in is what a query would have returned, and no rule here reads a table.

The order the refusals are checked in is the order the requirements put them, and it is visible to a
member: the link of `ACC-R08` is named first, because unlinking is what both acts need and it is the
answer that holds whichever of the two was attempted; then the transactions of `ACC-R06`/`R07`; and
then the one thing `ACC-R07` does not settle — a linked account, which is refused the delete because
deleting the row a connection's mapping points at is not a state this phase should reach.
"""

from __future__ import annotations

from dataclasses import replace

from spendle.accounts.domain.accounts import Account, AccountStatus
from spendle.accounts.domain.errors import (
    AccountHasTransactions,
    AccountHasTransferLinks,
    LinkedAccountNotDeletable,
)


def archived(account: Account) -> Account:
    """`ACC-R06`: the same account, kept, with the one fact an archive changes."""
    return replace(account, status=AccountStatus.ARCHIVED)


def require_archivable(account: Account, *, transfer_link_count: int) -> None:
    """`ACC-R08`: an account that is an end of a transfer link is not archived yet."""
    if transfer_link_count:
        raise AccountHasTransferLinks(transfer_link_count)


def require_deletable(
    account: Account, *, transaction_count: int, transfer_link_count: int
) -> None:
    """`ACC-R06`, `ACC-R07`, `ACC-R08`: what must be true of an account for it to go.

    The three answers in the order above: a link blocks the delete as it blocks the archive, a
    transaction means the account is archived rather than deleted, and an account a connection feeds
    is left to `003` rather than removed here.
    """
    if transfer_link_count:
        raise AccountHasTransferLinks(transfer_link_count)
    if transaction_count:
        raise AccountHasTransactions()
    if account.is_linked:
        raise LinkedAccountNotDeletable()
