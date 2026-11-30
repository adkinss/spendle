"""The SimpleFIN client: HTTPS, Basic auth, and the rule about which addresses it may call.

`SYN-R03` is the reason this file is more than three lines of `httpx`. Every address the client is
about to call is resolved and checked first, and the check happens *before* the request, so a
refused address costs no packet and a crafted setup token cannot make the server reach a machine
inside the household's network. The rule itself is the domain's
(`spendle.sync.domain.addresses`); what is here is the resolution that feeds it, the two calls the
protocol has (`SYN-R04`, `SYN-R05`), and the translation of everything that can go wrong on the wire
into the port's own vocabulary.

**The one setting, and what it does.** `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES` is off in every deployment
and on only in tests (`.env.example`, `003` section 4). With it on, the address rule is skipped and
the certificate of the address called is not verified, which is what lets the tests' fake — a
loopback address with a certificate no authority signed — stand in for the Bridge. With it off,
which is what a household runs, every address is checked and every certificate is verified, so the
exception cannot be reached by a deployment that has not deliberately turned it on.
"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Mapping
from datetime import UTC, datetime
from urllib.parse import SplitResult, unquote, urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from spendle.shared.domain.errors import InvalidInstant
from spendle.sync.domain.addresses import check_public
from spendle.sync.domain.errors import (
    AddressNotResolvable,
    ProviderAnswerUnreadable,
    ProviderRefused,
    ProviderUnreachable,
)
from spendle.sync.domain.reported import (
    ReportedAccount,
    ReportedConnection,
    ReportedError,
    ReportedSet,
    ReportedTransaction,
)

#: The deadline of one call. A sync is a background job, so a bank that has not answered in ten
#: seconds is a bank that is not answering (`SYN-R42`), and slice 3.7's retries wait longer anyway.
DEFAULT_TIMEOUT_SECONDS = 10.0
ACCOUNTS_PATH = "accounts"
SERVER_ERROR = 500


class SimpleFinProvider:
    """`SYN-R04`, `SYN-R05`: one `POST` to claim, and one `GET` per sync, and nothing else."""

    def __init__(
        self, *, allow_local_addresses: bool = False, timeout: float = DEFAULT_TIMEOUT_SECONDS
    ) -> None:
        self._allow_local_addresses = allow_local_addresses
        self._timeout = timeout

    async def claim(self, address: str) -> str:
        """`SYN-R04`: one `POST` to `address`, and the Access URL the answer carries."""
        await self._refuse_a_non_public_address(address)
        answer = await self._send("POST", address)
        return _access_url(answer.text)

    async def accounts(self, access_url: str, *, since: datetime, until: datetime) -> ReportedSet:
        """`SYN-R24`, `SYN-R25`: the accounts and transactions of one window, and no `pending`."""
        await self._refuse_a_non_public_address(access_url)
        parsed = urlsplit(access_url)
        answer = await self._send(
            "GET",
            f"{_without_credentials(parsed)}/{ACCOUNTS_PATH}",
            params={"start-date": str(_epoch(since)), "end-date": str(_epoch(until))},
            auth=httpx.BasicAuth(unquote(parsed.username or ""), unquote(parsed.password or "")),
        )
        return _account_set(answer)

    async def _refuse_a_non_public_address(self, url: str) -> None:
        """`SYN-R03`: the rule, before anything is sent, and only while the setting is off."""
        if self._allow_local_addresses:
            return
        host = urlsplit(url).hostname or ""
        check_public(host, await _addresses_of(host))

    async def _send(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        auth: httpx.Auth | None = None,
    ) -> httpx.Response:
        """One request, with everything that can go wrong on the wire translated.

        A client per call, because a sync runs once a day: a pooled connection kept open for the
        rest of the day would be a socket held for nothing, and a redirect is not followed, because
        `SYN-R05` allows no second request to the address that was called.
        """
        try:
            async with httpx.AsyncClient(
                verify=not self._allow_local_addresses,
                timeout=self._timeout,
                follow_redirects=False,
            ) as client:
                answer = await client.request(method, url, params=params, auth=auth)
        except httpx.TransportError as failure:
            raise ProviderUnreachable(str(failure)) from failure
        if answer.status_code >= SERVER_ERROR:
            raise ProviderUnreachable(f"it answered {answer.status_code}")
        if not answer.is_success:
            raise ProviderRefused(answer.status_code)
        return answer


async def _addresses_of(host: str) -> list[str]:
    """Every address this name resolves to, which is what the rule is about (`SYN-R03`).

    The resolver is the loop's own, so nothing here blocks the event loop while a name is looked up,
    and a name that resolves to nothing is a refusal rather than a failure of the request.
    """
    try:
        resolved = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as failure:
        raise AddressNotResolvable(host) from failure
    # An entry of the answer is a `(host, port)` pair whose host is the text the rule judges; the
    # socket module types it loosely, so it is narrowed here rather than trusted.
    addresses = {entry[4][0] for entry in resolved}
    return sorted(address for address in addresses if isinstance(address, str))


def _access_url(body: str) -> str:
    """`SYN-R04`: the answer's body, which is the Access URL the claim answered with.

    The shape is the spec's own definition (section 2): an `https` address carrying Basic-Auth
    credentials. A body that is not one — an error page answered `200`, say — is an answer that
    cannot be read rather than a credential to store and call.
    """
    text = body.strip()
    parsed = urlsplit(text)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.username:
        raise ProviderAnswerUnreadable("the claim did not answer with an Access URL")
    return text


def _without_credentials(parsed: SplitResult) -> str:
    """The Access URL without its credentials, which the request's own header carries instead."""
    authority = parsed.netloc.rpartition("@")[2]
    return f"{parsed.scheme}://{authority}{parsed.path.rstrip('/')}"


def _epoch(moment: datetime) -> int:
    """The instant as the Unix epoch seconds the protocol asks for (`SYN-R23`)."""
    if moment.tzinfo is None:
        raise InvalidInstant(
            "a sync window instant has no zone; instants are stored in UTC (SPD-R05)"
        )
    return int(moment.timestamp())


class _Transaction(BaseModel):
    """One transaction of the answer, in the protocol's own fields (`003` section 3)."""

    model_config = ConfigDict(extra="ignore")

    id: str
    posted: int
    amount: str
    description: str = ""
    payee: str | None = None


class _Account(BaseModel):
    """One account of the answer. The balance's date is the protocol's hyphenated `balance-date`."""

    model_config = ConfigDict(extra="ignore")

    id: str
    currency: str
    balance: str
    balance_date: int = Field(alias="balance-date")
    name: str = ""
    conn_id: str = ""
    transactions: list[_Transaction] = Field(default_factory=list)


class _Connection(BaseModel):
    """One connection of the answer, which names the institution a screen shows."""

    model_config = ConfigDict(extra="ignore")

    conn_id: str
    name: str = ""
    org_name: str = ""


class _Error(BaseModel):
    """One entry of the answer's `errlist` (`SYN-R41`): a connection, a code and a sentence."""

    model_config = ConfigDict(extra="ignore")

    conn_id: str = ""
    code: str = ""
    msg: str = ""


class _Answer(BaseModel):
    """A whole Account Set. The three lists are the whole of what this application reads of it.

    `accounts` has no default, and that is `SYN-R43`'s rule: an answer with no accounts list is not
    an answer at all, so it is refused here rather than read as a connection that reported nothing.
    The other two may be absent, because a connection with nothing to report is a normal answer.
    """

    model_config = ConfigDict(extra="ignore")

    accounts: list[_Account]
    errlist: list[_Error] = Field(default_factory=list)
    connections: list[_Connection] = Field(default_factory=list)


def _account_set(answer: httpx.Response) -> ReportedSet:
    """`SYN-R43`: the body read as the domain's records, or a refusal to read it at all.

    An `accounts` list that is missing is a refusal and not an empty answer, which is what `SYN-R43`
    asks for: an answer with no accounts in it would read as a connection that has none, and the
    difference between "nothing to report" and "not a report" is the whole of that rule.
    """
    try:
        parsed = _Answer.model_validate_json(answer.content)
    except ValidationError as failure:
        raise ProviderAnswerUnreadable("it is not an Account Set") from failure
    return ReportedSet(
        connections=tuple(
            ReportedConnection(conn_id=item.conn_id, name=item.name, org_name=item.org_name)
            for item in parsed.connections
        ),
        accounts=tuple(_reported_account(item) for item in parsed.accounts),
        errors=tuple(
            ReportedError(conn_id=item.conn_id, code=item.code, message=item.msg)
            for item in parsed.errlist
        ),
    )


def _reported_account(item: _Account) -> ReportedAccount:
    """One account of the answer, with its instants read as instants and its text left as text.

    `posted` and `balance-date` are epoch seconds in the protocol; they become aware instants in UTC
    here, because that is what they are. Which calendar date an instant falls on in the household's
    zone, and what an amount's decimal string comes to in minor units, are `SYN-R35` and `SYN-R36` —
    slice 3.6's rules, applied by the sync that stores the rows.
    """
    return ReportedAccount(
        id=item.id,
        name=item.name,
        conn_id=item.conn_id,
        currency=item.currency,
        balance=item.balance,
        balance_date=datetime.fromtimestamp(item.balance_date, tz=UTC),
        transactions=tuple(
            ReportedTransaction(
                id=row.id,
                posted=datetime.fromtimestamp(row.posted, tz=UTC),
                amount=row.amount,
                description=row.description,
                payee=row.payee,
            )
            for row in item.transactions
        ),
    )
