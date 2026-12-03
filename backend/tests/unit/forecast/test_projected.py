"""The arithmetic of the projected part: `FCT-R15` to `R23`, decided without a database.

`FCT-R15` models a category as the average of its monthly spending over the last three complete
months, less the average monthly committed amount of the same category over those months, so a bill
already counted as committed is never counted twice. `FCT-R16` scales the month in progress by the
share of its days that remain and leaves a future month whole; `FCT-R17` keeps a projection on its
own side of the month; `FCT-R18` uses the months the household has and says how many, or projects
zero and says it has none; `FCT-R19` projects income by the same arithmetic; and `R20`, `R21` and
`R23` are the label, the per-category figures and the whole minor units the answer is made of.

**Two roundings, and both are decided here rather than by accident.** An average is rounded half
away from zero, which is the project's own rule for an amount that has to land on a whole minor unit
(`SPD-R02`, `ACC-R42`). Scaling for the days that remain is not a rounding at all: `FCT-R23` spreads
a month's amount across its days, one whole number of minor units each, with the leftover going to
the last day — so the days that have gone and the days still to come always come to exactly the
whole month. `FCT-S17`'s -31000 over a 30-day November is 1033 a day with the last day taking 1043,
which is why the 16 days that remain carry -16538 rather than the -16533 a single multiplication
would give.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from spendle.forecast.domain.figures import Kind
from spendle.forecast.domain.horizon import Horizon, the_horizon_for
from spendle.forecast.domain.projected import (
    MONTHS_A_PROJECTION_IS_MODELLED_FROM,
    CategoryProjection,
    ProjectedAmount,
    the_days_of_a_month,
    the_months_a_projection_is_modelled_from,
    the_projections,
    the_share_that_remains,
)
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import CategoryAmount, MonthCategories
from tests.support.fixed_clock import FixedClock

HOUSEHOLD_ZONE = "America/New_York"
#: `FCT-S01`'s clock: midnight UTC on 15 November 2026, which is the evening of the 14th where the
#: household is — so November has 14 of its 30 days elapsed and 16 still to come.
THE_CLOCK = FixedClock.at(2026, 11, 15, 0, time_zone="UTC")
NOVEMBER = YearMonth(2026, 11)
DECEMBER = YearMonth(2026, 12)
AUGUST = YearMonth(2026, 8)
SEPTEMBER = YearMonth(2026, 9)
OCTOBER = YearMonth(2026, 10)
GROCERIES = "Groceries"
DINING = "Dining"
SUBSCRIPTIONS = "Subscriptions"
SALARY = "Salary"
OTHER_INCOME = "Other Income"


def the_horizon() -> Horizon:
    """The four periods the household is given at `FCT-S01`'s clock."""
    return the_horizon_for(clock=THE_CLOCK, zone=HOUSEHOLD_ZONE)


def a_category(name: str, amount_minor: int) -> CategoryAmount:
    """One category's figure for a month, as the categories area hands it over (`CAT-R29`)."""
    return CategoryAmount(
        category_id=name.casefold(), name=name, amount=Money.from_minor(amount_minor)
    )


def a_month_of_history(
    month: YearMonth,
    *,
    spending: Mapping[str, int],
    income: Mapping[str, int] | None = None,
    counted: int = 1,
) -> MonthCategories:
    """One month behind the horizon: its categories' figures, and what they were made of (`R18`)."""
    return MonthCategories(
        month=month,
        counted=counted,
        spending=tuple(a_category(name, amount) for name, amount in spending.items()),
        income=tuple(a_category(name, amount) for name, amount in (income or {}).items()),
    )


def a_committed_date(
    *, description: str, amount_minor: int, due_date: date, category: str | None = None
) -> CommittedOccurrence:
    """One date a confirmed bill expects, as the bills area hands it over (`FCT-R15`)."""
    return CommittedOccurrence(
        bill_id=f"bill-{description}",
        description=description,
        occurrence_id=f"{description}-{due_date.isoformat()}",
        due_date=due_date,
        amount=Money.from_minor(amount_minor),
        category_id=None if category is None else category.casefold(),
    )


def a_monthly_bill(
    *, description: str, amount_minor: int, category: str
) -> tuple[CommittedOccurrence, ...]:
    """The three dates a monthly bill expected in the months behind the horizon (`FCT-R15`).

    A monthly commitment of so much a month is three dates, one in each month, which is why
    `FCT-R15` divides what a bill cost by the months rather than by the dates: a quarterly bill
    holding one of the three dates is a third of a month's commitment.
    """
    return tuple(
        a_committed_date(
            description=description,
            amount_minor=amount_minor,
            due_date=date(2026, month, 5),
            category=category,
        )
        for month in (8, 9, 10)
    )


def in_the_month(amounts: Sequence[ProjectedAmount], month: YearMonth) -> ProjectedAmount:
    """The one period of a forecast a test is about (`FCT-R01`)."""
    found = [one for one in amounts if one.month == month]
    assert len(found) == 1, f"the forecast holds {len(found)} periods for {month}"
    return found[0]


def of_name(projections: Sequence[CategoryProjection], name: str) -> CategoryProjection:
    """One category's projection by name, which is how a test says which one it means."""
    found = [one for one in projections if one.name == name]
    assert len(found) == 1, f"the projections hold {len(found)} categories named {name!r}"
    return found[0]


def test_FCT_R15_a_category_projects_its_average_less_its_committed_months() -> None:
    """`FCT-R15`: three months of spending, no committed amount, and December is their average.

    -30000, -36000 and -33000 average to -33000, which is what the whole of December projects —
    and the parts the figure was worked out from are carried with it (`FCT-R21`).
    """
    projections = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -30000}),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -36000}),
            a_month_of_history(OCTOBER, spending={GROCERIES: -33000}),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )

    groceries = of_name(in_the_month(projections, DECEMBER).categories, GROCERIES)
    assert groceries.average == Money.from_minor(-33000)
    assert groceries.committed == Money.from_minor(0)
    assert groceries.amount == Money.from_minor(-33000)


def test_FCT_R15_a_bills_commitment_is_the_average_of_the_months_it_cost() -> None:
    """`FCT-R15`: a quarterly bill is a third of a month's commitment, so it is averaged by month.

    The bill falls due once in the three months and expects -30000, so the monthly committed amount
    of its category is -10000 — the average over those months rather than the sum. Subscriptions
    spends -20000 a month besides, so it projects -10000: the variable part, with the bill left to
    appear as committed for the months ahead of the horizon.
    """
    projections = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={SUBSCRIPTIONS: -20000}),
            a_month_of_history(SEPTEMBER, spending={SUBSCRIPTIONS: -15000}),
            a_month_of_history(OCTOBER, spending={SUBSCRIPTIONS: -25000}),
        ),
        occurrences=(
            a_committed_date(
                description="Home insurance",
                amount_minor=-30000,
                due_date=date(2026, 8, 5),
                category=SUBSCRIPTIONS,
            ),
        ),
        horizon=the_horizon(),
    )

    subscriptions = of_name(in_the_month(projections, DECEMBER).categories, SUBSCRIPTIONS)
    assert subscriptions.average == Money.from_minor(-20000)
    assert subscriptions.committed == Money.from_minor(-10000)
    assert subscriptions.amount == Money.from_minor(-10000)


def test_FCT_R15_an_average_that_is_not_whole_rounds_half_away_from_zero() -> None:
    """`FCT-R15`, `SPD-R02`: an average lands on a whole minor unit, a half going away from zero.

    -150 and -151 average to -150.50, which is -151; and -30001, -36000 and -33000 average to
    -33000.33, which is -33000. The rounding is the project's own (`ACC-R42`), so an average and a
    parsed amount are read the same way.
    """
    two_months = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -99000}, counted=0),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -150}),
            a_month_of_history(OCTOBER, spending={GROCERIES: -151}),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )
    three_months = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -30001}),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -36000}),
            a_month_of_history(OCTOBER, spending={GROCERIES: -33000}),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )

    halved = of_name(in_the_month(two_months, DECEMBER).categories, GROCERIES)
    thirded = of_name(in_the_month(three_months, DECEMBER).categories, GROCERIES)
    assert halved.amount == Money.from_minor(-151), "half a minor unit goes away from zero"
    assert thirded.amount == Money.from_minor(-33000)


def test_FCT_R15_the_months_behind_the_horizon_are_the_three_that_are_complete() -> None:
    """`FCT-R15`: the three months before the month in progress, oldest first.

    `FCT-R05` keeps a past month out of a forecast and `FCT-R16` treats the month in progress
    differently, so the months a projection is modelled from are the complete ones just behind it.
    """
    months = the_months_a_projection_is_modelled_from(the_horizon())

    assert MONTHS_A_PROJECTION_IS_MODELLED_FROM == 3
    assert months == (AUGUST, SEPTEMBER, OCTOBER)


def test_FCT_R16_a_future_month_is_whole_and_the_month_running_takes_the_days_to_come() -> None:
    """`FCT-R16`, `FCT-R23`: -31000 is -16538 for the 16 days left of November, and -31000 whole.

    December has not begun, so none of it has gone and all of it is to come; November has 14 of its
    30 days behind it, so it carries the 16 days that remain — summed from the month's own days
    (`the_days_of_a_month`), which is why the figure is 15 days at 1033 and one at 1043.
    """
    projections = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -30000}),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -32000}),
            a_month_of_history(OCTOBER, spending={GROCERIES: -31000}),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )
    current = the_horizon().current

    november = of_name(in_the_month(projections, NOVEMBER).categories, GROCERIES)
    december = of_name(in_the_month(projections, DECEMBER).categories, GROCERIES)
    assert (current.days_elapsed, current.days_remaining) == (14, 16)
    assert the_share_that_remains(Money.from_minor(-31000), period=current) == Money.from_minor(
        -16538
    )
    assert november.amount == Money.from_minor(-16538)
    assert december.amount == Money.from_minor(-31000), "a month that has not begun is whole"


def test_FCT_R17_a_projection_never_crosses_to_the_other_side_of_the_month() -> None:
    """`FCT-R17`: a subtraction that leaves nothing projects zero, and never the opposite sign.

    Spending projects nought rather than a positive number, whether the committed amount merely
    equals the average or exceeds it; income projects nought rather than a negative one, because
    `FCT-R19` computes it the same way.
    """
    spent_out = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={SUBSCRIPTIONS: -1599}),
            a_month_of_history(SEPTEMBER, spending={SUBSCRIPTIONS: -1599}),
            a_month_of_history(OCTOBER, spending={SUBSCRIPTIONS: -1599}),
        ),
        occurrences=a_monthly_bill(
            description="Streaming", amount_minor=-1599, category=SUBSCRIPTIONS
        ),
        horizon=the_horizon(),
    )
    over_spent = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -1000}),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -1000}),
            a_month_of_history(OCTOBER, spending={GROCERIES: -1000}),
        ),
        occurrences=a_monthly_bill(
            description="Dearer than the average", amount_minor=-6000, category=GROCERIES
        ),
        horizon=the_horizon(),
    )
    earned_out = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={}, income={SALARY: 1599}),
            a_month_of_history(SEPTEMBER, spending={}, income={SALARY: 1599}),
            a_month_of_history(OCTOBER, spending={}, income={SALARY: 1599}),
        ),
        occurrences=a_monthly_bill(
            description="An income dearer than the average", amount_minor=6000, category=SALARY
        ),
        horizon=the_horizon(),
    )

    december = in_the_month(spent_out, DECEMBER)
    overspent = in_the_month(over_spent, DECEMBER)
    overearned = in_the_month(earned_out, DECEMBER)
    assert of_name(december.categories, SUBSCRIPTIONS).amount.is_zero, "nothing left to project"
    assert overspent.spending.is_zero, "a dearer bill projects nought, not a positive amount"
    assert overearned.income.is_zero, "income never projects a negative amount"


def test_FCT_R18_a_month_that_holds_nothing_is_not_a_month_of_history() -> None:
    """`FCT-R18`: the months the household has are used, and the empty one is left out.

    August holds no row at all, so it is not a month of history: the average is over the two months
    that do hold something, and the answer says how many it used. A month nothing is known about
    must not drag an average towards nought, which is what counting it as a month of noughts would
    do.
    """
    projections = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -99000}, counted=0),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -30000}, counted=4),
            a_month_of_history(OCTOBER, spending={GROCERIES: -36000}, counted=2),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )

    december = in_the_month(projections, DECEMBER)
    groceries = of_name(december.categories, GROCERIES)
    assert december.months_used == (SEPTEMBER, OCTOBER)
    assert groceries.average == Money.from_minor(-33000)
    assert groceries.amount == Money.from_minor(-33000)


def test_FCT_R18_with_no_history_at_all_every_projection_is_zero_and_it_is_said() -> None:
    """`FCT-R18`: nothing behind the horizon means nought, said rather than left to be inferred.

    Every category is carried, as `CAT-R29` carries one with nothing in it — no reader supplies the
    nought itself — and the answer says it has no history to work from, which is the fact the basis
    statement and the screens are worded from (`FCT-R25`, `FCT-R28`).
    """
    projections = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -30000}, counted=0),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -36000}, counted=0),
            a_month_of_history(OCTOBER, spending={GROCERIES: -33000}, counted=0),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )

    for period in projections:
        assert period.months_used == ()
        assert period.has_no_history_to_work_from
        assert period.spending.is_zero
        assert period.income.is_zero
    assert [one.name for one in in_the_month(projections, DECEMBER).categories] == [GROCERIES]


def test_FCT_R19_income_is_projected_by_the_same_arithmetic() -> None:
    """`FCT-R19`: the income categories, the same average and the same subtraction.

    Salary holds +50000 in each of the three months and carries a committed +10000 a month, so it
    projects +40000 — the same arithmetic as the spending side, read from the `INCOME` categories
    the categories area names (`CAT-R01`, `CAT-R31`).
    """
    projections = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={}, income={SALARY: 50000}),
            a_month_of_history(SEPTEMBER, spending={}, income={SALARY: 50000}),
            a_month_of_history(OCTOBER, spending={}, income={SALARY: 50000}),
        ),
        occurrences=a_monthly_bill(
            description="A monthly retainer", amount_minor=10000, category=SALARY
        ),
        horizon=the_horizon(),
    )

    december = in_the_month(projections, DECEMBER)
    salary = of_name(december.income_categories, SALARY)
    assert (salary.average, salary.committed, salary.amount) == (
        Money.from_minor(50000),
        Money.from_minor(10000),
        Money.from_minor(40000),
    )
    assert december.income == Money.from_minor(40000)
    assert december.spending.is_zero, "an income category is not spending"


def test_FCT_R20_the_projected_part_is_labelled_and_names_the_months_it_used() -> None:
    """`FCT-R20`: labelled projected (`SPD-R22`), with the months it was averaged from named."""
    projections = the_projections(
        history=(
            a_month_of_history(AUGUST, spending={GROCERIES: -30000}),
            a_month_of_history(SEPTEMBER, spending={GROCERIES: -36000}),
            a_month_of_history(OCTOBER, spending={GROCERIES: -33000}),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )

    for period in projections:
        assert period.kind is Kind.PROJECTED
        assert period.months_used == (AUGUST, SEPTEMBER, OCTOBER)


def test_FCT_R21_a_projected_amount_is_the_sum_of_its_categories() -> None:
    """`FCT-R21`: the total can be taken apart, because the figures it was built from come with it.

    Both sides are asserted as their own sums, in minor units: what a period projects is the sum of
    the per-category amounts it carries, and nothing is rounded or lost on the way from the parts to
    the whole (`SPD-R01`). Groceries averages -21000 over the three months and Dining -12000, so the
    month projects -33000; Salary averages +50000 and Other Income +300, so the month earns +50300.

    Every month carries the same set of categories, as a month a real read is answered for does: the
    set is the household's own rather than a month's, so a category with nothing in one month is a
    nought in that month rather than a category missing from it (`CAT-R29`, `CAT-R11`).
    """
    projections = the_projections(
        history=(
            a_month_of_history(
                AUGUST,
                spending={GROCERIES: -30000, DINING: 0},
                income={SALARY: 50000, OTHER_INCOME: 300},
            ),
            a_month_of_history(
                SEPTEMBER,
                spending={GROCERIES: 0, DINING: -36000},
                income={SALARY: 50000, OTHER_INCOME: 300},
            ),
            a_month_of_history(
                OCTOBER,
                spending={GROCERIES: -33000, DINING: 0},
                income={SALARY: 50000, OTHER_INCOME: 300},
            ),
        ),
        occurrences=(),
        horizon=the_horizon(),
    )

    december = in_the_month(projections, DECEMBER)
    assert december.spending == sum_money(one.amount for one in december.categories)
    assert december.income == sum_money(one.amount for one in december.income_categories)
    assert december.spending == Money.from_minor(-33000)
    assert december.income == Money.from_minor(50300)


def test_FCT_R22_two_reads_of_one_history_are_identical_in_every_part() -> None:
    """`FCT-R22`, `FCT-R04`: the same stored data and the same clock, the same answer.

    The records are frozen and comparable, so two reads are equal as values and the periods and the
    categories come in the same order twice (`CAT-R11`'s own order, read once).
    """
    history = (
        a_month_of_history(AUGUST, spending={GROCERIES: -30000}, income={SALARY: 50000}),
        a_month_of_history(SEPTEMBER, spending={GROCERIES: -36000}, income={SALARY: 50000}),
        a_month_of_history(OCTOBER, spending={GROCERIES: -33000}, income={SALARY: 50000}),
    )

    first = the_projections(history=history, occurrences=(), horizon=the_horizon())
    second = the_projections(history=history, occurrences=(), horizon=the_horizon())

    assert first == second
    assert [one.month for one in first] == [one.month for one in second]
    assert [one.name for one in first[1].categories] == [one.name for one in second[1].categories]


def test_FCT_R23_a_months_amount_is_its_days_and_the_leftover_is_the_last_ones() -> None:
    """`FCT-R23`: whole minor units, spread over the days, the leftover on the last day.

    -31000 over November's 30 days is 1033 a day and 1043 on the 30th, so the days that have gone
    and the days still to come come to exactly -31000 — which is what makes the month in progress
    and the whole month agree rather than nearly agree. A leap February is 29 parts of +34 and a
    last one of +48, and together they are +1000.
    """
    november = the_days_of_a_month(Money.from_minor(-31000), month=NOVEMBER)
    february = the_days_of_a_month(Money.from_minor(1000), month=YearMonth(2028, 2))

    assert len(november) == 30
    assert november[:29] == (Money.from_minor(-1033),) * 29
    assert november[-1] == Money.from_minor(-1043)
    assert sum_money(november) == Money.from_minor(-31000)
    assert sum_money(november[:14]) + sum_money(november[14:]) == Money.from_minor(-31000)
    assert len(february) == 29
    assert february[:28] == (Money.from_minor(34),) * 28
    assert february[-1] == Money.from_minor(48)
    assert sum_money(february) == Money.from_minor(1000)
