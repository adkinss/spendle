"""What a response says about a claim (`SYN-R04`, `SYN-R11`).

One fact, and it is the address the claim was made to, redacted: a response names which bank
answered and holds no part of the credential — not the Access URL, not its password, not the token
that was pasted (`SYN-R11`, `SPD-R30`). The shape is `accounts/api/facts.py`'s: the thing the act
made, under the name of the thing.
"""

from __future__ import annotations

from pydantic import BaseModel

from spendle.sync.application.claim import Claim


class ClaimFacts(BaseModel):
    """`SYN-R11`: the claim address as it may be written down — its host and port only."""

    claim_address: str


class MadeClaimFacts(BaseModel):
    """`SYN-R04`: the answer to a claim, which is what that claim came to."""

    claim: ClaimFacts


def claim_facts(claim: Claim) -> ClaimFacts:
    """One claim, as a response carries it."""
    return ClaimFacts(claim_address=claim.claim_address)
