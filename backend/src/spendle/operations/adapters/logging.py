"""Structured log lines, with every credential redacted (`OPS-R37`, `SYN-R11`).

One line per event, as JSON, written to the container's output. A field whose name says it holds a
credential is replaced by a marker at every level; a field whose name says it holds a household
figure is left out at the normal level and appears only when detail is raised (`OPS-R38`). The
redactor also holds the instance's own secret values, so one cannot reach a line by being quoted
inside a message or a stack trace.

A library's own request log is raised out of the way rather than redacted: `httpx` writes the whole
URL it called, and a URL is what `SYN-R11` says a log line may not hold.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import traceback
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import TextIO

from spendle.shared.domain.log_detail import LogDetail

REDACTED = "«redacted»"
EXTRAS = "fields"

# Exact names, and name fragments, that say a field holds a credential.
CREDENTIAL_NAMES = frozenset(
    {
        "access_url",
        "api_key",
        "authorization",
        "cookie",
        "credential",
        "database_url",
        "dsn",
        "encryption_key",
        "password",
        "secret",
        "session_secret",
        "token",
    }
)
CREDENTIAL_MARKERS = (
    "password",
    "passwd",
    "secret",
    "token",
    "credential",
    "cookie",
    "authorization",
    "api_key",
    "access_url",
    "database_url",
)

# Exact names, and name fragments, that say a field holds a household figure.
PERSONAL_NAMES = frozenset(
    {
        "account_name",
        "amount",
        "balance",
        "description",
        "institution_name",
        "member_name",
        "memo",
        "payee",
        "transaction_description",
    }
)
PERSONAL_MARKERS = (
    "account_name",
    "institution_name",
    "member_name",
    "description",
    "amount",
    "balance",
    "payee",
    "memo",
)

# `scheme://user:password@host`, which is how a connection string carries one.
PASSWORD_IN_ADDRESS = re.compile(
    r"(?P<prefix>[a-zA-Z][a-zA-Z0-9+.\-]*://[^:/@\s]+:)(?P<password>[^@\s]+)@"
)

#: Libraries that log the address they called, at the level this instance writes at. `httpx` writes
#: one line per request with the whole URL in it, and the path of a claim address is the Bridge's
#: one-time token, which `SYN-R11` forbids a log line to hold. The transport's own request log is
#: therefore raised out of the way: what Spendle writes about a call is its own line, redacted.
QUIET_LOGGERS = ("httpx", "httpcore")


def _says_credential(name: str) -> bool:
    return name in CREDENTIAL_NAMES or any(marker in name for marker in CREDENTIAL_MARKERS)


def _says_personal(name: str) -> bool:
    return name in PERSONAL_NAMES or any(marker in name for marker in PERSONAL_MARKERS)


class Redactor:
    """What may be written: a credential never, a household figure only at detail (`OPS-R37`)."""

    def __init__(self, *, secrets: Sequence[str] = (), detail: LogDetail | bool = False) -> None:
        self._secrets = tuple(secret for secret in secrets if secret)
        self._detail = detail if isinstance(detail, LogDetail) else LogDetail(detailed=detail)

    def text(self, value: str) -> str:
        """A piece of text with every credential in it replaced, a connection string included."""
        scrubbed = PASSWORD_IN_ADDRESS.sub(lambda match: f"{match['prefix']}{REDACTED}@", value)
        for secret in self._secrets:
            scrubbed = scrubbed.replace(secret, REDACTED)
        return scrubbed

    def value(self, value: object) -> object:
        """A value of any shape, with the credentials inside its text replaced."""
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, Mapping):
            return {str(key): self.value(item) for key, item in value.items()}
        if isinstance(value, (bytes, bytearray)):
            return REDACTED
        if isinstance(value, Iterable):
            return [self.value(item) for item in value]
        return value

    def fields(self, given: Mapping[str, object]) -> dict[str, object]:
        """The fields a line may carry, in the order it gave them."""
        kept: dict[str, object] = {}
        for name, value in given.items():
            lowered = name.lower()
            if _says_credential(lowered):
                kept[name] = REDACTED
            elif _says_personal(lowered):
                if self._detail.detailed:
                    kept[name] = self.value(value)
            else:
                kept[name] = self.value(value)
        return kept


class JsonFormatter(logging.Formatter):
    """One JSON object per line: the time, the level, the logger, the message and the fields."""

    def __init__(self, redactor: Redactor) -> None:
        super().__init__()
        self._redactor = redactor

    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": self._redactor.text(record.getMessage()),
        }
        given = getattr(record, EXTRAS, None)
        if isinstance(given, Mapping):
            kept = self._redactor.fields({str(name): item for name, item in given.items()})
            if kept:
                line[EXTRAS] = kept
        if record.exc_info and record.exc_info[0] is not None:
            stack = "".join(traceback.format_exception(*record.exc_info)).strip()
            line["error"] = self._redactor.text(stack)
        return json.dumps(line, ensure_ascii=False, default=str)


def configure_logging(
    level: str,
    *,
    stream: TextIO | None = None,
    secrets: Sequence[str] = (),
    detail: LogDetail | bool = False,
) -> logging.Handler:
    """Write structured lines at `level`, redacting `secrets`, and answer with the handler.

    The root handler is replaced rather than added to, so calling this twice (a test, or a
    reconfiguration) never doubles the lines. `detail` is `OPS-R38`'s switch, and it is the
    household's own: a `LogDetail` the process keeps, so that turning the setting on takes effect on
    the next line, or a plain `bool` for a test that is about one line.
    """
    handler: logging.Handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(JsonFormatter(Redactor(secrets=secrets, detail=detail)))
    root = logging.getLogger()
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(level.upper())
    for name in QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    return handler
