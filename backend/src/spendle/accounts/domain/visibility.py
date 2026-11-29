"""Who may read an account, and who may change who else may: `ACC-R09` to `ACC-R13`.

Three requirements, one rule. `ACC-R09` says a private account is readable and writable only by its
owning member and by the members that member has granted access to; `ACC-R11` says no role is an
exception to that, an Owner of the household included; and `ACC-R12` says every read is scoped to
what the viewer may see and a request for anything else is refused as if it did not exist.

The two halves of `ACC-R11` — nothing in a list, and nothing through a named request — are one
function each: `visible_accounts` filters what a list may hold, and `require_may_read` is the
refusal, which is the same refusal an account that is not there gets. Nothing here reads a
household: scoping a read to the viewer's household is the repository's job (`ACC-R12`), because it
is a fact about the query rather than about the record.

`ACC-R10` is here too, because it is the same question from the other side: a grant is changed by
the account's owning member or by an Owner of the household, and by nobody else.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping

from spendle.accounts.domain.accounts import Account, Actor, Visibility, require_a_writer
from spendle.accounts.domain.errors import AccountNotFound
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role

#: What a caller passes when no grant has been read for the account in question.
NO_GRANTS: tuple[str, ...] = ()


def is_visible(
    account: Account,
    *,
    viewer_member_id: str,
    granted_member_ids: Collection[str] = NO_GRANTS,
) -> bool:
    """`ACC-R09`: whether this member may read this account.

    A shared account is the household's. A private one is its owning member's, plus the members that
    member has granted access to — and the owner is named first because a grant is for somebody
    else, so a grant that accidentally named the owner would still not be what makes it theirs.
    """
    if account.visibility is Visibility.SHARED:
        return True
    if viewer_member_id == account.owner_member_id:
        return True
    return viewer_member_id in granted_member_ids


def visible_accounts(
    accounts: Iterable[Account],
    *,
    viewer_member_id: str,
    grants_by_account: Mapping[str, Collection[str]],
) -> list[Account]:
    """`ACC-R09`, `ACC-R11`: the accounts of a list a viewer may see, in the order they came in.

    A private account of another member is simply absent, and the list says nothing about it — no
    count of what was left out, no placeholder: `ACC-S10` asserts that an Owner discovers nothing,
    which is only true if the absence is silent (`SPD-R12`).
    """
    return [
        account
        for account in accounts
        if is_visible(
            account,
            viewer_member_id=viewer_member_id,
            granted_member_ids=grants_by_account.get(account.id, NO_GRANTS),
        )
    ]


def require_may_read(
    account: Account | None,
    *,
    viewer_member_id: str,
    granted_member_ids: Collection[str] = NO_GRANTS,
) -> Account:
    """`ACC-R11`, `ACC-R12`: the account, or the refusal an account that is not there gets.

    The two cases are one refusal on purpose. "Refused as if it did not exist" is not a manner of
    speaking: a client cannot tell an account it may not see from one nobody holds, which is what
    keeps `ACC-R11` true of every route that reads an account by its id.
    """
    if account is None or not is_visible(
        account, viewer_member_id=viewer_member_id, granted_member_ids=granted_member_ids
    ):
        raise AccountNotFound()
    return account


def require_may_grant(actor: Actor, account: Account) -> None:
    """`ACC-R10` with `ACC-R13`: the owning member or a household Owner changes a grant.

    The role is refused first (`IDN-R50`), so a Viewer is refused before anything about the account
    is read; then the rule `ACC-R10` is named for. A Member who may write other accounts is refused
    unless the account is theirs, and an Owner of the household is allowed the act — which is what
    `ACC-R10` gives them over an account `ACC-R11` keeps hidden from them.
    """
    require_a_writer(actor)
    if actor.member_id == account.owner_member_id or actor.role is Role.OWNER:
        return
    raise Forbidden(
        f"a {actor.role.value} may not change the access to an account they do not own",
        actor.role,
    )
