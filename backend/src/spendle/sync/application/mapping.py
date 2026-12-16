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

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import Database, Repositories
from spendle.sync.domain.connections import Connection, require_an_owner
from spendle.sync.domain.errors import ReportedAccountNotFound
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

#: `ACC-R04`: the visibility a mapping leaves alone, which is the one an account is shared with.
THE_DEFAULT_VISIBILITY = "SHARED"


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


@dataclass(frozen=True)
class ReportedAccountsView:
    """`SYN-R14`: one connection's reported accounts, as the Map accounts screen reads them."""

    connection: Connection
    accounts: tuple[ReportedAccountView, ...]
    counts: ReportedAccountsSummary
    last_reported_at: datetime | None


def a_view(
    connection: Connection,
    accounts: list[ReportedAccount],
    *,
    mapped_by_source: Mapping[str, str],
) -> ReportedAccountsView:
    """`SYN-R14`, `R19`, `R45`: the rows, the counts, and the two marks the screen shows."""
    return ReportedAccountsView(
        connection=connection,
        accounts=tuple(
            ReportedAccountView(
                account=one,
                duplicate_of_connection_id=mapping_of(one, mapped_by_source=mapped_by_source),
                no_longer_reported=is_no_longer_reported(
                    one, last_successful_sync_at=connection.last_successful_sync_at
                ),
            )
            for one in accounts
        ),
        counts=summarize(accounts, mapped_by_source=mapped_by_source),
        last_reported_at=last_word_of(accounts),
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
            return a_view(
                connection,
                await repositories.reported.all_for(connection.id),
                mapped_by_source=await repositories.reported.mappings_by_source_account(
                    viewer.household_id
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
        name: str,
        type: str,
        visibility: str = THE_DEFAULT_VISIBILITY,
        owner_member_id: str | None = None,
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
            require_no_duplicate(
                account,
                mapped_by_source=await repositories.reported.mappings_by_source_account(
                    viewer.household_id
                ),
            )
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
