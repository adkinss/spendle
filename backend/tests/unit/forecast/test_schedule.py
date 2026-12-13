"""How a schedule is read and how its periods follow: `FCT-R32`, `FCT-R33`.

The six scenarios of section 4.7 read a household paid every second Friday, which is one of the five
cadences `BIL-R02` names. What is here is the arithmetic the scenarios do not reach: the monthly
family's kept day, the weekly and quarterly spacings, a household whose rows reach no cadence at
all, and the two readings about the anchor that `FCT-R32` leaves to a slice. Nothing here needs a
database: a schedule is a function of rows, and the rows are three fields.
"""

from __future__ import annotations

from datetime import date

from spendle.forecast.domain.schedule import (
    PayCadence,
    PaySchedule,
    takes_part_in_a_pay_schedule,
    the_pay_periods,
    the_pay_schedule,
)
from spendle.shared.domain.recurrence import RecurringRow

SALARY = "SALARY - Northfield Systems"
ACCOUNT = "checking-1"
INCOME_IDS = frozenset({"salary"})
NOTHING_IS_INCOME: frozenset[str] = frozenset()


def a_pay_on(when: date, *, amount_minor: int = 280000) -> RecurringRow:
    """One row of salary, which is all a schedule is read from (`FCT-R32`)."""
    return RecurringRow(
        transaction_id=f"row-{when.isoformat()}",
        account_id=ACCOUNT,
        merchant=SALARY,
        posted_date=when,
        amount_minor=amount_minor,
        category_id="salary",
    )


def test_a_monthly_household_keeps_its_day_and_clamps_a_short_month() -> None:
    """`FCT-R32`, `BIL-R03`: a household paid on the 31st is paid on the 30th in April.

    The kept day is the largest the group's rows show, so February's 28th is read as January's 31st
    clamped rather than as a second day of the month, and the next pay after 31 March is 30 April.
    """
    schedule = the_pay_schedule(
        [a_pay_on(date(2026, 1, 31)), a_pay_on(date(2026, 2, 28)), a_pay_on(date(2026, 3, 31))],
        today=date(2026, 4, 15),
        income_category_ids=INCOME_IDS,
    )

    assert schedule is not None
    assert schedule.cadence is PayCadence.MONTHLY
    assert schedule.day == 31, "the day the family keeps, not the day of the last row"
    assert schedule.anchor == date(2026, 3, 31)
    assert schedule.next_income_date == date(2026, 4, 30), "April has no 31st to be paid on"


def test_a_weekly_and_a_quarterly_household_are_read_by_their_own_spacing() -> None:
    """`FCT-R32`, `BIL-R02`: the same arithmetic reaches the tighter and the looser cadence.

    A weekly household's rows are seven days apart and a quarterly one's are three months apart, and
    each is matched by the spacing of its own dates rather than by a name anybody set.
    """
    weekly = the_pay_schedule(
        [a_pay_on(date(2026, 10, 2)), a_pay_on(date(2026, 10, 9)), a_pay_on(date(2026, 10, 16))],
        today=date(2026, 10, 20),
        income_category_ids=INCOME_IDS,
    )
    quarterly = the_pay_schedule(
        [a_pay_on(date(2026, 3, 15)), a_pay_on(date(2026, 6, 15)), a_pay_on(date(2026, 9, 15))],
        today=date(2026, 11, 1),
        income_category_ids=INCOME_IDS,
    )

    assert weekly is not None
    assert weekly.cadence is PayCadence.WEEKLY
    assert weekly.next_income_date == date(2026, 10, 23)
    assert quarterly is not None
    assert quarterly.cadence is PayCadence.QUARTERLY
    assert quarterly.next_income_date == date(2026, 12, 15)


def test_a_household_whose_rows_reach_no_cadence_has_no_schedule() -> None:
    """`FCT-R32`, `FCT-R28`: irregular money is not a schedule, and nothing is invented for it.

    The panel is told that no schedule could be read (`FCT-R28`) rather than being handed a period
    the rows do not describe — which is the case a household paid by the job is in.
    """
    schedule = the_pay_schedule(
        [a_pay_on(date(2026, 9, 3)), a_pay_on(date(2026, 9, 4)), a_pay_on(date(2026, 11, 13))],
        today=date(2026, 11, 14),
        income_category_ids=INCOME_IDS,
    )

    assert schedule is None


def test_only_the_households_own_income_rows_are_read() -> None:
    """`FCT-R32` with `FCT-R19` and `BIL-R08`: money arriving, on an income category, no flag set.

    A row that is not on an income category is not a pay (`FCT-R19`), an end of a transfer repeats
    nothing (`ACC-R28`), the funding of a paid-through pair repeats nothing either (`ACC-R74`) and a
    row a member left out of reports is in no figure at all (`ACC-R23`).
    """
    ordinary = a_pay_on(date(2026, 11, 13))
    a_transfer = RecurringRow(
        transaction_id="row-transfer",
        account_id=ACCOUNT,
        merchant="TRANSFER",
        posted_date=date(2026, 11, 13),
        amount_minor=50000,
        category_id="salary",
        part_of_a_transfer=True,
    )
    a_funding = RecurringRow(
        transaction_id="row-funding",
        account_id=ACCOUNT,
        merchant="PAYPAL INST XFER",
        posted_date=date(2026, 11, 13),
        amount_minor=50000,
        category_id="salary",
        funding_of_a_paid_through_pair=True,
    )
    left_out = RecurringRow(
        transaction_id="row-left-out",
        account_id=ACCOUNT,
        merchant="A GIFT",
        posted_date=date(2026, 11, 13),
        amount_minor=20000,
        category_id="salary",
        left_out_of_reports=True,
    )

    assert takes_part_in_a_pay_schedule(ordinary, income_category_ids=INCOME_IDS)
    assert not takes_part_in_a_pay_schedule(ordinary, income_category_ids=NOTHING_IS_INCOME)
    assert not takes_part_in_a_pay_schedule(a_transfer, income_category_ids=INCOME_IDS)
    assert not takes_part_in_a_pay_schedule(a_funding, income_category_ids=INCOME_IDS)
    assert not takes_part_in_a_pay_schedule(left_out, income_category_ids=INCOME_IDS)


def test_the_periods_follow_the_schedule_to_the_end_of_the_horizon() -> None:
    """`FCT-R33`: each period opens on a pay and closes the day before the next, whole or not.

    The first is the one the household is in — it opened on the anchor, before today — and the last
    is the one that still holds a day of the horizon: a period that would open after that day is not
    covered by it, so a fortnightly household read to 10 December has the two periods below.
    """
    schedule = PaySchedule(
        account_id=ACCOUNT,
        cadence=PayCadence.FORTNIGHTLY,
        anchor=date(2026, 11, 13),
        next_income_date=date(2026, 11, 27),
    )

    periods = the_pay_periods(
        schedule=schedule, today=date(2026, 11, 14), last_day=date(2026, 12, 10)
    )

    assert [(one.first_day, one.last_day) for one in periods] == [
        (date(2026, 11, 13), date(2026, 11, 26)),
        (date(2026, 11, 27), date(2026, 12, 10)),
    ]
    assert [one.is_in_progress for one in periods] == [True, False]
