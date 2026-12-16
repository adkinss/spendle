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

#: `ACC-R18`, `ACC-R48`: the origin a row a member's own file brought in carries.
IMPORT_ORIGIN = "IMPORT"

#: `PPL-R12`: the two statuses PayPal names that mean a transaction happened. `S` is completed and
#: `V` is reversed, and a reversal is stored as completed because PayPal sends the reversal as a row
#: of its own — the two rows together are the pair of movements. A `P` (pending) or a `D` (denied)
#: row is neither stored nor counted as rejected: nothing has happened yet in the first case, and
#: the second is a movement PayPal will not make.
STORABLE_STATUSES = frozenset({"S", "V"})


def may_be_stored(status: str | None) -> bool:
    """`PPL-R12`: whether a row the source reported is one that will be stored.

    A source that names no status reports only rows that happened — SimpleFIN's answer is a window
    of completed transactions — so nothing is filtered for it. A source that *does* name one is held
    to its own word: a pending or denied row is passed over silently rather than counted among a
    run's rejections, because it is not a row Spendle refused — it is not a transaction yet.
    """
    return status is None or status in STORABLE_STATUSES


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
    #: `PPL-R15`, `ACC-R23`: whether the row is kept out of every income and spending figure. A
    #: source states this for exactly one kind of row — a PayPal funding credit, which is a purchase
    #: seen from the other side rather than money that arrived — and it is false for every other row
    #: a source reports, because what a source says is not what a member decided.
    left_out_of_reports: bool = False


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
    left_out_of_reports: bool = False,
) -> SyncedTransaction:
    """`SYN-R34` to `SYN-R37`: one reported transaction as a row, or the refusal to make one.

    The amount is read first, so a run's rejections are counted for the reason rather than for the
    shape: text that is not an amount raises `InvalidMoney`, an amount that comes to nothing is
    `ACC-R26`'s refusal, and a description of nothing is refused last — the order a rejection can be
    read from.

    `left_out_of_reports` is the caller's, because what makes a row one to leave out of the figures
    is the source's own vocabulary rather than anything about the row's shape: PayPal's `T03` and
    `T07` funding credits (`PPL-R15`) are the only rows this version sets it for, and which they are
    is decided where that vocabulary lives (`sync.domain.paypal`).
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
        # `PLD-R14`: a source that writes a calendar date is believed as written; one that writes an
        # instant is read in the household's zone (`SYN-R35`).
        posted_date=(
            reported.on if reported.on is not None else posted_date_of(reported.posted, zone=zone)
        ),
        amount=amount,
        description=reported.description,
        source_id=reported.id,
        at=at,
        payee=reported.payee,
        left_out_of_reports=left_out_of_reports,
    )


def an_imported_transaction(
    *,
    id: str,
    household_id: str,
    account_id: str,
    posted_date: date,
    amount: Money,
    description: str,
    source_id: str,
    at: datetime,
    payee: str | None = None,
    left_out_of_reports: bool = False,
) -> SyncedTransaction:
    """`ACC-R48`, `PPL-R23`: one row a member's file wrote, stored as a sync stores a row.

    The two rules that can refuse a row — an amount that comes to nothing (`ACC-R26`) and a
    description that is blank — are deliberately **not** here: a file's row is judged where its own
    columns are read (`sync.domain.activity`), because a report names the line and the column a
    value came from rather than counting the row and carrying on (`SYN-S38`). What is here is the
    record's shape, which is the sync's own, so a row a file stored and a row a sync stored are one
    record and a report reads them one way.

    The date is the file's own: PayPal's download writes the *localized* completion date, so there
    is no instant to convert and no zone to convert it in (`SYN-R35` is the sync's reading of an
    instant, and a file does not give one). The origin is `IMPORT` from the first moment, which is
    what `ACC-R21` afterwards keeps a member from changing.
    """
    return SyncedTransaction(
        id=id,
        household_id=household_id,
        account_id=account_id,
        posted_date=posted_date,
        amount=amount,
        description=description,
        source_id=source_id,
        at=at,
        payee=payee,
        origin=IMPORT_ORIGIN,
        left_out_of_reports=left_out_of_reports,
    )


def the_fee_row_of_an_import(
    *,
    id: str,
    household_id: str,
    account_id: str,
    posted_date: date,
    fee: Money,
    source_id: str,
    at: datetime,
    suffix: str,
    description: str,
) -> SyncedTransaction | None:
    """`PPL-R14`, `VNM-R08`: the fee row a file's row comes to, or nothing when the fee is nothing.

    The same rule `paypal.the_fee_row_of` reads for a source's own row — the **source id** with the
    service's own suffix added, the same account and the same date, the fee's own amount, and the
    words that service calls the fee — written over the values a file's row already holds, because a
    file gives values and a source gives the strings it wrote. `id` is the fee row's own id, minted
    by the act that stores it: it is a row of its own (`ACC-R25`), and what makes it one is the
    source id it carries rather than the id the database files it under.

    `suffix` and `description` are the caller's because they are the *file's service's* own
    (`paypal.FEE_SUFFIX` and `paypal.THE_FEE_DESCRIPTION`, `statement.FEE_SUFFIX` and
    `statement.THE_FEE_DESCRIPTION`): a Venmo row's fee is described as Venmo describes it, and a
    row named for PayPal's words would be a row a member reading their statement would not
    recognise.
    """
    if fee.is_zero:
        return None
    return an_imported_transaction(
        id=id,
        household_id=household_id,
        account_id=account_id,
        posted_date=posted_date,
        amount=fee,
        description=description,
        source_id=f"{source_id}{suffix}",
        at=at,
    )
