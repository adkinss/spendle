"""Structured logs and redaction: `OPS-R37` (`PLAN.md` slice 0.4).

Logs are structured lines written to the container's output, every credential is redacted, and a
transaction description, an amount, an account name or an institution name does not appear at the
normal level. The redaction is a policy object, so a test reads what it does to a line rather than
trusting that nobody ever logs a secret.
"""

from __future__ import annotations

import io
import json
import logging
import sys
from collections.abc import Mapping
from datetime import datetime

import pytest

from spendle.operations.adapters.logging import REDACTED, configure_logging

SESSION_SECRET = "a-dummy-session-secret-that-is-long-enough-to-pass"

CREDENTIAL_FIELDS: dict[str, str] = {
    "access_url": "https://user:bridge-password@bridge.example/simplefin",
    "password": "hunter2",
    "session_secret": SESSION_SECRET,
    "encryption_key": "c3BlbmRsZS1kdW1teS1lbmNyeXB0aW9uLWtleTAwMDA=",
    "api_key": "sk-a-provider-key",
    "token": "an-invite-token",
    "authorization": "Bearer an-access-token",
    "cookie": "spendle_session=abc",
}

PERSONAL_FIELDS: dict[str, str] = {
    "account_name": "Joint Checking",
    "institution_name": "First Bank",
    "description": "Whole Foods Market",
    "amount": "42.00",
}


def emitted(
    stream: io.StringIO,
    message: str,
    fields: Mapping[str, object] | None = None,
    *,
    detail: bool = False,
) -> dict[str, object]:
    """Log one line at info level the way the application does, and return it parsed."""
    configure_logging(level="info", stream=stream, secrets=[SESSION_SECRET], detail=detail)
    logging.getLogger("spendle.sync").info(message, extra={"fields": fields or {}})
    written = stream.getvalue()
    assert written.endswith("\n"), "a log line ends with a newline"
    assert written.count("\n") == 1, f"one structured line expected, wrote {written!r}"
    parsed = json.loads(written)
    assert isinstance(parsed, dict)
    return parsed


def fields_of(line: dict[str, object]) -> dict[str, object]:
    """The fields a line carries; a line with nothing to add has no such key."""
    fields = line.get("fields", {})
    assert isinstance(fields, dict)
    return fields


def test_logging_draws_the_lines_it_writes_from_the_containers_own_output() -> None:
    """The default stream is stdout, which is where the container collects its output."""
    handler = configure_logging(level="info", secrets=[])
    assert isinstance(handler, logging.StreamHandler)
    assert handler.stream is sys.stdout


def test_logging_a_line_is_one_structured_json_object() -> None:
    """One line, one JSON object, holding the level, the logger, the message and the fields."""
    stream = io.StringIO()
    line = emitted(stream, "sync finished", {"accounts": 3})
    assert line["level"] == "INFO"
    assert line["logger"] == "spendle.sync"
    assert line["message"] == "sync finished"
    assert fields_of(line)["accounts"] == 3
    written = line["time"]
    assert isinstance(written, str)
    assert datetime.fromisoformat(written).tzinfo is not None


@pytest.mark.parametrize("detail", [False, True])
def test_OPS_R37_every_credential_is_redacted(detail: bool) -> None:
    """A credential field is replaced by its marker at every level, detail included."""
    stream = io.StringIO()
    line = emitted(stream, "sync finished", CREDENTIAL_FIELDS, detail=detail)
    written = json.dumps(line)
    for value in CREDENTIAL_FIELDS.values():
        assert value not in written, f"{value!r} reached the log"
    for name in CREDENTIAL_FIELDS:
        assert fields_of(line)[name] == REDACTED


def test_OPS_R37_a_credential_inside_the_message_is_scrubbed_too() -> None:
    """A secret is scrubbed wherever it appears, in the text of a line and in a database address."""
    stream = io.StringIO()
    line = emitted(
        stream,
        "connecting with "
        f"{SESSION_SECRET} to postgresql+asyncpg://spendle_app:change-me-password@postgres:5432/db",
    )
    message = str(line["message"])
    assert SESSION_SECRET not in message
    assert "change-me-password" not in message
    assert f"postgresql+asyncpg://spendle_app:{REDACTED}@postgres:5432/db" in message


def test_OPS_R37_personal_figures_do_not_appear_at_the_normal_level() -> None:
    """An account name, an institution, a description and an amount are left out at info level."""
    stream = io.StringIO()
    line = emitted(stream, "sync finished", PERSONAL_FIELDS)
    written = json.dumps(line)
    assert fields_of(line) == {}
    for value in PERSONAL_FIELDS.values():
        assert value not in written, f"{value!r} reached the log at the normal level"


def test_OPS_R37_detail_keeps_the_figures_and_still_redacts_the_credentials() -> None:
    """A raise in detail (OPS-R38) shows the figures and still never shows a credential."""
    stream = io.StringIO()
    line = emitted(stream, "sync finished", {**PERSONAL_FIELDS, **CREDENTIAL_FIELDS}, detail=True)
    assert fields_of(line)["account_name"] == "Joint Checking"
    assert fields_of(line)["amount"] == "42.00"
    assert fields_of(line)["access_url"] == REDACTED


def test_OPS_R37_an_exception_stays_one_line_and_is_scrubbed_as_well() -> None:
    """A failure is one line too, and the stack it carries cannot smuggle a secret out."""
    stream = io.StringIO()
    configure_logging(level="info", stream=stream, secrets=[SESSION_SECRET])
    try:
        raise ValueError(f"the secret is {SESSION_SECRET}")
    except ValueError:
        logging.getLogger("spendle.sync").warning(
            "sync failed", exc_info=True, extra={"fields": {"probe": "database"}}
        )
    written = stream.getvalue()
    assert written.count("\n") == 1, f"one line expected, wrote {written!r}"
    line = json.loads(written)
    assert line["level"] == "WARNING"
    assert "ValueError" in line["error"]
    assert SESSION_SECRET not in line["error"]


def test_SYN_R11_the_client_librarys_own_request_log_is_not_written() -> None:
    """`SYN-R11`: `httpx` logs the whole URL it called at info level, and a URL is not written."""
    stream = io.StringIO()
    configure_logging(level="info", stream=stream, secrets=[])
    logging.getLogger("httpx").info(
        "HTTP Request: POST https://bridge.example/simplefin/claim/ec7f1d4a"
    )
    assert stream.getvalue() == "", "the client wrote the address it called into the log"
    # What the application writes about a call is its own line, and this is the level it keeps.
    logging.getLogger("httpx").warning("something the library wants to be read")
    assert "something the library wants to be read" in stream.getvalue()


def test_logging_the_level_setting_decides_what_is_written() -> None:
    """`LOG_LEVEL` is the baseline the container writes at (`.env.example`)."""
    stream = io.StringIO()
    configure_logging(level="warning", stream=stream, secrets=[])
    logger = logging.getLogger("spendle.sync")
    logger.info("a detail nobody asked for")
    logger.warning("something worth knowing")
    written = stream.getvalue()
    assert "a detail nobody asked for" not in written
    assert "something worth knowing" in written
