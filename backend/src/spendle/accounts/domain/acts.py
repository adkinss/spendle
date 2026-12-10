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

from collections.abc import Sequence
from dataclasses import replace

from spendle.accounts.domain.accounts import (
    Account,
    AccountStatus,
    Actor,
    check_account_name,
)
from spendle.accounts.domain.errors import (
    AccountHasTransactions,
    AccountHasTransferLinks,
    ArchivedAccountCannotBeRenamed,
    CannotRenameThisAccount,
    LinkedAccountNotDeletable,
)
from spendle.shared.domain.viewer import Role


def archived(account: Account) -> Account:
    """`ACC-R06`: the same account, kept, with the one fact an archive changes."""
    return replace(account, status=AccountStatus.ARCHIVED)


def require_may_rename(actor: Actor, account: Account) -> None:
    """`ACC-R63`: the owning member or an `OWNER` of the household, and nobody else.

    The role a Viewer fails on is not read here: whether the actor may write at all is
    `require_a_writer`'s refusal, and it comes first, so a Viewer is refused by role rather than by
    ownership (`ACC-R13`). What is left is the rule this function is named for — `ACC-R10`'s rule
    for a grant, chosen over `ACC-R04`'s owner-only visibility change — which an Owner is exempt
    from and a Member who is not the owner is not.
    """
    if actor.role is Role.OWNER or actor.member_id == account.owner_member_id:
        return
    raise CannotRenameThisAccount()


def require_renameable(account: Account) -> None:
    """`ACC-R63` with `ACC-R06`: an archived account is not renamed."""
    if account.status is AccountStatus.ARCHIVED:
        raise ArchivedAccountCannotBeRenamed()


def renamed(account: Account, *, name: str, active_names: Sequence[str]) -> Account:
    """`ACC-R63`: the same account under a new name, or the refusal a taken one gets.

    The comparison is against the household's *other* active accounts, so an account never holds its
    own name against itself and fixing a name's case — `"personal loan"` becoming `"Personal Loan"`
    — is an act a member can make (`ACC-R03`, read as `spendle.categories.domain.acts.renamed` reads
    it). Everything else about the account is untouched, and its status in particular cannot move:
    `require_renameable` has already refused an archived one.
    """
    others = [held for held in active_names if held != account.name]
    return replace(account, name=check_account_name(name, active_names=others))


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
