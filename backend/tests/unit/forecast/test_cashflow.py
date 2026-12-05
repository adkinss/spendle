"""Three readings the running balance takes where the spec is silent: `FCT-R34`, `FCT-R35`.

Section 4.7's scenarios read a household paid every second Friday. What is here is what they do not
reach, and each is a reading `spendle.forecast.domain.cashflow` writes out in its own docstring: a
month the schedule holds no income date in carries its income forward to the next date the line
covers, a bill whose own date has gone by comes off the first day the line has, and an account no
source has reported a balance for has no line at all rather than one starting at nought.

Nothing here needs a database: the projection is a function of the four answers it is handed.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from datetime import UTC, date, datetime

from spendle.forecast.domain.cashflow import CashFlow, the_cash_flow
from spendle.forecast.domain.committed import CommittedAmount
from spendle.forecast.domain.horizon import the_horizon_for
from spendle.forecast.domain.projected import ProjectedAmount
from spendle.forecast.domain.schedule import PayCadence
from spendle.shared.domain.accounts import StartingBalance
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.money import Money
from spendle.shared.domain.recurrence import RecurringRow
from spendle.shared.domain.timezone import YearMonth
from tests.support.fixed_clock import FixedClock

#: The phase's own clock (`FCT-S01`): midnight UTC on 15 November 2026, which is the 14th where the
#: household is, so the horizon is November 2026 to February 2027 and its first remaining day is the
#: 15th of November (`FCT-R02`, `FCT-R34`).
NOW = datetime(2026, 11, 15, 0, 0, tzinfo=UTC)
HORIZON = the_horizon_for(clock=FixedClock(NOW), zone="America/New_York")
TODAY = date(2026, 11, 14)
FIRST_DAY_THAT_REMAINS = date(2026, 11, 15)
LAST_DAY_OF_THE_HORIZON = date(2027, 2, 28)
ACCOUNT = "checking-1"
SALARY = "salary"
SALARY_TEXT = "SALARY - Northfield Systems"


def a_cash_flow(
    *,
    pays: Sequence[date] = (),
    income_minor: int = 0,
    committed: Sequence[CommittedAmount] = (),
    balance_minor: int | None = 0,
) -> CashFlow:
    """The projection over this module's horizon, from the four answers it is handed.

    Every month of the horizon projects the same income and nothing is spent, because what these
    tests are about is where income and bills land rather than how much they are: a test that needs
    a different arrangement says so through one of the four arguments.
    """
    return the_cash_flow(
        horizon=HORIZON,
        today=TODAY,
        income_rows=[
            RecurringRow(
                transaction_id=f"pay-{when.isoformat()}",
                account_id=ACCOUNT,
                merchant=SALARY_TEXT,
                posted_date=when,
                amount_minor=100000,
                category_id=SALARY,
            )
            for when in pays
        ],
        income_category_ids=frozenset({SALARY}),
        committed=committed,
        projected=[
            ProjectedAmount(
                month=period.month,
                months_used=(),
                spending=Money.from_minor(0),
                income=Money.from_minor(income_minor),
                categories=(),
                income_categories=(),
            )
            for period in HORIZON.periods
        ],
        starting_balances=[
            StartingBalance(
                account_id=ACCOUNT,
                name="Checking",
                balance=None if balance_minor is None else Money.from_minor(balance_minor),
            )
        ],
    )


def test_a_month_with_no_income_date_carries_its_income_to_the_next_one() -> None:
    """`FCT-R34`: a quarterly pay arrives whole on its own date, and the months between carry it.

    The reading `spendle.forecast.domain.cashflow` writes down: a month the schedule holds no date
    in carries its projected income forward, so the money is neither lost nor invented on a day the
    schedule does not name. Three months of it arrive together on 15 February 2027.
    """
    cash_flow = a_cash_flow(
        pays=(date(2026, 5, 15), date(2026, 8, 15), date(2026, 11, 15)),
        income_minor=100000,
    )

    assert cash_flow.schedule is not None
    assert cash_flow.schedule.cadence is PayCadence.QUARTERLY
    assert cash_flow.schedule.next_income_date == FIRST_DAY_THAT_REMAINS, "the only date left"
    line = cash_flow.accounts[0]
    assert line.days[0].on == FIRST_DAY_THAT_REMAINS
    assert line.days[0].balance == Money.from_minor(100000), "November's own income, on its date"
    arriving = [one for one in line.days if one.balance != Money.from_minor(100000)]
    assert arriving[0].on == date(2027, 2, 15), "and the rest in one lump"
    assert arriving[0].balance == Money.from_minor(400000), "four months of it, on the pay date"


def test_the_projected_income_lands_on_the_schedules_own_dates_only() -> None:
    """`FCT-R34`: every movement of the line is on a date the schedule itself names.

    The household is paid every second Friday from 13 November, so income arrives on 27 November and
    every other date of that sequence — and no other day of the line moves at all.
    """
    cash_flow = a_cash_flow(
        pays=(
            date(2026, 10, 2),
            date(2026, 10, 16),
            date(2026, 10, 30),
            date(2026, 11, 13),
        ),
        income_minor=100000,
    )

    assert cash_flow.schedule is not None
    assert cash_flow.schedule.cadence is PayCadence.FORTNIGHTLY
    line = cash_flow.accounts[0]
    moved = {
        later.on
        for earlier, later in itertools.pairwise(line.days)
        if later.balance != earlier.balance
    }
    assert moved, "the income moves the line somewhere"
    assert moved <= set(
        cash_flow.schedule.dates_between(first=FIRST_DAY_THAT_REMAINS, last=LAST_DAY_OF_THE_HORIZON)
    ), "and it moves it on the schedule's own dates and nowhere else"


def test_an_overdue_bill_comes_off_the_first_day_that_remains() -> None:
    """`FCT-R34`, `FCT-R11`: a bill nobody paid does not vanish behind the start of the line.

    Its own due date is history — `FCT-R11` counts it in the current month — so its money comes off
    the first day the line has. Dropping it instead is the "quietly short of money" `FCT-R36`
    refuses.
    """
    cash_flow = a_cash_flow(
        committed=[
            CommittedAmount(
                month=YearMonth(2026, 11),
                amount=Money.from_minor(-5000),
                occurrences=(
                    CommittedOccurrence(
                        bill_id="bill-1",
                        description="BROADBAND - Northfield Telecom",
                        category_id=None,
                        occurrence_id="date-1",
                        due_date=date(2026, 11, 5),
                        amount=Money.from_minor(-5000),
                        account_id=ACCOUNT,
                    ),
                ),
            )
        ]
    )

    line = cash_flow.accounts[0]
    assert line.days[0].on == FIRST_DAY_THAT_REMAINS
    assert line.days[0].balance == Money.from_minor(-5000), "it comes off the first day there is"


def test_an_account_with_no_balance_has_no_line_at_all() -> None:
    """`FCT-R34`, `FCT-R25`: nothing is drawn from a nought nobody ever reported.

    A linked account no sync has reported a snapshot for has no balance (`ACC-R14`, `ACC-R16`), so
    it has no days and no low points — and the answer says so with `has_no_balance` rather than
    starting a line at nought, which would be a figure no source reported.
    """
    cash_flow = a_cash_flow(balance_minor=None)

    line = cash_flow.accounts[0]
    assert line.has_no_balance
    assert line.days == ()
    assert line.low_points == ()
    assert line.the_low_point_of_the_period_in_progress is None
