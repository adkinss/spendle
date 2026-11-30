"""Claiming a setup token: `SYN-R02` to `SYN-R05` (`PLAN.md` slice 3.2, and 3.3's log line).

One use case. It checks who is asking (`SYN-R01`), reads the address the pasted token names
(`SYN-R02`), asks the bank to claim it (`SYN-R04`) and answers with what a response may say about it
(`SYN-R11`). The port does the talking and this does the deciding, so the `403` of `SYN-R04` becomes
the sentence the spec asks for. It is written here rather than in the client, which knows a status
and not a reason.

**The Access URL is read and not kept.** It is the whole secret of a connection (`SYN-R09`); the key
that encrypts it is slice 3.3's and the table that holds it is slice 3.4's, so this slice claims the
token, proves the link works, and writes the credential down nowhere (`SYN-R11`). Nothing else about
the claim is provisional: the rules above are all of `SYN-R01` to `R05`, and slice 3.4 adds the
record this act will leave, not the act itself.

**One log line, and it is redacted.** The act writes a line of its own, because a claim is the one
thing this slice does that changes what the instance can reach, and because `SYN-R11` governs log
lines as much as responses. The address in it goes through `redacted`, so what a reader sees is the
host and the port: the token in the path of the claim address is the credential, and the path is not
written.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.ports import BankProvider
from spendle.sync.domain.addresses import redacted
from spendle.sync.domain.connections import require_an_owner
from spendle.sync.domain.errors import ProviderRefused, SetupTokenRefused
from spendle.sync.domain.setup_tokens import claim_address_of

#: `SYN-R04`: the one status that is about the token rather than about the call that carried it.
ALREADY_CLAIMED = 403

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Claim:
    """`SYN-R11`: what one claim came to, as far as a response is allowed to say it."""

    claim_address: str


class ClaimConnection:
    """`SYN-R01` to `SYN-R05`: one Owner, one pasted token, one `POST`."""

    def __init__(self, *, provider: BankProvider) -> None:
        self._provider = provider

    async def __call__(self, *, viewer: Viewer, setup_token: str) -> Claim:
        """The claim, or the refusal that says what is wrong with the token or with the bank."""
        require_an_owner(viewer)
        address = claim_address_of(setup_token)
        await self._claim(address)
        redacted_address = redacted(address)
        # `SYN-R11`: one line for the one act, and the only address in it is the host and the port.
        logger.info("claimed a connection", extra={"fields": {"claim_address": redacted_address}})
        return Claim(claim_address=redacted_address)

    async def _claim(self, address: str) -> None:
        """`SYN-R04`: the one `POST`, with the `403` reported in the spec's own words.

        The Access URL the answer carries is returned to nobody: the client reads it, checks that it
        is an Access URL, and it is dropped here, because this slice has nowhere to put it and every
        place it could go — a response, a log line — is one `SYN-R11` forbids. Slice 3.4 is where it
        is encrypted and stored.
        """
        try:
            await self._provider.claim(address)
        except ProviderRefused as refused:
            if refused.status != ALREADY_CLAIMED:
                raise
            raise SetupTokenRefused() from refused
