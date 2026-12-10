"""The accounts area's use cases: making an account, reading them, and the acts on one.

`ACC-S01` to `ACC-S13` and `S16` live here, over the ports of this package. Every rule they apply is
in `domain/`; what these do is the order and the transaction: who is asked first (`ACC-R13`,
`IDN-R50`), what is read (`ACC-R12`), and what is written together — the archive as one write, the
delete with its record as one act, a grant and the read it turns on as two sides of one row
(`SPD-R26`).

Three decisions in this module are the slice's rather than the spec's, and each is in its note:

- **The member who makes an account owns it.** `ACC-R01` gives an account an owning member and
  `ACC-R04` gives that member its visibility; the spec never says the creator is the owner, so the
  route takes no owner from the request and a member's account is theirs.
- **A Viewer is refused before anything is read**, which is what makes `ACC-S03`'s "without storing
  anything" true of the refusal rather than lucky: the role is checked, and only then is the
  household's name list asked for.
- **An account's delete records its whole record** (`ACC-R07`): the row is gone afterwards, so the
  trail is the only place the facts of it survive for `SPD-R28`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from spendle.accounts.application.balances import balance_of
from spendle.accounts.application.ports import Database, Repositories
from spendle.accounts.domain.accounts import (
    Account,
    AccountStatus,
    AccountType,
    Actor,
    Visibility,
    check_visibility_change,
    new_account,
    parse_visibility,
    require_a_creator,
    require_a_writer,
)
from spendle.accounts.domain.acts import (
    archived,
    renamed,
    require_archivable,
    require_deletable,
    require_may_rename,
    require_renameable,
)
from spendle.accounts.domain.balances import AccountBalance
from spendle.accounts.domain.errors import AccountNotFound, GrantNotFound
from spendle.accounts.domain.net_worth import NetWorth, net_worth_of
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.visibility import (
    require_may_grant,
    require_may_read,
    visible_accounts,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`: the one act of this slice the trail records, with the account's whole record.
ACCOUNT_DELETED_KIND = "account_deleted"
#: `IDN-R51`, `ACC-R63`: the rename of an account, recorded with the name before and the name after.
ACCOUNT_RENAMED_KIND = "account_renamed"


@dataclass(frozen=True)
class AccountWithBalance:
    """`ACC-R16`: an account and the balance a reader is shown with it, or nothing where none is.

    `reported_name` is `ACC-R64`'s: for a linked account, the name the connection last reported
    (`SYN-R14`), a fact beside the member's own name rather than a second name to act on. It is
    nothing for a manual account, and nothing for a linked one the source has not reported yet.
    """

    account: Account
    balance: AccountBalance | None
    reported_name: str | None = None


async def reported_names_of(
    repositories: Repositories, accounts: Sequence[Account]
) -> dict[str, str]:
    """`ACC-R64`, `SYN-R14`: the reported name of each linked account, keyed by the account's id.

    The links are gathered first and asked for in one read (`SPD-R33`), so a list of twenty linked
    accounts is one query rather than twenty. A manual account has no link and is not asked about
    (`ACC-R64`), and a link the source has never reported is simply absent from the answer.
    """
    links: dict[tuple[str, str], list[str]] = {}
    for account in accounts:
        linked = account.linked_to
        if linked is not None:
            links.setdefault((linked.connection_id, linked.source_account_id), []).append(
                account.id
            )
    if not links:
        return {}
    found = await repositories.reported_names.reported_names(list(links))
    return {
        account_id: found[pair]
        for pair, account_ids in links.items()
        if pair in found
        for account_id in account_ids
    }


async def shown(
    repositories: Repositories, account: Account, *, now: datetime
) -> AccountWithBalance:
    """`ACC-R16`, `ACC-R64`: an account as a reader is shown it — its balance, and its bank's name.

    One helper for every place an account is answered with, so a create, an archive, a rename and a
    read cannot disagree about what a linked account is shown with — the shape `balance_of` already
    has for the balance.
    """
    balance = await balance_of(repositories, account, now=now)
    names = await reported_names_of(repositories, [account])
    return AccountWithBalance(account=account, balance=balance, reported_name=names.get(account.id))


def account_details(account: Account) -> dict[str, object]:
    """`ACC-R07`: the account's whole record, as the trail keeps it when the row is gone.

    Every fact of `ACC-R01` is here, and the account's id among them, because the row the record
    describes no longer exists to be read: `SPD-R28` wants enough to reconstruct what was there.
    """
    return {
        "account_id": account.id,
        "name": account.name,
        "type": account.type.value,
        "institution_name": account.institution_name,
        "owner_member_id": account.owner_member_id,
        "visibility": account.visibility.value,
        "status": account.status.value,
        "opening_balance_minor": account.opening_balance.minor_units,
        "created_at": account.created_at.isoformat(),
        "linked": account.is_linked,
    }


async def readable_account(
    repositories: Repositories, *, viewer: Viewer, account_id: str
) -> Account:
    """`ACC-R11`, `ACC-R12`: the account the viewer may read, or the refusal absence gets.

    One helper for every read and every act, so no route can scope a read a little differently from
    its neighbour: the lookup is by the viewer's household, and what a household holds but the
    viewer may not see is refused with the same answer an id nobody holds gets.
    """
    held = await repositories.accounts.find_by_id(account_id, household_id=viewer.household_id)
    return require_may_read(
        held,
        viewer_member_id=viewer.member_id,
        granted_member_ids=await repositories.grants.members_with_access(account_id),
    )


class CreateAccount:
    """`ACC-S01` to `ACC-S04`: an active member makes a manual account, and owns it."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        name: str,
        type: AccountType | str,
        opening_balance: Money,
        visibility: Visibility | str = Visibility.SHARED,
        institution_name: str | None = None,
    ) -> AccountWithBalance:
        """The account as it was stored, with the balance a reader is shown (`ACC-R15`, `R16`).

        A linked account is not made here: it carries a connection and a source account id
        (`ACC-R01`), and both belong to a connection this phase has not got.
        """
        actor = Actor.of(viewer)
        require_a_creator(actor, linked=False)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            made = new_account(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                name=name,
                type=type,
                owner_member_id=viewer.member_id,
                actor=actor,
                opening_balance=opening_balance,
                now=now,
                active_names=await repositories.accounts.active_names(viewer.household_id),
                visibility=visibility,
                institution_name=institution_name,
            )
            await repositories.accounts.add(made)
            answer = await shown(repositories, made, now=now)

        return answer


class ReadAccounts:
    """`ACC-S05`, `ACC-S09`: the account list, and only what the viewer may see."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, status: AccountStatus = AccountStatus.ACTIVE
    ) -> list[AccountWithBalance]:
        """The household's accounts of one status, filtered to the viewer's own (`ACC-R09`, `R11`).

        Without a status asked for, the list is the active accounts, which is what `ACC-R06` calls
        the default list an archive leaves. An archived list is read by asking for it, and each
        account is answered with its balance and the time that balance belongs to (`ACC-R16`).
        """
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            held = visible_accounts(
                await repositories.accounts.all_in(viewer.household_id, status=status),
                viewer_member_id=viewer.member_id,
                grants_by_account=await repositories.grants.by_account(viewer.household_id),
            )
            names = await reported_names_of(repositories, held)
            return [
                AccountWithBalance(
                    account=one,
                    balance=await balance_of(repositories, one, now=now),
                    reported_name=names.get(one.id),
                )
                for one in held
            ]


class ReadAccount:
    """`ACC-S09`, `ACC-S10`: one account, with the balance it is shown with."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, account_id: str) -> AccountWithBalance:
        """The account, or the refusal absence gets (`ACC-R11`, `ACC-R12`)."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            return await shown(repositories, account, now=now)


class ReadAccountTransactions:
    """`ACC-S12`, `ACC-S13`: one account's transactions, if the viewer may read the account."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, account_id: str) -> list[Transaction]:
        """The rows of an account the viewer may see, newest posted first (`ACC-R35`, `ACC-R20`).

        The visibility of the account is checked before a row is read, and another household's
        account is not found at all: `ACC-R12` scopes every read of money data, and this is one.
        """
        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            return await repositories.transactions.all_for(account.id)


class ReadNetWorth:
    """`ACC-S16`: the total over the accounts the viewer may see, and how many accounts that is."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> NetWorth:
        """`ACC-R17`: one balance per visible account, added in minor units, with its count.

        Every account the viewer may see is in the count, archived ones included: `ACC-R06` keeps an
        archived account's history and its money, so a total that dropped it would be short by an
        amount nobody chose to hide. What the answer never does is name or count an account the
        viewer may not see (`ACC-R11`), so the two holes are the same shape and only one is ours.
        """
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            held = visible_accounts(
                await repositories.accounts.all_in(viewer.household_id),
                viewer_member_id=viewer.member_id,
                grants_by_account=await repositories.grants.by_account(viewer.household_id),
            )
            balances = [await balance_of(repositories, one, now=now) for one in held]
        return net_worth_of(balances)


class ArchiveAccount:
    """`ACC-S05`, `ACC-S08`: the account is kept and hidden, or the link that blocks it is named."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, account_id: str) -> AccountWithBalance:
        """`ACC-R06`, `ACC-R08`: the archived account, or the refusal that changes nothing.

        The role comes first (`ACC-R13`), then the account the viewer may see, then the count
        `ACC-R08` blocks on. Nothing is written unless all three pass, and what is written is one
        column: an archive changes a status and keeps everything else (`ACC-R06`) — the balance
        among it, which is why it is read before the status moves.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_archivable(
                account,
                transfer_link_count=await repositories.accounts.count_transfer_links(account.id),
            )
            await repositories.accounts.archive(account.id)
            answer = await shown(repositories, archived(account), now=now)

        return answer


class DeleteAccount:
    """`ACC-S06` to `ACC-S08`: the account goes, and the trail keeps the record of what it was."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, account_id: str) -> None:
        """`ACC-R06` to `ACC-R08`: the row is removed and one record of it is written.

        The two writes are one transaction (`SPD-R26`), the order the refusals are checked in is
        `acts.require_deletable`'s, and the record is written before the block ends so the deletion
        and the reason for it are never one without the other.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_deletable(
                account,
                transaction_count=await repositories.accounts.count_transactions(account.id),
                transfer_link_count=await repositories.accounts.count_transfer_links(account.id),
            )
            await repositories.accounts.remove(account.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=ACCOUNT_DELETED_KIND,
                at=now,
                details=account_details(account),
            )


class GrantAccess:
    """`ACC-S11`, `ACC-R10`: a private account is opened to one member."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, account_id: str, member_id: str) -> None:
        """The grant is written, or the refusal that names who may not write one.

        The account is read by household and *not* by visibility: `ACC-R10` gives the act to an
        Owner of the household over an account `ACC-R11` keeps hidden from them, so an Owner who
        cannot read it can still open it to somebody else. A Member who is not the owner, and a
        Viewer, are refused by `require_may_grant` before anything is written.
        """
        actor = Actor.of(viewer)
        async with self._database.repositories() as repositories:
            account = await repositories.accounts.find_by_id(
                account_id, household_id=viewer.household_id
            )
            if account is None:
                raise AccountNotFound()
            require_may_grant(actor, account)
            await repositories.grants.add(
                account_id=account.id, member_id=member_id, at=self._clock.now()
            )


class RevokeGrant:
    """`ACC-S11`, `ACC-R10`: the access a member was given is taken back."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, account_id: str, member_id: str) -> None:
        """The grant is removed, or `GrantNotFound` says there was none to remove (`ACC-R10`)."""
        actor = Actor.of(viewer)
        async with self._database.repositories() as repositories:
            account = await repositories.accounts.find_by_id(
                account_id, household_id=viewer.household_id
            )
            if account is None:
                raise AccountNotFound()
            require_may_grant(actor, account)
            if not await repositories.grants.remove(account_id=account.id, member_id=member_id):
                raise GrantNotFound()


class ReadGrants:
    """`ACC-R10`: the members an account is open to.

    The read is for the screen `docs/mocks/phase-02-accounts/account.html` draws, which is the one
    place a grant can be found and taken off again: `ACC-R10` gives the *change* to the owning
    member or an Owner, and nothing but this read tells either of them which members hold one.

    Scoped the way every other read of an account is (`ACC-R11`, `ACC-R12`) rather than by who may
    change a grant: what it answers is the members an account is open to, which is nothing
    `ACC-R09` keeps from a reader of the account.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, account_id: str) -> list[str]:
        """`ACC-R10`: the member ids the account has been granted to, or the refusal of absence."""
        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            return await repositories.grants.members_with_access(account.id)


class ChangeVisibility:
    """`ACC-R04`: the owning member changes who may see an account, and nobody else does.

    The rule itself is `domain/accounts.check_visibility_change`, which slice 2.1 tested; what is
    here is the order and the one write. The role comes first (`ACC-R13`, so a Viewer is refused
    before anything is read), then the account the viewer may see — which is what makes an account
    another member owns and has hidden refused as *absent* rather than as theirs
    (`ACC-R11`) — and then the ownership `ACC-R04` is about.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, account_id: str, visibility: Visibility | str
    ) -> AccountWithBalance:
        """The account as it now stands, with the balance a reader is shown (`ACC-R16`)."""
        actor = Actor.of(viewer)
        require_a_writer(actor)
        wanted = parse_visibility(visibility)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            changed = check_visibility_change(viewer.member_id, account, wanted)
            await repositories.accounts.save_visibility(changed.id, changed.visibility)
            answer = await shown(repositories, changed, now=now)

        return answer


class RenameAccount:
    """`ACC-S63`, `ACC-R63`: an account is renamed by its owner or an Owner, and it is recorded.

    The rule itself is `domain/acts`, which slice 2.1's tests hold; what is here is the order and
    two writes. The role comes first (`ACC-R13`, so a Viewer is refused before anything is read),
    then the account the viewer may see — which is what makes an account another member owns and has
    hidden refused as *absent* rather than as theirs (`ACC-R11`) — then who may rename it
    (`require_may_rename`), then the one thing `ACC-R06` forbids (`require_renameable`), and only
    then the name. The write and its record are one transaction (`SPD-R26`), so an act and the
    record of it are never one without the other.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, account_id: str, name: str) -> AccountWithBalance:
        """`ACC-R63`: the account as it now stands, with the name it was given (`ACC-R16`)."""
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_may_rename(actor, account)
            require_renameable(account)
            changed = renamed(
                account,
                name=name,
                active_names=await repositories.accounts.active_names(viewer.household_id),
            )
            await repositories.accounts.save_name(changed.id, changed.name)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=ACCOUNT_RENAMED_KIND,
                at=now,
                details={
                    "account_id": changed.id,
                    "from": account.name,
                    "to": changed.name,
                },
            )
            answer = await shown(repositories, changed, now=now)

        return answer
