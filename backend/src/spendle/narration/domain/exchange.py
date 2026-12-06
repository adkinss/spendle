"""One exchange with the provider: the request that goes out and the answer that comes back.

`LLM-R12` and `LLM-R16` make the request two pieces of text — the instruction the provider is
given and the payload it is asked about — and `LLM-R22` and `LLM-R24` make the answer four facts:
the narration, the model that wrote it, and its two token counts. Those are the whole of what
crosses the port, so no use case names a JSON key, a header or a status code, and the provider's
own vocabulary stays in the adapter.

The token counts are optional because a provider is allowed to report none: a local server often
does not. `None` is therefore "not reported" rather than "none used", a distinction the call record
of `LLM-R24` has to be able to make.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NarrationRequest:
    """`LLM-R12`, `LLM-R16`: the instruction and the payload, which are one request together."""

    #: `LLM-R16`: the requirements text sent to the provider, which tells it to use no figure other
    #: than those in the payload.
    instruction: str
    #: `LLM-R12`, `LLM-R15`: the exact JSON body, built from summary figures and reproducible.
    payload: str


@dataclass(frozen=True)
class NarrationAnswer:
    """`LLM-R22`, `LLM-R24`: what one call came back with."""

    #: `LLM-R21`: the narration itself, as the provider wrote it and unjudged by this area.
    text: str
    #: `LLM-R22`: the model that wrote it, so a reader can judge how current it is.
    model: str
    #: `LLM-R24`: what the call cost, or nothing when the provider reported no usage.
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
