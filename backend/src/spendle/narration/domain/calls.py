"""The three words a call's outcome may be (`LLM-R24`, `LLM-R25`), and the record one leaves.

`LLM-R24` records each call with its outcome, and `LLM-R25` says a discarded narration is recorded
as `DISCARDED` with the reason it was thrown away for. The approved `calls.html` draws the three a
row may hold: succeeded, discarded and failed.

**Failed is every way a call comes to nothing**, whether the provider did not answer within the
deadline (`LLM-R09`), refused with a status this client does not accept, or answered a body that
cannot be read — because what a member reads the record for is that it failed and why, and the
sentence beside the word is the reason. That sentence is `reason`, which is what a discarded row
carries too.

**And `NarrationCall` is what the record is**, so the one shape a call is written in is the domain's
rather than a signature of six arguments an adapter has to trust: `LLM-R24` makes the row its time,
its member, the model, the token counts, the outcome and a fingerprint of the payload — and never
the payload itself or the narration, which is why neither is a field here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class CallOutcome(StrEnum):
    """`LLM-R24`: what one call came to, in the three words the record holds."""

    #: `LLM-R22`: the provider answered, and the narration may be shown.
    SUCCEEDED = "SUCCEEDED"
    #: `LLM-R19`, `LLM-R20`, `LLM-R25`: the answer named a figure of its own and was thrown away.
    DISCARDED = "DISCARDED"
    #: `LLM-R09`: no narration came back at all, and `reason` says what happened.
    FAILED = "FAILED"


@dataclass(frozen=True)
class NarrationCall:
    """`LLM-R24`: what one call leaves behind, and what it deliberately does not.

    The member and the household are not here: they are what the record is *scoped* by rather than
    what the call itself came to, so the write is handed them beside this record (`LLM-R17`).
    """

    #: `LLM-R24`: when the call was made, in the household's own clock.
    at: datetime
    #: `LLM-R22`, `LLM-R24`: the model that answered, or the one that was asked when none did.
    model: str
    #: `LLM-R24`: succeeded, discarded or failed (`LLM-R25`).
    outcome: CallOutcome
    #: `LLM-R24`: a fingerprint of the payload, which reproduces it without keeping it.
    payload_fingerprint: str
    #: `LLM-R24`: what the call cost, or nothing when the provider reported no usage at all.
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    #: `LLM-R20`, `LLM-R25`: the sentence a discard or a failure came to. A kept call has none.
    reason: str | None = None
