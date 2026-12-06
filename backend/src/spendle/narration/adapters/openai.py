"""The model provider client: one OpenAI-style chat completion, over `httpx` (`LLM-R06`, `LLM-R11`).

`LLM-R11` is why this file is not a provider's own SDK: the request is made with the HTTP client the
project already has, and what is here is the protocol as it is written down — a `POST` to
`<base URL>/chat/completions` carrying the model and the two messages, and the reply's text, model
and token counts read back out of the answer. The same client therefore reaches a public service and
a local server, because `LLM-R06` names a protocol rather than a service.

`LLM-R09` is why the retry is here rather than in a use case: a call has a deadline of thirty
seconds and is retried at most once, and both numbers are this file's own constants (`D32`),
because they are about one call rather than about the household. What is retried is the failure
that could answer differently — a provider that did not answer, and a `5xx` — and never a refusal
or a body that cannot be read: the same request with the same key would be refused the same way.

**The key travels in the header and nowhere else** (`LLM-R08`, `LLM-R11`): it is a constructor
argument, it is put in `Authorization` when there is one, and it is written into no message and no
log. A local server needs none, so an empty key sends no header at all.

The base URL is the configured address of `LLM-R03`, which usually ends in `/v1`; the path below is
appended to it, so `https://api.example.com/v1` and `http://192.168.1.50:11434/v1` are the two ends
of what `LLM-S06` accepts.
"""

from __future__ import annotations

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from spendle.narration.application.ports import Database, NarrationProvider
from spendle.narration.domain.errors import (
    ProviderAnswerUnreadable,
    ProviderRefused,
    ProviderUnreachable,
)
from spendle.narration.domain.exchange import NarrationAnswer, NarrationRequest
from spendle.narration.domain.settings import NarrationSettings

#: `LLM-R09` with `D32`: the deadline of one call, in seconds, and the single retry beside it. Both
#: are this client's own rather than a household's setting, because both are about one call: a
#: provider that has not answered in thirty seconds is a provider that is not answering, and one
#: second attempt is the whole of what `LLM-R09` allows.
DEADLINE_SECONDS = 30.0
RETRIES = 1
#: `LLM-R06`: the path an OpenAI-style completion is at, appended to the configured base URL.
COMPLETIONS_PATH = "chat/completions"
SERVER_ERROR = 500


class OpenAiCompatibleProvider:
    """`LLM-R06`, `LLM-R09`: one `POST` per attempt, and nothing else."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str = "",
        deadline: float = DEADLINE_SECONDS,
        retries: int = RETRIES,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._api_key = api_key
        self._deadline = deadline
        self._retries = retries

    async def complete(self, request: NarrationRequest) -> NarrationAnswer:
        """`LLM-R09`: the answer, or the failure the last attempt came to.

        The loop is the retry: the one failure that could answer differently is tried again, up to
        the number this client holds, and the ones that could not are raised where they are met.
        """
        attempt = 0
        while True:
            try:
                return await self._ask(request)
            except ProviderUnreachable:
                if attempt >= self._retries:
                    raise
                attempt += 1

    async def _ask(self, request: NarrationRequest) -> NarrationAnswer:
        """One attempt, with everything that can go wrong on the wire translated.

        A client per call, because a narration is asked for now and then rather than in a loop: a
        pooled connection kept open for the rest of the day would be a socket held for nothing. A
        redirect is not followed, so a base URL that answers with one is a refusal rather than a
        second address this client was never configured with.
        """
        try:
            async with httpx.AsyncClient(timeout=self._deadline, follow_redirects=False) as client:
                answer = await client.post(
                    f"{self._base_url}/{COMPLETIONS_PATH}",
                    json={
                        "model": self._model,
                        "messages": [
                            {"role": "system", "content": request.instruction},
                            {"role": "user", "content": request.payload},
                        ],
                        "stream": False,
                    },
                    headers=self._headers(),
                )
        except httpx.TransportError as failure:
            raise ProviderUnreachable(str(failure)) from failure
        if answer.status_code >= SERVER_ERROR:
            raise ProviderUnreachable(f"it answered {answer.status_code}")
        if not answer.is_success:
            raise ProviderRefused(answer.status_code)
        return _answer(answer, model_asked_for=self._model)

    def _headers(self) -> dict[str, str]:
        """`LLM-R08`: the key in the one header it belongs in, and no header when there is none."""
        if not self._api_key:
            return {}
        return {"Authorization": f"Bearer {self._api_key}"}


class OpenAiClients:
    """`LLM-R06`, `LLM-R08`: the client for a household's stored settings, built when it is called.

    The key never reaches a use case: it is read here, from the settings repository, and handed to
    the client's constructor, which is the only thing that ever holds it (`SYN-R11`, `LLM-R08`). The
    address, the model and the key are read per call rather than once at startup, because an Owner
    can change any of them between two narrations (`LLM-R03`) and a client built at boot would keep
    calling the address they left.

    The deadline and the retry count are this object's own, handed in by the composition root, so
    the one place they can be a fraction of a second is a test that has to meet a deadline (`D32`).
    """

    def __init__(
        self,
        *,
        database: Database,
        deadline: float = DEADLINE_SECONDS,
        retries: int = RETRIES,
    ) -> None:
        self._database = database
        self._deadline = deadline
        self._retries = retries

    async def for_the(self, settings: NarrationSettings) -> NarrationProvider:
        """`LLM-R06`, `LLM-R08`: a client for this address and model, with the key it has stored."""
        async with self._database.repositories() as repositories:
            key = await repositories.settings.key_for(settings.household_id)
        return OpenAiCompatibleProvider(
            base_url=settings.base_url,
            model=settings.model,
            api_key=key or "",
            deadline=self._deadline,
            retries=self._retries,
        )


class _Message(BaseModel):
    """The assistant's own message, which is where the narration is (`LLM-R21`)."""

    model_config = ConfigDict(extra="ignore")

    content: str = ""


class _Choice(BaseModel):
    """One choice of the answer. A completion this application can read holds at least one."""

    model_config = ConfigDict(extra="ignore")

    message: _Message


class _Usage(BaseModel):
    """`LLM-R24`: what the call cost, as the provider reports it."""

    model_config = ConfigDict(extra="ignore")

    prompt_tokens: int = 0
    completion_tokens: int = 0


class _Completion(BaseModel):
    """A whole chat completion, of which this application reads four facts.

    `choices` has no default, which is the rule `SYN-R43` makes for an Account Set's accounts list:
    an answer with no choices in it is not an answer at all, so it is refused here rather than read
    as a narration of no text. The other two may be absent, because a provider that names no model
    and reports no usage is still a provider that answered.
    """

    model_config = ConfigDict(extra="ignore")

    choices: list[_Choice]
    model: str = ""
    usage: _Usage | None = None


def _answer(response: httpx.Response, *, model_asked_for: str) -> NarrationAnswer:
    """`LLM-R22`, `LLM-R27`: the body read as an answer, or a refusal to read it at all."""
    try:
        parsed = _Completion.model_validate_json(response.content)
    except ValidationError as failure:
        raise ProviderAnswerUnreadable("it is not a chat completion") from failure
    if not parsed.choices:
        raise ProviderAnswerUnreadable("it holds no choice")
    # `LLM-R22`: the answer names the model that wrote it, and a provider that names none is read as
    # the one that was asked for, so a narration always has a model to be shown with.
    usage = parsed.usage
    return NarrationAnswer(
        text=parsed.choices[0].message.content,
        model=parsed.model or model_asked_for,
        prompt_tokens=None if usage is None else usage.prompt_tokens,
        completion_tokens=None if usage is None else usage.completion_tokens,
    )
