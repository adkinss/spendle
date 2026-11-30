"""What a successful call reported, as the source reported it (`SYN-R14`, `SYN-R24`).

The values here are the protocol's own: an instant is an instant (the epoch seconds the answer
carried, read as one), and an amount and a balance are the decimal *strings* they were sent as. That
is deliberate. `SYN-R35` and `SYN-R36` are rules about how those values become a calendar date in
the household's zone and minor units of money, and they belong to the sync that stores them (slice
3.6) rather than to the reading of the answer, so a record here is evidence of what arrived and
nothing more. `SPD-R02`'s rounding rule has one home, and it is not this one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ReportedConnection:
    """One connection the answer names, which is what "reported by" on a screen is read from."""

    conn_id: str
    name: str
    org_name: str


@dataclass(frozen=True)
class ReportedTransaction:
    """One transaction as reported: its id, its instant, its amount text, its description."""

    id: str
    posted: datetime
    amount: str
    description: str
    payee: str | None = None


@dataclass(frozen=True)
class ReportedAccount:
    """One reported account, with the balance it reported and the rows that came with it."""

    id: str
    name: str
    conn_id: str
    currency: str
    balance: str
    balance_date: datetime
    transactions: tuple[ReportedTransaction, ...] = ()


@dataclass(frozen=True)
class ReportedError:
    """One entry of the answer's `errlist` (`SYN-R41`): a connection, a code, the source's text."""

    conn_id: str
    code: str
    message: str


@dataclass(frozen=True)
class ReportedSet:
    """A whole answer: the connections it names, the accounts it holds, and its own errors."""

    connections: tuple[ReportedConnection, ...] = ()
    accounts: tuple[ReportedAccount, ...] = ()
    errors: tuple[ReportedError, ...] = ()
