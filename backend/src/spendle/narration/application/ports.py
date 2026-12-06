"""The port the narration asks a model provider through (`LLM-R06`, `LLM-R09`, `LLM-R11`).

One method, and the client in `adapters/openai.py` is its only implementation: `LLM-R06` names a
protocol rather than a service — any OpenAI-style chat completion endpoint, a public one or a
local server — so this port is what a second protocol would implement, exactly as `BankProvider`
is for the bank (`PLAN.md` §3). What crosses it is the two pieces of text that go out and the four
facts that come back (`narration.domain.exchange`), so a use case names no JSON key, no header, no
status code and no timeout: the deadline, the single retry, and the translation of everything that
can go wrong on the wire are the adapter's (`LLM-R09`, `D32`).

The key is deliberately not a parameter here. It is one of the settings of `LLM-R03`, stored
encrypted (`LLM-R08`), and it reaches the client when the client is built — by the composition root,
from the settings — so no use case ever holds it (`SYN-R11`).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from spendle.narration.domain.exchange import NarrationAnswer, NarrationRequest


@runtime_checkable
class NarrationProvider(Protocol):
    """`LLM-R06`, `LLM-R09`: the model provider, as the application calls it: one completion."""

    async def complete(self, request: NarrationRequest) -> NarrationAnswer:
        """`LLM-R06`: one OpenAI-style call, and the narration it answered with.

        Raises `ProviderUnreachable` when the provider did not answer within the deadline or
        answered a `5xx` — after the single retry `LLM-R09` allows — `ProviderRefused` for a status
        this client does not accept, and `ProviderAnswerUnreadable` when what it answered is not a
        chat completion. The answer's text is passed on as it was written: whether it may be shown
        is `LLM-R19`'s rule, and it is the caller's.
        """
        ...
