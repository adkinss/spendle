"""The three words a call's outcome may be (`LLM-R24`, `LLM-R25`).

`LLM-R24` records each call with its outcome, and `LLM-R25` says a discarded narration is recorded
as `DISCARDED` with the reason it was thrown away for. The approved `calls.html` draws the three a
row may hold: succeeded, discarded and failed.

**Failed is every way a call comes to nothing**, whether the provider did not answer within the
deadline (`LLM-R09`), refused with a status this client does not accept, or answered a body that
cannot be read — because what a member reads the record for is that it failed and why, and the
sentence beside the word is the reason. That sentence is `reason`, which is what a discarded row
carries too.
"""

from __future__ import annotations

from enum import StrEnum


class CallOutcome(StrEnum):
    """`LLM-R24`: what one call came to, in the three words the record holds."""

    #: `LLM-R22`: the provider answered, and the narration may be shown.
    SUCCEEDED = "SUCCEEDED"
    #: `LLM-R19`, `LLM-R20`, `LLM-R25`: the answer named a figure of its own and was thrown away.
    DISCARDED = "DISCARDED"
    #: `LLM-R09`: no narration came back at all, and `reason` says what happened.
    FAILED = "FAILED"
