"""Ids: version 7 UUIDs, minted from the application's clock.

An id carries the instant it was made, so rows sort by creation without a second column, and the
clock is the seam that makes that instant a test can pin (`SPD-R05`, `FCT-R03`).
"""

from __future__ import annotations

import secrets
import uuid

from spendle.shared.domain.clock import Clock

_MILLISECOND_LIMIT = 1 << 48


def new_id(clock: Clock) -> str:
    """A version 7 UUID: 48 bits of the clock's milliseconds, then randomness."""
    millis = int(clock.now().timestamp() * 1000)
    if not 0 <= millis < _MILLISECOND_LIMIT:
        raise ValueError(f"the clock is outside the range a v7 id can carry: {millis}")
    number = (
        (millis << 80)
        | (7 << 76)
        | (secrets.randbits(12) << 64)
        | (0b10 << 62)
        | secrets.randbits(62)
    )
    return str(uuid.UUID(int=number))
