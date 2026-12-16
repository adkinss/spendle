"""`PLD-R03`: the one base address Plaid is called at, and the values the setting may hold.

Nothing a member enters chooses the address Spendle calls: Plaid's two hosts are fixed, and
`PLAID_ENV` is the deployment's one way to pick between them. The two allowed values are
`production`, which is also what an unset or empty setting means, and `sandbox`; any other value is
refused, naming the setting, before a request is made. The one exception is the test-only setting of
section 4 of `specs/016-plaid.md`, which lets the tests reach a loopback fake and is off in every
deployment.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlsplit

from spendle.shared.domain.errors import CredentialUnreadable, InvalidSetting
from spendle.sync.domain.errors import PlaidEnvNotAllowed

#: `PLD-R03`: Plaid's production host, which is what the setting means when it is not set at all.
PRODUCTION_BASE = "https://production.plaid.com"
#: `PLD-R03`: Plaid's sandbox host, the setting's other allowed value.
SANDBOX_BASE = "https://sandbox.plaid.com"
#: `PLD-R03`: the setting's allowed values, each with the host it names.
HOSTS: dict[str, str] = {"production": PRODUCTION_BASE, "sandbox": SANDBOX_BASE}
#: `PLD-R03`: the setting a refusal names.
SETTING = "PLAID_ENV"


def base_address(setting: str | None) -> str:
    """`PLD-R03`: the host a `PLAID_ENV` value names, or the refusal that names the setting."""
    if not setting:
        return PRODUCTION_BASE
    host = HOSTS.get(setting)
    if host is None:
        raise PlaidEnvNotAllowed(setting=setting, allowed=tuple(HOSTS))
    return host


def plaid_base(setting: str | None, *, allow_local: bool) -> str:
    """`PLD-R03`: the address Plaid is called at, judged once, where the application is built.

    With the test-only setting off, which is every deployment, the value is `base_address`'s and a
    value that is neither environment refuses the start. With it on, `PLAID_ENV` may hold the
    loopback address of the fake of `specs/016-plaid.md` section 4, because the setting is the one
    place the address is chosen and a test that reached the fake any other way would prove nothing
    about the code a deployment runs.
    """
    if allow_local and setting and setting.startswith("https://"):
        return setting.rstrip("/")
    return base_address(setting)


@dataclass(frozen=True)
class PlaidKeys:
    """`PLD-R01`, `PLD-R02`: the household's client ID and secret, together a secret.

    Both are kept out of `repr`, so a keys object that reaches a log line or a trace says nothing
    (`SYN-R11`). The stored form is the JSON `as_text` writes, encrypted by the repository's own
    cipher (`SYN-R09`), and `from_text` is the one place a stored value is read back as keys. It
    lives in the domain because the application holds and passes it, and only the client of
    `adapters.plaid` sends it.
    """

    client_id: str = ""
    secret: str = ""

    def __repr__(self) -> str:
        return "PlaidKeys(...)"

    def as_text(self) -> str:
        """`PLD-R02`: the keys as the one encrypted column holds them."""
        return json.dumps({"client_id": self.client_id, "secret": self.secret})

    @classmethod
    def from_text(cls, text: str) -> PlaidKeys:
        """`PLD-R02`, `SYN-R43`: stored keys read back, or the refusal to read them."""
        try:
            held = json.loads(text)
            return cls(client_id=str(held["client_id"]), secret=str(held["secret"]))
        except (ValueError, TypeError, KeyError) as failure:
            raise CredentialUnreadable(
                "The stored Plaid keys are not a client ID and secret."
            ) from failure

    def ending(self) -> str:
        """`PLD-R21`: the last four characters of the client ID, which is all a page may be told."""
        return self.client_id[-ENDING_LENGTH:]


#: `PLD-R21`: how many characters of the client ID the Plaid page is told.
ENDING_LENGTH = 4


@dataclass(frozen=True)
class HeldKeys:
    """`PLD-R21`: the household's keys with the two facts the page is told about their check."""

    keys: PlaidKeys
    checked_at: datetime
    checked_by_member_id: str


#: `PLD-R06`: the setting a refusal of the redirect URI names.
REDIRECT_SETTING = "PLAID_REDIRECT_URI"
#: `PLD-R07`: the connection's name when Link reported none, which is the word for the service.
DEFAULT_PLAID_NAME = "Plaid"


def check_redirect_uri(uri: str | None, *, base: str) -> None:
    """`PLD-R06`, `PLD-S07`: Production asks for `https`, so a start with anything else is refused.

    The rule is about the two together: Sandbox accepts `http://localhost`, and an unset or empty
    setting means no redirect URI at all. The refusal names the setting, as every refusal of a
    setting does (`OPS-R02`), before any request is made.
    """
    if not uri or base != PRODUCTION_BASE:
        return
    if urlsplit(uri).scheme != "https":
        raise InvalidSetting(
            REDIRECT_SETTING, "Use an https address while PLAID_ENV is production."
        )


@dataclass(frozen=True)
class PlaidExchange:
    """`PLD-R07`: what Plaid answers for a public token: the whole credential, and the Item's id.

    Both are kept out of `repr`, so an exchange that reaches a log line or a trace says nothing
    (`SYN-R11`). The access token is the connection's one secret and is stored encrypted
    (`PLD-R02`); the Item's id is a fact about the connection and is stored in the clear.
    """

    access_token: str = field(default="", repr=False)
    item_id: str = field(default="", repr=False)


@dataclass(frozen=True)
class PlaidAccount:
    """`PLD-R11`, `PLD-R12`: one account of `/accounts/get`, as Plaid names its facts.

    The balance is the text of `balances.current` and not a number, so a rounding rule has one
    home (`SPD-R02`) and it is not the reading of an answer.
    """

    account_id: str
    name: str
    currency: str
    mask: str | None = None
    kind: str = ""
    subtype: str = ""
    current: str | None = None
