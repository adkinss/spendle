"""PayPal, faked: the local server the tests reach instead of PayPal's API.

`PLAN.md` section 4 and `specs/014-paypal.md` section 4 name this fake, and nothing else uses it:
the application has no path to this package, and a test reaches it through the real client over a
real socket. `server.py` holds the server, its fixtures and its knobs.
"""

from __future__ import annotations

from tests.support.paypal_fake.server import (
    ACCESS_TOKEN,
    BALANCES_PATH,
    PAGE_SIZE,
    TOKEN_PATH,
    TRANSACTIONS_PATH,
    FakePayPal,
    Received,
    default_balances,
    default_transactions,
    many_transactions,
    transaction,
)

__all__ = [
    "ACCESS_TOKEN",
    "BALANCES_PATH",
    "PAGE_SIZE",
    "TOKEN_PATH",
    "TRANSACTIONS_PATH",
    "FakePayPal",
    "Received",
    "default_balances",
    "default_transactions",
    "many_transactions",
    "transaction",
]
