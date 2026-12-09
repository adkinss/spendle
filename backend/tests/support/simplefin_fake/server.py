"""The SimpleFIN fake: a real HTTPS server on a loopback address, with a knob per failure.

Built on the standard library — `http.server`, `ssl`, `threading` — with `cryptography`, already a
dependency of the application, making the self-signed certificate the server uses. Nothing secret is
committed: the key is made when a test starts the fake and thrown away when it stops. The
certificate is why every test reaches this server with `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES` on and none
with it off, which is exactly the exception `SYN-R03` names.

The two calls the protocol has are here, and a knob for every failure `003` names:

| Knob | What it does |
|---|---|
| `claim_status`, `claim_body` | the status and the body the next claim answers with |
| `accounts_status`, `accounts_body` | the same for the next Account Set; `None` means the fixture |
| `errors` | entries merged into the answer's `errlist`, which is a partial failure (`SYN-R41`) |
| `delay` | seconds an answer waits, which is how a timeout is met |
| `drops` | how many connections to close without answering at all (`SYN-R42`) |
| `accounts_redirect` | the address a `GET` of the account set answers `307` with (`SYN-S47`) |

Every request it receives is recorded — method, path, query and headers — so a test can hold the
client to what it sent. `SYN-S04` reads that list to prove a refused address sent nothing, and
`SYN-S22`, `SYN-S25` and `SYN-S09` will read it for the window, the absent `pending` parameter and
the one `POST` a claim is.
"""

from __future__ import annotations

import ipaddress
import json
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

FIXTURE = Path(__file__).parent / "fixtures" / "account_set.json"
#: The token inside the claim address, which is the Bridge's own one-time value (`SYN-R04`).
CLAIM_TOKEN = "claim-token-1"
CLAIM_PATH = f"/simplefin/claim/{CLAIM_TOKEN}"
ACCOUNTS_PATH = "/simplefin/accounts"
ACCESS_PATH = "/simplefin"
#: The path a redirect answers with, so a test's second `GET` reaches a path this fake serves rather
#: than the one it was refused from (`SYN-S47`).
REDIRECTED_ACCOUNTS_PATH = "/simplefin/accounts/redirected"
#: The credentials the Access URL carries, which are not secrets: the fake has no data to protect.
ACCESS_USER = "bridge-user"
ACCESS_PASSWORD = "bridge-password-not-a-secret"


@dataclass(frozen=True)
class Received:
    """One request the fake was sent, as the fake saw it."""

    method: str
    path: str
    query: Mapping[str, list[str]]
    headers: Mapping[str, str]


class FakeBank:
    """The SimpleFIN Bridge, as far as this application can tell."""

    def __init__(self, *, account_set: str | None = None) -> None:
        self.account_set = (
            account_set if account_set is not None else FIXTURE.read_text(encoding="utf-8")
        )
        self.claim_status = 200
        self.claim_body: str | None = None
        self.accounts_status = 200
        self.accounts_body: str | None = None
        self.errors: Sequence[Mapping[str, str]] = ()
        self.delay = 0.0
        self.drops = 0
        #: `SYN-S47`, `SYN-S48`: the address a `GET` of the account set answers `307` with, and
        #: `None` for the ordinary answer. A test sets it to a path on this fake, or to any other
        #: address, which is how a redirect to somewhere the address rule refuses is met.
        self.accounts_redirect: str | None = None
        self._requests: list[Received] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._directory: tempfile.TemporaryDirectory[str] | None = None
        self._port = 0

    def __enter__(self) -> FakeBank:
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    def start(self) -> None:
        """Bring the server up on a loopback address and a port the system chooses."""
        directory = tempfile.TemporaryDirectory(prefix="simplefin-fake-")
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
    def claim_address(self) -> str:
        """The address a setup token decodes to (`SYN-R02`), which is one `POST`."""
        return f"https://{self.address}{CLAIM_PATH}"

    @property
    def access_url(self) -> str:
        """The Access URL a claim answers with: `https`, with its Basic-Auth credentials in it."""
        return f"https://{ACCESS_USER}:{ACCESS_PASSWORD}@{self.address}{ACCESS_PATH}"

    @property
    def requests(self) -> tuple[Received, ...]:
        """Every request the fake has been sent, in the order it was sent them."""
        return tuple(self._requests)

    def record(self, request: Received) -> None:
        """Keep one request, for a test to hold the client to."""
        self._requests.append(request)

    @property
    def account_paths(self) -> tuple[str, ...]:
        """Every path a `GET` may reach: the account set's own, and a redirect's target (`SYN-S47`).

        A path outside them is answered `404`, as the claim's is, so a client that sends a read
        somewhere the protocol does not have fails a test rather than passing one.
        """
        if self.accounts_redirect is None:
            return (ACCOUNTS_PATH,)
        return (ACCOUNTS_PATH, urlsplit(self.accounts_redirect).path)

    def claim_answer(self) -> tuple[int, str]:
        """The status and the body the next claim answers with, as the knobs stand."""
        body = self.claim_body if self.claim_body is not None else self.access_url
        return (self.claim_status, body)

    def account_answer(self) -> tuple[int, str]:
        """The status and the body the next Account Set answers with, `errlist` merged in."""
        if self.accounts_body is not None:
            return (self.accounts_status, self.accounts_body)
        answer: dict[str, Any] = json.loads(self.account_set)
        answer["errlist"] = [*answer["errlist"], *self.errors]
        return (self.accounts_status, json.dumps(answer))


class _Handler(BaseHTTPRequestHandler):
    """One request: the protocol's two paths, with the knobs in front of both.

    A path the protocol does not have is answered `404` rather than with the nearest thing, so a
    client that sends its claim somewhere else fails a test instead of passing one.
    """

    owner: FakeBank

    def do_POST(self) -> None:
        self._answer(self.owner.claim_answer(), paths=(CLAIM_PATH,))

    def do_GET(self) -> None:
        self._answer(self.owner.account_answer(), paths=self.owner.account_paths)

    def _answer(self, answer: tuple[int, str], *, paths: tuple[str, ...]) -> None:
        asked = urlsplit(self.path)
        self.owner.record(
            Received(
                method=self.command,
                path=asked.path,
                query=parse_qs(asked.query),
                headers={name.lower(): value for name, value in self.headers.items()},
            )
        )
        if asked.path not in paths:
            self._write(404, "no such path")
            return
        if self._redirect_is_due(asked.path):
            self._write(
                307,
                "the account set is elsewhere",
                location=self.owner.accounts_redirect or "",
            )
            return
        if self.owner.drops > 0:
            self.owner.drops -= 1
            # Answer nothing at all and let the connection close: the client sees a server that hung
            # up, which is `SYN-R42`'s dropped connection, and the socket is closed the ordinary way
            # rather than out from under the handler that is still finishing.
            self.close_connection = True
            return
        if self.owner.delay:
            time.sleep(self.owner.delay)
        self._write(*answer)

    def _redirect_is_due(self, path: str) -> bool:
        """`SYN-S47`: the account set answers `307` while the knob stands, and only there."""
        return (
            self.command == "GET"
            and path == ACCOUNTS_PATH
            and self.owner.accounts_redirect is not None
        )

    def _write(self, status: int, body: str, *, location: str | None = None) -> None:
        written = body.encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            if location is not None:
                self.send_header("Location", location)
            self.send_header("Content-Length", str(len(written)))
            self.end_headers()
            self.wfile.write(written)
        except OSError:
            # The client's deadline passed and it hung up before the answer was due, which is what
            # the delay knob is for (`SYN-R42`): a server does not fail because a client left, and a
            # traceback here would be noise in a test run's output rather than a finding.
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a run's output is the tests' own."""
        return


def _handler_for(bank: FakeBank) -> type[_Handler]:
    """A handler class that answers for this bank, so two fakes in one run never meet."""

    class Bound(_Handler):
        owner = bank

    return Bound


def _certificate(directory: Path) -> Path:
    """A self-signed certificate for the loopback address, made here and thrown away with the run.

    `cryptography` is already a dependency of the application — it is what `SYN-R09`'s cipher is
    built on — so the fake uses it rather than committing a key to the repository. The name covers
    both `127.0.0.1` and `localhost`, which are the two ways a test names this server.
    """
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "simplefin-fake")])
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
