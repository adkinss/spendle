"""The model provider, faked: a real HTTP server on a loopback address, with a knob per answer.

Built on the standard library — `http.server`, `threading`, `json` — with no dependency of its own,
and answering the one request an OpenAI-style completion is (`LLM-R06`): a `POST` to
`/v1/chat/completions` carrying a model and two messages. What comes back is a chat completion
holding the text, the model and the token counts the application reads (`LLM-R22`, `LLM-R24`).

The five answers of `LLM-R27` are here, one knob each:

| Knob | What it does |
|---|---|
| `reply` | the text the model "wrote", which is `REPLY` unless a test says otherwise |
| `reply = INVENTED_AMOUNT_REPLY` | the reply that names an amount no payload holds (`LLM-S15`) |
| `delay` | seconds an answer waits, which is how a deadline is met (`LLM-S07`) |
| `status`, `body` | a refusal (`401` with `REFUSAL_BODY`) and a malformed body (`LLM-R27`) |
| `names_its_model` | whether the answer names the model that wrote it |

Every request it receives is recorded — method, path, headers, and both the parsed and the raw
body — so a test can hold the client to what it sent. `LLM-S21` reads that list to show the
recorded request is there, and `LLM-S10` will search the raw text of it for every field `LLM-R13`
forbids.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

#: `LLM-R06`: the path an OpenAI-style completion is at, which is the only one this fake answers.
COMPLETIONS_PATH = "/v1/chat/completions"
#: The model an answer names, which is the one `LLM-S17` reads a narration back with.
MODEL_NAME = "example-small"
#: The instant an answer is dated with, in the epoch seconds the protocol carries.
CREATED = 1_794_744_000


@dataclass(frozen=True)
class Received:
    """One request the fake was sent, as the fake saw it."""

    method: str
    path: str
    headers: Mapping[str, str]
    #: The body as the JSON object it is, which is what a test reads a field of.
    body: Mapping[str, Any]
    #: The body exactly as it arrived, which is what a search for a forbidden field is made of
    #: (`LLM-R13`, `LLM-S10`): a value could be hidden in a key as easily as in a sentence.
    text: str


class FakeModel:
    """The model provider, as far as this application can tell."""

    #: `LLM-R27`: a normal reply, which is what an answer carries unless a test says otherwise. It
    #: names only figures a payload of `LLM-R12` holds, so `LLM-R19`'s check keeps it as it stands.
    REPLY = (
        "You spent $412.55 on Groceries this month, and two bills are due before the 20th. "
        "Your forecast ends the period at $1,204.00."
    )
    #: `LLM-R27`: a reply that invents an amount — $9,999.00 is in no payload these tests build — so
    #: the check of `LLM-R19` has a real reply to discard (`LLM-S15`).
    INVENTED_AMOUNT_REPLY = (
        "You spent $412.55 on Groceries this month, and $9,999.00 on something else entirely."
    )
    #: `LLM-R27`: a refusal, in the shape an OpenAI-style service refuses in. Nothing reads it but
    #: the test that shows a `401` is refused rather than read.
    REFUSAL_BODY = json.dumps(
        {"error": {"message": "Incorrect API key provided.", "type": "invalid_request_error"}}
    )

    def __init__(self) -> None:
        self.reply = self.REPLY
        self.model = MODEL_NAME
        self.names_its_model = True
        self.status = 200
        self.body: str | None = None
        self.delay = 0.0
        self.prompt_tokens = 412
        self.completion_tokens = 96
        self._requests: list[Received] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._port = 0

    def __enter__(self) -> FakeModel:
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    def start(self) -> None:
        """Bring the server up on a loopback address and a port the system chooses."""
        server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_for(self))
        server.daemon_threads = True
        self._server = server
        self._port = int(server.server_address[1])
        self._thread = threading.Thread(target=server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop answering. Nothing is left behind: the fake holds no file and no certificate."""
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._server = None
        self._thread = None

    @property
    def address(self) -> str:
        """The host and port the server answers on, which is a loopback address."""
        return f"127.0.0.1:{self._port}"

    @property
    def base_url(self) -> str:
        """`LLM-R03`: the base URL a client is configured with, ending where a service's does."""
        return f"http://{self.address}/v1"

    @property
    def requests(self) -> tuple[Received, ...]:
        """Every request the fake has been sent, in the order it was sent them."""
        return tuple(self._requests)

    def record(self, request: Received) -> None:
        """Keep one request, for a test to hold the client to (`LLM-R28`)."""
        self._requests.append(request)

    def answer(self) -> tuple[int, str]:
        """The status and the body the next answer carries, as the knobs stand.

        `body` overrides everything, which is how a refusal written by hand and a malformed body are
        asked for. Otherwise the body is a chat completion of the model, the reply and the token
        counts the knobs hold.
        """
        if self.body is not None:
            return (self.status, self.body)
        completion: dict[str, Any] = {
            "id": "chatcmpl-1",
            "object": "chat.completion",
            "created": CREATED,
            "model": self.model if self.names_its_model else "",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": self.reply},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
                "total_tokens": self.prompt_tokens + self.completion_tokens,
            },
        }
        return (self.status, json.dumps(completion))


class _Handler(BaseHTTPRequestHandler):
    """One request: the completion path, with the knobs in front of it.

    A path that is not the completion path is answered `404` rather than with the nearest thing,
    so a client that sends its request somewhere else fails a test instead of passing one.
    """

    owner: FakeModel

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        text = self.rfile.read(length).decode("utf-8")
        asked = urlsplit(self.path)
        self.owner.record(
            Received(
                method=self.command,
                path=asked.path,
                headers={name.lower(): value for name, value in self.headers.items()},
                body=_parsed(text),
                text=text,
            )
        )
        if asked.path != COMPLETIONS_PATH:
            self._write(404, "no such path")
            return
        if self.owner.delay:
            time.sleep(self.owner.delay)
        self._write(*self.owner.answer())

    def _write(self, status: int, body: str) -> None:
        written = body.encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(written)))
            self.end_headers()
            self.wfile.write(written)
        except OSError:
            # The client's deadline passed and it hung up before the answer was due, which is what
            # the delay knob is for (`LLM-S07`): a server does not fail because a client left, and a
            # traceback here would be noise in a run's output rather than a finding.
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a run's output is the tests' own."""
        return


def _handler_for(model: FakeModel) -> type[_Handler]:
    """A handler class that answers for this model, so two fakes in one run never meet."""

    class Bound(_Handler):
        owner = model

    return Bound


def _parsed(text: str) -> Mapping[str, Any]:
    """The body as the JSON object it is, or nothing when it is not one.

    A body that holds no field is still recorded — `text` keeps it exactly as it arrived — because
    what a test reads here is what was *sent*, and an empty mapping is a fair reading of something
    that is not a JSON object.
    """
    try:
        parsed: Any = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}
