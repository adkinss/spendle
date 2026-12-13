"""How the household is paid, and the periods that follow: `FCT-R32`, `FCT-R33`.

A pay schedule is *read*, never configured: an anchor date and a cadence, taken from the household's
own income rows by the principle `BIL-R01` uses for a repeating charge (`FCT-R32`), so a household
that changes how it is paid is followed without a setting being edited. A **pay period** is the
span from one income date of that schedule to the day before the next (`FCT-R33`), which is why a
period may cross a month boundary and usually does.

**Five readings this module takes, each written here so a wrong one is visible rather than buried.**
They are the points `FCT-R32` and `FCT-R33` leave to a slice — the spec says *what* a schedule is
read from and *that* it names its anchor and cadence, not how a group is chosen — and each is
reversible without touching the answer's shape.

1. **A group is one merchant on one account**, which is `BIL-R01`'s own key. Two employers paying
   into one account are two groups; one employer paying into two accounts is likewise two, because
   the schedule says where the money arrives as well as when (`FCT-R34`).
2. **The household's schedule is the group with the most rows.** `FCT-R32` speaks of one schedule
   for one household; a household with two incomes has two regular streams, and the one it is paid
   by most often is the one its periods are read from. Ties are broken by the most recent date,
   then by merchant and by account, so two reads of one household cannot choose differently
   (`FCT-R38`).
3. **The anchor is the group's most recent row on or before the household's today** — the pay that
   opened the period in progress — and a group whose rows are all still to come anchors on its
   earliest, so a schedule read before the first pay dates itself rather than inventing one.
4. **The five cadences are `BIL-R02`'s five**, with the same spacing, the same room around a date
   that drifts and the same least number of rows. They are written here rather than imported
   because the bills area's domain is not this area's to read (`PLAN.md` §3) — what `FCT-R32`
   adopts is the *principle*, and a group whose rows reach none of the five has no schedule at all,
   which is the case `FCT-R28` says the panel is told about rather than a period being invented.
5. **A monthly schedule keeps the largest day its rows show** (`BIL-R03`'s own arithmetic), clamped
   to a shorter month, so a household paid on the 31st is paid on the 30th in April.

Nothing here reads a balance, a bill or a category: what a schedule is made of is dates, an amount
sign and a merchant, and every fact of it comes off the rows the accounts area answered with.
"""

from __future__ import annotations

import calendar
import itertools
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from spendle.shared.domain.recurrence import RecurringRow


class PayCadence(StrEnum):
    """`FCT-R32`, `BIL-R02`: how often the household is paid.

    The five are `BIL-R02`'s own list, because a pay schedule is a repeating payment read the other
    way round: weekly, every second week, monthly, quarterly and annually are the same five shapes.
    """

    WEEKLY = "WEEKLY"
    FORTNIGHTLY = "FORTNIGHTLY"
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    ANNUAL = "ANNUAL"


@dataclass(frozen=True)
class Spacing:
    """`BIL-R02`, `FCT-R32`: a cadence's dates, and how many of them a group needs.

    `months` and `days` are the step between two of a cadence's dates, one of which is always zero;
    `tolerance_days` is the room a date has to drift within; and `least_rows` is the smallest group
    that may be read as this cadence at all, which `BIL-R04` sets at three for the three shorter
    cadences and two for the two longer ones.
    """

    months: int
    days: int
    tolerance_days: int
    least_rows: int


#: `FCT-R32`, `BIL-R02`, `BIL-R04`: the five cadences, tightest spacing first, which is the order
#: they are tried in — so a group that could be read two ways answers the tighter one.
SPACING: Mapping[PayCadence, Spacing] = {
    PayCadence.WEEKLY: Spacing(months=0, days=7, tolerance_days=1, least_rows=3),
    PayCadence.FORTNIGHTLY: Spacing(months=0, days=14, tolerance_days=2, least_rows=3),
    PayCadence.MONTHLY: Spacing(months=1, days=0, tolerance_days=3, least_rows=3),
    PayCadence.QUARTERLY: Spacing(months=3, days=0, tolerance_days=5, least_rows=2),
    PayCadence.ANNUAL: Spacing(months=12, days=0, tolerance_days=7, least_rows=2),
}


@dataclass(frozen=True)
class PaySchedule:
    """`FCT-R32`: the anchor and the cadence the household's income is read to arrive on.

    The anchor is the pay that opened the period the household is in, and `next_income_date` is the
    first date of the same sequence after it — both read on the household's own today, so a
    schedule is an answer about one instant rather than a rule that would have to be re-read to be
    used. The account is the one the money arrives in, which is what `FCT-R34` credits; `day` is
    the day of the month a monthly or quarterly family keeps (`BIL-R03`), and nothing for a weekly
    or fortnightly one, which has no day to keep.
    """

    account_id: str
    cadence: PayCadence
    anchor: date
    next_income_date: date
    day: int | None = None

    def the_date_after(self, when: date) -> date:
        """`FCT-R32`: the next date of this schedule's sequence, one cadence step on from `when`."""
        return _one_step_on(when, spacing=SPACING[self.cadence], day=self.day)

    def dates_between(self, *, first: date, last: date) -> tuple[date, ...]:
        """`FCT-R32`: the schedule's own dates inside these two days, oldest first.

        The sequence is stepped from the anchor rather than searched for, so a date is one this
        schedule really holds: `FCT-R34` credits income on these dates and on no others.
        """
        when = self.anchor
        while when < first:
            when = self.the_date_after(when)
        dates: list[date] = []
        while when <= last:
            dates.append(when)
            when = self.the_date_after(when)
        return tuple(dates)


@dataclass(frozen=True)
class PayPeriod:
    """`FCT-R33`: the span from one income date to the day before the next.

    Its first day *is* the income date that opens it, so there is one fact here and not two, and its
    last day is the day before the next pay — which is what makes a period cross a month boundary.
    A period whose dates run past the horizon is returned whole: what a period is does not depend on
    how far ahead a forecast looks.
    """

    opens_on: date
    last_day: date
    is_in_progress: bool

    @property
    def first_day(self) -> date:
        """`FCT-R33`: the period's first day, which is the income date that opens it."""
        return self.opens_on


def takes_part_in_a_pay_schedule(row: RecurringRow, *, income_category_ids: frozenset[str]) -> bool:
    """`FCT-R32` with `FCT-R19` and `BIL-R08`: money arriving on an income category, no flag set.

    Detection looks for money leaving (`BIL-R01`); this reads the other side of the ledger, so the
    sign is the other way round — and the row has to carry one of the household's `INCOME`
    categories (`CAT-R01`), which is the mark `FCT-R19` makes a projection of income from. The flags
    are `BIL-R08`'s own, read as `ACC-R28`, `ACC-R74` and `ACC-R23` widen them: an end of a transfer
    repeats nothing, the funding of a paid-through pair repeats nothing either, and a row a member
    marked "leave out of reports" is in no figure at all. The purchase is the other end of the
    pair's link and it does repeat, so the two ends are two flags.
    """
    if row.category_id not in income_category_ids:
        return False
    if not row.amount_minor > 0:
        return False
    if row.part_of_a_transfer or row.funding_of_a_paid_through_pair:
        return False
    return not row.left_out_of_reports


def the_pay_schedule(
    rows: Iterable[RecurringRow], *, today: date, income_category_ids: frozenset[str]
) -> PaySchedule | None:
    """`FCT-R32`: the household's own schedule, or nothing when its history holds no cadence.

    A household paid in a pattern the five cadences do not describe has no schedule, which is the
    fact `FCT-R28` has the panel state rather than a period invented for it.
    """
    for group in _the_groups_by_how_the_household_is_paid(
        rows, income_category_ids=income_category_ids
    ):
        cadence = _the_cadence_of(group)
        if cadence is None:
            continue
        anchor = _the_anchor_of(group, today=today)
        day = _the_day_kept(group, cadence=cadence)
        return PaySchedule(
            account_id=group[0].account_id,
            cadence=cadence,
            anchor=anchor,
            next_income_date=_the_next_date_after(anchor, cadence=cadence, day=day, today=today),
            day=day,
        )
    return None


def the_pay_periods(*, schedule: PaySchedule, today: date, last_day: date) -> tuple[PayPeriod, ...]:
    """`FCT-R33`: the periods the horizon covers, from the one in progress onwards.

    The anchor opens the first of them, because `FCT-R32` anchors a schedule on the pay that opened
    the period the household is in; each following period opens on the next date of the sequence and
    runs to the day before the one after it. The last period is the one that still holds a day of
    the horizon, and it is returned whole even when its own last day falls past the end of it.
    """
    periods: list[PayPeriod] = []
    opens_on = schedule.anchor
    while opens_on <= last_day:
        ends_on = schedule.the_date_after(opens_on) - timedelta(days=1)
        periods.append(
            PayPeriod(
                opens_on=opens_on,
                last_day=ends_on,
                is_in_progress=opens_on <= today <= ends_on,
            )
        )
        opens_on = schedule.the_date_after(opens_on)
    return tuple(periods)


def _the_groups_by_how_the_household_is_paid(
    rows: Iterable[RecurringRow], *, income_category_ids: frozenset[str]
) -> list[list[RecurringRow]]:
    """`FCT-R32`: the rows that take part, by merchant and account, the household's group first.

    The first group is the one a schedule is read from: the most rows, then the most recent date,
    then merchant and account — an order of the rows themselves, so two reads of one household
    choose the same group (`FCT-R38`).
    """
    collected: dict[tuple[str, str], list[RecurringRow]] = {}
    for row in rows:
        if not takes_part_in_a_pay_schedule(row, income_category_ids=income_category_ids):
            continue
        collected.setdefault((row.merchant, row.account_id), []).append(row)
    groups = [
        sorted(group, key=lambda one: (one.posted_date, one.transaction_id))
        for _, group in sorted(collected.items())
    ]
    return sorted(
        groups,
        key=lambda group: (
            -len(group),
            -group[-1].posted_date.toordinal(),
            group[0].merchant,
            group[0].account_id,
        ),
    )


def _the_cadence_of(group: Sequence[RecurringRow]) -> PayCadence | None:
    """`FCT-R32`, `BIL-R02`: the cadence this group's own dates are spaced by, or nothing."""
    for cadence, spacing in SPACING.items():
        if len(group) < spacing.least_rows:
            continue
        if _follows(group, spacing):
            return cadence
    return None


def _follows(group: Sequence[RecurringRow], spacing: Spacing) -> bool:
    """`FCT-R32`, `BIL-R03`: whether every gap between this group's dates is this cadence's."""
    if spacing.months:
        kept = _largest_day(group)
        for earlier, later in itertools.pairwise(group):
            if _months_between(earlier.posted_date, later.posted_date) != spacing.months:
                return False
            expected = _the_same_day_months_on(later.posted_date, months=0, day=kept)
            if abs((later.posted_date - expected).days) > spacing.tolerance_days:
                return False
        return True
    return all(
        abs((later.posted_date - earlier.posted_date).days - spacing.days) <= spacing.tolerance_days
        for earlier, later in itertools.pairwise(group)
    )


def _one_step_on(when: date, *, spacing: Spacing, day: int | None) -> date:
    """One cadence step on from a date, which is the arithmetic `BIL-R17` clamps."""
    if spacing.months:
        return _the_same_day_months_on(when, months=spacing.months, day=day or when.day)
    return when + timedelta(days=spacing.days)


def _the_same_day_months_on(when: date, *, months: int, day: int) -> date:
    """The date `months` calendar months on from `when`, on `day`, clamped to that month's last."""
    total = when.month - 1 + months
    year = when.year + total // 12
    month = total % 12 + 1
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def _months_between(earlier: date, later: date) -> int:
    """Whole calendar months from one date to the next, which a monthly cadence is counted in."""
    return (later.year - earlier.year) * 12 + (later.month - earlier.month)


def _largest_day(group: Sequence[RecurringRow]) -> int:
    """`BIL-R03`: the day a family keeps — the largest its rows show, so a clamp stays a clamp."""
    return max(row.posted_date.day for row in group)


def _the_day_kept(group: Sequence[RecurringRow], *, cadence: PayCadence) -> int | None:
    """`BIL-R03`: the day of the month a monthly family keeps, and nothing for a daily one."""
    return _largest_day(group) if SPACING[cadence].months else None


def _the_anchor_of(group: Sequence[RecurringRow], *, today: date) -> date:
    """`FCT-R32`: the most recent pay on or before today, or the earliest when all are to come."""
    already_paid = [row.posted_date for row in group if row.posted_date <= today]
    return already_paid[-1] if already_paid else group[0].posted_date


def _the_next_date_after(
    anchor: date, *, cadence: PayCadence, day: int | None, today: date
) -> date:
    """`FCT-R32`: the first date of the sequence after today, stepped forward from the anchor."""
    spacing = SPACING[cadence]
    when = _one_step_on(anchor, spacing=spacing, day=day)
    while when <= today:
        when = _one_step_on(when, spacing=spacing, day=day)
    return when
