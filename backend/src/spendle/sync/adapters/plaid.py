"""The Plaid client: the one transport every call of the service is made through (`PLD-R03`).

Plaid is the fourth outside service this application calls (`SPD-R29`). It is called at exactly
one base address — `PLD-R03`'s setting, whose two allowed values are Plaid's production and
sandbox hosts — and never at one a member typed. Every call is a `POST` of a JSON body, the
household's keys travel in the two headers Plaid names, and an error is read by its `error_code`
alone (`PLD-R18`).

This module holds what every call shares and the first call, the keys check of `PLD-R01`. The
calls that make a link token, exchange a public token, read a page of `/transactions/sync` and
the accounts, and remove an Item are added by the slices that need them, each one more method on
the same transport.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import httpx

from spendle.sync.domain.errors import (
    PlaidEnvNotAllowed,
    PlaidRefused,
    ProviderAnswerUnreadable,
    ProviderUnreachable,
)
from spendle.sync.domain.plaid import HOSTS, PlaidKeys

#: `PLD-R01`: the call the keys are checked with. It lists one institution, which every pair of keys
#: may do, so a refusal here is a refusal of the keys and of nothing else.
KEYS_PATH = "/institutions/get"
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
    ) -> None:
        self._base = base.rstrip("/")
        self._allow_local_addresses = allow_local_addresses
        self._timeout = timeout

    async def check_keys(self, keys: PlaidKeys) -> None:
        """`PLD-R01`: exactly one request, and nothing else at all.

        A refusal reaches the caller as `PlaidRefused` carrying Plaid's `error_code`, a Plaid
        that does not answer or answers something unreadable raises its own failure, and all
        three store nothing, because nothing is written until this returns.
        """
        await self._post(KEYS_PATH, keys, {"count": 1, "offset": 0, "country_codes": ["US"]})

    async def link_token(self, keys: PlaidKeys, *, household_id: str) -> str:
        """`PLD-R05`, `PLD-R06`: one link token, asking for what Spendle reads and nothing more.

        The product is `transactions`, the history 90 days (which is `SYN-R23`'s first window), the
        country `US`, the user is the household's own id, and the client name is `Spendle`. No
        redirect URI is sent: `PLAID_REDIRECT_URI` is slice 27.4's setting, and a desktop browser
        needs none (`docs/research/plaid.md` section 5). The token is returned and kept nowhere
        (`PLD-R02`).
        """
        answer = await self._post(
            LINK_CALL_PATH,
            keys,
            {
                "client_name": CLIENT_NAME,
                "language": "en",
                "country_codes": [COUNTRY],
                "user": {"client_user_id": household_id},
                "products": [PRODUCT],
                "transactions": {"days_requested": HISTORY_DAYS},
            },
        )
        token = answer.get("link_token")
        if not isinstance(token, str) or not token:
            raise ProviderAnswerUnreadable("the answer holds no link token")
        return token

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
