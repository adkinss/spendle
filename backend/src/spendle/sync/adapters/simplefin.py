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
from urllib.parse import SplitResult, unquote, urljoin, urlsplit, urlunsplit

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
#: `SYN-R51`: what a run's sentence says when a call failed at the transport and the failure carried
#: no words of its own. A blank after the colon is exactly what `SYN-R47`'s error-text column exists
#: to prevent — *"The bank did not answer: ."* is a failure nobody can act on (`D54`).
DEADLINE_FAILURE = "the call did not finish inside the deadline"
CONNECTION_FAILURE = "a connection to the bank could not be made"
LOOKUP_FAILURE = "the bank's address could not be resolved"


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
        """`SYN-R24`, `SYN-R25`, `SYN-R50`: the accounts of one window, and no `pending`."""
        await self._refuse_a_non_public_address(access_url)
        parsed = urlsplit(access_url)
        answer = await self._send(
            "GET",
            f"{_without_credentials(parsed)}/{ACCOUNTS_PATH}",
            params={"start-date": str(_epoch(since)), "end-date": str(_epoch(until))},
            auth=httpx.BasicAuth(unquote(parsed.username or ""), unquote(parsed.password or "")),
            follow_one_redirect=True,
        )
        return _account_set(answer)

    async def _refuse_a_non_public_address(self, url: str) -> None:
        """`SYN-R03`: the rule, before anything is sent, and only while the setting is off."""
        if self._allow_local_addresses:
            return
        await self._judge_the_address(url)

    async def _judge_a_redirect_target(self, target: str, *, called: str) -> None:
        """`SYN-R50`: the target of one redirect, judged before the second packet is sent.

        The address that was called needs no new check: it was judged before the first request, or
        exempted by the test-only setting, which exists for the address the *caller* named. Any
        *other* address a server's answer names must pass `SYN-R03`, and the setting does not exempt
        it — a redirect is a second address, and it is the one `SYN-R03` is about, because a
        token or a Bridge that points a read at a machine inside the household's network is exactly
        what the rule stops. A target the rule refuses is refused with the rule's own sentence,
        before any request is made to it.
        """
        if _authority_of(target) == _authority_of(called):
            return
        await self._judge_the_address(target)

    async def _judge_the_address(self, url: str) -> None:
        """`SYN-R03`: the addresses a name resolves to, refused by the rule if any is not public."""
        host = urlsplit(url).hostname or ""
        check_public(host, await _addresses_of(host))

    async def _send(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        auth: httpx.Auth | None = None,
        follow_one_redirect: bool = False,
    ) -> httpx.Response:
        """One request, with everything that can go wrong on the wire translated.

        A client per call, because a sync runs once a day: a pooled connection kept open for the
        rest of the day would be a socket held for nothing.

        A redirect is read here rather than by `httpx` (`follow_redirects` is off), because the
        address rule has to judge the target *before* the second request and `httpx` would make it
        first. Only a caller that asks for it (`SYN-R50`, the account read) has one followed, and
        only one: a second answer is read as any answer is, so another `3xx` is the same refusal a
        claim's `3xx` is — `SYN-R04` and `SYN-R05` are about the claim address, and it sends `POST`
        and never asks, so a redirect there stays the refusal those rules make it.
        """
        async with httpx.AsyncClient(
            verify=not self._allow_local_addresses,
            timeout=self._timeout,
            follow_redirects=False,
        ) as client:
            answer = await self._one(
                client, method, url, params=params, auth=auth, accept_a_redirect=follow_one_redirect
            )
            if follow_one_redirect and _points_somewhere_else(answer):
                target = _where_it_points(answer, called=url)
                await self._judge_a_redirect_target(target, called=url)
                answer = await self._one(client, "GET", target, params=params, auth=auth)
        return answer

    async def _one(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None,
        auth: httpx.Auth | None,
        accept_a_redirect: bool = False,
    ) -> httpx.Response:
        """One request, with a failure on the wire and an unusable status read as this port's words.

        `SYN-R51` is the three arms below: a deadline that passed, a connection that could not be
        made and a name that could not be resolved are each named in the sentence a run is recorded
        with, and anything else the transport says is kept when it said anything at all. What stood
        here until `D54` was `str(failure)` alone, which is empty for the commonest of them and left
        the run's sentence reading "The bank did not answer: ." — no kind, nothing to act on.

        A `3xx` is a failure here — the answer a claim's is (`SYN-R04`) — unless the caller asked to
        read one (`SYN-R50`). That is the *first* request of the account read and never the second,
        so a redirect that points at another redirect is refused rather than walked.
        """
        try:
            answer = await client.request(method, url, params=params, auth=auth)
        except httpx.TimeoutException as failure:
            raise ProviderUnreachable(DEADLINE_FAILURE) from failure
        except httpx.ConnectError as failure:
            raise ProviderUnreachable(_kind_of(failure)) from failure
        except httpx.TransportError as failure:
            raise ProviderUnreachable(str(failure) or type(failure).__name__) from failure
        if accept_a_redirect and _points_somewhere_else(answer):
            return answer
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


def _points_somewhere_else(answer: httpx.Response) -> bool:
    """`SYN-R50`: a `3xx` that says where to go. One with no `Location` says nothing to follow."""
    return 300 <= answer.status_code < 400 and bool(answer.headers.get("location"))


def _where_it_points(answer: httpx.Response, *, called: str) -> str:
    """Where one redirect points, as an `https` address with no credentials of its own (`SYN-R50`).

    The `Location` may be a path rather than an address, so it is read against the address that was
    called. A target that is not `https`, or that names no host, is not one this client takes, and
    the redirect's own status is the refusal for it — the rule about *addresses* is `SYN-R03`'s, and
    it is applied to the target next. Credentials in the target are dropped rather than used: the
    read's credential is the Access URL's (`SYN-R11`), and an address a bank's answer chose is not
    one to send somebody else's secret to.
    """
    parsed = urlsplit(_joined(called, answer.headers.get("location", "")))
    if parsed.scheme != "https" or not parsed.hostname:
        raise ProviderRefused(answer.status_code)
    authority = parsed.netloc.rpartition("@")[2]
    return urlunsplit((parsed.scheme, authority, parsed.path, parsed.query, ""))


def _authority_of(url: str) -> str:
    """The host and port an address names, which is what makes two addresses the same one."""
    return urlsplit(url).netloc.rpartition("@")[2].lower()


def _joined(called: str, location: str) -> str:
    """A `Location` read against the address that was called, as the address it names (`SYN-R50`).

    `urljoin` is typed as returning `Any`, because its answer follows whether the base it was given
    was text or bytes. It is a string here, always, and naming that keeps the type checker able to
    see the address this returns rather than an `Any` spreading out of this function.
    """
    joined: str = urljoin(called, location)
    return joined


def _kind_of(failure: httpx.ConnectError) -> str:
    """`SYN-R51`: a name that could not be resolved reads apart from a refused connection."""
    return LOOKUP_FAILURE if _a_lookup_failed(failure) else CONNECTION_FAILURE


def _a_lookup_failed(failure: BaseException) -> bool:
    """Whether a name lookup is what failed, however far down `httpx` and the socket wrapped it."""
    current: BaseException | None = failure
    for _ in range(10):
        if current is None:
            return False
        if isinstance(current, socket.gaierror):
            return True
        current = current.__cause__ or current.__context__
    return False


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
