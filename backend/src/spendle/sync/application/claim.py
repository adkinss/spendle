"""Claiming a setup token: the token, the address, the one `POST`, and the connection it makes.

`SYN-R01` to `SYN-R07` live here (`PLAN.md` slices 3.2, 3.3 and 3.4). One use case: it checks who is
asking (`SYN-R01`), reads the address the pasted token names (`SYN-R02`), asks the bank to claim it
(`SYN-R04`), encrypts what came back and stores the connection it becomes (`SYN-R09`), and answers
with what a response may say about it (`SYN-R11`). The port does the talking and this does the
deciding, so the `403` of `SYN-R04` becomes the sentence the spec asks for.

**What changed in slice 3.4.** Slice 3.2 read the Access URL and dropped it, because the key that
encrypts it (3.3) and the table that holds it (3.4) did not exist yet. This slice is where they
meet: the claim now leaves a connection behind, its credential encrypted by the repository
(`spendle.sync.adapters.connections`), which is the only thing in the application that ever holds
one. Nothing else about the act moved — it is still exactly one `POST` to the claim address
(`SYN-S09`) and nothing else, which is why the validation call of `SYN-R08` is its own act
(`spendle.sync.application.connections`).

**One log line, and it is redacted.** The act writes a line of its own, because a claim is the one
thing this area does that changes what the instance can reach, and because `SYN-R11` governs log
lines as much as responses. The address in it goes through `redacted`, so what a reader sees is the
host and the port: the token in the path of the claim address is the credential, and the path is not
written.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import BankProvider, Database
from spendle.sync.domain.addresses import redacted
from spendle.sync.domain.connections import (
    Connection,
    new_connection,
    require_an_owner,
    require_room_for_another,
)
from spendle.sync.domain.errors import ProviderRefused, SetupTokenRefused
from spendle.sync.domain.services import Service
from spendle.sync.domain.setup_tokens import claim_address_of
from spendle.sync.domain.states import ConnectionState
from spendle.sync.domain.ways import Way

#: `SYN-R04`: the one status that is about the token rather than about the call that carried it.
ALREADY_CLAIMED = 403
#: `SYN-R53`: the service a claim makes a connection of. The SimpleFIN claim is the only one this
#: version has, and a later specification adds its own — with its own page (`SYN-R55`) and its own
#: way of being read — rather than changing this one.
CLAIMED_SERVICE = Service.SIMPLEFIN

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Claim:
    """`SYN-R04`, `SYN-R07`, `SYN-R11`: what one claim came to, as a response may say it."""

    claim_address: str
    connection: Connection


def name_for(address: str, *, given: str | None) -> str:
    """`SYN-R07`: a new connection's name, from the form or from the address the token named.

    The spec says a connection has a name and never says where it comes from. The form the approved
    mock draws has only the token field, so a name a member typed wins when there is one and the
    host `SYN-R11` allows to be written is the fallback; the bank's own institution name arrives
    with a successful read, which is slice 3.6's.
    """
    if given is not None:
        return given
    return redacted(address) or "A bank connection"


class ClaimConnection:
    """`SYN-S06`, `S07`, `S09`, `SYN-R01` to `R07`: one Owner, one pasted token, one connection.

    Three things happen in order and nothing else does. The role is asked first (`SYN-R01`), then
    the household's count (`SYN-R06`), and only then is the claim sent — so a sixth connection, or a
    request from a Member, reaches nowhere. What the claim answers is encrypted and stored, and the
    one credential this application holds is never read into a response (`SYN-R11`).
    """

    def __init__(self, *, database: Database, provider: BankProvider, clock: Clock) -> None:
        self._database = database
        self._provider = provider
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        setup_token: str,
        connection_id: str | None = None,
        name: str | None = None,
    ) -> Claim:
        """The claim, or the refusal that says what is wrong with the token or the household.

        With a `connection_id` this is `SYN-R33`'s other half: a new setup token, claimed
        successfully, puts an existing connection back to `ACTIVE` with a fresh credential. Without
        one it is `SYN-R08`'s add, and `SYN-R06`'s limit applies.
        """
        require_an_owner(viewer)
        address = claim_address_of(setup_token)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            attached = None
            if connection_id is None:
                require_room_for_another(
                    await repositories.connections.count_live(
                        viewer.household_id, service=CLAIMED_SERVICE
                    ),
                    service=CLAIMED_SERVICE,
                )
            else:
                attached = await readable_connection(
                    repositories, viewer=viewer, connection_id=connection_id
                )

        # `SYN-R04`: exactly one `POST`, and the answer is the Access URL. Nothing is written until
        # it has answered, so a refused claim leaves the table exactly as it was.
        access_url = await self._claim(address)
        redacted_address = redacted(address)

        async with self._database.repositories() as repositories:
            if attached is None:
                connection = new_connection(
                    id=new_id(self._clock),
                    household_id=viewer.household_id,
                    name=name_for(address, given=name),
                    service=CLAIMED_SERVICE,
                    # `SYN-R58`: the SimpleFIN claim is the one act here, and it reads by sync.
                    # Every connection the household held before the way was recorded does too.
                    way=Way.SYNC,
                    created_by_member_id=viewer.member_id,
                    now=now,
                )
                await repositories.connections.add(connection, access_url=access_url)
            else:
                await repositories.connections.reattach(attached.id, access_url=access_url, at=now)
                connection = replace(attached, state=ConnectionState.ACTIVE)

        # `SYN-R11`: one line for the one act, and the only address in it is the host and the port.
        logger.info("claimed a connection", extra={"fields": {"claim_address": redacted_address}})
        return Claim(claim_address=redacted_address, connection=connection)

    async def _claim(self, address: str) -> str:
        """`SYN-R04`: the one `POST`, with the `403` reported in the spec's own words."""
        try:
            return await self._provider.claim(address)
        except ProviderRefused as refused:
            if refused.status != ALREADY_CLAIMED:
                raise
            raise SetupTokenRefused() from refused
