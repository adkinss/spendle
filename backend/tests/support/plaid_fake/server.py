"""The Plaid fake: a real HTTPS server on a loopback address, with a knob per failure.

Built on the standard library — `http.server`, `ssl`, `threading` — as `paypal_fake` is, and it
makes its self-signed certificate the same way (`specs/016-plaid.md` section 4). Every call
Plaid has is a `POST` of a JSON body, and the fake answers the six this application makes and
`404` to any other path, so a client that sends a request somewhere else fails a test instead of
passing one:

| Path | What the fake answers |
|---|---|
| `/institutions/get` | the keys check (`PLD-R01`): an empty list, or `INVALID_API_KEYS` |
| `/link/token/create` | a link token, in update mode too (`PLD-R06`, `PLD-R08`) |
| `/item/public_token/exchange` | the access token and the Item's id, or `INVALID_PUBLIC_TOKEN` |
| `/transactions/sync` | one page of `pages` for the cursor asked, or an error (`PLD-R09`) |
| `/accounts/get` | `accounts` (`PLD-R11`) |
| `/item/remove` | `{}`, or the status `remove_status` (`PLD-R20`) |

The knobs, one for each failure the specification names:

| Knob | What it does |
|---|---|
| `errors[path]` | answer the *next* requests to a path with `(status, error_code)`, in order |
| `always[path]` | answer *every* request to a path with `(status, error_code)` |
| `mutation_on_page`, `mutations` | answer the mutation error on that page, that many times |
| `fail_page` | answer `500` to a named page of `/transactions/sync`, however often it is asked |
| `malformed` | answer with a body that is not JSON |
| `delay` | seconds an answer waits, which is how a timeout is met |
| `drops` | how many connections to close without answering at all |

The keys, the public token and the access token the fake accepts are its attributes, so a test
that sends the wrong one is refused as Plaid refuses it. Every request is recorded — path,
headers and the parsed body — so a test proves what the client sent from what the fake saw
(`PLD-S01`, `PLD-S07`).
"""

from __future__ import annotations

import json
import ssl
import tempfile
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from tests.support.paypal_fake.server import _certificate
from tests.support.plaid_fake.fixtures import default_accounts, default_pages

#: The six paths the specification has, and the only ones this fake answers.
KEYS_PATH = "/institutions/get"
LINK_TOKEN_PATH = "/link/token/create"
EXCHANGE_PATH = "/item/public_token/exchange"
SYNC_PATH = "/transactions/sync"
ACCOUNTS_PATH = "/accounts/get"
REMOVE_PATH = "/item/remove"
PATHS = (KEYS_PATH, LINK_TOKEN_PATH, EXCHANGE_PATH, SYNC_PATH, ACCOUNTS_PATH, REMOVE_PATH)

#: What the fake accepts. None is a secret: the fake has no data to protect.
CLIENT_ID = "fake-plaid-client-id"
SECRET = "fake-plaid-secret"
PUBLIC_TOKEN = "public-sandbox-fake"
ACCESS_TOKEN = "access-sandbox-fake"
ITEM_ID = "item-fake-1"
INSTITUTION_NAME = "First Platypus Bank"
LINK_TOKEN = "link-sandbox-fake"

MUTATION = "TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION"


@dataclass(frozen=True)
class Received:
    """One request the fake was sent, as the fake saw it."""

    method: str
    path: str
    headers: Mapping[str, str]
    body: Mapping[str, Any]


def cursor_for(page: int) -> str:
    """The cursor that asks for page `page` (counted from zero): none for the first."""
    return "" if page == 0 else f"cursor-{page}"


def error(code: str) -> dict[str, Any]:
    """One of Plaid's error bodies, whose `error_code` a client reads a refusal from (`PLD-R18`)."""
    return {
        "error_type": "ITEM_ERROR",
        "error_code": code,
        "error_message": f"the fake says {code}",
        "display_message": None,
        "request_id": "r",
    }


class FakePlaid:
    """Plaid's API, as far as this application can tell."""

    def __init__(
        self,
        *,
        pages: Sequence[Mapping[str, Any]] | None = None,
        accounts: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        self.pages: list[dict[str, Any]] = (
            [dict(one) for one in pages] if pages is not None else default_pages()
        )
        self.accounts: list[dict[str, Any]] = (
            [dict(one) for one in accounts] if accounts is not None else default_accounts()
        )
        self.client_id = CLIENT_ID
        self.secret = SECRET
        self.public_token = PUBLIC_TOKEN
        self.access_token = ACCESS_TOKEN
        self.errors: dict[str, list[tuple[int, str]]] = {}
        self.always: dict[str, tuple[int, str]] = {}
        #: `PLD-R10`, `PLD-S13`: the page (from zero) that answers the mutation error, and how many
        #: times it still does. Page two, once, is `mutation_on_page = 1` and `mutations = 1`.
        self.mutation_on_page: int | None = None
        self.mutations = 0
        #: `PLD-S12`: the page (from zero) that answers `500`, however often it is asked.
        self.fail_page: int | None = None
        self.remove_status = 200
        self.malformed = False
        self.delay = 0.0
        self.drops = 0
        self._requests: list[Received] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._directory: tempfile.TemporaryDirectory[str] | None = None
        self._port = 0

    def __enter__(self) -> FakePlaid:
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    def start(self) -> None:
        """Bring the server up on a loopback address and a port the system chooses."""
        directory = tempfile.TemporaryDirectory(prefix="plaid-fake-")
        certificate = _certificate(Path(directory.name))
        server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_for(self))
        server.daemon_threads = True
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certificate / "certificate.pem", certificate / "key.pem")
        server.socket = context.wrap_socket(server.socket, server_side=True)
        self._directory = directory
        self._server = server
        self._port = int(server.server_address[1])
        self._thread = threading.Thread(target=server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop answering, and throw the certificate away with the run."""
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
        if self._directory is not None:
            self._directory.cleanup()
        self._server = None
        self._thread = None
        self._directory = None

    @property
    def base(self) -> str:
        """The base address a client is pointed at, which is a loopback one (`PLD-R03`)."""
        return f"https://127.0.0.1:{self._port}"

    @property
    def requests(self) -> tuple[Received, ...]:
        """Every request the fake has been sent, in the order it was sent them."""
        return tuple(self._requests)

    def requests_to(self, path: str) -> tuple[Received, ...]:
        """The requests one path was sent, which a test counts and reads the cursors from."""
        return tuple(one for one in self._requests if one.path == path)

    def record(self, request: Received) -> None:
        """Keep one request, for a test to hold the client to."""
        self._requests.append(request)

    def answer(self, request: Received) -> tuple[int, str]:
        """The status and the body for one request, as the knobs stand."""
        path = request.path
        if path not in PATHS:
            return (404, "no such path")
        if not self._keys_are_right(request):
            return (401, json.dumps(error("INVALID_API_KEYS")))
        if self.errors.get(path):
            status, code = self.errors[path].pop(0)
            return (status, json.dumps(error(code)))
        if path in self.always:
            status, code = self.always[path]
            return (status, json.dumps(error(code)))
        if path == KEYS_PATH:
            return (200, json.dumps({"institutions": [], "total": 0, "request_id": "r"}))
        if path == LINK_TOKEN_PATH:
            body = {"link_token": LINK_TOKEN, "expires_at": "", "request_id": "r"}
            return (200, json.dumps(body))
        if path == EXCHANGE_PATH:
            return self._exchange(request.body)
        if path == REMOVE_PATH:
            if self.remove_status != 200:
                return (self.remove_status, json.dumps(error("INTERNAL_SERVER_ERROR")))
            return (200, json.dumps({"request_id": "r"}))
        if request.body.get("access_token") != self.access_token:
            return (400, json.dumps(error("INVALID_ACCESS_TOKEN")))
        if path == ACCOUNTS_PATH:
            return (200, json.dumps({"accounts": self.accounts, "request_id": "r"}))
        return self._sync(str(request.body.get("cursor") or ""))

    def _keys_are_right(self, request: Received) -> bool:
        """Plaid takes the keys in the headers or in the body (`plaid.md` section 2)."""
        client_id = request.headers.get("plaid-client-id") or request.body.get("client_id")
        secret = request.headers.get("plaid-secret") or request.body.get("secret")
        return client_id == self.client_id and secret == self.secret

    def _exchange(self, body: Mapping[str, Any]) -> tuple[int, str]:
        if body.get("public_token") != self.public_token:
            return (400, json.dumps(error("INVALID_PUBLIC_TOKEN")))
        answer = {"access_token": self.access_token, "item_id": ITEM_ID, "request_id": "r"}
        return (200, json.dumps(answer))

    def _sync(self, cursor: str) -> tuple[int, str]:
        """One page for the cursor asked: the cursor names the page, and the last page ends it."""
        page = 0 if not cursor else int(cursor.removeprefix("cursor-"))
        if self.fail_page is not None and page == self.fail_page:
            return (500, json.dumps(error("INTERNAL_SERVER_ERROR")))
        if self.mutation_on_page == page and self.mutations > 0:
            self.mutations -= 1
            return (400, json.dumps(error(MUTATION)))
        held = self.pages[page] if page < len(self.pages) else {}
        answer = {
            "added": held.get("added", []),
            "modified": held.get("modified", []),
            "removed": held.get("removed", []),
            "next_cursor": cursor_for(min(page + 1, len(self.pages))),
            "has_more": page + 1 < len(self.pages),
            "request_id": "r",
        }
        return (200, json.dumps(answer))


class _Handler(BaseHTTPRequestHandler):
    """One request: the six paths, with the knobs in front of each."""

    owner: FakePlaid

    def do_POST(self) -> None:
        raw = self._read_body()
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            body = {}
        request = Received(
            method=self.command,
            path=self.path,
            headers={name.lower(): value for name, value in self.headers.items()},
            body=body if isinstance(body, dict) else {},
        )
        self.owner.record(request)
        if self.owner.drops > 0:
            self.owner.drops -= 1
            self.close_connection = True
            return
        if self.owner.delay:
            time.sleep(self.owner.delay)
        status, text = self.owner.answer(request)
        self._write(status, "not json at all" if self.owner.malformed else text)

    def do_GET(self) -> None:
        self.owner.record(Received(method=self.command, path=self.path, headers={}, body={}))
        self._write(404, "no such path")

    def _read_body(self) -> str:
        length = int(self.headers.get("Content-Length") or "0")
        return self.rfile.read(length).decode("utf-8") if length else ""

    def _write(self, status: int, body: str) -> None:
        written = body.encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(written)))
            self.end_headers()
            self.wfile.write(written)
        except OSError:
            # The client's deadline passed and it hung up before the answer was due, which is what
            # the delay knob is for (`SYN-R42`): a server does not fail because a client left.
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a run's output is the tests' own."""
        return


def _handler_for(plaid: FakePlaid) -> type[_Handler]:
    """A handler class that answers for this fake, so two fakes in one run never meet."""

    class Bound(_Handler):
        owner = plaid

    return Bound
