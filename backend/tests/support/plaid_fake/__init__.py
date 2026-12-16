"""Plaid, faked: the local server the tests reach instead of Plaid's API.

`PLAN.md` section 4 and `specs/016-plaid.md` section 4 name this fake, and nothing else uses it: the
application has no path to this package, and a test reaches it through the real client over a real
socket. `server.py` holds the server and its knobs, and `fixtures.py` the data it answers from.
"""

from __future__ import annotations

from tests.support.plaid_fake.fixtures import (
    CHECKING,
    CREDIT_CARD,
    INVESTMENT,
    account,
    default_accounts,
    default_pages,
    page,
    transaction,
)
from tests.support.plaid_fake.server import (
    ACCESS_TOKEN,
    ACCOUNTS_PATH,
    CLIENT_ID,
    EXCHANGE_PATH,
    INSTITUTION_NAME,
    ITEM_ID,
    KEYS_PATH,
    LINK_TOKEN,
    LINK_TOKEN_PATH,
    MUTATION,
    PUBLIC_TOKEN,
    REMOVE_PATH,
    SECRET,
    SYNC_PATH,
    FakePlaid,
    Received,
    cursor_for,
)

__all__ = [
    "ACCESS_TOKEN",
    "ACCOUNTS_PATH",
    "CHECKING",
    "CLIENT_ID",
    "CREDIT_CARD",
    "EXCHANGE_PATH",
    "INSTITUTION_NAME",
    "INVESTMENT",
    "ITEM_ID",
    "KEYS_PATH",
    "LINK_TOKEN",
    "LINK_TOKEN_PATH",
    "MUTATION",
    "PUBLIC_TOKEN",
    "REMOVE_PATH",
    "SECRET",
    "SYNC_PATH",
    "FakePlaid",
    "Received",
    "account",
    "cursor_for",
    "default_accounts",
    "default_pages",
    "page",
    "transaction",
]
