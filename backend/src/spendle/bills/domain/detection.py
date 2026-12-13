"""Finding a repeating payment among transactions: `BIL-R01` to `BIL-R09`.

Detection is a computation and a proposal (`BIL-R09`). It is handed the rows a read has selected
and it answers with the candidates those rows are: no bill, no due date and no change to any
transaction comes out of it, which is why this module holds no store and no clock. What it decides
is four things.

- **The groups.** One per merchant and account (`BIL-R01`), over expense rows only, and three
  kinds of row are not looked at at all — a positive amount, an end of a transfer, a row marked
  "leave out of reports" (`BIL-R08`).
- **The cadence.** Each of `BIL-R02`'s five is matched by the spacing of the group's own dates,
  with the room each allows a date that drifts. A monthly family keeps its day of the month
  (`BIL-R03`) — the largest day its rows show — and a month that cannot hold that day clamps it to
  its last, which is exactly the arithmetic `BIL-R17` will do for a due date in slice 5.3.
- **How few occurrences may make one** (`BIL-R04`): three for the three shorter cadences, two for
  the two longer ones.
- **The amounts**, which must be one level — every amount within a fifth of the group's median —
  or one step from one level to another (`BIL-R05`). A group three levels wide is refused
  (`BIL-R06`), as is one a member has categorised as income.

**The readings this slice takes where the spec is silent**, each written here so a wrong one is
visible rather than buried, and each reversible:

1. **A step is between two levels that each hold.** `BIL-R05` says "one steady jump from one
  amount to another", so the rows are read in date order and a step is a split of them into a
  before and an after where *each* side is one level. Two levels is the most a group may hold; a
  group like 100, 160, 260 is not read as one step of many but refused.
2. **The income exclusion is the group's, not the row's.** `BIL-R06` excludes "a group of
  transactions that a member has explicitly categorized as one of the `INCOME` categories" — a
  group whose rows are income, not a group that holds one income row. Detection proposes and a
  member decides (`SPD-R21`), so the smaller of the two refusals is the right one.
3. **A group matches at most one cadence**, tried from the tightest spacing outwards, so a group
  that could be read two ways cannot answer two candidates for one merchant and account.
4. **The merchant is the normalized one the row carries** (`ACC-R24`), not the raw description:
  two spellings of one payee are one repeating payment, which is what normalizing is for.

The answer is deterministic because the groups are sorted by merchant and then account, and a
group's rows by date: the same rows answer the same candidates however often detection runs
(`BIL-R07`).
"""

from __future__ import annotations

import calendar
import itertools
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from spendle.shared.domain.recurrence import RecurringRow

#: `BIL-R05`: the room an amount has around the median of its group, as a per cent of it.
AMOUNT_ROOM_PERCENT = 20


class Cadence(StrEnum):
    """`BIL-R02`: how often a repeating payment repeats.

    `BIL-R13`'s one-off is a bill with no cadence at all rather than a sixth member of this enum,
    which slice 5.2 says with a nullable column.
    """

    WEEKLY = "WEEKLY"
    FORTNIGHTLY = "FORTNIGHTLY"
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    ANNUAL = "ANNUAL"


@dataclass(frozen=True)
class Spacing:
    """`BIL-R02`, `BIL-R04`: a cadence's dates, and how few of them may make a candidate."""

    #: Whole calendar months and days between two of a cadence's dates, one of which is always
    #: zero.
    months: int
    days: int
    #: `BIL-R02`: how far a date may sit from where the cadence expects it, in calendar days.
    tolerance_days: int
    #: `BIL-R04`: the least occurrences a candidate of this cadence may be made of.
    least_occurrences: int


#: `BIL-R02`, `BIL-R04`: the five cadences, tightest spacing first, which is the order they are
#: tried in. A group is matched by its own gaps: 7 days within 1, 14 within 2, one month within 3
#: days, 3 months within 5 and 12 months within 7.
SPACING: Mapping[Cadence, Spacing] = {
    Cadence.WEEKLY: Spacing(months=0, days=7, tolerance_days=1, least_occurrences=3),
    Cadence.FORTNIGHTLY: Spacing(months=0, days=14, tolerance_days=2, least_occurrences=3),
    Cadence.MONTHLY: Spacing(months=1, days=0, tolerance_days=3, least_occurrences=3),
    Cadence.QUARTERLY: Spacing(months=3, days=0, tolerance_days=5, least_occurrences=2),
    Cadence.ANNUAL: Spacing(months=12, days=0, tolerance_days=7, least_occurrences=2),
}


#: `INS-R15`: how many times a year each cadence of `BIL-R02` falls due, which is what a monthly
#: figure is scaled from — a year of weeks, of fortnights, of quarters or of months. The counts
#: are the calendar's own rather than an average, because a rule that reported a different
#: monthly amount for a weekly bill each run would not be deterministic (`INS-R08`).
TIMES_A_YEAR: Mapping[Cadence, int] = {
    Cadence.WEEKLY: 52,
    Cadence.FORTNIGHTLY: 26,
    Cadence.MONTHLY: 12,
    Cadence.QUARTERLY: 4,
    Cadence.ANNUAL: 1,
}


def times_a_year_of(cadence: Cadence | None) -> int | None:
    """`INS-R15`, `BIL-R13`: how many times a year a cadence falls due, and nothing for a one-off.

    `BIL-R13`'s one-off is a bill with no cadence at all rather than a cadence that never repeats,
    so it has no count of a year either — which is the fact `INS-R15` and `INS-R16` refuse a bill
    on rather than a nought they would divide by.
    """
    return None if cadence is None else TIMES_A_YEAR[cadence]


@dataclass(frozen=True)
class Candidate:
    """`BIL-R01` to `BIL-R06`: a repeating payment detection found, and the rows it is made of.

    A proposal rather than a bill (`BIL-R09`): it has no id, because nothing has stored it yet,
    and it has no due date, because a candidate has none until a member confirms it (`BIL-R16`,
    slice 5.3).
    """

    merchant: str
    account_id: str
    cadence: Cadence
    #: `BIL-R03`: the day of the month a monthly family keeps, and nothing for a weekly or
    #: fortnightly candidate, which has no day to keep.
    day: int | None
    #: `BIL-R14`: the group's most recent amount, which is what a confirmed bill is prefilled
    #: with.
    expected_amount_minor: int
    #: The group itself, oldest first, which is what the candidate is made of.
    transactions: tuple[RecurringRow, ...]

    @property
    def count(self) -> int:
        """How many occurrences the group holds, which is `BIL-R04`'s least and no more."""
        return len(self.transactions)


def with_the_income_mark(
    rows: Iterable[RecurringRow], *, income_category_ids: frozenset[str]
) -> list[RecurringRow]:
    """`BIL-R06`: the rows, each marked when the category it carries is one of the income kind's.

    What a member's own categorisation means for a group is the bills area's rule, and which
    categories are the income ones is `CAT-R01`'s kind in the categories area's table — so the ids
    are read through a port (`spendle.bills.application.ports.IncomeCategories`) and the mark is
    made here, where the rest of the group's rules are. A row carrying no category, or one of
    another kind, is marked no.
    """
    return [
        replace(row, categorised_as_income=row.category_id in income_category_ids) for row in rows
    ]


def takes_part_in_detection(row: RecurringRow) -> bool:
    """`BIL-R01`, `BIL-R08`: whether this row is looked at at all.

    Four ways it is not, and they are the same four however the rows arrive: a row that is not an
    expense, a row that is an end of a transfer, the funding of a paid-through pair (`ACC-R74`) and
    a row a member marked "leave out of reports". The purchase is the other end of the pair's link
    and it does take part, which is why the two ends are two flags. The income flag is deliberately
    not read here: `BIL-R06` excludes a group of income rather than a row, so it is decided where
    the group is.
    """
    if not row.amount_minor < 0:
        return False
    if row.part_of_a_transfer or row.funding_of_a_paid_through_pair:
        return False
    return not row.left_out_of_reports


def detect_candidates(rows: Iterable[RecurringRow]) -> list[Candidate]:
    """`BIL-R01` to `BIL-R09`: the candidates these rows are, by merchant and then by account.

    The whole of detection: the rows that take part, grouped by merchant and account; the cadence
    each group matches by the spacing of its own dates; and the amounts each group holds. A group
    that reaches none of the five cadences, holds fewer occurrences than the one it reaches
    requires, or is wider than one step in its amounts is not in the answer — what detection makes
    of a group is a proposal, and a group it cannot propose is nothing rather than a partial
    candidate.
    """
    candidates: list[Candidate] = []
    for group in _groups(rows):
        candidate = _candidate_of(group)
        if candidate is not None:
            candidates.append(candidate)
    return sorted(candidates, key=lambda item: (item.merchant, item.account_id, str(item.cadence)))


def _groups(rows: Iterable[RecurringRow]) -> list[list[RecurringRow]]:
    """`BIL-R01`: the rows that take part, by merchant and account, each group in date order.

    The order is the whole of `BIL-R07`'s repeatability at this level: two runs over the same rows
    — in whatever order they arrive — read the same groups in the same order.
    """
    collected: dict[tuple[str, str], list[RecurringRow]] = {}
    for row in rows:
        if not takes_part_in_detection(row):
            continue
        collected.setdefault((row.merchant, row.account_id), []).append(row)
    return [
        sorted(group, key=lambda item: (item.posted_date, item.transaction_id))
        for _, group in sorted(collected.items())
    ]


def _candidate_of(group: Sequence[RecurringRow]) -> Candidate | None:
    """The candidate one group is, or nothing when the group is not one (`BIL-R04` to `R06`)."""
    if not _amounts_are_one_level_or_one_step(group):
        return None
    if all(row.categorised_as_income for row in group):
        return None
    for cadence, spacing in SPACING.items():
        if len(group) < spacing.least_occurrences:
            continue
        if _follows(group, spacing):
            return Candidate(
                merchant=group[0].merchant,
                account_id=group[0].account_id,
                cadence=cadence,
                day=_day_kept(group, spacing),
                expected_amount_minor=group[-1].amount_minor,
                transactions=tuple(group),
            )
    return None


def _follows(group: Sequence[RecurringRow], spacing: Spacing) -> bool:
    """`BIL-R02`, `BIL-R03`: whether every gap between this group's dates is this cadence's."""
    if spacing.months:
        kept = _largest_day(group)
        for earlier, later in itertools.pairwise(group):
            if _months_between(earlier.posted_date, later.posted_date) != spacing.months:
                return False
            expected = _in_the_month(later.posted_date, kept)
            if abs((later.posted_date - expected).days) > spacing.tolerance_days:
                return False
        return True
    for earlier, later in itertools.pairwise(group):
        gap = (later.posted_date - earlier.posted_date).days
        if abs(gap - spacing.days) > spacing.tolerance_days:
            return False
    return True


def _day_kept(group: Sequence[RecurringRow], spacing: Spacing) -> int | None:
    """`BIL-R03`: the day of the month a monthly family keeps, and nothing for a daily one."""
    return _largest_day(group) if spacing.months else None


def _largest_day(group: Sequence[RecurringRow]) -> int:
    """`BIL-R03`: the day a group keeps — the largest its rows show.

    February the 28th after January the 31st is a month clamping a day rather than a bill moving
    its date, so the group's day is the largest among its rows and the others are read against it.
    """
    return max(row.posted_date.day for row in group)


def _in_the_month(day: date, kept: int) -> date:
    """The date `kept` stands for in this day's month, clamped to that month's last day."""
    return day.replace(day=min(kept, calendar.monthrange(day.year, day.month)[1]))


def _months_between(earlier: date, later: date) -> int:
    """Whole calendar months from one date to the next, which a monthly cadence is counted in."""
    return (later.year - earlier.year) * 12 + (later.month - earlier.month)


def _amounts_are_one_level_or_one_step(group: Sequence[RecurringRow]) -> bool:
    """`BIL-R05`, `BIL-R06`: one level, or one step between two levels — and no third.

    The amounts are read in date order and every split of them into a before and an after is
    tried, so a group that holds together on both sides of exactly one rise or fall is a candidate
    and no other shape is. Absolute amounts are what is compared: detection looks at expenses, so
    the sign is the same on every row of a group and carries nothing of its own (`BIL-R01`).
    """
    amounts = [abs(row.amount_minor) for row in group]
    if _within_the_room(amounts):
        return True
    return any(
        _within_the_room(amounts[:split]) and _within_the_room(amounts[split:])
        for split in range(1, len(amounts))
    )


def _within_the_room(amounts: Sequence[int]) -> bool:
    """`BIL-R05`: whether every one of these amounts is within a fifth of their median."""
    middle = _median(amounts)
    return all(abs(amount - middle) * 100 <= middle * AMOUNT_ROOM_PERCENT for amount in amounts)


def _median(amounts: Sequence[int]) -> int:
    """The middle amount, and the midpoint of the two middle ones when the count is even.

    Integer arithmetic throughout, in whole minor units (`SPD-R01`): the room is compared as a
    ratio of integers rather than as a percentage of a float, so no cent is rounded twice.
    """
    ordered = sorted(amounts)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) // 2
