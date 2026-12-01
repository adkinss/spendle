"""The linked account a mapping makes: `SYN-R15` with `ACC-R01` to `ACC-R05`. The sync area's
mapping creates a Spendle account, and the account is this area's: its rules (`ACC-R02` to
`ACC-R05`), the uniqueness of its name (`ACC-R03`) and its row are all here, behind the
`LinkedAccounts` port the sync area declares. An area talks to its neighbours through ports rather
than through their internals (`PLAN.md` §3), so the port is the sync area's and this writer is
handed to it by the composition root — exactly as `SqlAuditTrail` is handed to two other areas'
databases. Nothing here imports the sync area, and nothing here needs to: what crosses the port is
plain values, and this writer is structurally the port. The transaction is the caller's own, so the
account and the mapping that names it commit together (`SYN-R15`, `SPD-R26`). **The key to `members`
is the migration's.** An area's metadata holds no key into another area's table, so the owning
member is not looked up before it is written: the insert fails the key, and that failure is
translated here into `MemberNotFound` — the same refusal the grants of `ACC-R10` answer an unknown
member with. The name is judged first and by `ACC-R03`'s own rule, so a name an active account
already holds is refused in the domain rather than by the index.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters.accounts import SqlAccounts
from spendle.accounts.domain.accounts import Actor, LinkedSource, new_account
from spendle.accounts.domain.errors import MemberNotFound
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer

#: `SYN-R15`, `ACC-R14`: what a linked account's own opening balance is, before anything reports
#: one. Nothing, deliberately: a linked account's balance arrives with the sync that reports it
#: (`SYN-R39`), so the opening balance is where the first snapshot is measured from rather than a
#: figure anybody typed.
OPENING_BALANCE = Money.from_minor(0)


class SqlLinkedAccounts:
    """The linked accounts a connection feeds, written over the caller's own transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection
        self._accounts = SqlAccounts(connection)

    async def add(
        self,
        *,
        id: str,
        name: str,
        type: str,
        visibility: str,
        owner_member_id: str,
        connection_id: str,
        source_account_id: str,
        at: datetime,
        viewer: Viewer,
    ) -> str:
        """`SYN-R15`, `ACC-R01` to `ACC-R05`: the account a mapping makes, or the refusal of one.
        The two linked columns move together, as `accounts.a_linked_account_carries_both` requires:
        an account a connection feeds carries the connection and the source's own id for it, which
        is what a later sync reads to know where its rows belong (`SYN-R34`).
        """
        made = new_account(
            id=id,
            household_id=viewer.household_id,
            name=name,
            type=type,
            owner_member_id=owner_member_id,
            actor=Actor.of(viewer),
            opening_balance=OPENING_BALANCE,
            now=at,
            active_names=await self._accounts.active_names(viewer.household_id),
            visibility=visibility,
            linked_to=LinkedSource(
                connection_id=connection_id, source_account_id=source_account_id
            ),
        )
        try:
            await self._accounts.add(made)
        except IntegrityError as exc:
            raise MemberNotFound() from exc
        return made.id
