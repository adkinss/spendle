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
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from enum import StrEnum
from urllib.parse import urlsplit

from spendle.shared.domain.errors import CredentialUnreadable, InvalidSetting
from spendle.sync.domain.errors import PlaidEnvNotAllowed
from spendle.sync.domain.reported import ReportedAccount, ReportedSet, ReportedTransaction
from spendle.sync.domain.states import AttemptOutcome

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


#: `PLD-R15`: the ISO 4217 code for "no currency", which an account or a row that names none is read
#: with, so one rule refuses both (`SYN-R17`).
NO_CURRENCY = "XXX"
#: `PLD-R10`: how many times one run starts its read again after the bank's data moved under it.
RESTARTS = 3
#: `PLD-R17`: the two Plaid account types whose `current` is money owed, which `ACC-R02` stores as
#: a negative balance (`SPD-R03`).
OWED_KINDS = frozenset({"credit", "loan"})
#: `PLD-R12`: the one type Spendle does not read, and the sentence that says so.
INVESTMENT_KIND = "investment"
THE_INVESTMENT_SENTENCE = (
    "Spendle reads bank and card accounts. It does not read investment accounts."
)


class ItemRemoval(StrEnum):
    """`PLD-R20`: what Disconnect's call to `/item/remove` came to, which the page is told.

    A failed removal never stops the disconnect, so it is a fact beside the disconnected
    connection and no refusal: `NOT_REMOVED` is what makes the page say that the Item can still
    show in Plaid's Dashboard.
    """

    REMOVED = "REMOVED"
    NOT_REMOVED = "NOT_REMOVED"


#: `PLD-R01`, `PLD-R18`: the `error_code`s that mean the two keys are wrong. Plaid answers
#: `INVALID_API_KEYS` for a wrong secret and `INVALID_CLIENT_ID` for a wrong client ID, and
#: `UNAUTHORIZED_ENVIRONMENT` for keys that are not for the host asked. The household's mistake is
#: the same in all three, so the check of `PLD-R01` and a sync's read both use this one set.
KEYS_REFUSED_CODES = frozenset(
    {"INVALID_API_KEYS", "INVALID_CLIENT_ID", "UNAUTHORIZED_ENVIRONMENT"}
)
#: `PLD-R18`: the four codes only the member's own sign-in at the bank can mend.
LOGIN_NEEDED_CODES = frozenset(
    {"ITEM_LOGIN_REQUIRED", "ACCESS_NOT_GRANTED", "ITEM_NOT_FOUND", "INVALID_ACCESS_TOKEN"}
)
#: `PLD-R18`, `SYN-R42`: the three codes that are Plaid or a bank not answering, retried as a `5xx`.
NOT_ANSWERING_CODES = frozenset(
    {"RATE_LIMIT_EXCEEDED", "INSTITUTION_DOWN", "INSTITUTION_NOT_RESPONDING"}
)
#: `PLD-R18`: a bank with more history than `/transactions/sync` will send.
HISTORY_TOO_LARGE_CODE = "TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED"
#: `PLD-R18`: the first pull of a new Item is not finished, which is no failure at all.
PRODUCT_NOT_READY = "PRODUCT_NOT_READY"


def outcome_for_plaid_code(error_code: str) -> AttemptOutcome:
    """`PLD-R18`: a Plaid answer's `error_code`, read as what it means. The code alone decides.

    The four of the member's own sign-in are the one outcome SimpleFIN's refused credential is, so
    the state is `NEEDS_REATTACH` and only *Reconnect with Plaid* ends it (`SYN-R33`). The keys
    and the too-large history have outcomes of their own, because each has its own sentence
    (`PLD-R19`). The three of a source not answering are `UNAVAILABLE`, which `SYN-R42` retries.
    Every other code, a blank one included, is one failed attempt that is not retried: an answer
    Spendle cannot use would be refused again. No code leaves `PAYMENT_DUE`, which is SimpleFIN's
    alone, and `PRODUCT_NOT_READY` is read before this is asked, because it is no failure.
    """
    if error_code in LOGIN_NEEDED_CODES:
        return AttemptOutcome.CREDENTIAL_REFUSED
    if error_code in KEYS_REFUSED_CODES:
        return AttemptOutcome.PLAID_KEYS_REFUSED
    if error_code == HISTORY_TOO_LARGE_CODE:
        return AttemptOutcome.PLAID_HISTORY_TOO_LARGE
    if error_code in NOT_ANSWERING_CODES:
        return AttemptOutcome.UNAVAILABLE
    return AttemptOutcome.REFUSED


def money_out_is_negative(amount: str) -> str:
    """`PLD-R14`, `SPD-R03`: Plaid's amount with its sign turned, as text for `SYN-R36`'s parser.

    Plaid says a positive amount is money that left the account, and Spendle says a negative one is.
    The turn is made on the text so that the rounding stays one rule's (`SPD-R02`): text that is not
    an amount stays not an amount and is counted as rejected (`SYN-S38`).
    """
    held = amount.strip()
    return held[1:] if held.startswith("-") else f"-{held}"


def balance_as_owed_or_held(current: str, *, kind: str) -> str:
    """`PLD-R17`, `ACC-R02`: `balances.current` with the sign the account's type gives it.

    Plaid reports what a card or a loan owes as a positive number, and Spendle stores money owed as
    a negative balance, so those two types are turned and every other type is kept as sent.
    """
    return money_out_is_negative(current) if kind in OWED_KINDS else current


@dataclass(frozen=True)
class PlaidTransaction:
    """`PLD-R13` to `PLD-R15`: one `added` entry of `/transactions/sync`, as Plaid names it.

    The amount is text and not a number, so `SPD-R02`'s rule has one home. `currency` is the ISO
    code or, when Plaid names only an unofficial one, that code, and `XXX` when it names neither.
    """

    transaction_id: str
    account_id: str
    amount: str
    on: date
    name: str
    merchant_name: str | None
    pending: bool
    currency: str


@dataclass(frozen=True)
class PlaidChanges:
    """`PLD-R09`, `PLD-R16`: everything one read of `/transactions/sync` came to, and its cursor.

    `modified` and `removed` are only the ids Plaid named: Spendle never applies either
    (`SYN-R40`, `SYN-R44`), it counts the ones it holds.
    """

    added: tuple[PlaidTransaction, ...]
    modified: tuple[str, ...]
    removed: tuple[str, ...]
    cursor: str


@dataclass(frozen=True)
class PlaidItem:
    """`PLD-R07`, `PLD-R09`: a Plaid connection's Item, and where its last stored sync ended."""

    item_id: str
    cursor: str | None = None


def reported_set_of(
    accounts: Sequence[PlaidAccount], changes: PlaidChanges | None, *, item_id: str, at: datetime
) -> ReportedSet:
    """`PLD-R11` to `PLD-R17`: what one run read, as the set every service's sync is stored from.

    Each account of `/accounts/get` is reported with the rows `added` names for it, the posted
    ones only (`PLD-R13`: a pending row is not reported at all, so it is neither stored nor
    counted), the amount turned so that money out is negative (`PLD-R14`), and the balance signed
    by the account's type (`PLD-R17`). A row of an account `/accounts/get` did not name is left
    out, because nothing can map it. The balance is dated by the run, as SimpleFIN's is by the
    source, and an account that states none is reported with none, which stores no snapshot.
    """
    posted = [one for one in (changes.added if changes is not None else ()) if not one.pending]
    return ReportedSet(
        accounts=tuple(
            ReportedAccount(
                id=account.account_id,
                name=account.name,
                conn_id=item_id,
                currency=account.currency or NO_CURRENCY,
                balance=(
                    ""
                    if account.current is None
                    else balance_as_owed_or_held(account.current, kind=account.kind)
                ),
                balance_date=at,
                transactions=tuple(
                    ReportedTransaction(
                        id=one.transaction_id,
                        posted=datetime.combine(one.on, time.min, tzinfo=UTC),
                        amount=money_out_is_negative(one.amount),
                        description=one.name,
                        payee=one.merchant_name,
                        on=one.on,
                        currency=one.currency,
                    )
                    for one in posted
                    if one.account_id == account.account_id
                ),
                mask=account.mask,
                kind=account.kind,
                subtype=account.subtype,
            )
            for account in accounts
        )
    )
