"""The rules a setting must satisfy before the instance starts (`OPS-R02`, `OPS-R04`).

Each rule here is a pure function of the text the environment holds: it answers with the value the
rest of the application uses, or refuses with `InvalidSetting`, naming the setting and what is wrong
with it. Nothing here reads the environment; that is the adapter's job.
"""

from __future__ import annotations

import base64
import binascii
import ipaddress
from urllib.parse import urlsplit

from spendle.shared.domain.errors import InvalidSetting, InvalidTimeZone
from spendle.shared.domain.timezone import parse_zone

MODES = ("development", "production")
LOG_LEVELS = "debug, info, warning or error"
ENCRYPTION_KEY_BYTES = 32
SESSION_SECRET_BYTES = 32
SESSION_SECRET_PROBLEM = f"must be at least {SESSION_SECRET_BYTES} bytes of text"
ENCRYPTION_KEY_PROBLEM = "must be 32 bytes of Base64, as `openssl rand -base64 32` writes it"
ADDRESS_PROBLEM = "must be a PostgreSQL URL using the asyncpg driver, as in postgresql+asyncpg://"

FLAGS: dict[str, bool] = {"1": True, "0": False, "true": True, "false": False}


def check_secret(value: str, *, setting: str) -> str:
    """`IDN-R40`: a session secret short enough to guess is not a secret."""
    if len(value.encode("utf-8")) < SESSION_SECRET_BYTES:
        raise InvalidSetting(setting, SESSION_SECRET_PROBLEM)
    return value


def check_encryption_key(value: str, *, setting: str) -> bytes:
    """`SYN-R09`: the key the cipher needs, exactly 32 bytes, written as Base64."""
    try:
        key = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidSetting(setting, ENCRYPTION_KEY_PROBLEM) from exc
    if len(key) != ENCRYPTION_KEY_BYTES:
        raise InvalidSetting(
            setting,
            f"must decode to exactly {ENCRYPTION_KEY_BYTES} bytes, and this decodes to {len(key)}",
        )
    return key


def check_database_url(value: str, *, setting: str) -> str:
    """`OPS-R06`: the connection the application uses, with a host, a password and a database."""
    parsed = urlsplit(value)
    if parsed.scheme != "postgresql+asyncpg":
        raise InvalidSetting(setting, ADDRESS_PROBLEM)
    if not parsed.hostname:
        raise InvalidSetting(setting, "names no host")
    if not parsed.password:
        raise InvalidSetting(setting, "carries no password")
    if not parsed.path.strip("/"):
        raise InvalidSetting(setting, "names no database")
    return value


def check_base_url(value: str, *, setting: str) -> str:
    """The address a member reaches Spendle at, which links are joined onto (`.env.example`)."""
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"}:
        raise InvalidSetting(setting, "must start with http:// or https://")
    if not parsed.netloc:
        raise InvalidSetting(setting, "names no host")
    if parsed.path not in {"", "/"}:
        raise InvalidSetting(setting, "must carry no path, because links are joined onto it")
    if parsed.query or parsed.fragment:
        raise InvalidSetting(setting, "must carry no query and no fragment")
    return value.rstrip("/")


def check_optional_url(value: str | None, *, setting: str) -> str | None:
    """An address that may be empty, where empty means the feature is off (`LLM-R03`)."""
    if not value:
        return None
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise InvalidSetting(setting, "must be an http:// or https:// address, or empty")
    return value


def check_mode(value: str, *, setting: str) -> str:
    """`OPS-R05`: anything other than `development` — an unset value included — is production."""
    if value not in MODES:
        raise InvalidSetting(setting, "must be development or production")
    return value


def check_log_level(value: str, *, setting: str) -> str:
    """`OPS-R37`: the baseline the container writes at."""
    level = value.strip().lower()
    if level not in {"debug", "info", "warning", "error"}:
        raise InvalidSetting(setting, f"must be {LOG_LEVELS}")
    return level


def check_bind_address(value: str, *, setting: str) -> str:
    """`OPS-R04`: an address to listen on; the container's own one is in the example."""
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError as exc:
        raise InvalidSetting(setting, f"must be an address, and {value!r} is not one") from exc


def check_port(value: str, *, setting: str) -> int:
    """The port the web server publishes on the host (`.env.example`)."""
    port = whole_number(value, setting=setting)
    if not 1 <= port <= 65535:
        raise InvalidSetting(setting, "must be a port from 1 to 65535")
    return port


def check_hour(value: str, *, setting: str) -> int:
    """`OPS-R32`: an hour of the day a new household starts with, zero-padded in the example."""
    hour = whole_number(value, setting=setting)
    if not 0 <= hour <= 23:
        raise InvalidSetting(setting, "must be an hour from 0 to 23")
    return hour


def check_flag(value: str, *, setting: str) -> bool:
    """A setting that is on or off, as `1`/`0` (`SYN-R03`)."""
    flag = FLAGS.get(value.strip().lower())
    if flag is None:
        raise InvalidSetting(setting, "must be 1 or 0")
    return flag


def check_at_least(value: str, *, setting: str, minimum: int) -> int:
    """A whole number with a floor (`LLM-R03`)."""
    number = whole_number(value, setting=setting)
    if number < minimum:
        raise InvalidSetting(setting, f"must be at least {minimum}")
    return number


def check_time_zone(value: str, *, setting: str) -> str:
    """`SPD-R07`: the household's zone, answered as the name the database will hold."""
    try:
        return parse_zone(value).key
    except InvalidTimeZone as exc:
        raise InvalidSetting(setting, f"is not a known time zone: {value!r}") from exc


def check_directory(value: str, *, setting: str) -> str:
    """`OPS-R17`: an absolute path, because a relative one means a different place per process.

    A backup written relative to whatever directory a process happened to start in is a backup
    nobody can find afterwards, so the shape is refused at startup rather than resolved and
    forgotten (`OPS-R02`, `OPS-R17`).
    """
    path = value.strip()
    if not path.startswith("/"):
        raise InvalidSetting(setting, "must be an absolute path, as in /backups")
    return path


def whole_number(value: str, *, setting: str) -> int:
    """Text that is a whole number written in full, `06` included (`.env.example`)."""
    text = value.strip()
    if not text.isdigit():
        raise InvalidSetting(setting, f"must be a whole number, and {value!r} is not one")
    return int(text)
