"""What a successful call reported, as the source reported it (`SYN-R14`, `SYN-R24`, `SYN-R41`).

The values here are the protocol's own: an instant is an instant (the epoch seconds the answer
carried, read as one), and an amount and a balance are the decimal *strings* they were sent as. That
is deliberate. `SYN-R35` and `SYN-R36` are rules about how those values become a calendar date in
the household's zone and minor units of money, and they belong to the sync that stores them (slice
3.6) rather than to the reading of the answer, so a record here is evidence of what arrived and
nothing more. `SPD-R02`'s rounding rule has one home, and it is not this one.

`SYN-R41` is the other thing an answer can carry: an `errlist`, whose entries name the *connection*
the source could not serve. `ReportedSet.error_about` is the one place that list is read as a fact
about this application's own connection — an entry that names a `conn_id` this connection's reported
accounts carry, or that names none at all — which is what makes a partial failure one connection's
rather than the household's.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class ReportedConnection:
    """One connection the answer names, which is what "reported by" on a screen is read from."""

    conn_id: str
    name: str
    org_name: str


@dataclass(frozen=True)
class ReportedTransaction:
    """One transaction as reported: its id, its instant, its amount text, its description.

    `status` is the source's own word about where the transaction stands, when it gives one, and it
    is deliberately *not* read here: what a status means for what is stored is the sync's own rule
    (`PPL-R12`), and the two sources differ — SimpleFIN reports completed transactions and names no
    status at all, which is why this is nothing for every row it sends.

    `event_code` and `fee` are the same kind of thing: PayPal's own words about the row, carried
    rather than judged. `event_code` is its five-character transaction event code (`PPL-R13`), which
    is what names a row the holder gave no subject and what says whether a credit is the funding of
    a purchase (`PPL-R15`); `fee` is the fee PayPal took, as the decimal string it sent, which is
    what makes a second row (`PPL-R14`). SimpleFIN states neither, and both are nothing for every
    row it sends.
    """

    id: str
    posted: datetime
    amount: str
    description: str
    payee: str | None = None
    status: str | None = None
    event_code: str | None = None
    fee: str | None = None
    #: `PLD-R14`: the calendar date as the source wrote it, which needs no conversion to the
    #: household's zone (`SYN-R35` reads an instant, and Plaid sends a date). Nothing for the
    #: services that send an instant.
    on: date | None = None
    #: `PLD-R15`: the code of the row's own currency, for a service that states one for each row.
    currency: str | None = None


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
    #: `PLD-R12`: the facts a service gives of an account beyond the four of `SYN-R14`, read by
    #: `SYN-R19`'s twin rule and by the form. Nothing for a service that gives none.
    institution: str | None = None
    mask: str | None = None
    kind: str | None = None
    subtype: str | None = None


@dataclass(frozen=True)
class ReportedError:
    """One entry of the answer's `errlist` (`SYN-R41`): a connection, a code, the source's text."""

    conn_id: str
    code: str
    message: str

    @property
    def sentence(self) -> str:
        """`SYN-R41`: the error's code and its text, which is what a run records for it.

        One string rather than two fields, because the rule asks for "that error's code and text
        recorded" and a screen reads one sentence. A source that named no code gives its own text
        alone: a record saying ": the institution is unavailable" would explain itself with a colon.
        """
        return f"{self.code}: {self.message}" if self.code else self.message


@dataclass(frozen=True)
class ReportedSet:
    """A whole answer: the connections it names, the accounts it holds, and its own errors."""

    connections: tuple[ReportedConnection, ...] = ()
    accounts: tuple[ReportedAccount, ...] = ()
    errors: tuple[ReportedError, ...] = ()

    def error_about(self, *, conn_ids: Collection[str]) -> ReportedError | None:
        """`SYN-R41`: the entry about *this* connection, or nothing when the error is another's.

        `conn_ids` are the source's own connection ids that this connection's reported accounts
        carry, which is how one Spendle connection recognises itself in an answer. An entry that
        names a `conn_id` in that set is this connection's, and an entry that names none is this
        connection's too — the answer came from its own call, so an error the source did not
        attribute is about the call it answered.

        An entry naming anything else is another connection's business, and it is *not* raised: the
        rule's other half is that one connection's entry "SHALL NOT stop the sync of the other
        connections", so what this returns for those is nothing at all. The first entry that is
        ours is the one returned, because a run records one sentence (`SYN-R47`).
        """
        for error in self.errors:
            if not error.conn_id or error.conn_id in conn_ids:
                return error
        return None
