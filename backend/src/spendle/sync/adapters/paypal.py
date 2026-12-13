"""The PayPal client: the token, the pieces, the pages, the halving and the balances (`PPL-R03`).

PayPal's Transaction Search is the second outside service this application calls (`SPD-R29`). It is
called at exactly one base address — `PPL-R03`'s setting, whose two allowed values are PayPal's live
host and its sandbox — and never at one a member typed, so this client has none of the address rule
`simplefin.py` carries. What it has instead is the shape of the read the specification asks for:

- **One token, held in memory only** (`PPL-R06`). A run asks for a token when it holds none that is
  still good, and the token is never stored: it is the credential's short-lived shadow, and
  `SYN-R11` forbids it anywhere but memory.
- **The window in pieces of at most 31 days** (`PPL-R08`). PayPal answers at most 31 days per
  request, so `sync.domain.pieces` cuts the window and this reads every piece, page by page until
  the last page the answer names, with the fields and the filter the rule names.
- **A piece PayPal refuses is halved** (`PPL-R11`), down to a piece of one day; a refusal of that
  one day fails the run, naming the day.
- **The balances once per run** (`PPL-R09`), each balance becoming one reported account keyed by its
  currency, which is what a sync maps or ignores (`SYN-R15`).

**Nothing here stores and nothing here decides a date.** Every value crosses as the source reported
it — an instant as an instant, an amount as the decimal string it arrived as — so which calendar
date it becomes in the household's zone (`SYN-R35`) and what it comes to in minor units (`SYN-R36`)
stay where those rules live, in the sync that stores the rows. What *is* decided here is a row's
description, because the three names `PPL-R13` reads arrive in PayPal's own fields and the words of
a T-code are PayPal's own vocabulary (`sync.domain.paypal`); what a row *means* for what is stored —
its status (`PPL-R12`), its fee row (`PPL-R14`) and its funding flag (`PPL-R15`) — crosses as the
source's own words and is judged by the sync. The read is finished before anything is returned,
which is the client's half of `PPL-R10`: a failure in any page or in the balances raises rather
than returning a partial answer, so the sync has nothing to store and stores nothing.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from spendle.shared.domain.clock import Clock, SystemClock
from spendle.sync.domain.errors import (
    PayPalBaseNotAllowed,
    PayPalRefusesTransactionSearch,
    PieceTooLarge,
    ProviderAnswerUnreadable,
    ProviderRefused,
    ProviderUnreachable,
)

# `PPL-R02`, `PPL-R05`: the credential's own home is `sync.domain.paypal`, and this is a deliberate
# re-export of it — the adapter's own name for it since slice 23.2, and the alias is what makes the
# re-export explicit rather than something a type checker has to infer.
from spendle.sync.domain.paypal import (
    ALLOWED_BASES,
    LIVE_BASE,
    NOT_AUTHORIZED,
    the_description_of,
    the_words_of_a_t_code,
)
from spendle.sync.domain.paypal import PayPalCredential as PayPalCredential
from spendle.sync.domain.pieces import Piece, halved, pieces_of
from spendle.sync.domain.reported import (
    ReportedAccount,
    ReportedConnection,
    ReportedSet,
    ReportedTransaction,
)
from spendle.sync.domain.states import NOT_AUTHORIZED_STATUS
from spendle.sync.domain.window import Window

#: `PPL-R03`, `PPL-R06`, `PPL-R08`: the three paths this client calls, and nothing else. The
#: sign-in path is named `OAUTH_PATH` rather than after the token it answers with, because a
#: constant whose name holds *token* reads to a secrets scanner as one (`S105`) and it is not.
OAUTH_PATH = "/v1/oauth2/token"
TRANSACTIONS_PATH = "/v1/reporting/transactions"
BALANCES_PATH = "/v1/reporting/balances"
#: `PPL-R08`: the parameters every transactions request carries, as the rule writes them.
FIELDS = "transaction_info,payer_info"
ONLY_BALANCE_AFFECTING = "Y"
PAGE_SIZE = 500
#: `PPL-R11`: the name PayPal refuses a range too wide with.
TOO_LARGE = "RESULTSET_TOO_LARGE"
#: The deadline of one call, and PayPal's own server-error boundary (`SYN-R42`).
DEFAULT_TIMEOUT_SECONDS = 10.0
SERVER_ERROR = 500
#: `PPL-R18`: the status PayPal asks Spendle to slow down with, which `SYN-R42` retries.
TOO_MANY_REQUESTS = 429
#: `SYN-R51`: what a call that failed at the transport says when the failure carried no words.
DEADLINE_FAILURE = "the call did not finish inside the deadline"
CONNECTION_FAILURE = "a connection to PayPal could not be made"


@dataclass(frozen=True)
class _Row:
    """One transaction of the answer, with the currency it belongs to (`PPL-R13`, `PPL-R16`)."""

    currency: str
    transaction: ReportedTransaction


class _TooLarge(Exception):
    """`PPL-R11`, internal: this piece was refused as `RESULTSET_TOO_LARGE`, so it is halved."""


class PayPalProvider:
    """`PPL-R03`, `PPL-R06`, `PPL-R08`: one read of a window, and the token it is made with."""

    def __init__(
        self,
        *,
        base: str = LIVE_BASE,
        allow_local_addresses: bool = False,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        clock: Clock | None = None,
    ) -> None:
        self._base = base.rstrip("/")
        self._allow_local_addresses = allow_local_addresses
        self._timeout = timeout
        #: `FCT-R03`: the clock, because the token's life is a fact about the current instant and
        #: nothing in this application reads the system time outside `shared.domain.clock`.
        self._clock: Clock = clock if clock is not None else SystemClock()
        #: `PPL-R06`: the token and the instant it stops being good, in memory only.
        self._token: str | None = None
        self._token_good_until: datetime | None = None

    async def check_credential(self, credential: PayPalCredential) -> None:
        """`PPL-R02`, `PPL-R07`: exactly one token request, and nothing else at all.

        This is the whole of what making a PayPal connection by sync asks PayPal: the two values are
        proved by one token request, and no account is read, because `PPL-R02` leaves the connection
        *unchecked* until its first read (`SYN-R08`). A refusal reaches the caller as the port's own
        `ProviderRefused`, and a PayPal that does not answer or answers something unreadable raises
        its own failure — all three store nothing, because nothing is written until this returns.
        """
        self._refuse_a_base_the_rule_does_not_allow()
        await self._ask_for_a_token(credential)

    async def read(
        self, credential: PayPalCredential, *, since: datetime, until: datetime
    ) -> ReportedSet:
        """`PPL-R08`-`R11`: every page of every piece, and the balances, as one answer.

        Nothing is returned until every piece, every page and the balances have been read, which is
        the client's half of `PPL-R10`: a failure raises here rather than returning a partial
        answer, so the sync that stores what this returns has nothing to store when it fails.
        """
        self._refuse_a_base_the_rule_does_not_allow()
        token = await self._a_token_that_is_still_good(credential)
        rows: list[_Row] = []
        for piece in pieces_of(Window(since=since, until=until)):
            rows.extend(await self._every_transaction(token, piece))
        balances = await self._balances(token)
        return _reported(rows, balances)

    def _refuse_a_base_the_rule_does_not_allow(self) -> None:
        """`PPL-R03`: with the test-only setting off, only PayPal's two addresses may be called.

        The setting's own value is validated when it is read (`base_address`), so a deployment never
        reaches here with a value the rule refuses. This is the second half of `PPL-S04`: with
        `PAYPAL_ALLOW_LOCAL_ADDRESSES` off, the fake's loopback address is not one of the two and no
        request is made to it, which is what keeps the exception the tests' alone.
        """
        if self._allow_local_addresses:
            return
        if self._base not in ALLOWED_BASES:
            raise PayPalBaseNotAllowed(setting=self._base, allowed=ALLOWED_BASES)

    async def _a_token_that_is_still_good(self, credential: PayPalCredential) -> str:
        """`PPL-R06`: the token held while it is good, or a fresh one when it is not."""
        now = self._clock.now()
        if (
            self._token is not None
            and self._token_good_until is not None
            and now < self._token_good_until
        ):
            return self._token
        return await self._ask_for_a_token(credential)

    async def _ask_for_a_token(self, credential: PayPalCredential) -> str:
        """`PPL-R06`: one token request, and the token held with the life PayPal gave it."""
        answer = await self._send(
            "POST",
            OAUTH_PATH,
            auth=httpx.BasicAuth(credential.client_id, credential.secret),
            data={"grant_type": "client_credentials"},
        )
        _refuse_a_status(answer)
        token = _token_answer(answer)
        self._token = token.access_token
        self._token_good_until = self._clock.now() + timedelta(seconds=token.expires_in)
        return self._token

    async def _every_transaction(self, token: str, piece: Piece) -> list[_Row]:
        """`PPL-R08`, `PPL-R11`: every row of one piece, halving it when PayPal refuses it.

        A piece wider than PayPal will answer comes back as `RESULTSET_TOO_LARGE`, and the rule's
        way out is to ask for less: the piece is split in half and each half read the same way. A
        piece of a single day cannot be split again (`halved` returns nothing), so a refusal there
        is the run's own failure, with the day named.
        """
        try:
            return await self._pages_of(token, piece)
        except _TooLarge:
            half = halved(piece)
            if half is None:
                raise PieceTooLarge(piece.since.date()) from None
            rows: list[_Row] = []
            for part in half:
                rows.extend(await self._every_transaction(token, part))
            return rows

    async def _pages_of(self, token: str, piece: Piece) -> list[_Row]:
        """`PPL-R08`: one piece, read page by page until the last page the answer names."""
        rows: list[_Row] = []
        page = 1
        while True:
            answer = await self._send(
                "GET",
                TRANSACTIONS_PATH,
                params=_transaction_params(piece, page),
                headers=_bearer(token),
            )
            _refuse_a_piece_that_is_too_large(answer)
            _refuse_a_status(answer)
            read = _transactions_answer(answer)
            rows.extend(_rows_of(read))
            if page >= read.total_pages:
                return rows
            page += 1

    async def _balances(self, token: str) -> _BalancesAnswer:
        """`PPL-R09`: the balances, once for the whole run."""
        answer = await self._send("GET", BALANCES_PATH, headers=_bearer(token))
        _refuse_a_status(answer)
        return _balances_answer(answer)

    async def _send(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
        auth: httpx.Auth | None = None,
        data: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        """One request, with everything that can go wrong on the wire translated.

        A client per call, because a sync runs once a day: a pooled connection kept open for the
        rest of the day would be a socket held for nothing. The certificate is verified unless the
        test-only setting is on, which is the same exception `PPL-R03` names for the address.
        """
        async with httpx.AsyncClient(
            verify=not self._allow_local_addresses,
            timeout=self._timeout,
            follow_redirects=False,
        ) as client:
            try:
                return await client.request(
                    method,
                    f"{self._base}{path}",
                    params=params,
                    headers=headers,
                    auth=auth,
                    data=data,
                )
            except httpx.TimeoutException as failure:
                raise ProviderUnreachable(DEADLINE_FAILURE) from failure
            except httpx.ConnectError as failure:
                raise ProviderUnreachable(CONNECTION_FAILURE) from failure
            except httpx.TransportError as failure:
                raise ProviderUnreachable(str(failure) or type(failure).__name__) from failure


def _transaction_params(piece: Piece, page: int) -> dict[str, str]:
    """`PPL-R08`: the parameters every transactions request carries, as the rule writes them."""
    return {
        "start_date": piece.since.isoformat(),
        "end_date": piece.until.isoformat(),
        "fields": FIELDS,
        "balance_affecting_records_only": ONLY_BALANCE_AFFECTING,
        "page_size": str(PAGE_SIZE),
        "page": str(page),
    }


def _bearer(token: str) -> dict[str, str]:
    """`PPL-R06`: the token as the bearer credential every read carries."""
    return {"Authorization": f"Bearer {token}"}


def _refuse_a_status(answer: httpx.Response) -> None:
    """`SYN-R42`, `PPL-R18`: a status this client does not accept, read as the port's own refusal.

    A `429`, a `5xx` and a transport failure are one thing to `PPL-R18`: the source did not answer
    anything Spendle can use, so `SYN-R42`'s retry is what follows and all three are
    `ProviderUnreachable` here. A `401` is the credential refused, and every other status — a `402`
    among them, because `PAYMENT_DUE` is SimpleFIN's billing state and not PayPal's — is one refusal
    Spendle cannot use.

    A `403` is read by its *body* (`PPL-R18`): PayPal names the refusal, and the one name that means
    "this app may not search transactions" is raised as `PayPalRefusesTransactionSearch`, whose
    sentence is `PPL-R19`'s own. A `403` that names anything else is a refusal like any other.
    """
    if answer.status_code == TOO_MANY_REQUESTS or answer.status_code >= SERVER_ERROR:
        raise ProviderUnreachable(f"it answered {answer.status_code}")
    if not answer.is_success:
        if answer.status_code == NOT_AUTHORIZED_STATUS and _the_name_of(answer) == NOT_AUTHORIZED:
            raise PayPalRefusesTransactionSearch()
        raise ProviderRefused(answer.status_code)


def _the_name_of(answer: httpx.Response) -> str:
    """`PPL-R18`: PayPal's own name for a refusal, when the body carries one it can be read from.

    A body that is not JSON, or one that is JSON without a `name`, answers nothing: the refusal is
    then read by its status alone, which is what every `403` was read by before this rule.
    """
    try:
        held = json.loads(answer.content)
    except ValueError:
        return ""
    if not isinstance(held, dict):
        return ""
    return str(held.get("name", ""))


def _refuse_a_piece_that_is_too_large(answer: httpx.Response) -> None:
    """`PPL-R11`: a `400` naming `RESULTSET_TOO_LARGE` is the one refusal a piece is halved for."""
    if answer.status_code == 400 and TOO_LARGE in answer.text:
        raise _TooLarge()


def _token_answer(answer: httpx.Response) -> _TokenAnswer:
    """`PPL-R06`, `SYN-R43`: the token request's body, or a refusal to read it."""
    try:
        return _TokenAnswer.model_validate_json(answer.content)
    except ValidationError as failure:
        raise ProviderAnswerUnreadable("the token request did not answer with a token") from failure


def _transactions_answer(answer: httpx.Response) -> _TransactionsAnswer:
    """`PPL-R08`, `SYN-R43`: one page of the search, or a refusal to read it."""
    try:
        return _TransactionsAnswer.model_validate_json(answer.content)
    except ValidationError as failure:
        raise ProviderAnswerUnreadable("a page of transactions is not a page") from failure


def _balances_answer(answer: httpx.Response) -> _BalancesAnswer:
    """`PPL-R09`, `SYN-R43`: the balances read, or a refusal to read it."""
    try:
        return _BalancesAnswer.model_validate_json(answer.content)
    except ValidationError as failure:
        raise ProviderAnswerUnreadable("the balances read is not a balances answer") from failure


def _rows_of(answer: _TransactionsAnswer) -> list[_Row]:
    """`PPL-R13`, `PPL-R14`: one page's transactions, with their currencies and their fees.

    The source's own values cross unchanged: the id, the instant, the amount's decimal string, the
    status and the T-code it gave the transaction, and the fee it took. The description is the first
    of the three names `PPL-R13` reads that is not blank — the other party's name, the subject, then
    PayPal's own words for the T-code — which is decided here because the three arrive in PayPal's
    fields and the words of a code are PayPal's vocabulary (`sync.domain.paypal`).
    """
    rows: list[_Row] = []
    for detail in answer.transaction_details:
        info = detail.transaction_info
        name = _payer_name(detail.payer_info)
        rows.append(
            _Row(
                currency=info.transaction_amount.currency_code,
                transaction=ReportedTransaction(
                    id=info.transaction_id,
                    posted=_instant(info.transaction_initiation_date),
                    amount=info.transaction_amount.value,
                    description=the_description_of(
                        name,
                        info.transaction_subject,
                        the_words_of_a_t_code(info.transaction_event_code),
                    ),
                    payee=name or None,
                    # `PPL-R12`: the status crosses as the source wrote it, and what it means for
                    # what is stored is the sync's own rule rather than this client's.
                    status=info.transaction_status,
                    # `PPL-R13`, `PPL-R15`: the T-code, which names a row the holder gave no subject
                    # and says whether a credit is the funding of a purchase.
                    event_code=info.transaction_event_code,
                    # `PPL-R14`: the fee, which is what makes a second row.
                    fee=None if info.fee_amount is None else info.fee_amount.value,
                ),
            )
        )
    return rows


def _payer_name(payer: _Payer | None) -> str:
    """`PPL-R13`: the other party's name when the answer carries one, and nothing otherwise."""
    if payer is None or payer.payer_name is None:
        return ""
    return payer.payer_name.alternate_full_name


def _instant(text: str) -> datetime:
    """`PPL-R13`, `SYN-R43`: an instant as the answer wrote it, or a refusal to read it."""
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as failure:
        raise ProviderAnswerUnreadable(f"a date is not an instant: {text!r}") from failure
    if moment.tzinfo is None:
        raise ProviderAnswerUnreadable(f"a date has no zone: {text!r}")
    return moment


def _reported(rows: Sequence[_Row], balances: _BalancesAnswer) -> ReportedSet:
    """`PPL-R09`, `PPL-R13`: the balances as reported accounts, and the rows on their currency.

    One reported account per balance currency, keyed by the currency code (`PPL-R09`), and each row
    goes to the account of its own currency: a row in a currency no balance names is left off, which
    cannot happen in practice but is stated rather than assumed. The instant the balances were taken
    is the accounts' own balance date, and it is the same for all of them because one call answered
    them. The one reported connection is PayPal itself, which is what a screen names the source by.
    """
    taken_at = _instant(balances.as_of_time)
    by_currency: dict[str, list[ReportedTransaction]] = {}
    for row in rows:
        by_currency.setdefault(row.currency, []).append(row.transaction)
    accounts = tuple(
        ReportedAccount(
            id=balance.currency,
            name=f"PayPal {balance.currency}",
            conn_id="",
            currency=balance.currency,
            balance=balance.total_balance.value,
            balance_date=taken_at,
            transactions=tuple(by_currency.get(balance.currency, ())),
        )
        for balance in balances.balances
    )
    return ReportedSet(
        connections=(ReportedConnection(conn_id="", name="PayPal", org_name="PayPal"),),
        accounts=accounts,
    )


class _Money(BaseModel):
    """One amount, as PayPal sends it: a currency code and a decimal string (`PPL-R13`)."""

    model_config = ConfigDict(extra="ignore")

    currency_code: str
    value: str


class _PayerName(BaseModel):
    """The other party's name, in the one field of `payer_name` this application reads."""

    model_config = ConfigDict(extra="ignore")

    alternate_full_name: str = ""


class _Payer(BaseModel):
    """`PPL-R13`: the other party of a transaction, when the answer carries one."""

    model_config = ConfigDict(extra="ignore")

    payer_name: _PayerName | None = None


class _TransactionInfo(BaseModel):
    """One transaction's own fields, of which this application reads the six the rules name."""

    model_config = ConfigDict(extra="ignore")

    transaction_id: str
    transaction_initiation_date: str
    transaction_status: str = ""
    transaction_event_code: str = ""
    transaction_subject: str = ""
    transaction_amount: _Money
    fee_amount: _Money | None = None


class _TransactionDetail(BaseModel):
    """One entry of a page: the transaction, and the other party (`PPL-R13`)."""

    model_config = ConfigDict(extra="ignore")

    transaction_info: _TransactionInfo
    payer_info: _Payer | None = None


class _TransactionsAnswer(BaseModel):
    """One page of the transactions search (`PPL-R08`).

    The list may be empty — a piece with nothing in it is a normal answer — but `total_pages` is
    what the reading stops at, so a page that names no further page ends the piece.
    """

    model_config = ConfigDict(extra="ignore")

    transaction_details: list[_TransactionDetail] = Field(default_factory=list)
    total_pages: int = 1
    page: int = 1


class _Balance(BaseModel):
    """One balance of the answer: a currency and its total (`PPL-R09`)."""

    model_config = ConfigDict(extra="ignore")

    currency: str
    total_balance: _Money


class _BalancesAnswer(BaseModel):
    """The balances read: one balance per currency, and the instant they were taken (`PPL-R09`)."""

    model_config = ConfigDict(extra="ignore")

    balances: list[_Balance] = Field(default_factory=list)
    as_of_time: str


class _TokenAnswer(BaseModel):
    """The token request's answer: the token, and the life PayPal gives it (`PPL-R06`)."""

    model_config = ConfigDict(extra="ignore")

    access_token: str
    expires_in: int
