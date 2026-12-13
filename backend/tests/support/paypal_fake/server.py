"""The PayPal fake: a real HTTPS server on a loopback address, with a knob per failure.

Built on the standard library — `http.server`, `ssl`, `threading` — with `cryptography`, already a
dependency of the application, making the self-signed certificate the server uses. Nothing secret is
committed: the key is made when a test starts the fake and thrown away when it stops. The
certificate is why every test reaches this server with `PAYPAL_ALLOW_LOCAL_ADDRESSES` on and none
with it off, which is exactly the exception `PPL-R03` names.

The three calls the specification has are here, and a knob for every failure it names:

| Knob | What it does |
|---|---|
| `token_status`, `token_body` | the status and the body the next token request answers with |
| `transactions_status`, `transactions_body` | the same for the next transactions page |
| `transactions_statuses` | the statuses the next transactions requests are answered with |
| `fail_page` | answer `500` to a named page of a named piece, however often it is asked |
| `balances_status`, `balances_body` | the same for the next balances read |
| `refuse_over_days` | answer `400 RESULTSET_TOO_LARGE` for a range wider than this many days |
| `not_authorized` | answer `403 NOT_AUTHORIZED` to a read |
| `malformed` | answer `200` with a body that is not JSON |
| `delay` | seconds an answer waits, which is how a timeout is met |
| `drops` | how many connections to close without answering at all |

Every request it receives is recorded — method, path, query, headers and body — so a test proves the
pieces, the pages and the parameters from what the fake saw (`PPL-R08`, `PPL-S07`, `PPL-S09`).
"""

from __future__ import annotations

import ipaddress
import json
import math
import ssl
import tempfile
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

#: The paths the specification has, and the only ones this fake answers (`PPL-R03`, `PPL-R08`).
TOKEN_PATH = "/v1/oauth2/token"
TRANSACTIONS_PATH = "/v1/reporting/transactions"
BALANCES_PATH = "/v1/reporting/balances"
#: The token a request is answered with. Not a secret: the fake has no data to protect.
ACCESS_TOKEN = "fake-access-token"
#: `PPL-R08`: the page size PayPal answers with, and the code a range too wide is refused with.
PAGE_SIZE = 500
TOO_LARGE = "RESULTSET_TOO_LARGE"
NOT_AUTHORIZED = "NOT_AUTHORIZED"


@dataclass(frozen=True)
class Received:
    """One request the fake was sent, as the fake saw it."""

    method: str
    path: str
    query: Mapping[str, list[str]]
    headers: Mapping[str, str]
    body: str


def transaction(
    transaction_id: str,
    *,
    initiated_at: str,
    amount: str,
    currency: str = "USD",
    fee: str = "0.00",
    status: str = "S",
    event_code: str = "T0006",
    subject: str = "",
    name: str = "",
) -> dict[str, Any]:
    """One transaction of the answer, in PayPal's own field names (`PPL-R13`, `PPL-R14`)."""
    payer: dict[str, Any] = {}
    if name:
        payer["payer_name"] = {"alternate_full_name": name}
    return {
        "transaction_info": {
            "transaction_id": transaction_id,
            "transaction_initiation_date": initiated_at,
            "transaction_status": status,
            "transaction_event_code": event_code,
            "transaction_subject": subject,
            "transaction_amount": {"currency_code": currency, "value": amount},
            "fee_amount": {"currency_code": currency, "value": fee},
        },
        "payer_info": payer,
    }


def default_transactions() -> list[dict[str, Any]]:
    """A handful of named rows the tests work from, one of each state and kind (`PPL-R12`)."""
    return [
        transaction(
            "TX-1",
            initiated_at="2026-11-06T03:30:00+00:00",
            amount="100.00",
            fee="-3.20",
            subject="Invoice 42",
            name="Ada Lovelace",
        ),
        transaction(
            "TX-2", initiated_at="2026-11-06T09:00:00+00:00", amount="-42.00", event_code="T0006"
        ),
        transaction(
            "TX-3", initiated_at="2026-11-06T09:00:00+00:00", amount="42.00", event_code="T0700"
        ),
        transaction("TX-4", initiated_at="2026-11-07T09:00:00+00:00", amount="10.00", status="P"),
        transaction("TX-5", initiated_at="2026-11-07T09:00:00+00:00", amount="20.00", status="D"),
        transaction("TX-6", initiated_at="2026-11-07T09:00:00+00:00", amount="30.00", status="V"),
    ]


def many_transactions(count: int) -> list[dict[str, Any]]:
    """`count` rows spread over ten days, so one window holds enough to need several pages."""
    start = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
    return [
        transaction(
            f"BULK-{index:05d}",
            initiated_at=(start + timedelta(hours=index % 240)).isoformat(),
            amount="1.00",
        )
        for index in range(count)
    ]


def default_balances() -> list[dict[str, Any]]:
    """Two balances, one of them not the household's currency (`PPL-R09`, `PPL-R16`)."""
    return [
        {
            "currency": "USD",
            "primary": True,
            "total_balance": {"currency_code": "USD", "value": "1234.56"},
        },
        {
            "currency": "EUR",
            "primary": False,
            "total_balance": {"currency_code": "EUR", "value": "88.00"},
        },
    ]


class FakePayPal:
    """PayPal's API, as far as this application can tell."""

    def __init__(
        self,
        *,
        transactions: Sequence[Mapping[str, Any]] | None = None,
        balances: Sequence[Mapping[str, Any]] | None = None,
        expires_in: int = 32400,
        as_of_time: str = "2026-11-08T00:00:00+00:00",
    ) -> None:
        self.transactions: list[dict[str, Any]] = (
            [dict(one) for one in transactions]
            if transactions is not None
            else default_transactions()
        )
        self.balances: list[dict[str, Any]] = (
            [dict(one) for one in balances] if balances is not None else default_balances()
        )
        self.expires_in = expires_in
        self.as_of_time = as_of_time
        self.token_status = 200
        self.token_body: str | None = None
        self.transactions_status = 200
        self.transactions_body: str | None = None
        #: `PPL-R18`, `PPL-S20`: the statuses to answer the *next* transactions requests with, in
        #: order, before the fixture is answered. `[429, 429]` is a source that asks Spendle to slow
        #: down twice and then answers, which is how a retry is proved to have happened.
        self.transactions_statuses: list[int] = []
        #: `PPL-S11`: the page of a piece to answer `500` to, as `(piece, page)` counted from one in
        #: the order the client asks them — the second page of the second piece is `(2, 2)`. The
        #: page fails however often it is asked, so the retry of `SYN-R42` meets it too and the run
        #: fails rather than recovering.
        self.fail_page: tuple[int, int] | None = None
        #: The pieces a `start_date` has been seen for, in the order they were asked, so a piece can
        #: be named by its number (`fail_page`). A piece re-asked after a retry keeps its number.
        self._pieces_seen: list[datetime] = []
        self.balances_status = 200
        self.balances_body: str | None = None
        #: `PPL-R11`: a range wider than this many days is refused as `RESULTSET_TOO_LARGE`.
        self.refuse_over_days: float | None = None
        #: `PPL-R18`: a read answered `403 NOT_AUTHORIZED`.
        self.not_authorized = False
        #: `SYN-R43`: a body that is not JSON at all.
        self.malformed = False
        self.delay = 0.0
        self.drops = 0
        self._requests: list[Received] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._directory: tempfile.TemporaryDirectory[str] | None = None
        self._port = 0

    def __enter__(self) -> FakePayPal:
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    def start(self) -> None:
        """Bring the server up on a loopback address and a port the system chooses."""
        directory = tempfile.TemporaryDirectory(prefix="paypal-fake-")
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
    def address(self) -> str:
        """The host and port the server answers on, which is a loopback address."""
        return f"127.0.0.1:{self._port}"

    @property
    def base(self) -> str:
        """The base address a client is pointed at, which is a loopback one (`PPL-R03`)."""
        return f"https://{self.address}"

    @property
    def requests(self) -> tuple[Received, ...]:
        """Every request the fake has been sent, in the order it was sent them."""
        return tuple(self._requests)

    def record(self, request: Received) -> None:
        """Keep one request, for a test to hold the client to."""
        self._requests.append(request)

    @property
    def token_requests(self) -> tuple[Received, ...]:
        """`PPL-R06`, `PPL-S07`: the token requests, which a test counts."""
        return tuple(one for one in self._requests if one.path == TOKEN_PATH)

    @property
    def transaction_requests(self) -> tuple[Received, ...]:
        """`PPL-R08`, `PPL-S09`: the transactions requests, which a test reads the pieces from."""
        return tuple(one for one in self._requests if one.path == TRANSACTIONS_PATH)

    def token_answer(self) -> tuple[int, str]:
        """The status and the body the next token request answers with, as the knobs stand."""
        if self.token_body is not None:
            return (self.token_status, self.token_body)
        if self.token_status != 200:
            return (self.token_status, json.dumps(_error("AUTHENTICATION_FAILURE")))
        answer = {
            "scope": "https://uri.paypal.com/services/reporting/search/read",
            "access_token": ACCESS_TOKEN,
            "token_type": "Bearer",
            "app_id": "APP-1",
            "expires_in": self.expires_in,
        }
        return (200, json.dumps(answer))

    def transactions_answer(self, query: Mapping[str, list[str]]) -> tuple[int, str]:
        """One page of the transactions search, read from the fixture (`PPL-R08`, `PPL-S09`)."""
        if self.transactions_statuses:
            return (self.transactions_statuses.pop(0), json.dumps(_error("SOMETHING_ELSE")))
        if self.transactions_body is not None:
            return (self.transactions_status, self.transactions_body)
        if self.not_authorized:
            return (403, json.dumps(_error(NOT_AUTHORIZED)))
        if self.transactions_status != 200:
            return (self.transactions_status, json.dumps(_error("SOMETHING_ELSE")))
        start = _instant(query["start_date"][0])
        end = _instant(query["end_date"][0])
        page = int(query.get("page", ["1"])[0])
        if self.fail_page is not None and (self._piece_number(start), page) == self.fail_page:
            return (500, json.dumps(_error("SOMETHING_ELSE")))
        if self.refuse_over_days is not None and _days(start, end) > self.refuse_over_days:
            return (400, json.dumps(_error(TOO_LARGE)))
        page_size = int(query.get("page_size", [str(PAGE_SIZE)])[0])
        rows = [one for one in self.transactions if start <= _initiated(one) < end]
        total = len(rows)
        total_pages = max(1, math.ceil(total / page_size))
        window = rows[(page - 1) * page_size : page * page_size]
        answer = {
            "transaction_details": window,
            "page": page,
            "total_items": total,
            "total_pages": total_pages,
        }
        return (200, json.dumps(answer))

    def _piece_number(self, start: datetime) -> int:
        """`PPL-S11`: which piece a request is for, counted as the client first asks for them."""
        if start not in self._pieces_seen:
            self._pieces_seen.append(start)
        return self._pieces_seen.index(start) + 1

    def balances_answer(self) -> tuple[int, str]:
        """The balances read, once per run (`PPL-R09`)."""
        if self.balances_body is not None:
            return (self.balances_status, self.balances_body)
        if self.not_authorized:
            return (403, json.dumps(_error(NOT_AUTHORIZED)))
        if self.balances_status != 200:
            return (self.balances_status, json.dumps(_error("SOMETHING_ELSE")))
        return (200, json.dumps({"balances": self.balances, "as_of_time": self.as_of_time}))


class _Handler(BaseHTTPRequestHandler):
    """One request: the specification's three paths, with the knobs in front of each.

    A path the specification does not have is answered `404` rather than with the nearest thing, so
    a client that sends a request somewhere else fails a test instead of passing one.
    """

    owner: FakePayPal

    def do_POST(self) -> None:
        asked = urlsplit(self.path)
        body = self._read_body()
        self.owner.record(
            Received(
                method=self.command,
                path=asked.path,
                query=parse_qs(asked.query),
                headers={name.lower(): value for name, value in self.headers.items()},
                body=body,
            )
        )
        if asked.path != TOKEN_PATH:
            self._write(404, "no such path")
            return
        self._answer(self.owner.token_answer())

    def do_GET(self) -> None:
        asked = urlsplit(self.path)
        query = parse_qs(asked.query)
        self.owner.record(
            Received(
                method=self.command,
                path=asked.path,
                query=query,
                headers={name.lower(): value for name, value in self.headers.items()},
                body="",
            )
        )
        if asked.path == TRANSACTIONS_PATH:
            self._answer(self.owner.transactions_answer(query))
            return
        if asked.path == BALANCES_PATH:
            self._answer(self.owner.balances_answer())
            return
        self._write(404, "no such path")

    def _answer(self, answer: tuple[int, str]) -> None:
        if self.owner.drops > 0:
            self.owner.drops -= 1
            self.close_connection = True
            return
        if self.owner.delay:
            time.sleep(self.owner.delay)
        status, body = answer
        self._write(status, "not json at all" if self.owner.malformed else body)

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


def _handler_for(paypal: FakePayPal) -> type[_Handler]:
    """A handler class that answers for this fake, so two fakes in one run never meet."""

    class Bound(_Handler):
        owner = paypal

    return Bound


def _error(name: str) -> dict[str, Any]:
    """One of PayPal's error bodies, whose name a client reads a refusal from (`PPL-R11`)."""
    return {"name": name, "message": name, "details": []}


def _initiated(one: Mapping[str, Any]) -> datetime:
    """The instant a fixture transaction was initiated, as the fake reads its own fixture."""
    info = one["transaction_info"]
    return _instant(info["transaction_initiation_date"])


def _instant(text: str) -> datetime:
    """An RFC 3339 instant as the fake reads it, so a comparison is between instants."""
    return datetime.fromisoformat(text)


def _days(start: datetime, end: datetime) -> float:
    """How wide a range is, in days, which is what `refuse_over_days` is measured in."""
    return (end - start).total_seconds() / 86400.0


def _certificate(directory: Path) -> Path:
    """A self-signed certificate for the loopback address, made here and thrown away with the run.

    `cryptography` is already a dependency of the application — it is what `SYN-R09`'s cipher is
    built on — so the fake uses it rather than committing a key to the repository. The name covers
    both `127.0.0.1` and `localhost`, which are the two ways a test names this server.
    """
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "paypal-fake")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=3650))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ipaddress.IPv4Address("127.0.0.1"))]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    (directory / "certificate.pem").write_bytes(
        certificate.public_bytes(serialization.Encoding.PEM)
    )
    (directory / "key.pem").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return directory
