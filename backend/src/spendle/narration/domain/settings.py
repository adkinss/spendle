"""The narration's four settings, the switch, and the rules a value has to pass (`LLM-R01` to
`R03`).

`LLM-R03` names four settings — the base URL, the model name, the API key and a daily limit — and
`LLM-R01` adds the switch they are turned on with. Only an active Owner changes any of them
(`LLM-R02`), and the refusal that says so is written once, here, so every act is refused in the same
words (`IDN-R50`).

**The record carries no key** (`LLM-R05`, `LLM-R08`). `NarrationSettings` holds whether one is
*stored* and never the key itself, for the reason `sync.domain.connections.Connection` holds no
Access URL: every place a record can go — a response, a log line, an audit record — is one `LLM-R08`
forbids the key to be, and keeping it out of the record is what makes that true by construction
rather than by everyone remembering.

**The base URL's rule is the opposite of the bank's** (`LLM-R07`). A plain `http` address is
accepted here only when its host is a loopback or a private-network address, because a local model
runs on the household's own network and a public service may not be used in the clear; the kinds
themselves are
`spendle.shared.domain.addresses`', which the bank's rule reads the other way round. An address that
carries a user name or a password is refused too, because the key belongs in the `Authorization`
header (`LLM-R08`) and the audit record of a change writes the base URL down.

**The daily limit is the household's own day** (`LLM-R10` with `SPD-R06`): `the_limit_resets_at` is
the next midnight where the household is, which is the same boundary every other period in this
application uses.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

from spendle.narration.domain.errors import BaseUrlNotAllowed, DailyLimitReached
from spendle.shared.domain.addresses import is_local
from spendle.shared.domain.errors import Forbidden, ValidationFailed
from spendle.shared.domain.timezone import Zone, start_of_day, to_local
from spendle.shared.domain.viewer import Role, Viewer

#: `LLM-R03`: how many narrations a household may make in a day, which `OPS-R32` names as 20.
DEFAULT_DAILY_LIMIT = 20
#: `LLM-R03`: how long a model name may be. No requirement bounds it; the column is text and this is
#: the same shape a connection's name has, so a paste of a whole page is refused rather than stored.
MODEL_MAX_LENGTH = 64
#: `LLM-R03`: how long a base URL may be, for the same reason.
BASE_URL_MAX_LENGTH = 200
#: `IDN-R51`, `LLM-R05`: the kind every change to these settings is recorded under, so the audit
#: view's filter finds them and no other area's change is mistaken for one of these.
SETTINGS_CHANGED_KIND = "narration_settings_changed"
#: The schemes an OpenAI-style endpoint is reached with (`LLM-R06`).
SCHEMES = ("http", "https")
ONE_DAY = timedelta(days=1)


def require_an_owner(viewer: Viewer) -> None:
    """`LLM-R02`, `IDN-R50`: only an active Owner changes these settings, and the refusal says so.

    It names the role that may act rather than the one the caller holds, because section 5.14 of the
    plain-words amendment has the screen say *Only an Owner can change these.* and section 6 keeps a
    role's own code — `VIEWER` — off a screen.
    """
    if viewer.role is not Role.OWNER:
        raise Forbidden("Only an Owner can change these.", viewer.role)


@dataclass(frozen=True)
class NarrationSettings:
    """`LLM-R03`: the four settings, the switch, and never the key (`LLM-R05`, `LLM-R08`)."""

    household_id: str
    #: `LLM-R01`: off in every new install, and only an Owner turns it on.
    enabled: bool
    base_url: str
    model: str
    daily_limit: int
    #: `LLM-R05`: whether a key is stored. The key itself is the repository's to hold, and it never
    #: reaches a use case, a response or a record.
    api_key_saved: bool


@dataclass(frozen=True)
class NarrationDefaults:
    """`D31`: the values a household starts with, which are the environment's own.

    `LLM_BASE_URL`, `LLM_MODEL` and `LLM_DAILY_LIMIT` are declared in `.env.example`, and they are
    read as the seed a new household's settings answer with — the way `DEFAULT_SYNC_HOUR` is. The
    stored settings are the real ones, and the switch is deliberately not among these: `LLM-R01` has
    narration off in every new install whatever the environment says.
    """

    base_url: str
    model: str
    daily_limit: int


@dataclass(frozen=True)
class SettingChange:
    """`LLM-R05`: one setting that moved, with its old value and its new one."""

    setting: str
    before: object
    after: object


def check_base_url(value: str, *, max_length: int = BASE_URL_MAX_LENGTH) -> str:
    """`LLM-R03`, `LLM-R06`: an endpoint address, or the refusal that it is not one.

    The shape is checked here and the scheme's rule is `check_base_url_is_local` below, because that
    one needs the addresses a host resolves to and resolving is the adapter's. What is refused here
    is what can be judged from the text alone: a scheme that is neither `http` nor `https`, no host
    at all, credentials in the address — which `LLM-R08` keeps out, since the key belongs in the
    header and this address is written into the audit record — and a query or a fragment, neither of
    which an endpoint's base URL carries.
    """
    trimmed = value.strip()
    if not trimmed:
        raise BaseUrlNotAllowed("A base URL is needed: the address of the model provider to call.")
    if len(trimmed) > max_length:
        raise BaseUrlNotAllowed(f"A base URL is at most {max_length} characters.")
    parsed = urlsplit(trimmed)
    if parsed.scheme not in SCHEMES:
        raise BaseUrlNotAllowed("A base URL must start with http:// or https://.")
    if not parsed.hostname:
        raise BaseUrlNotAllowed("A base URL must name a host.")
    if parsed.username or parsed.password:
        raise BaseUrlNotAllowed(
            "A base URL must carry no user name and no password: the API key goes in the"
            " Authorization header of each request."
        )
    if parsed.query or parsed.fragment:
        raise BaseUrlNotAllowed("A base URL must carry no query and no fragment.")
    return trimmed


def check_base_url_is_local(value: str, addresses: Sequence[str]) -> None:
    """`LLM-R07`: a plain `http` address only to a loopback or a private-network address.

    `addresses` is every address the host resolved to, which the caller has already looked up: the
    rule is about the addresses a name *resolves to* rather than about the text of the name, so a
    name that answers with a public address and a private one is refused for the public one. The
    rule is asked only of an `http` address — `https` reaches anything — and the caller is what
    decides that, because only it can see the scheme without resolving.
    """
    host = urlsplit(value).hostname or ""
    for address in addresses:
        if is_local(address):
            continue
        shown = address if host == address else f"{host!r}, which resolves to {address},"
        raise BaseUrlNotAllowed(
            "Spendle calls a plain-http address only when it is on the household's own network,"
            f" and this one is {shown} which is not a loopback or a private address. Use https://"
            " for a public service, or the local address of your own server."
        )


def check_model(value: str, *, max_length: int = MODEL_MAX_LENGTH) -> str:
    """`LLM-R03`: the model name, which an OpenAI-style call sends as it stands.

    It may be empty, because a household that has not set one has not turned narration on either
    (`LLM-R01`): the schema refuses the pair, and this only refuses a name too long to be one.
    """
    trimmed = value.strip()
    if len(trimmed) > max_length:
        raise ValidationFailed(f"A model name is at most {max_length} characters.")
    return trimmed


def check_daily_limit(value: int, *, minimum: int = 1) -> int:
    """`LLM-R03`, `LLM-R10`: a limit of at least one. Zero is what the switch is for (`LLM-R01`)."""
    if value < minimum:
        raise ValidationFailed(f"The daily limit must be at least {minimum} narration a day.")
    return value


def the_limit_resets_at(now: datetime, zone: Zone) -> datetime:
    """`LLM-R10`, `SPD-R06`: the next midnight where the household is, as an instant.

    The day a limit counts is the household's own, so the reset is its own midnight rather than
    UTC's: a household in New York that has spent its day at 21:00 is not refused for a day that
    UTC has already begun.
    """
    return start_of_day(to_local(now, zone).date() + ONE_DAY, zone)


def require_room(held: int, *, limit: int, resets_at: datetime, zone: Zone) -> None:
    """`LLM-R10`, `LLM-S03`: the household's day's calls, refused past its limit.

    The refusal names the moment the limit resets in the household's own clock and carries the
    instant beside it, for the reason `SYN-R22`'s does: what a member reads has to be a time
    they can act on, and a screen renders its own moments (`SPD-R05`).
    """
    if held >= limit:
        raise DailyLimitReached(limit=limit, resets_at=resets_at, zone=zone)


def the_changes(
    before: NarrationSettings, wanted: NarrationSettings, *, api_key_saved: bool
) -> list[SettingChange]:
    """`LLM-R05`: every setting that moved, in `LLM-R03`'s own order, with both of its values.

    The key's two values are booleans rather than keys: neither record holds a key, so what is
    recorded is that one was saved — before and after — and never what it is.
    """
    pairs = (
        ("enabled", before.enabled, wanted.enabled),
        ("base_url", before.base_url, wanted.base_url),
        ("model", before.model, wanted.model),
        ("api_key", before.api_key_saved, api_key_saved),
        ("daily_limit", before.daily_limit, wanted.daily_limit),
    )
    return [
        SettingChange(setting=setting, before=was, after=becomes)
        for setting, was, becomes in pairs
        if was != becomes
    ]


def as_details(changes: Sequence[SettingChange]) -> dict[str, object]:
    """`LLM-R05`: the record's own shape, which is the trail's shape for a setting everywhere."""
    return {
        "changes": [
            {"setting": change.setting, "from": change.before, "to": change.after}
            for change in changes
        ]
    }


def a_day_of(zone: Zone, now: datetime) -> tuple[datetime, datetime]:
    """`SPD-R06`: the household's own day, as the two instants a count is taken over.

    `since` is midnight where the household is and `until` is the next one, so a call made at 23:30
    local belongs to the day the household saw rather than to the next one UTC's clock reached.
    """
    local_date: date = to_local(now, zone).date()
    return start_of_day(local_date, zone), start_of_day(local_date + ONE_DAY, zone)
