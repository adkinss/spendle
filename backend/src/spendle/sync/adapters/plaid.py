"""The Plaid client: the one transport every call of the service is made through (`PLD-R03`).

Plaid is the fourth outside service this application calls (`SPD-R29`). It is called at exactly
one base address — `PLD-R03`'s setting, whose two allowed values are Plaid's production and
sandbox hosts — and never at one a member typed. Every call is a `POST` of a JSON body, the
household's keys travel in the two headers Plaid names, and an error is read by its `error_code`
alone (`PLD-R18`).

This module holds what every call shares and the calls made so far: the keys check of `PLD-R01`, the
link token (`PLD-R05`, `PLD-R08`), the exchange of a public token (`PLD-R07`) and the read of an
Item's accounts (`PLD-R11`). The calls that read a page of `/transactions/sync` and remove an Item
are added by the slices that need them, each one more method on the same transport.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date
from typing import Any

import httpx

from spendle.sync.domain.errors import (
    PlaidDataKeptChanging,
    PlaidEnvNotAllowed,
    PlaidRefused,
    ProviderAnswerUnreadable,
    ProviderUnreachable,
)
from spendle.sync.domain.plaid import (
    HOSTS,
    NO_CURRENCY,
    RESTARTS,
    PlaidAccount,
    PlaidChanges,
    PlaidExchange,
    PlaidKeys,
    PlaidTransaction,
)

#: `PLD-R01`: the call the keys are checked with. It lists one institution, which every pair of keys
#: may do, so a refusal here is a refusal of the keys and of nothing else.
KEYS_PATH = "/institutions/get"
#: `PLD-R07`, `PLD-R11`: the exchange of a public token, and the read of an Item's accounts.
EXCHANGE_PATH = "/item/public_token/exchange"
ACCOUNTS_PATH = "/accounts/get"
#: `PLD-R09`, `PLD-R10`: the call a page is read with, the page size asked, and the error code that
#: says the bank's data moved while the pages were being read.
SYNC_PATH = "/transactions/sync"
REMOVE_PATH = "/item/remove"
PAGE_SIZE = 500
MUTATION_CODE = "TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION"
#: `PLD-R05`, `PLD-R06`: the call a link token is made with, and what the token asks Link for.
LINK_CALL_PATH = "/link/token/create"
CLIENT_NAME = "Spendle"
COUNTRY = "US"
PRODUCT = "transactions"
HISTORY_DAYS = 90
#: The deadline of one call, and Plaid's own server-error boundary (`SYN-R42`).
DEFAULT_TIMEOUT_SECONDS = 10.0
SERVER_ERROR = 500
#: `SYN-R51`: what a call that failed at the transport says when the failure carried no words.
DEADLINE_FAILURE = "the call did not finish inside the deadline"
CONNECTION_FAILURE = "a connection to Plaid could not be made"


class PlaidProvider:
    """`PLD-R03`: one call to Plaid, made at the one address the setting names."""

    def __init__(
        self,
        *,
        base: str,
        allow_local_addresses: bool = False,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        redirect_uri: str | None = None,
    ) -> None:
        self._base = base.rstrip("/")
        self._redirect_uri = redirect_uri or None
        self._allow_local_addresses = allow_local_addresses
        self._timeout = timeout

    async def check_keys(self, keys: PlaidKeys) -> None:
        """`PLD-R01`: exactly one request, and nothing else at all.

        A refusal reaches the caller as `PlaidRefused` carrying Plaid's `error_code`, a Plaid
        that does not answer or answers something unreadable raises its own failure, and all
        three store nothing, because nothing is written until this returns.
        """
        await self._post(KEYS_PATH, keys, {"count": 1, "offset": 0, "country_codes": ["US"]})

    async def link_token(
        self, keys: PlaidKeys, *, household_id: str, access_token: str | None = None
    ) -> str:
        """`PLD-R05`, `PLD-R06`, `PLD-R08`: one link token, asking for what Spendle reads only.

        The product is `transactions`, the history 90 days (which is `SYN-R23`'s first window), the
        country `US`, the user is the household's own id, and the client name is `Spendle`. A
        redirect URI is sent only when the setting holds one, and a desktop browser needs none
        (`docs/research/plaid.md` section 5). With an access token the call is Link's update mode:
        it names the Item and asks for no product, because Plaid repairs the login that exists. The
        token is returned and kept nowhere (`PLD-R02`).
        """
        body: dict[str, Any] = {
            "client_name": CLIENT_NAME,
            "language": "en",
            "country_codes": [COUNTRY],
            "user": {"client_user_id": household_id},
        }
        if access_token is None:
            body["products"] = [PRODUCT]
            body["transactions"] = {"days_requested": HISTORY_DAYS}
        else:
            body["access_token"] = access_token
        if self._redirect_uri is not None:
            body["redirect_uri"] = self._redirect_uri
        answer = await self._post(LINK_CALL_PATH, keys, body)
        token = answer.get("link_token")
        if not isinstance(token, str) or not token:
            raise ProviderAnswerUnreadable("the answer holds no link token")
        return token

    async def exchange(self, keys: PlaidKeys, public_token: str) -> PlaidExchange:
        """`PLD-R07`: one call, and the access token and the Item's id it answers with."""
        answer = await self._post(EXCHANGE_PATH, keys, {"public_token": public_token})
        access_token = answer.get("access_token")
        item_id = answer.get("item_id")
        if not isinstance(access_token, str) or not access_token:
            raise ProviderAnswerUnreadable("the answer holds no access token")
        if not isinstance(item_id, str) or not item_id:
            raise ProviderAnswerUnreadable("the answer holds no Item id")
        return PlaidExchange(access_token=access_token, item_id=item_id)

    async def accounts(self, keys: PlaidKeys, access_token: str) -> tuple[PlaidAccount, ...]:
        """`PLD-R11`, `PLD-R12`: the Item's accounts, from one call and nothing else."""
        answer = await self._post(ACCOUNTS_PATH, keys, {"access_token": access_token})
        held = answer.get("accounts")
        if not isinstance(held, list):
            raise ProviderAnswerUnreadable("the answer holds no accounts")
        return tuple(_account(one) for one in held)

    async def remove_item(self, keys: PlaidKeys, access_token: str) -> None:
        """`PLD-R20`: one call that ends the Item at Plaid, so it stops counting against the plan.

        Whatever Plaid answers is the caller's to read: a refusal, a Plaid that does not answer and
        an answer that cannot be read each cross as their own failure, and the caller decides that
        none of them stops a disconnect.
        """
        await self._post(REMOVE_PATH, keys, {"access_token": access_token})

    async def changes(
        self, keys: PlaidKeys, access_token: str, *, cursor: str | None
    ) -> PlaidChanges:
        """`PLD-R09`, `PLD-R10`: every page from `cursor`, and nothing returned until the last.

        The pages are followed by the cursor each answer carries, until one says `has_more` is
        false. A page that answers the mutation error discards every page held and starts again
        from the cursor the read began with, at most `RESTARTS` times; the next such answer is
        `PlaidDataKeptChanging`, which fails the run (`PLD-S13`). Any other refusal crosses as
        it came, so `PLD-R18` reads it.
        """
        restarts = 0
        while True:
            try:
                return await self._read_every_page(keys, access_token, cursor=cursor)
            except PlaidRefused as refused:
                if refused.error_code != MUTATION_CODE:
                    raise
                if restarts >= RESTARTS:
                    raise PlaidDataKeptChanging() from refused
                restarts += 1

    async def _read_every_page(
        self, keys: PlaidKeys, access_token: str, *, cursor: str | None
    ) -> PlaidChanges:
        """One read from `cursor` to the last page, held in memory until it is whole (`PLD-R09`)."""
        added: list[PlaidTransaction] = []
        modified: list[str] = []
        removed: list[str] = []
        asking = cursor
        while True:
            body: dict[str, Any] = {"access_token": access_token, "count": PAGE_SIZE}
            if asking:
                body["cursor"] = asking
            answer = await self._post(SYNC_PATH, keys, body)
            added.extend(_transaction(one) for one in _list_of(answer, "added"))
            modified.extend(_id_of(one) for one in _list_of(answer, "modified"))
            removed.extend(_id_of(one) for one in _list_of(answer, "removed"))
            next_cursor = answer.get("next_cursor")
            if not isinstance(next_cursor, str) or not next_cursor:
                raise ProviderAnswerUnreadable("the answer holds no cursor")
            asking = next_cursor
            has_more = answer.get("has_more")
            if not isinstance(has_more, bool):
                raise ProviderAnswerUnreadable("the answer does not say whether more follows")
            if not has_more:
                return PlaidChanges(
                    added=tuple(added),
                    modified=tuple(modified),
                    removed=tuple(removed),
                    cursor=next_cursor,
                )

    def _refuse_a_base_the_rule_does_not_allow(self) -> None:
        """`PLD-R03`: with the test-only setting off, only Plaid's two hosts may be called.

        The setting's own value is judged when the application is built, so a deployment never
        reaches here with a value the rule refuses. This is the second half of `PLD-S04`: with
        `PLAID_ALLOW_LOCAL_ADDRESSES` off, the fake's loopback address is not one of the two and no
        request is made to it, which is what keeps the exception the tests' alone.
        """
        if self._allow_local_addresses:
            return
        if self._base not in HOSTS.values():
            raise PlaidEnvNotAllowed(setting=self._base, allowed=tuple(HOSTS))

    async def _post(self, path: str, keys: PlaidKeys, body: Mapping[str, Any]) -> dict[str, Any]:
        """One request, with everything that can go wrong on the wire translated.

        A client per call, because a sync runs once a day: a pooled connection kept open for the
        rest of the day would be a socket held for nothing. The certificate is verified unless
        the test-only setting is on, which is the same exception `PLD-R03` names for the
        address.
        """
        self._refuse_a_base_the_rule_does_not_allow()
        headers = {"PLAID-CLIENT-ID": keys.client_id, "PLAID-SECRET": keys.secret}
        async with httpx.AsyncClient(
            verify=not self._allow_local_addresses,
            timeout=self._timeout,
            follow_redirects=False,
        ) as client:
            try:
                answer = await client.post(f"{self._base}{path}", json=body, headers=headers)
            except httpx.TimeoutException as failure:
                raise ProviderUnreachable(DEADLINE_FAILURE) from failure
            except httpx.ConnectError as failure:
                raise ProviderUnreachable(CONNECTION_FAILURE) from failure
            except httpx.TransportError as failure:
                raise ProviderUnreachable(str(failure) or type(failure).__name__) from failure
        return _read(answer)


def _read(answer: httpx.Response) -> dict[str, Any]:
    """`PLD-R18`, `SYN-R42`, `SYN-R43`: an answer read as a body, or as the refusal it is.

    A `5xx` is the bank not answering, which `SYN-R42` retries. Any other error status is Plaid
    naming a problem, and its `error_code` is what crosses. A body that cannot be read as a JSON
    object is the source's own problem, whatever the status, and it changes nothing.
    """
    if answer.status_code >= SERVER_ERROR:
        raise ProviderUnreachable(f"it answered {answer.status_code}")
    try:
        held = json.loads(answer.content)
    except ValueError as failure:
        raise ProviderAnswerUnreadable("the answer is not JSON") from failure
    if not isinstance(held, dict):
        raise ProviderAnswerUnreadable("the answer is not an object")
    if not answer.is_success:
        raise PlaidRefused(answer.status_code, error_code=str(held.get("error_code") or ""))
    return held


def _list_of(answer: Mapping[str, Any], name: str) -> list[object]:
    """`SYN-R43`: one list of a page, or the refusal to read a page that has none."""
    held = answer.get(name)
    if not isinstance(held, list):
        raise ProviderAnswerUnreadable(f"the answer holds no {name} list")
    return held


def _id_of(one: object) -> str:
    """`PLD-R16`: the transaction id an entry of `modified` or `removed` names."""
    held = one.get("transaction_id") if isinstance(one, dict) else None
    if not isinstance(held, str) or not held:
        raise ProviderAnswerUnreadable("an entry holds no transaction id")
    return held


def _transaction(one: object) -> PlaidTransaction:
    """`PLD-R13` to `PLD-R15`: one `added` entry, or the refusal to read an answer that is not one.

    The amount is kept as the text Plaid wrote, so `SPD-R02` has one rounding rule; a number that
    is not one is read as text that is not an amount and the sync counts the row as rejected.
    The currency is the ISO code, else the unofficial one, else `XXX`, so a row that names none is
    refused by the same rule as a row in another currency (`PLD-R15`).
    """
    if not isinstance(one, dict):
        raise ProviderAnswerUnreadable("a transaction is not an object")
    transaction_id = one.get("transaction_id")
    account_id = one.get("account_id")
    posted = one.get("date")
    if not isinstance(transaction_id, str) or not transaction_id:
        raise ProviderAnswerUnreadable("a transaction holds no id")
    if not isinstance(account_id, str) or not account_id:
        raise ProviderAnswerUnreadable("a transaction holds no account")
    try:
        on = date.fromisoformat(str(posted))
    except ValueError as failure:
        raise ProviderAnswerUnreadable("a transaction holds no date") from failure
    merchant = one.get("merchant_name")
    currency = one.get("iso_currency_code") or one.get("unofficial_currency_code")
    amount = one.get("amount")
    return PlaidTransaction(
        transaction_id=transaction_id,
        account_id=account_id,
        amount="" if amount is None or isinstance(amount, bool) else str(amount),
        on=on,
        name=str(one.get("name") or ""),
        merchant_name=merchant if isinstance(merchant, str) and merchant.strip() else None,
        pending=one.get("pending") is True,
        currency=str(currency or NO_CURRENCY),
    )


def _account(one: object) -> PlaidAccount:
    """`PLD-R12`: one account of the answer, or the refusal to read an answer that is not one."""
    if not isinstance(one, dict):
        raise ProviderAnswerUnreadable("an account is not an object")
    account_id = one.get("account_id")
    if not isinstance(account_id, str) or not account_id:
        raise ProviderAnswerUnreadable("an account holds no id")
    balances = one.get("balances")
    balances = balances if isinstance(balances, dict) else {}
    current = balances.get("current")
    currency = balances.get("iso_currency_code") or balances.get("unofficial_currency_code")
    mask = one.get("mask")
    return PlaidAccount(
        account_id=account_id,
        name=str(one.get("name") or account_id),
        currency=str(currency or ""),
        mask=mask if isinstance(mask, str) else None,
        kind=str(one.get("type") or ""),
        subtype=str(one.get("subtype") or ""),
        current=None if current is None else str(current),
    )
