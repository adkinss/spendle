"""The household's Plaid keys, and Link: the token, the exchange, update mode (`PLD-R01` to `R08`).

Three acts, and each is one thing the Plaid page draws. **Entering the keys** (`PLD-R01`) is a
check of exactly one call, and only after it succeeds is a row written, so a refusal leaves the
table exactly as it was; replacing them is the same act, and no connection is read or written by it.
**Reading the keys' facts** (`PLD-R21`) says whether keys are held, how their client ID ends, when
they were checked and by whom, and never the keys. **Asking for a link token** (`PLD-R05`) is the
first step of *Connect a bank*: the household's room is read first (`SYN-R06`, `PLD-R04`), then the
keys, and only then is Plaid asked, so a refusal never reaches Plaid.

**Connecting a bank** (`PLD-R07`) is the other end of Link: the public token is exchanged in one
call, and the connection, its sealed access token and its Item are written in one transaction, so a
refusal leaves the tables as they were. **Reconnecting** (`PLD-R08`) opens Link in update mode and,
when it succeeds, proves the Item with one read and returns the connection to `ACTIVE`, keeping
its token, its cursor and its accounts.

Every act is an Owner's (`SYN-R01`). The link token is returned and kept nowhere: it is in the one
answer of the act that made it, which is the exception the amended `PLD-R02` names, and in no log
line, no audit record and no row.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import datetime

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import ExternalFailure
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import Database, Plaid
from spendle.sync.domain.connections import (
    Connection,
    check_name,
    new_connection,
    require_an_owner,
    require_room_for_another,
)
from spendle.sync.domain.errors import (
    ConnectionNotFound,
    PlaidKeysMissing,
    PlaidKeysRefused,
    PlaidRefused,
)
from spendle.sync.domain.mapping import SourceAccount, new_reported_account
from spendle.sync.domain.plaid import DEFAULT_PLAID_NAME, NO_CURRENCY, PlaidAccount, PlaidKeys
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import ConnectionState
from spendle.sync.domain.ways import Way

#: `SYN-R11`, `OPS-R37`: the logger these acts write their one line to, named once so a test can
#: read it back rather than guess it. The line names the household's act and never a value of the
#: keys.
PLAID_KEYS_LOGGER = "spendle.sync.application.plaid"

#: `SYN-R53`: the service every connection this module makes room for is of.
PLAID = Service.PLAID

logger = logging.getLogger(PLAID_KEYS_LOGGER)


@dataclass(frozen=True)
class KeysFacts:
    """`PLD-R21`: what Spendle holds about the household's keys, and nothing more.

    `held` is the whole answer for a household with none. The rest is the last four characters of
    the client ID, the time of the check and the name of the Owner who made it: the secret and the
    rest of the client ID are not here, so no response can carry them.
    """

    held: bool
    client_id_ends_in: str | None = None
    checked_at: datetime | None = None
    checked_by: str | None = None


async def check_the_keys(plaid: Plaid, keys: PlaidKeys) -> None:
    """`PLD-R01`: one call, and Plaid's refusal of the keys in this area's own words.

    Every other way the call can fail \u2014 a Plaid that does not answer, an answer that cannot be
    read, an address the rule refuses \u2014 is left as it is, because each is its own failure with
    its own sentence and none of them is the household's mistake. What is turned into this area's
    refusal is the one that *is* about the two values: Plaid would not accept them.
    """
    try:
        await plaid.check_keys(keys)
    except PlaidRefused as refused:
        if refused.error_code in KEYS_REFUSED_CODES:
            raise PlaidKeysRefused() from refused
        raise


#: `PLD-R01`, `PLD-R18`: the `error_code`s that mean the two values are wrong. Plaid answers
#: `INVALID_API_KEYS` for a wrong secret and `INVALID_CLIENT_ID` for a wrong client ID, and the
#: household's mistake is the same in both: copy the values again.
KEYS_REFUSED_CODES = frozenset(
    {"INVALID_API_KEYS", "INVALID_CLIENT_ID", "UNAUTHORIZED_ENVIRONMENT"}
)


class EnterPlaidKeys:
    """`PLD-R01`, `PLD-S01`, `PLD-S02`: keys checked once, then stored, replacing any held."""

    def __init__(self, *, database: Database, plaid: Plaid, clock: Clock) -> None:
        self._database = database
        self._plaid = plaid
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, client_id: str, secret: str) -> KeysFacts:
        """The facts of the keys now held, or the refusal of a viewer or of the keys."""
        require_an_owner(viewer)
        keys = PlaidKeys(client_id=client_id.strip(), secret=secret.strip())
        await check_the_keys(self._plaid, keys)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            # `PLD-R01`: one row for the household, replaced in one statement. A connection is
            # not read here and not written, so none changes when the keys do.
            await repositories.plaid_keys.save(
                viewer.household_id, keys=keys, checked_at=now, checked_by=viewer.member_id
            )
            name = await repositories.members.display_name_of(viewer.member_id)
        logger.info("stored the household's Plaid keys", extra={"fields": {"service": PLAID.value}})
        return KeysFacts(
            held=True, client_id_ends_in=keys.ending(), checked_at=now, checked_by=name
        )


class ReadPlaidKeys:
    """`PLD-R21`, `PLD-S25`: what Spendle holds about the keys, and never the keys."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> KeysFacts:
        """The facts of the keys held, or the one fact that none are."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            held = await repositories.plaid_keys.find(viewer.household_id)
            if held is None:
                return KeysFacts(held=False)
            name = await repositories.members.display_name_of(held.checked_by_member_id)
        return KeysFacts(
            held=True,
            client_id_ends_in=held.keys.ending(),
            checked_at=held.checked_at,
            checked_by=name,
        )


class AskForALinkToken:
    """`PLD-R04`, `PLD-R05`, `PLD-S05`: the first step of *Connect a bank*."""

    def __init__(self, *, database: Database, plaid: Plaid) -> None:
        self._database = database
        self._plaid = plaid

    async def __call__(self, *, viewer: Viewer) -> str:
        """One link token, or the refusal of a viewer, of a full service or of missing keys."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            # `SYN-R06`: the room is read first, so a full service never reaches Plaid.
            require_room_for_another(
                await repositories.connections.count_live(viewer.household_id, service=PLAID),
                service=PLAID,
            )
            held = await repositories.plaid_keys.find(viewer.household_id)
        if held is None:
            raise PlaidKeysMissing()
        return await self._plaid.link_token(held.keys, household_id=viewer.household_id)


def _the_name(name: str | None) -> str:
    """`PLD-R07`, `SYN-R07`: the institution's name as Link reported it, or the word *Plaid*.

    Plaid's exchange answers no name, so the page sends the one Link showed the member. A name
    that is nothing but spaces is a name Link did not give, which is the rule `PPL-R02` applies.
    """
    return check_name((name or "").strip() or DEFAULT_PLAID_NAME)


def _a_line_for(connection: Connection, *, act: str) -> None:
    """`SYN-R11`: one line for one act, naming the connection and never a token."""
    logger.info(
        act,
        extra={
            "fields": {
                "connection_id": connection.id,
                "service": connection.service.value,
                "way": connection.way.value,
            }
        },
    )


def _reported_by(
    accounts: tuple[PlaidAccount, ...], *, item_id: str, institution: str
) -> list[SourceAccount]:
    """`PLD-R12`: each account as the first read reports it, with the Item as its `conn_id`.

    A currency Plaid did not name is stored as `XXX`, the ISO code for none, because the column
    may not be blank (`SYN-R14`) and `PLD-R15` keeps such an account from being mapped.
    """
    return [
        SourceAccount(
            source_account_id=one.account_id,
            conn_id=item_id,
            name=one.name,
            currency=one.currency or NO_CURRENCY,
            institution=institution,
            mask=one.mask,
            kind=one.kind,
            subtype=one.subtype,
        )
        for one in accounts
    ]


class ConnectABank:
    """`PLD-R07`, `PLD-S08`: Link's success, exchanged once, and the connection made with it."""

    def __init__(self, *, database: Database, plaid: Plaid, clock: Clock) -> None:
        self._database = database
        self._plaid = plaid
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, public_token: str, institution_name: str | None = None
    ) -> Connection:
        """The connection the exchange made, or the refusal of a viewer, a room, keys or Plaid."""
        require_an_owner(viewer)
        name = _the_name(institution_name)
        async with self._database.repositories() as repositories:
            # `SYN-R06`, `PLD-R04`: the room and the keys are read before Plaid is asked, so a
            # refusal of either never reaches the exchange.
            require_room_for_another(
                await repositories.connections.count_live(viewer.household_id, service=PLAID),
                service=PLAID,
            )
            held = await repositories.plaid_keys.find(viewer.household_id)
        if held is None:
            raise PlaidKeysMissing()

        # `PLD-R07`: one call. A public token Plaid refuses leaves nothing behind, because nothing
        # has been written yet and the Item was never made.
        exchanged = await self._plaid.exchange(held.keys, public_token.strip())
        now = self._clock.now()
        connection = new_connection(
            id=new_id(self._clock),
            household_id=viewer.household_id,
            name=name,
            service=PLAID,
            way=Way.SYNC,
            created_by_member_id=viewer.member_id,
            now=now,
        )
        async with self._database.repositories() as repositories:
            await repositories.connections.add(connection, access_url=exchanged.access_token)
            await repositories.plaid_items.add(connection.id, item_id=exchanged.item_id)

        # `PLD-R07`: the first read lists the accounts. The Item exists at Plaid by now, so a read
        # that fails does not undo the connection: forgetting an Item would leave it counted
        # against Plaid's ten with nothing in Spendle that could remove it. The accounts are
        # listed by the first sync instead (`SYN-R14`).
        try:
            accounts = await self._plaid.accounts(held.keys, exchanged.access_token)
        except ExternalFailure:
            accounts = ()
        if accounts:
            async with self._database.repositories() as repositories:
                await repositories.reported.record(
                    connection.id,
                    accounts=[
                        new_reported_account(
                            id=new_id(self._clock),
                            connection_id=connection.id,
                            source=source,
                            reported_at=now,
                        )
                        for source in _reported_by(
                            accounts, item_id=exchanged.item_id, institution=name
                        )
                    ],
                )
        _a_line_for(connection, act="made a Plaid connection")
        return connection


async def _a_plaid_connection_to_repair(
    database: Database, *, viewer: Viewer, connection_id: str
) -> tuple[Connection, str, PlaidKeys]:
    """`PLD-R08`, `IDN-R49`: the connection, its token and the household's keys, or the refusal.

    A connection of another service holds no Plaid token at all, so it is refused as absent, as
    `ReplacePayPalCredential` refuses a connection that is not PayPal's. A removed connection
    holds no token (`SYN-R12`), which raises `ConnectionIsGone`.
    """
    async with database.repositories() as repositories:
        connection = await readable_connection(
            repositories, viewer=viewer, connection_id=connection_id
        )
        if connection.service is not PLAID:
            raise ConnectionNotFound()
        access_token = await repositories.connections.access_url(connection.id)
        held = await repositories.plaid_keys.find(viewer.household_id)
    if held is None:
        raise PlaidKeysMissing()
    return connection, access_token, held.keys


class AskForAnUpdateLinkToken:
    """`PLD-R08`, `PLD-R05`: the first step of *Reconnect with Plaid*, for the connection's Item."""

    def __init__(self, *, database: Database, plaid: Plaid) -> None:
        self._database = database
        self._plaid = plaid

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> str:
        """One link token in update mode, or the refusal of a viewer, a connection or the keys."""
        require_an_owner(viewer)
        _, access_token, keys = await _a_plaid_connection_to_repair(
            self._database, viewer=viewer, connection_id=connection_id
        )
        return await self._plaid.link_token(
            keys, household_id=viewer.household_id, access_token=access_token
        )


class ReconnectWithPlaid:
    """`PLD-R08`, `PLD-S10`, `SYN-R33`: update mode's success, proved by one read."""

    def __init__(self, *, database: Database, plaid: Plaid, clock: Clock) -> None:
        self._database = database
        self._plaid = plaid
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> Connection:
        """The connection back to `ACTIVE`, or the refusal of a viewer, a connection or Plaid.

        Link's own success says the member signed in; it does not say Plaid now serves the Item.
        So the connection is returned to `ACTIVE` only by a read Plaid answers (`SYN-R33`), and a
        read it refuses leaves the state as it was. Nothing about the token, the cursor or the
        accounts is written: update mode keeps all three (`PLD-R08`).
        """
        require_an_owner(viewer)
        connection, access_token, keys = await _a_plaid_connection_to_repair(
            self._database, viewer=viewer, connection_id=connection_id
        )
        await self._plaid.accounts(keys, access_token)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            await repositories.connections.reactivate(connection.id, at=now)
        _a_line_for(connection, act="reconnected a Plaid connection")
        return replace(connection, state=ConnectionState.ACTIVE, last_attempt_at=now)
