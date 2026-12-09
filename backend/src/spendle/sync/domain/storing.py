"""How a reported transaction becomes a row Spendle stores: `SYN-R34` to `SYN-R37`, with `ACC-R26`.

Four decisions, and each is the spec's own sentence turned into a function. `SYN-R34` is the row's
identity: the source's own id as the source id, and the origin `SYNC`, which is what `ACC-R21`
afterwards keeps a member from changing. `SYN-R35` is the date — the `posted` instant converted to
the household's zone and reduced to a calendar day (`SPD-R04`, `SPD-R06`), never the UTC day.
`SYN-R36` is the amount, parsed by `Money.parse` and by nothing else, so a synced amount and an
imported one round the same way (`SPD-R02`, `ACC-R42`). `SYN-R37` is the source's text, kept
exactly as it arrived.

What cannot be stored is refused here rather than at the write, because a run counts it and carries
on: an amount of zero (`ACC-R26`, a rule about transactions and not about how one was entered), an
amount that is not a number, and a description of nothing, which the schema refuses for every
origin (`description_is_not_blank`). Nothing here decides what a payee of whitespace is — that is
the accounts area's own rule (`ACC-R22`), applied by the writer that stores the row — so this record
carries what the source said and the sync's own rules stop at what the row *is*.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import Zone, to_local
from spendle.sync.domain.errors import UnstorableTransaction
from spendle.sync.domain.reported import ReportedTransaction

#: `SYN-R34`: the one origin a synced row has, and the word the schema stores (`ACC-R18`).
SYNC_ORIGIN = "SYNC"


@dataclass(frozen=True)
class SyncedTransaction:
    """`SYN-R34` to `SYN-R37`: one reported transaction as the sync will store it.

    The id is minted by the act that syncs rather than here: every id in this application is a
    version 7 UUID made from the clock, and the clock is the application layer's seam (`SPD-R05`,
    `FCT-R03`).
    """

    id: str
    household_id: str
    account_id: str
    posted_date: date
    amount: Money
    description: str
    source_id: str
    at: datetime
    payee: str | None = None
    origin: str = SYNC_ORIGIN


def money_of(value: str) -> Money:
    """`SYN-R36`, `SPD-R02`: an amount as the source wrote it, in minor units.

    `Money.parse` and not a second parser: `ACC-R42` says a file's amount and a synced one are read
    by one rule, and calling the same function is how that stays true. Text that is not an amount
    raises `InvalidMoney` (`SPD-R01`, `SPD-R02`).
    """
    return Money.parse(value)


def posted_date_of(posted: datetime, *, zone: Zone) -> date:
    """`SYN-R35`, `SPD-R04`: the calendar date the household was on when this posted."""
    return to_local(posted, zone).date()


def a_storable_transaction(
    *,
    id: str,
    household_id: str,
    account_id: str,
    reported: ReportedTransaction,
    zone: Zone,
    at: datetime,
) -> SyncedTransaction:
    """`SYN-R34` to `SYN-R37`: one reported transaction as a row, or the refusal to make one.

    The amount is read first, so a run's rejections are counted for the reason rather than for the
    shape: text that is not an amount raises `InvalidMoney`, an amount that comes to nothing is
    `ACC-R26`'s refusal, and a description of nothing is refused last — the order a rejection can be
    read from.
    """
    amount = money_of(reported.amount)
    if amount.is_zero:
        raise UnstorableTransaction(f"An amount of {reported.amount} is not a transaction.")
    if not reported.description.strip():
        raise UnstorableTransaction(
            f"The transaction {reported.id} has no description, and a row needs one."
        )
    return SyncedTransaction(
        id=id,
        household_id=household_id,
        account_id=account_id,
        posted_date=posted_date_of(reported.posted, zone=zone),
        amount=amount,
        description=reported.description,
        source_id=reported.id,
        at=at,
        payee=reported.payee,
    )
