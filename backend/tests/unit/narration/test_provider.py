"""The provider port, the narration client and the local fake (`LLM-S08`, `LLM-S21`).

`LLM-R11` asks two things of this slice: the project's dependency list holds no
provider-specific software library, and a narration is asked for with the HTTP client the project
already has. `LLM-R26` to `LLM-R28` ask for the third: every narration test talks to a local fake
built on the standard library, no test needs an API key, and the fake keeps the request it was
sent so a test can hold the client to what it sent.

Nothing here is doubled. The client is the one the application builds — `httpx`, a real socket, a
real HTTP exchange — and the fake is a real server on a loopback address, which is the arrangement
`tests/unit/sync/test_provider.py` already has with the bank. The tests after `LLM-S08` and
`LLM-S21` are the port's own rules (`LLM-R06`, `LLM-R09`, `LLM-R22`, `LLM-R24`), which the
scenarios of 10.4 will read through a use case.
"""

from __future__ import annotations

import ast
import inspect
import re
import time
import tomllib
from pathlib import Path
from typing import Any

import pytest

from spendle.narration.adapters import openai as openai_adapter
from spendle.narration.adapters.openai import (
    DEADLINE_SECONDS,
    RETRIES,
    OpenAiCompatibleProvider,
)
from spendle.narration.domain.errors import (
    ProviderAnswerUnreadable,
    ProviderRefused,
    ProviderUnreachable,
)
from spendle.narration.domain.exchange import NarrationRequest
from tests.support.llm_fake import FakeModel

#: This file is four levels below the root, so `parents[3]` is the backend project itself.
BACKEND = Path(__file__).resolve().parents[3]
#: `LLM-R11`: the project's own dependency list, which is what the scenario reads.
PYPROJECT = BACKEND / "pyproject.toml"
#: The model the client asks for, which is the one `LLM-S17` names when it reads a narration back.
MODEL = "example-small"
#: `LLM-R26`: a key no service would accept, because no test may need a real one.
TEST_KEY = "not-a-real-key"
#: `LLM-R16`'s instruction and `LLM-R12`'s payload are 10.3's business; what is held here is that
#: the port carries both of them, whatever they are, and that the client puts them where the
#: protocol says they go.
INSTRUCTION = "Use no figure other than those in the payload."
PAYLOAD = (
    '{"month": "2026-11", "category_totals": [{"category": "Groceries", "amount": "-412.55"}]}'
)
#: `LLM-R11`: libraries that would be a second way to talk to a model. None may be a dependency, and
#: none may be imported by the client.
PROVIDER_LIBRARIES = frozenset(
    {
        "anthropic",
        "cohere",
        "google-genai",
        "google-generativeai",
        "groq",
        "llama-cpp-python",
        "litellm",
        "mistralai",
        "ollama",
        "openai",
        "together",
        "transformers",
        "vllm",
    }
)


def client(
    fake: FakeModel, *, key: str = TEST_KEY, deadline: float = 5.0
) -> OpenAiCompatibleProvider:
    """The real client, pointed at the fake: its address comes from the fake and nowhere else."""
    return OpenAiCompatibleProvider(
        base_url=fake.base_url, model=MODEL, api_key=key, deadline=deadline
    )


def a_request() -> NarrationRequest:
    """One request, as 10.3's payload builder will hand it to the port."""
    return NarrationRequest(instruction=INSTRUCTION, payload=PAYLOAD)


def _imports(path: Path) -> set[str]:
    """Every module a file imports by its full dotted name, read from its source.

    Read with `ast` rather than guessed at from the text, so an import under `TYPE_CHECKING` counts:
    it is still a dependency. A relative import is left out, because what this asks is what a file
    reaches for outside itself.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module)
    return names


def _declared_dependencies() -> set[str]:
    """The project's own dependency list, read as the list it is (`LLM-R11`)."""
    declared: dict[str, Any] = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    requirements: list[str] = [
        *declared["project"]["dependencies"],
        *declared["dependency-groups"]["dev"],
    ]
    return {_requirement_name(item) for item in requirements}


def _requirement_name(requirement: str) -> str:
    """The library a requirement names: `httpx==0.28.1` is `httpx` (`PEP 508`)."""
    return re.split(r"[<>=!~;\[\s]", requirement, maxsplit=1)[0].lower()


def test_LLM_S08_the_dependency_list_holds_no_provider_library() -> None:
    """`LLM-R11`: no provider-specific software library is a dependency of this project."""
    declared = _declared_dependencies()
    assert "httpx" in declared, "the HTTP client the project already has is no longer a dependency"
    for library in sorted(PROVIDER_LIBRARIES):
        assert library not in declared, f"the dependency list holds {library}"


def test_LLM_S08_the_request_is_made_with_the_library_already_in_use() -> None:
    """`LLM-R11`: the client asks over `httpx`, and reaches for no library of a provider's own."""
    imported = _imports(Path(openai_adapter.__file__))
    assert "httpx" in imported, "the narration client no longer asks over the project's own client"
    reached_for = sorted({name.split(".")[0] for name in imported} & PROVIDER_LIBRARIES)
    assert reached_for == [], f"the narration client imports {reached_for}"


@pytest.mark.anyio
async def test_LLM_S21_every_narration_test_talks_to_the_local_fake_provider() -> None:
    """`LLM-R26`, `LLM-R27`: the address a narration test calls is the fake's, on a loopback one."""
    with FakeModel() as fake:
        assert fake.base_url.startswith("http://127.0.0.1:"), "the fake is not a local address"
        answer = await client(fake).complete(a_request())
        assert answer.text == FakeModel.REPLY
        assert [request.method for request in fake.requests] == ["POST"]


def test_LLM_S21_no_narration_test_needs_an_api_key() -> None:
    """`LLM-R26`: nothing reads the environment, so no test can come to need a real key.

    The client is handed its facts (`LLM-R03`) rather than reading them, which is what `D31`
    decides: the settings are the database's and reach the client as arguments. A key that no
    service would accept is therefore all a test uses, and the exchange that proves the fake answers
    anyway is the test above.
    """
    imported = _imports(Path(openai_adapter.__file__))
    assert "os" not in imported, "the narration client reads the environment for its settings"
    assert not any(
        name.startswith("spendle.operations.adapters.environment") for name in imported
    ), "the narration client reads the environment's settings instead of being handed them"
    handed = set(inspect.signature(OpenAiCompatibleProvider).parameters)
    assert {"base_url", "model", "api_key"} <= handed, "a setting is not handed to the client"


@pytest.mark.anyio
async def test_LLM_S21_the_fakes_recorded_request_is_available_to_the_test() -> None:
    """`LLM-R28`: the request the fake received is there for a test to read, `LLM-S10` included."""
    with FakeModel() as fake:
        await client(fake).complete(a_request())
        asked = fake.requests[0]
    assert asked.path == "/v1/chat/completions"
    assert asked.body["model"] == MODEL
    assert asked.text, "the raw body is not kept, so a search for a forbidden field cannot be made"


def test_the_deadline_is_thirty_seconds_and_the_call_is_retried_once() -> None:
    """`LLM-R09` with `D32`: the two numbers are this client's own, held rather than assumed."""
    assert DEADLINE_SECONDS == 30.0
    assert RETRIES == 1


def _recorded(fake: FakeModel, count: int) -> bool:
    """Whether the fake has recorded `count` requests, waiting for its handler to be scheduled.

    A request that has reached the server is recorded by a handler thread of its own, and a loaded
    machine may schedule that thread after the client has given up. The wait is bounded, and it is
    about the *record* rather than about the answer: with the retry gone, only one request is ever
    recorded, so this answers False and the claim above is still what fails.
    """
    limit = time.monotonic() + 5.0
    while time.monotonic() < limit and len(fake.requests) < count:
        time.sleep(0.01)
    return len(fake.requests) >= count


@pytest.mark.anyio
async def test_a_provider_that_answers_past_the_deadline_is_a_failure_and_is_retried_once() -> None:
    """`LLM-R09`, `LLM-S07`: the deadline is met, one retry is made, and then the call has failed.

    The deadline here is a fraction of a second and the fake answers just past it (`D32`): what the
    scenario's "31 seconds" means is *just beyond the deadline*, and the 30 seconds themselves are
    held by the test above.

    **The two numbers leave the retry room to arrive.** `httpx.AsyncClient` puts the deadline on the
    connection as well as on the answer, so a tenth of a second is also a tenth of a second for the
    second attempt to connect and be *received* — and under `-n auto`, one worker a core, the fake's
    handler thread can be scheduled later. Half a second against a fake that answers after one is
    still *just past the deadline*, and does leave that room.
    """
    with FakeModel() as fake:
        fake.delay = 1.0
        with pytest.raises(ProviderUnreachable):
            await client(fake, deadline=0.5).complete(a_request())
        assert _recorded(fake, 2), "the call was not retried exactly once"


@pytest.mark.anyio
async def test_a_status_this_client_does_not_accept_is_a_refusal_and_is_not_retried() -> None:
    """`LLM-R09`, `LLM-R27`: a refusal is the provider's answer, so asking again is pointless."""
    with FakeModel() as fake:
        fake.status = 401
        fake.body = FakeModel.REFUSAL_BODY
        with pytest.raises(ProviderRefused) as refused:
            await client(fake).complete(a_request())
        assert "401" in str(refused.value)
        assert len(fake.requests) == 1, "a refusal was tried more than once"


@pytest.mark.anyio
async def test_a_body_that_is_not_a_chat_completion_is_a_failure() -> None:
    """`LLM-R27`: a malformed body is a failure of the call rather than an empty narration."""
    with FakeModel() as fake:
        fake.body = "this is not JSON at all"
        with pytest.raises(ProviderAnswerUnreadable):
            await client(fake).complete(a_request())


@pytest.mark.anyio
async def test_a_completion_with_no_choice_in_it_is_a_failure_too() -> None:
    """`LLM-R27`: "nothing to say" and "not an answer" are two answers, as `SYN-R43` has it."""
    with FakeModel() as fake:
        fake.body = '{"model": "example-small", "choices": []}'
        with pytest.raises(ProviderAnswerUnreadable):
            await client(fake).complete(a_request())


@pytest.mark.anyio
async def test_the_answer_carries_its_text_the_model_that_wrote_it_and_its_tokens() -> None:
    """`LLM-R22`, `LLM-R24`: the facts a narration and its call record are made of."""
    with FakeModel() as fake:
        fake.prompt_tokens = 412
        fake.completion_tokens = 96
        answer = await client(fake).complete(a_request())
    assert answer.text == FakeModel.REPLY
    assert answer.model == MODEL
    assert (answer.prompt_tokens, answer.completion_tokens) == (412, 96)


@pytest.mark.anyio
async def test_an_answer_that_names_no_model_is_read_with_the_one_that_was_asked_for() -> None:
    """`LLM-R22`: a narration always names a model, so one that names none is read as asked."""
    with FakeModel() as fake:
        fake.names_its_model = False
        answer = await client(fake).complete(a_request())
    assert answer.model == MODEL


@pytest.mark.anyio
async def test_a_reply_that_invents_an_amount_comes_back_as_it_was_written() -> None:
    """`LLM-R27`: the fake can invent an amount, and the port passes it on unjudged.

    Judging it is `LLM-R19`'s rule and 10.4's slice: what is held here is that the client neither
    repairs a reply nor refuses one, so the check that discards it has something real to refuse.
    """
    with FakeModel() as fake:
        fake.reply = FakeModel.INVENTED_AMOUNT_REPLY
        answer = await client(fake).complete(a_request())
    assert answer.text == FakeModel.INVENTED_AMOUNT_REPLY


@pytest.mark.anyio
async def test_the_request_carries_the_model_the_instruction_and_the_payload() -> None:
    """`LLM-R06`: one OpenAI-style call, each half of the request where the protocol puts it."""
    with FakeModel() as fake:
        await client(fake).complete(a_request())
        asked = fake.requests[0]
    assert asked.body["messages"] == [
        {"role": "system", "content": INSTRUCTION},
        {"role": "user", "content": PAYLOAD},
    ]
    assert asked.body["stream"] is False


@pytest.mark.anyio
async def test_the_key_is_sent_as_a_bearer_token_and_an_empty_key_sends_no_header() -> None:
    """`LLM-R03`, `LLM-R08`: the key travels in the header and nowhere else, and a local model may
    need none.
    """
    with FakeModel() as fake:
        await client(fake).complete(a_request())
        assert fake.requests[0].headers["authorization"] == f"Bearer {TEST_KEY}"
        assert TEST_KEY not in fake.requests[0].text, "the key was written into the body"
        await client(fake, key="").complete(a_request())
        assert "authorization" not in fake.requests[1].headers
