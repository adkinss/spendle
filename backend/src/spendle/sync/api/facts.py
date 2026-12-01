"""What a response says about a connection (`SYN-R07`, `SYN-R11`, `SYN-R30`).

Two things, and neither is the credential: the facts of `SYN-R07` — the name, the state, the times —
and the state's own sentence, which `SYN-R30` asks for in words and `SYN-R31` asks to be the thing a
screen shows rather than a colour. A response names which bank answered and holds no part of the
secret — not the Access URL, not its password, not the token that was pasted (`SYN-R11`, `SPD-R30`).
The shape is `accounts/api/facts.py`'s: the thing the act made, under the name of the thing.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from spendle.sync.application.claim import Claim
from spendle.sync.domain.connections import Connection
from spendle.sync.domain.states import MEANING


class ConnectionFacts(BaseModel):
    """`SYN-R07`, `SYN-R30`: one connection's facts, with the state said in words.

    `state_text` is `SYN-R30`'s meaning rather than a second copy of it: the screen prints this
    string, and `SYN-R31`'s "text and not colour alone" is satisfied by its being here at all. Every
    instant is text, as `accounts/api/facts.py` renders one (`SPD-R05`), so a response is JSON
    without a serialiser being told about `datetime`.
    """

    id: str
    name: str
    state: str
    state_text: str
    created_at: str
    last_successful_sync_at: str | None
    last_attempt_at: str | None
    last_attempt_outcome: str | None


class ClaimFacts(BaseModel):
    """`SYN-R04`, `SYN-R11`: the claim address as it may be written down, and what it made."""

    claim_address: str
    connection: ConnectionFacts


class MadeClaimFacts(BaseModel):
    """`SYN-R04`: the answer to a claim, which is what that claim came to."""

    claim: ClaimFacts


class MadeConnectionFacts(BaseModel):
    """`SYN-R07`: the answer to an act on one connection, which is that connection."""

    connection: ConnectionFacts


class ConnectionsFacts(BaseModel):
    """`SYN-R07`: the household's connections, as a list."""

    connections: list[ConnectionFacts]


def connection_facts(connection: Connection) -> ConnectionFacts:
    """One connection, as a response carries it."""
    return ConnectionFacts(
        id=connection.id,
        name=connection.name,
        state=connection.state.value,
        state_text=MEANING[connection.state],
        created_at=connection.created_at.isoformat(),
        last_successful_sync_at=_instant(connection.last_successful_sync_at),
        last_attempt_at=_instant(connection.last_attempt_at),
        last_attempt_outcome=(
            None
            if connection.last_attempt_outcome is None
            else connection.last_attempt_outcome.value
        ),
    )


def claim_facts(claim: Claim) -> ClaimFacts:
    """One claim, as a response carries it."""
    return ClaimFacts(
        claim_address=claim.claim_address, connection=connection_facts(claim.connection)
    )


def _instant(value: datetime | None) -> str | None:
    """An instant as the client reads it, or nothing when there is none (`SYN-R07`)."""
    return None if value is None else value.isoformat()
