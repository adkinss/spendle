"""The data the Plaid fake answers from, in Plaid's own field names (`PLD-R12` to `PLD-R17`).

Nothing here is real: the names, the digits and the amounts are made up for the tests, and the
shapes are the ones `docs/research/plaid.md` section 4 reads from Plaid's own pages. An amount
is a JSON number, as Plaid sends it, and a positive one is money that leaves the account
(`PLD-R14`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

#: The ids of the three accounts the default fixture holds.
CHECKING = "acc-checking"
CREDIT_CARD = "acc-card"
INVESTMENT = "acc-invest"


def transaction(
    transaction_id: str,
    *,
    amount: float,
    date: str = "2026-11-05",
    account_id: str = CHECKING,
    name: str = "SQ *COFFEE CO 1234",
    merchant_name: str | None = "Coffee Co",
    pending: bool = False,
    currency: str | None = "USD",
    unofficial_currency: str | None = None,
) -> dict[str, Any]:
    """One transaction of a page (`PLD-R13`, `PLD-R14`, `PLD-R15`)."""
    return {
        "transaction_id": transaction_id,
        "account_id": account_id,
        "amount": amount,
        "date": date,
        "name": name,
        "merchant_name": merchant_name,
        "pending": pending,
        "iso_currency_code": currency,
        "unofficial_currency_code": unofficial_currency,
    }


def account(
    account_id: str,
    *,
    name: str,
    mask: str | None,
    kind: str,
    subtype: str,
    current: float | None,
    currency: str | None = "USD",
) -> dict[str, Any]:
    """One account of `/accounts/get` (`PLD-R11`, `PLD-R12`, `PLD-R17`)."""
    return {
        "account_id": account_id,
        "name": name,
        "official_name": f"{name} (official)",
        "mask": mask,
        "type": kind,
        "subtype": subtype,
        "balances": {
            "current": current,
            "available": current,
            "iso_currency_code": currency,
            "unofficial_currency_code": None,
        },
    }


def default_accounts() -> list[dict[str, Any]]:
    """A checking account ending in `4821`, a credit card, and an investment account."""
    return [
        account(
            CHECKING,
            name="Plaid Checking",
            mask="4821",
            kind="depository",
            subtype="checking",
            current=1000.00,
        ),
        account(
            CREDIT_CARD,
            name="Plaid Credit Card",
            mask="3333",
            kind="credit",
            subtype="credit card",
            current=250.00,
        ),
        account(
            INVESTMENT,
            name="Plaid IRA",
            mask="5555",
            kind="investment",
            subtype="ira",
            current=9000.00,
        ),
    ]


def page(
    *,
    added: Iterable[Mapping[str, Any]] = (),
    modified: Iterable[Mapping[str, Any]] = (),
    removed: Iterable[str] = (),
) -> dict[str, Any]:
    """What one answer of `/transactions/sync` carries besides its cursor (`PLD-R09`)."""
    return {
        "added": [dict(one) for one in added],
        "modified": [dict(one) for one in modified],
        "removed": [{"transaction_id": one} for one in removed],
    }


def default_pages() -> list[dict[str, Any]]:
    """Three pages, so a run has to follow its cursor twice before it reads the last (`PLD-S11`)."""
    return [
        page(added=[transaction("TX-1", amount=12.34), transaction("TX-2", amount=-500.00)]),
        page(added=[transaction("TX-3", amount=7.00, date="2026-11-06", merchant_name=None)]),
        page(added=[transaction("TX-4", amount=3.50, date="2026-11-07")]),
    ]
