"""The mapping acts: what the source reported, and what the Owner decided about each account.
`SYN-S14`, `S16`, `S17` and `S18` live here, over the ports of this package, and the two acts beside
them are `SYN-R16`'s "an ignored account is re-offerable" and `SYN-R20`'s unmap. Every rule these
apply is in `domain/`; what they do is the order and the transaction — who is asked first
(`SYN-R01`), what is read (`SYN-R18`, `SYN-R19`), and what is written together: the mapping and the
linked account it names commit as one act (`SYN-R15`, `SPD-R26`). **The account a mapping makes is
the accounts area's** (`ACC-R01`). It is reached through the `LinkedAccounts` port, so `ACC-R02` to
`ACC-R05` are applied by the code that writes them and a mapping is refused in the same words as an
account made by hand. **Two of that area's words this area names**, and both because the answer
is not the form's to give: the visibility a form leaves alone, which is the word `ACC-R04` names,
and the type of a service whose one reported account is the household's balance at it — a
`WALLET`, which is a fact about the service rather than a choice (`VNM-R02`, `PPL-R04`,
`SYN-R15`). Every other account's type is the member's answer. **Nothing here appends to the
audit trail.** `IDN-R51`
lists the acts the trail records, and the mapping is not among them; the trail is the identity
area's rule, and an area adds a record where its own spec asks for one (`SYN-R12`'s disconnect), not
wherever an act seems important.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import Database, Repositories
from spendle.sync.domain.connections import Connection, require_an_owner
from spendle.sync.domain.errors import (
    AccountAlreadyHasAFeed,
    AMappingNeedsAnAccountOrAName,
    ConnectionIsGone,
    ExistingAccountNotFound,
    FeedCannotMoveToItsOwnConnection,
    ReportedAccountIsNotMapped,
    ReportedAccountNotFound,
)
from spendle.sync.domain.feeds import (
    FeedableAccount,
    looks_like_a_twin,
    require_a_type_the_service_may_feed,
    require_an_active_account,
    the_feed_of,
    the_service_may_feed,
)
from spendle.sync.domain.mapping import (
    ReportedAccount,
    ReportedAccountsSummary,
    ReportedAccountState,
    is_no_longer_reported,
    last_word_of,
    mapping_of,
    require_a_kind_that_maps,
    require_a_mapping_to_remove,
    require_mappable,
    require_no_duplicate,
    require_the_households_currency,
    require_the_services_type,
    summarize,
)
from spendle.sync.domain.services import Service

#: `ACC-R04`: the visibility a mapping leaves alone, which is the one an account is shared with.
THE_DEFAULT_VISIBILITY = "SHARED"


#: `SYN-R61`, `IDN-R51`: the audit record of a moved feed.
FEED_MOVED_KIND = "feed_moved"


@dataclass(frozen=True)
class Twin:
    """`SYN-R19`: the other connection that already feeds an account this one looks like, and whose
    it is. Said on the mapping form before the Owner chooses, and never a reason to refuse.
    """

    connection_id: str
    connection_name: str
    owner_member_id: str
    owner_name: str
    #: The twin's own reported account, which *Move the feed to it* names (`SYN-R61`).
    reported_account_id: str = ""


@dataclass(frozen=True)
class ReportedAccountView:
    """`SYN-R15`, `R19`, `R45`: one reported account, with what the rules make of it. The three
    derived facts are computed here rather than by a screen, so the read and the refusal cannot
    disagree about them: whether another connection already maps it, and whether the source has
    stopped naming it.
    """

    account: ReportedAccount
    duplicate_of_connection_id: str | None
    no_longer_reported: bool
    #: `SYN-R19`: a Plaid twin, or nothing.
    twin: Twin | None = None


@dataclass(frozen=True)
class ReportedAccountsView:
    """`SYN-R14`: one connection's reported accounts, as the Map accounts screen reads them."""

    connection: Connection
    accounts: tuple[ReportedAccountView, ...]
    counts: ReportedAccountsSummary
    last_reported_at: datetime | None
    #: `SYN-R60`: the accounts the form offers beside *a new account*: active, with no feed, and
    #: of a type this connection's service may feed.
    existing_accounts: tuple[FeedableAccount, ...] = ()


def a_view(
    connection: Connection,
    accounts: list[ReportedAccount],
    *,
    mapped_by_source: Mapping[str, str],
    twins: Mapping[str, Twin] | None = None,
    existing_accounts: tuple[FeedableAccount, ...] = (),
) -> ReportedAccountsView:
    """`SYN-R14`, `R19`, `R45`, `R60`: the rows, the counts, and the marks the screen shows."""
    found = twins or {}
    return ReportedAccountsView(
        connection=connection,
        accounts=tuple(
            ReportedAccountView(
                account=one,
                duplicate_of_connection_id=mapping_of(one, mapped_by_source=mapped_by_source),
                no_longer_reported=is_no_longer_reported(
                    one, last_successful_sync_at=connection.last_successful_sync_at
                ),
                twin=found.get(one.id),
            )
            for one in accounts
        ),
        counts=summarize(accounts, mapped_by_source=mapped_by_source),
        last_reported_at=last_word_of(accounts),
        existing_accounts=existing_accounts,
    )


async def the_reported_account(
    repositories: Repositories, *, connection: Connection, reported_account_id: str
) -> ReportedAccount:
    """`SYN-R15`, `R18`: one reported account of this connection, or the refusal absence gets."""
    held = await repositories.reported.find_by_id(reported_account_id, connection_id=connection.id)
    if held is None:
        raise ReportedAccountNotFound()
    return held


def one_view(connection: Connection, account: ReportedAccount) -> ReportedAccountView:
    """One reported account as an act leaves it (`SYN-R15`, `R16`, `R20`). A duplicate is not among
    its marks: the row an act has just answered for is the mapping itself rather than another
    connection's twin, which is what the read marks and an act does not.
    """
    return ReportedAccountView(
        account=account,
        duplicate_of_connection_id=None,
        no_longer_reported=is_no_longer_reported(
            account, last_successful_sync_at=connection.last_successful_sync_at
        ),
    )


async def the_twins(
    repositories: Repositories,
    *,
    viewer: Viewer,
    connection: Connection,
    fed: Sequence[ReportedAccount],
) -> dict[str, Twin]:
    """`SYN-R19`, `PLD-R12`: for each reported account of a Plaid connection that nothing feeds, the
    other connection's account it looks like, and whose connection that is.

    Only Plaid is read here: the other services' ids are the same across connections, and the
    duplicate rule reads them (`mapping_of`). Nothing is refused for being a twin.
    """
    if connection.service is not Service.PLAID:
        return {}
    held = {
        one.id: one
        for one in await repositories.connections.all_in(viewer.household_id)
        if one.is_live
    }
    found: dict[str, Twin] = {}
    for one in await repositories.reported.all_for(connection.id):
        if one.state is ReportedAccountState.MAPPED:
            continue
        for other in fed:
            holder = held.get(other.connection_id)
            if holder is None or not looks_like_a_twin(one, other):
                continue
            found[one.id] = Twin(
                connection_id=holder.id,
                connection_name=holder.name,
                owner_member_id=holder.created_by_member_id,
                owner_name=await repositories.members.display_name_of(holder.created_by_member_id),
                reported_account_id=other.id,
            )
            break
    return found


async def the_existing_accounts(
    repositories: Repositories,
    *,
    viewer: Viewer,
    connection: Connection,
    fed: Sequence[ReportedAccount],
) -> tuple[FeedableAccount, ...]:
    """`SYN-R60`, `SYN-R15`: the accounts of the household that this connection may feed.

    Active, in the household's currency (every account is, `SPD-R07`), of a type the service may
    feed, and fed by no live connection. A disconnected connection holds no mapping, so the
    account it fed is among these (`SYN-R13`, `SYN-S64`).
    """
    taken = {one.spendle_account_id for one in fed}
    return tuple(
        account
        for account in (
            FeedableAccount(*row) for row in await repositories.linked.feedable(viewer=viewer)
        )
        if account.is_active
        and account.id not in taken
        and the_service_may_feed(type=account.type, service=connection.service)
    )


async def take_an_existing_account(
    repositories: Repositories,
    *,
    viewer: Viewer,
    connection: Connection,
    source_account_id: str,
    account_id: str,
) -> FeedableAccount:
    """`SYN-R59`, `SYN-R60`: an account that exists takes a feed from this connection.

    The refusals are asked in the order a member meets them: the account is there (and theirs to
    read, `ACC-R11`), it is active, its type is one the service feeds, and nothing feeds it. Only
    then are its two link columns written. Nothing else of the account moves (`SPD-R18`).
    """
    try:
        UUID(account_id)
    except ValueError:
        raise ExistingAccountNotFound() from None
    held = await repositories.linked.feedable([account_id], viewer=viewer)
    if not held:
        raise ExistingAccountNotFound()
    account = FeedableAccount(*held[0])
    require_an_active_account(account)
    require_a_type_the_service_may_feed(type=account.type, service=connection.service)
    feed = the_feed_of(account.id, await repositories.reported.mapped_in(viewer.household_id))
    if feed is not None:
        holder = await repositories.connections.find_by_id(
            feed.connection_id, household_id=viewer.household_id
        )
        raise AccountAlreadyHasAFeed(
            connection_id=feed.connection_id,
            connection_name=feed.connection_id if holder is None else holder.name,
        )
    await repositories.linked.link(
        account_id=account.id,
        connection_id=connection.id,
        source_account_id=source_account_id,
    )
    return account


class ReadReportedAccounts:
    """`SYN-R14`, `R19`, `R45`: the accounts one connection's bank reported, and what each became.
    An Owner's read (`SYN-R01`), like every other act here. It is also what reports a duplicate: the
    household's mappings are read with the connection's rows, so a row another connection already
    feeds says which connection that is rather than being quietly listed.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> ReportedAccountsView:
        """The reported accounts as the source's last answer left them, and never a request."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            reported = await repositories.reported.all_for(connection.id)
            fed = await repositories.reported.mapped_in(viewer.household_id)
            return a_view(
                connection,
                reported,
                mapped_by_source=await repositories.reported.mappings_by_source_account(
                    viewer.household_id
                ),
                twins=await the_twins(repositories, viewer=viewer, connection=connection, fed=fed),
                existing_accounts=await the_existing_accounts(
                    repositories, viewer=viewer, connection=connection, fed=fed
                ),
            )


class MapReportedAccount:
    """`SYN-S14`, `S17`, `S18`, `SYN-R15`, `R17`, `R18`, `R19`: one mapping, and the account it
    makes. **Four refusals stand between the form and the account**, and they are asked in the order
    a member meets them: the decision the row already carries (`SYN-R18`), the currency the source
    reported (`SYN-R17`), the other connection that already feeds this source account (`SYN-R19`),
    and the type a service whose one reported account is its own balance does not have — a balance
    there is a wallet (`VNM-R02`, `PPL-R04`). Only then is the account made — so a refused mapping
    is one nothing was created for, which is what `SYN-S16`'s "no account is created" and
    `SYN-S17`'s "only one linkage exists" are about.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        connection_id: str,
        reported_account_id: str,
        name: str | None = None,
        type: str | None = None,
        visibility: str = THE_DEFAULT_VISIBILITY,
        owner_member_id: str | None = None,
        existing_account_id: str | None = None,
    ) -> ReportedAccountView:
        """The reported account as it now stands, or the refusal that says why it cannot be mapped.
        The owning member is the form's, and the member who is mapping when the form names none:
        `ACC-R01` gives an account one owner and the spec never says the two are the same, so a form
        that asks gets its answer and a form that does not gets the acting Owner.
        """
        require_an_owner(viewer)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            account = await the_reported_account(
                repositories, connection=connection, reported_account_id=reported_account_id
            )
            require_mappable(account)
            require_a_kind_that_maps(account)
            require_the_households_currency(account)
            if existing_account_id is None:
                require_no_duplicate(
                    account,
                    mapped_by_source=await repositories.reported.mappings_by_source_account(
                        viewer.household_id
                    ),
                )
            if existing_account_id is not None:
                # `SYN-R60`, `SYN-R62`: an account that exists takes the feed, and the mapping
                # records the newest date the account holds.
                taken = await take_an_existing_account(
                    repositories,
                    viewer=viewer,
                    connection=connection,
                    source_account_id=account.source_account_id,
                    account_id=existing_account_id,
                )
                await repositories.reported.map_to(
                    account.id,
                    spendle_account_id=taken.id,
                    switch_over_date=taken.newest_posted_date,
                    switched_from_connection_id=taken.linked_connection_id,
                )
                return one_view(
                    connection,
                    replace(
                        account,
                        state=ReportedAccountState.MAPPED,
                        spendle_account_id=taken.id,
                        switch_over_date=taken.newest_posted_date,
                        switched_from_connection_id=taken.linked_connection_id,
                    ),
                )
            if name is None or type is None:
                raise AMappingNeedsAnAccountOrAName()
            # `SYN-R15`, `VNM-R02`, `PPL-R04`: the type, asked after the three refusals a member
            # meets first, and taken from the rule rather than from the form: a service whose one
            # reported account is the household's balance there has one type, and every other
            # account's type is the form's own answer.
            the_type = require_the_services_type(named=type, service=connection.service)
            # `SYN-R15`, `ACC-R01`: the account, and the mapping that names it, in one transaction.
            made = await repositories.linked.add(
                id=new_id(self._clock),
                name=name,
                type=the_type,
                visibility=visibility,
                owner_member_id=owner_member_id or viewer.member_id,
                connection_id=connection.id,
                source_account_id=account.source_account_id,
                at=now,
                viewer=viewer,
            )
            await repositories.reported.map_to(account.id, spendle_account_id=made)
        return one_view(
            connection,
            replace(account, state=ReportedAccountState.MAPPED, spendle_account_id=made),
        )


class IgnoreReportedAccount:
    """`SYN-R16`, `SYN-R15`: nothing of this reported account is tracked, and nothing is created.
    The decision is one row and no account at all, which is what makes it re-offerable: the reported
    account is still there saying what the source said, and mapping it later is the same act it
    would have been had it never been ignored. A row that is already mapped is refused rather than
    ignored, because ignoring it would leave a mapping naming an account nothing tracks (`SYN-R18`).
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, connection_id: str, reported_account_id: str
    ) -> ReportedAccountView:
        """The reported account as it now stands, or the refusal that it is already mapped."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            account = await the_reported_account(
                repositories, connection=connection, reported_account_id=reported_account_id
            )
            require_mappable(account)
            await repositories.reported.ignore(account.id)
        return one_view(
            connection,
            replace(account, state=ReportedAccountState.IGNORED, spendle_account_id=None),
        )


class UnmapReportedAccount:
    """`SYN-R20`, `SYN-R13`: the mapping goes, and the linked account keeps everything it holds. The
    linked account is not touched at all — not its name, not its transactions, not its balance
    history — and what makes it no longer syncing is that no mapping names it (`SYN-R15`). The
    reported account is left `UNMAPPED` rather than deleted, so the source's own record of it
    survives and it can be mapped again.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, connection_id: str, reported_account_id: str
    ) -> ReportedAccountView:
        """The reported account as it now stands, or the refusal that it is not mapped."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            account = await the_reported_account(
                repositories, connection=connection, reported_account_id=reported_account_id
            )
            require_a_mapping_to_remove(account)
            await repositories.reported.unmap(account.id)
        return one_view(
            connection,
            replace(account, state=ReportedAccountState.UNMAPPED, spendle_account_id=None),
        )


class MoveFeed:
    """`SYN-R61`, `SYN-S61`: a mapped account's feed moves to a reported account of another live
    connection that is not mapped, in one act.

    The old mapping ends as `SYN-R20` ends one, the new one names the same account, and the account,
    its rows, its splits, its links, its categories and its tags are not touched (`SPD-R18`). The
    switch-over date is the newest posted date the account holds (`SYN-R62`). One audit record
    names both connections (`IDN-R51`). It is one transaction, so a refusal anywhere leaves the old
    feed as it was.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        connection_id: str,
        reported_account_id: str,
        to_connection_id: str,
        to_reported_account_id: str,
    ) -> ReportedAccountView:
        """The new mapping as it now stands, or the refusal that says why the feed cannot move."""
        require_an_owner(viewer)
        now = self._clock.now()
        if to_connection_id == connection_id:
            raise FeedCannotMoveToItsOwnConnection()
        async with self._database.repositories() as repositories:
            from_connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            to_connection = await readable_connection(
                repositories, viewer=viewer, connection_id=to_connection_id
            )
            if not to_connection.is_live:
                raise ConnectionIsGone()
            old = await the_reported_account(
                repositories, connection=from_connection, reported_account_id=reported_account_id
            )
            require_a_mapping_to_remove(old)
            new = await the_reported_account(
                repositories,
                connection=to_connection,
                reported_account_id=to_reported_account_id,
            )
            require_mappable(new)
            require_a_kind_that_maps(new)
            require_the_households_currency(new)
            account_id = old.spendle_account_id
            if account_id is None:
                raise ReportedAccountIsNotMapped()
            held = await repositories.linked.feedable([account_id], viewer=viewer)
            if not held:
                raise ExistingAccountNotFound()
            account = FeedableAccount(*held[0])
            require_a_type_the_service_may_feed(type=account.type, service=to_connection.service)
            await repositories.reported.unmap(old.id)
            await repositories.linked.link(
                account_id=account.id,
                connection_id=to_connection.id,
                source_account_id=new.source_account_id,
            )
            await repositories.reported.map_to(
                new.id,
                spendle_account_id=account.id,
                switch_over_date=account.newest_posted_date,
                switched_from_connection_id=from_connection.id,
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=FEED_MOVED_KIND,
                at=now,
                details={
                    "account_id": account.id,
                    "from_connection_id": from_connection.id,
                    "from_connection_name": from_connection.name,
                    "to_connection_id": to_connection.id,
                    "to_connection_name": to_connection.name,
                },
            )
        return one_view(
            to_connection,
            replace(
                new,
                state=ReportedAccountState.MAPPED,
                spendle_account_id=account.id,
                switch_over_date=account.newest_posted_date,
                switched_from_connection_id=from_connection.id,
            ),
        )
