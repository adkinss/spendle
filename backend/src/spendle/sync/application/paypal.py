"""Making a PayPal connection, its two ways and its credential (`PPL-R01`, `R02`, `R04`, `R07`).

Three acts, and each is the one thing its page draws. **By sync** (`PPL-R01`'s first way) is a
pasted client ID and secret: the household's room is read first (`SYN-R06`), PayPal is asked once to
prove the two values (`PPL-R02`), and only then is the connection written — so a refusal leaves the
table exactly as it was. **By file** (`PPL-R01`'s second way) is a name alone: no request is made,
now or ever, and the one account the connection reports is written with it (`PPL-R04`). **A new
client ID and secret** (`PPL-R07`) is the same check for a connection that already exists, and it is
the only thing that ends `NEEDS_REATTACH`.

**The connection is left unchecked.** `PPL-R02` says a connection made stays unchecked until its
first read succeeds, and the check is a token request rather than a read — so what is written here
has no attempt at all (`last_attempt_at` is NULL) and the validation call of `SYN-R08` is what
follows. That is the whole reason the check is not the read: `PPL-R08` asks for a window and a set
of balances, and none of that is what proves a credential works.

**The way is not a parameter of the form.** Each act writes its own way, and the one that takes a
credential is the one that reads by sync, so a connection by file cannot be given a credential by a
request that fills in the wrong form.
"""

from __future__ import annotations

import logging
from dataclasses import replace

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import Database, PayPal
from spendle.sync.domain.connections import (
    Connection,
    check_name,
    new_connection,
    require_an_owner,
    require_room_for_another,
)
from spendle.sync.domain.errors import (
    ConnectionNotFound,
    FileConnectionHoldsNoCredential,
    PayPalRefusedTheCredential,
    ProviderRefused,
)
from spendle.sync.domain.paypal import (
    DEFAULT_PAYPAL_NAME,
    PayPalCredential,
    the_account_a_file_connection_reports,
)
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import AttemptOutcome, ConnectionState
from spendle.sync.domain.ways import Way

#: `SYN-R11`, `OPS-R37`: the logger these acts write their one line to, named once so a test can
#: read it back rather than guess it. The line names the connection and its way, and never a value
#: of the credential (`PPL-R05`).
PAYPAL_CREDENTIAL_LOGGER = "spendle.sync.application.paypal"

#: `SYN-R53`: the service every act here makes a connection of.
PAYPAL = Service.PAYPAL

logger = logging.getLogger(PAYPAL_CREDENTIAL_LOGGER)


def the_name(name: str | None) -> str:
    """`PPL-R02`, `PPL-R04`: the name the form gave, or the word PayPal when it gave none.

    The approved page says the field is optional and that Spendle uses the name *PayPal* when it is
    left empty (`docs/mocks/phase-23-paypal/add-paypal.html`), which is `SYN-R07`'s own rule applied
    to the fallback: a name that is nothing but spaces is a name the form left empty.
    """
    given = (name or "").strip()
    return check_name(given or DEFAULT_PAYPAL_NAME)


async def check_the_credential(paypal: PayPal, credential: PayPalCredential) -> None:
    """`PPL-R02`, `PPL-R07`: one token request, and PayPal's refusal in this area's own words.

    Every other way the call can fail — a PayPal that does not answer, an answer that cannot be
    read, a base address the rule refuses — is left as it is, because each is its own failure with
    its own sentence and none of them is the household's mistake. What is turned into this area's
    refusal is the one that *is* about the two values: PayPal would not accept them.
    """
    try:
        await paypal.check_credential(credential)
    except ProviderRefused as refused:
        raise PayPalRefusedTheCredential() from refused


def _a_line_for(connection: Connection) -> None:
    """`SYN-R11`, `OPS-R37`: one line for the one act, and no value of the credential in it."""
    logger.info(
        "made a PayPal connection",
        extra={
            "fields": {
                "connection_id": connection.id,
                "service": connection.service.value,
                "way": connection.way.value,
            }
        },
    )


class AddPayPalConnection:
    """`PPL-R01`, `PPL-R02`, `SYN-R06`: a connection by sync, from a client ID and a secret."""

    def __init__(self, *, database: Database, paypal: PayPal, clock: Clock) -> None:
        self._database = database
        self._paypal = paypal
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, client_id: str, secret: str, name: str | None = None
    ) -> Connection:
        """The connection the check made, or the refusal of a viewer, a room or the two values."""
        require_an_owner(viewer)
        now = self._clock.now()
        connection_name = the_name(name)
        # `SYN-R06`: the room is read before PayPal is called at all, so a household at its number
        # of PayPal connections asks nothing and stores nothing.
        async with self._database.repositories() as repositories:
            require_room_for_another(
                await repositories.connections.count_live(viewer.household_id, service=PAYPAL),
                service=PAYPAL,
            )

        credential = PayPalCredential(client_id=client_id.strip(), secret=secret.strip())
        await check_the_credential(self._paypal, credential)

        connection = new_connection(
            id=new_id(self._clock),
            household_id=viewer.household_id,
            name=connection_name,
            service=PAYPAL,
            way=Way.SYNC,
            created_by_member_id=viewer.member_id,
            now=now,
        )
        async with self._database.repositories() as repositories:
            await repositories.connections.add(connection, access_url=credential.as_text())
        _a_line_for(connection)
        return connection


class AddPayPalFileConnection:
    """`PPL-R01`, `PPL-R04`, `SYN-R06`: a PayPal connection by file, from a name alone."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, name: str | None = None) -> Connection:
        """The connection and the one account it reports, or the refusal of a viewer or a room."""
        require_an_owner(viewer)
        now = self._clock.now()
        connection = new_connection(
            id=new_id(self._clock),
            household_id=viewer.household_id,
            name=the_name(name),
            service=PAYPAL,
            way=Way.FILE,
            created_by_member_id=viewer.member_id,
            now=now,
        )
        async with self._database.repositories() as repositories:
            require_room_for_another(
                await repositories.connections.count_live(viewer.household_id, service=PAYPAL),
                service=PAYPAL,
            )
            # `SYN-R58`: no credential, so the column is NULL and the row's own check agrees.
            await repositories.connections.add(connection, access_url=None)
            # `PPL-R04`: the one account the connection reports is written in the same transaction
            # as the connection, so a connection by file is never one with nothing to map.
            await repositories.reported.record(
                connection.id,
                accounts=[
                    the_account_a_file_connection_reports(
                        id=new_id(self._clock), connection_id=connection.id, at=now
                    )
                ],
            )
        _a_line_for(connection)
        return connection


class ReplacePayPalCredential:
    """`PPL-R07`, `SYN-R33`: a new client ID and secret for a connection by sync, checked once."""

    def __init__(self, *, database: Database, paypal: PayPal, clock: Clock) -> None:
        self._database = database
        self._paypal = paypal
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, connection_id: str, client_id: str, secret: str
    ) -> Connection:
        """The connection back to `ACTIVE`, or the refusal of a viewer, a connection or a value."""
        require_an_owner(viewer)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            # The route names the PayPal credential of a PayPal connection, so a connection of
            # another service has no such credential at all and is refused as absent (`IDN-R49`);
            # a PayPal connection that reads files has none either (`SYN-R58`).
            if connection.service is not PAYPAL:
                raise ConnectionNotFound()
            if not connection.reads_by_sync:
                raise FileConnectionHoldsNoCredential()

        credential = PayPalCredential(client_id=client_id.strip(), secret=secret.strip())
        await check_the_credential(self._paypal, credential)

        async with self._database.repositories() as repositories:
            # `SYN-R33`: the credential is replaced and the state set in one statement, so the two
            # cannot become one without the other. `PPL-R07`: nothing else about the connection
            # moves, and its accounts and their history are not touched at all.
            await repositories.connections.reattach(
                connection.id, access_url=credential.as_text(), at=now
            )
        logger.info(
            "replaced a PayPal credential",
            extra={"fields": {"connection_id": connection.id, "service": PAYPAL.value}},
        )
        return replace(
            connection,
            state=ConnectionState.ACTIVE,
            last_attempt_at=now,
            last_attempt_outcome=AttemptOutcome.SUCCEEDED,
        )
