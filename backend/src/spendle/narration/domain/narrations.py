"""One narration, and the window a stored one is reused in: `LLM-R18`, `LLM-R22`, `LLM-R24` (10.4).

`LLM-R17` makes a narration the description of one member's figures, so a narration is read with the
member it was made for and the instant it was made; `LLM-R22` makes those two things what a reader
is shown, so a reader can judge how current it is; and `LLM-R18` makes a stored answer reusable for
twenty-four hours, which is the one number this module holds.

**A discarded narration is a `Narration` with no text.** `LLM-R19` throws the answer away whole, so
what is left is the fact of it and the reason (`LLM-R20`) — one record with `text` as nothing,
rather than a second kind of thing for a screen and a store to learn.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from spendle.narration.domain.calls import CallOutcome

#: `LLM-R18`: how long a stored answer is reused rather than asked for again. One number, here, so
#: the read that looks for a stored answer and the write that stores one cannot disagree about it.
REUSE_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class Narration:
    """`LLM-R22`, `LLM-R24`: what one narration is, whether it is shown or only recorded."""

    #: `LLM-R21`: the narration itself, or nothing when it was discarded whole (`LLM-R19`).
    text: str | None
    #: `LLM-R22`: the model that wrote it, which is what a reader judges it by.
    model: str
    #: `LLM-R22`: when it was made, which a reuse keeps rather than moving (`LLM-R18`).
    made_at: datetime
    #: `LLM-R24`: a fingerprint of the body it was built from, and never the body itself.
    payload_fingerprint: str
    #: `LLM-R24`: what the call cost, or nothing when the provider reported no usage at all.
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    #: `LLM-R19`, `LLM-R24`: what the call came to, and the sentence a discard or a failure came to.
    outcome: CallOutcome = CallOutcome.SUCCEEDED
    reason: str | None = None
