"""What feeds an account, for the page that names it: `SYN-R62`, `SYN-R63`.

The accounts area cannot import this one, and the connections read is an Owner's (`SYN-R01`), so the
answer to *which connection feeds this account* is given here, to any active member who may read the
account. It holds the two connections' names and service words and one date and one count; it holds
no credential, no cursor, no Item id and no account number (`SYN-R11`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.ports import Database, Repositories
from spendle.sync.domain.errors import ExistingAccountNotFound
from spendle.sync.domain.feeds import the_feed_of


@dataclass(frozen=True)
class ConnectionNamed:
    """`SYN-R63`: a connection as the account's page names it."""

    connection_id: str
    connection_name: str
    service: str


@dataclass(frozen=True)
class AccountFeed:
    """`SYN-R63`: the connection that feeds an account, and what a move left behind."""

    connection: ConnectionNamed
    switch_over_date: date | None
    switched_from: ConnectionNamed | None
    skipped_before_the_switch: int


async def _named(
    repositories: Repositories, *, viewer: Viewer, connection_id: str
) -> ConnectionNamed | None:
    """A connection by the name it has, which a removed connection keeps (`SYN-R13`)."""
    found = await repositories.connections.find_by_id(
        connection_id, household_id=viewer.household_id
    )
    if found is None:
        return None
    return ConnectionNamed(
        connection_id=found.id, connection_name=found.name, service=found.service.value
    )


class ReadTheFeedOfAnAccount:
    """`SYN-R63`: what feeds one account, or nothing, for a member who may read the account."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, account_id: str) -> AccountFeed | None:
        """An account that is not there and one the member may not read are one refusal
        (`ACC-R11`); an account nothing feeds answers nothing.
        """
        try:
            UUID(account_id)
        except ValueError:
            raise ExistingAccountNotFound() from None
        async with self._database.repositories() as repositories:
            if not await repositories.linked.feedable([account_id], viewer=viewer):
                raise ExistingAccountNotFound()
            fed = the_feed_of(
                account_id, await repositories.reported.mapped_in(viewer.household_id)
            )
            if fed is None:
                return None
            feeding = await _named(repositories, viewer=viewer, connection_id=fed.connection_id)
            if feeding is None:
                return None
            before = (
                None
                if fed.switched_from_connection_id is None
                else await _named(
                    repositories, viewer=viewer, connection_id=fed.switched_from_connection_id
                )
            )
            return AccountFeed(
                connection=feeding,
                switch_over_date=fed.switch_over_date,
                switched_from=before,
                skipped_before_the_switch=await repositories.runs.skipped_before_the_switch(
                    fed.connection_id
                ),
            )
