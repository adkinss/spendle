"""The rows one run reads, as the rules of `007` section 3.3 read them: `INS-R07`, `INS-R14`.

`INS-R07` says the rules read the data once for the whole run, and `INS-R14` says the engine reads
only stored data and changes nothing: so what crosses into a rule is this `Survey` — records of the
household's own rows — and what a rule answers with is `Finding`s. Nothing here is read or written
by the rules themselves; the read that builds a `Survey` out of the tables belongs to the slice that
gathers it, and every record below names the column it comes from.

**What a record carries is what a rule needs, and nothing else.** A bill is here as the rules see
it: what names it to a member, whether it is confirmed (`BIL-R10`, `BIL-R11`), whether it is a
subscription (`INS-R16`), how many times a year its cadence falls due, and the category it sits on.
The count of a year's occurrences is the fact a monthly figure is scaled from
(`spendle.insights.domain.rates`), and it is a plain number rather than another area's cadence
vocabulary, so this area names nothing of the bills area's (`PLAN.md` section 3). A recorded price
is one `BIL-R34` entry, and a payment is one transaction that paid a bill, which is what
`INS-R15`'s "occurrences seen at the old amount" counts.

**A row `INS-R21` excludes never arrives here.** A transaction a member marked "leave out of
reports", a transfer, a skipped occurrence and a paused bill are excluded by the read that builds
the survey, because the rule they are excluded from is the same one whichever rule would have read
them. `INS-R19`'s dismissed proposal is the same shape by another route: a dismissal removes the
candidate row (`BIL-R12`), so there is nothing for a read to leave out.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.shared.domain.timezone import YearMonth


@dataclass(frozen=True)
class BillRow:
    """`INS-R07`, `INS-R15`: one bill of the household, as the rules read it.

    `is_confirmed` is the bills area's own answer about its own column (`BillState`, `BIL-R11`),
    and `times_a_year` is how many times the bill's cadence falls due in a year — 12 for a monthly
    bill, and nothing at all for a one-off, whose cadence is none (`BIL-R13`).
    """

    bill_id: str
    #: `BIL-R10`: the bill's description, which is what names it to a member.
    label: str
    #: `BIL-R10`, `SPD-R01`: the amount the bill expects, signed as every amount is.
    expected_amount_minor: int
    is_confirmed: bool
    times_a_year: int | None
    category_id: str | None = None
    #: `INS-R16`: the bills area's own answer about its own kind column (`BillKind`, `BIL-R10`) —
    #: whether this bill is a subscription. It is a yes or a no rather than another area's
    #: vocabulary, for the reason `is_confirmed` is.
    is_a_subscription: bool = False


@dataclass(frozen=True)
class RecordedPrice:
    """`INS-R15`, `BIL-R34`: one price a bill moved to, accepted or merely recorded.

    The two amounts are the entry's own, and `changed_on` and `transaction_id` are the day and the
    transaction `BIL-R34` recorded it from, which is how the rise is named and ordered. Where a
    member has accepted the entry, `is_accepted` says so; the rule treats both the same way, because
    `INS-R15` names both.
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
class PaymentRow:
    """`INS-R15`, `INS-R19`: one payment of a bill, which is one occurrence seen.

    The amount and the day are the transaction's own (`ACC-R18`), and `merchant` is `ACC-R24`'s
    normalized one, so a payment reads in a sentence the way the row it names does.
    """

    bill_id: str
    transaction_id: str
    amount_minor: int
    posted_date: date
    merchant: str


@dataclass(frozen=True)
class SpendingRow:
    """`INS-R17`, `INS-R02`: one transaction of the month, as a rule reads one.

    The row a category's spending is measured in: its id, how it is named to a member, the day it
    was posted and its signed amount (`ACC-R18`, `SPD-R01`). `INS-R21`'s exclusions — a transfer, a
    row a member marked "leave out of reports" — are made by the read that builds the survey, so a
    row that arrives here is one this rule may count. `INS-R19` reads a candidate's own group as
    these same rows, because the four facts a rule needs of a transaction are the same four either
    way.
    """

    transaction_id: str
    label: str
    posted_date: date
    amount_minor: int


@dataclass(frozen=True)
class MonthOfSpending:
    """`INS-R17`: one complete month's slice, which is what a baseline is averaged from.

    The month and what that category came to in it, from the 1st up to the same day of the month as
    the month being read — the read caps each slice at that month's own length, because February has
    no 30th. The figure is the month's own, so a baseline is three of these averaged
    (`spendle.insights.domain.insight.average_of`).
    """

    month: YearMonth
    amount_minor: int


@dataclass(frozen=True)
class CategoryRow:
    """`INS-R17`: one category's spending so far this month, and the months behind it.

    `transactions` are the whole month's rows in that category read to the day, which `INS-R17`
    makes the finding's evidence; `baseline_months` are the last three complete months read to the
    same day of the month, which is what the estimate is measured against.
    """

    category_id: str
    #: `CAT-R02`: the category's name, which is what a sentence calls it.
    label: str
    transactions: tuple[SpendingRow, ...]
    baseline_months: tuple[MonthOfSpending, ...]


@dataclass(frozen=True)
class WindowOfPayments:
    """`INS-R18`, `BIL-R18`: one date a bill falls due on, its window, and the payments in it.

    `BIL-R18` makes the window seven days either side of the date for a monthly, quarterly or annual
    bill and two for a weekly or fortnightly one, and those two ends cross here as plain dates
    because the arithmetic is the bills area's own (`the_window_of`). The rule keeps only the
    payments whose day falls inside them, so a grouping the read got wrong cannot raise a finding
    the requirement would not allow. `due_date` is what tells one window of a bill from another, and
    it is half of the finding's identity.
    """

    bill_id: str
    #: `BIL-R10`: the bill's description, which is what names it to a member.
    label: str
    due_date: date
    starts_on: date
    ends_on: date
    payments: tuple[PaymentRow, ...]

    def holds(self, when: date) -> bool:
        """`BIL-R18`: whether a day is inside this window, either end included."""
        return self.starts_on <= when <= self.ends_on


@dataclass(frozen=True)
class CandidateRow:
    """`INS-R19`, `BIL-R01`: one proposal of a repeating charge, as the rules read it.

    The merchant `ACC-R24` normalizes, the group's most recent amount and how many times a year the
    cadence it matched falls due are the candidate's own three facts (`BIL-R07`, `BIL-R14`), and
    `detected_on` is the day of the first run that found it — the row's `first_seen_at` as a day in
    the household's own zone, because `INS-R19` counts 60 days back from a day and not from an
    instant. `transactions` are the group's rows, which `INS-R19` makes the finding's evidence.

    `is_confirmed` is the one member's answer that is still a row to read: `BIL-R11` makes a
    confirmation create a bill naming the candidate rather than removing it, so the fact is on the
    proposal. A dismissal is not a fact any rule reads, because `BIL-R12` removes the proposal
    outright — a dismissed group has no row left to arrive here at all.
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
    transactions: tuple[SpendingRow, ...]


@dataclass(frozen=True)
class FeeRow:
    """`INS-R20`: the "Fees" category `CAT-R03` created, over the last 90 days.

    `category_id` is what keeps the rule working after a rename, so it is the row's identity and the
    finding's key; `label` is the category's name as it stands today (`CAT-R02`), which is what a
    sentence calls it. The read hands the rows it found in the window and the rule keeps the ones
    that fall inside it, for the reason the billing windows of `INS-R18` cross as two dates.

    There is no row here for a household whose fees category has been deleted: `INS-R20` has the
    rule stay silent, and a category that is gone is not a row a read could answer with at all.
    """

    category_id: str
    label: str
    transactions: tuple[SpendingRow, ...]


@dataclass(frozen=True)
class Survey:
    """`INS-R07`: the household's rows, read once for the whole run and handed to every rule."""

    bills: tuple[BillRow, ...] = ()
    prices: tuple[RecordedPrice, ...] = ()
    payments: tuple[PaymentRow, ...] = ()
    categories: tuple[CategoryRow, ...] = ()
    windows: tuple[WindowOfPayments, ...] = ()
    candidates: tuple[CandidateRow, ...] = ()
    #: `INS-R20`: the fees category and its last 90 days, or nothing when it has been deleted.
    fees: FeeRow | None = None
    #: `INS-R07`, `INS-R19`, `INS-R20`: the day this survey was read, in the household's own zone,
    #: which is what `NEW_REPEATING_CHARGE`'s 60 days and `BANK_FEES`' 90 are counted back from.
    #: The rules are otherwise functions of their rows and of nothing else, so the run's day crosses
    #: here rather than into a rule, and a survey read without one is a survey those rules refuse
    #: (`INS-R10`).
    read_on: date | None = None
