"""The bills area's own rows as another area reads them: `INS-R07`, `INS-R15`.

`INS-R07` has the engine compute every rule over the household's stored data, and five of the
eight record types a survey holds are this area's rows: a bill, a price it moved to, the dates
it falls due on with the payments inside them, and the proposals nobody has answered. The
rules are the insights area's, so what crosses the boundary is a record both areas can name,
and neither reaches into the other's layers for it (`PLAN.md` section 3) — exactly as
`spendle.shared.domain.matching` is for the bills area's own read of the accounts area's rows.

**No cadence and no kind crosses.** `BIL-R02` names five cadences, `BIL-R13` a one-off and
`BIL-R10` two kinds, and `007` names none of them: what a rule is about is how many times a
year a cadence falls due, whether a bill is a subscription, and whether it is confirmed —
three plain facts rather than three vocabularies to hold in common. `is_confirmed` and
`is_a_subscription` are this area's own answers about its own columns (`BillState`,
`BillKind`), read where those columns live, which is the same arrangement
`categorised_as_income` of `spendle.shared.domain.recurrence` uses.

**A paused bill never arrives.** `INS-R21` excludes it from every rule, and a paused bill is
`BIL-R21`'s state, so the read that builds a survey leaves it out — the bill and the prices of
it together, because a price names a bill nothing else in the survey holds. What a *rule* then
has to decide about is a bill that counts, and nothing more.

**The merchant of a price is `ACC-R24`'s form of the paying row's own description**, read
through the same adapter detection reads those rows through, so a sentence names a price the
way the row that caused it does rather than in a second form written here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class BillAsRead:
    """`INS-R07`, `INS-R15`, `INS-R16`: one bill, as the insights rules read it.

    The description, which is what names the bill to a member (`BIL-R10`), and the amount it
    expects, signed as every amount is (`SPD-R01`), arrive as they stand; the three facts
    about its cadence, its kind and its state arrive as a count, a yes or a no, and a yes or a
    no.
    """

    bill_id: str
    label: str
    expected_amount_minor: int
    is_confirmed: bool
    #: `INS-R15`, `BIL-R02`, `BIL-R13`: how many times a year the bill's cadence falls due — 12 for
    #: a monthly bill — and nothing at all for a one-off, whose cadence is none.
    times_a_year: int | None
    category_id: str | None = None
    #: `INS-R16`, `BIL-R10`: whether the bill is of the subscription kind.
    is_a_subscription: bool = False


@dataclass(frozen=True)
class PriceAsRecorded:
    """`INS-R15`, `BIL-R34`: one price a bill moved to, accepted or merely recorded.

    The two amounts are the entry's own, `changed_on` the day the new price was paid on and
    `transaction_id` the row it was recorded from, which is what names the rise and orders it.
    Where a member has accepted the entry, `is_accepted` says so; `INS-R15` names both kinds
    alike.
    """

    bill_id: str
    previous_amount_minor: int
    new_amount_minor: int
    changed_on: date
    transaction_id: str
    is_accepted: bool
    #: `ACC-R24`: the merchant of the transaction that paid the new price, which is the row's label.
    merchant: str


@dataclass(frozen=True)
class PaymentAsRead:
    """`INS-R18`, `INS-R15`: one payment of a bill, which is one occurrence seen.

    The amount and the day are the paying transaction's own (`ACC-R18`), and `merchant` is
    `ACC-R24`'s normalized one, so a payment reads in a sentence the way the row that paid it does.
    """

    transaction_id: str
    amount_minor: int
    posted_date: date
    merchant: str


@dataclass(frozen=True)
class DueDateAsRead:
    """`INS-R07`, `INS-R18`, `BIL-R18`: one date a bill falls due on, its window and its payments.

    The two ends are `BIL-R18`'s own arithmetic — seven days either side of the date for a monthly,
    quarterly or annual bill and two for a weekly or fortnightly one — crossed as plain dates so the
    arithmetic stays where it is written (`the_window_of`) and a rule holds no second copy of it.
    `due_date` is what tells one window of a bill from another, and it is half of that finding's
    identity.

    **Only the payments inside the window are here.** A member may tie a payment to a date by hand
    (`BIL-R26`), and a hand link can sit outside the window the rule reads, so what is attached is
    the bill's payments that fall inside these two days — the rule then counts what it is given
    rather than grouping the rows again.
    """

    bill_id: str
    #: `BIL-R10`: the bill's description, which is what names it to a member.
    label: str
    due_date: date
    starts_on: date
    ends_on: date
    payments: tuple[PaymentAsRead, ...] = ()


@dataclass(frozen=True)
class SpendingAsRead:
    """`INS-R19`: one transaction as one row of a group detection found (`BIL-R01`).

    The row this area groups by: its id, the merchant the group is named by (`ACC-R24`), the day it
    posted and its signed amount. A group row is the accounts area's, read here through the adapter
    detection reads them through, so a candidate's evidence is the same rows the candidate was found
    among rather than a second reading of them.
    """

    transaction_id: str
    #: `ACC-R24`, `BIL-R01`: the normalized merchant, which is what names the group and its rows.
    label: str
    posted_date: date
    amount_minor: int


@dataclass(frozen=True)
class CandidateAsRead:
    """`INS-R19`, `BIL-R07`: one proposal of a repeating charge, as the rules read it.

    The merchant, the group's most recent amount and how many times a year the cadence falls due are
    the candidate's own three facts, and `detected_on` is the day of the first run that found it —
    the row's `first_seen_at` as a day in the household's own zone (`SPD-R05`), because `INS-R19`
    counts sixty days back from a day and not from an instant. `transactions` are the group's rows,
    which `INS-R19` makes the finding's evidence.

    `is_confirmed` is the one member's answer that leaves a row to read: `BIL-R11` makes a
    confirmation create a bill naming the candidate rather than removing it, so the fact is read
    from that bill's own existence. A dismissal is not a fact any rule reads, because `BIL-R12`
    removes the proposal outright — a dismissed group has no candidate here at all.
    """

    candidate_id: str
    #: `ACC-R24`, `BIL-R14`: the normalized merchant, which is what names the group to a member.
    label: str
    #: `BIL-R14`: the group's most recent amount, signed as every amount is (`SPD-R01`).
    amount_minor: int
    #: `BIL-R02`, `BIL-R04`: how many times the cadence it matched falls due in a year.
    times_a_year: int
    detected_on: date
    is_confirmed: bool
    transactions: tuple[SpendingAsRead, ...] = ()


@dataclass(frozen=True)
class BillsAsRead:
    """`INS-R07`: the household's bills, their history and their proposals, as one answer.

    The bills are the household's own confirmed and unconfirmed ones, oldest first; the prices are
    every entry of every one of those bills, each bill's own history in its own order; the due dates
    are the dates of those same bills, each bill's own schedule by date; and the candidates are the
    proposals detection left, by merchant. One answer rather than four calls because the four are
    one reading — a price, a date and a proposal are one household's rows, and a read that fetched
    them apart could answer with a price or a date for a bill it left out.
    """

    bills: tuple[BillAsRead, ...] = ()
    prices: tuple[PriceAsRecorded, ...] = ()
    due_dates: tuple[DueDateAsRead, ...] = ()
    candidates: tuple[CandidateAsRead, ...] = ()
