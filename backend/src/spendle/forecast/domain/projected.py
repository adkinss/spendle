"""What a period projects: `FCT-R15` to `FCT-R23`.

A projection is the household's own history read forward. Section 3.4 of the spec is every rule
about that, and this module is the arithmetic and the four decisions it takes:

- **A category is modelled from its own months** (`FCT-R15`): the average of its monthly spending
  over the complete months behind the horizon, less the average monthly committed amount of the same
  category over those same months — so a bill already counted as committed is never counted twice,
  and a bill the household has been paying for comes out of the spending it is already inside.
- **The months are the ones the household has** (`FCT-R18`): a month nothing was counted in is not a
  month of history and is not averaged in, and with no history at all every figure is nought, which
  the answer says rather than leaving a reader to infer it from a row of noughts.
- **A period is scaled by the days it has left** (`FCT-R16`) — the month in progress and no other,
  because a month that has not begun has all of its days to come.
- **A projection never crosses to the other side of the month** (`FCT-R17`): a spending category
  never projects a positive amount and an income category never projects a negative one, so a
  subtraction that leaves nothing projects zero.

**Two roundings, both decided here rather than left to the machine.** An average is rounded half
away from zero, the project's own rule for an amount that has to land on a whole number of minor
units (`SPD-R02`, `ACC-R42`). Scaling is not a rounding at all: `FCT-R23` spreads a month's amount
over its days, one whole number of minor units each, with the leftover going to the last day — so
the days behind and the days to come always come to exactly the month they are part of (`SPD-R01`).

**Every figure is a sum of the figures it was built from.** A period's projected spending is the sum
of its categories' amounts and its income the sum of the income categories' — added as integers and
never re-rounded (`FCT-R21`), so a total can be taken apart and put back together with no minor unit
lost on the way.

**A date is taken out of the month it falls in, not the month `FCT-R11` moves it to.** The overdue
rule is about a period of the horizon, where a bill that has gone by must not vanish from the
picture; this is a subtraction from what a month behind the horizon cost, and a date that fell due
in August is part of August whether or not anybody has paid it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.forecast.domain.figures import Kind
from spendle.forecast.domain.horizon import Horizon, Period
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import CategoryAmount, MonthCategories

#: `FCT-R15`: how many complete months a projection is modelled from.
MONTHS_A_PROJECTION_IS_MODELLED_FROM = 3


@dataclass(frozen=True)
class CategoryProjection:
    """`FCT-R15` to `FCT-R17`: one category's modelled amount, and the parts it was worked out from.

    `average` is the months' average spending in that category and `committed` the months' average
    committed amount of it, and `amount` is what is left of the two — kept on the category's own
    side (`FCT-R17`) and scaled for the days the period has left (`FCT-R16`). All three are carried
    because `FCT-R21` asks for a total that can be taken apart, and because the three are the
    columns the approved `projected.html` draws.

    `amount` is a whole period's worth only for a month that has not begun; for the month in
    progress it is the days that remain, so the three do not always add up and are not meant to.
    """

    category_id: str
    name: str
    average: Money
    committed: Money
    amount: Money


@dataclass(frozen=True)
class ProjectedAmount:
    """`FCT-R15` to `FCT-R21`: one period of the horizon, modelled from the household's own history.

    Both sides of the month are here — `spending`, the sum of the categories' amounts, and `income`,
    the sum of the income categories' (`FCT-R19`, `FCT-R21`) — with the per-category figures each
    was built from, so either can be taken apart. Every category of the set is carried, nought and
    all, because a reader that has to supply a missing nought is a reader that can disagree with the
    total (`CAT-R29`).

    `months_used` is what `FCT-R20` asks the answer to name, oldest first; it is empty exactly when
    the household has no history to work from at all, which is `has_no_history_to_work_from`.

    The three kinds are never added together silently (`SPD-R22`), so `kind` names what every figure
    here is: money modelled from history, rather than money that has moved (`FCT-R06`) or money a
    bill commits (`FCT-R08`).
    """

    month: YearMonth
    months_used: tuple[YearMonth, ...]
    spending: Money
    income: Money
    categories: tuple[CategoryProjection, ...]
    income_categories: tuple[CategoryProjection, ...]

    @property
    def kind(self) -> Kind:
        """`FCT-R20`: the money modelled from the household's own history, named as what it is."""
        return Kind.PROJECTED

    @property
    def has_no_history_to_work_from(self) -> bool:
        """`FCT-R18`: whether there was a single month of history to model anything from."""
        return not self.months_used


def the_months_a_projection_is_modelled_from(horizon: Horizon) -> tuple[YearMonth, ...]:
    """`FCT-R15`: the complete months behind the horizon, oldest first.

    `FCT-R05` keeps a past month out of a forecast and `FCT-R16` treats the month in progress
    differently from the rest, so the months a projection looks at are the three complete ones just
    behind the horizon's first: August, September and October for a horizon that starts in November.
    """
    months: list[YearMonth] = []
    month = horizon.reference_month
    for _ in range(MONTHS_A_PROJECTION_IS_MODELLED_FROM):
        month = month.previous()
        months.append(month)
    return tuple(reversed(months))


def spread_over_the_days(amount: Money, *, days: int) -> tuple[Money, ...]:
    """`FCT-R23`: an amount as so many days, one whole number of minor units each.

    Each day carries the same amount, and the minor units left over go to the last day — so the days
    of a span always sum to exactly the amount they are a span of, and part of it can be added up
    without a minor unit appearing or disappearing (`SPD-R01`). The division is of the amount's
    magnitude, so a month of spending and a month of income are read the same way round, and the
    sign of every part is the amount's own (`SPD-R03`). A span with no days in it carries nothing,
    which is what a month whose days have all gone comes to (`FCT-R16`).

    It is a count of days rather than a month because two rules need it: `FCT-R16` spreads a month
    over its own days, and `FCT-R34` spreads the month in progress over the days it has *left*, one
    figure a day (`spendle.forecast.domain.cashflow`). One arithmetic read twice is how two figures
    come to disagree about a day.
    """
    if days <= 0:
        return ()
    whole, leftover = divmod(abs(amount.minor_units), days)
    each = Money.from_minor(whole)
    last = Money.from_minor(whole + leftover)
    if amount.is_negative:
        each, last = -each, -last
    return (each,) * (days - 1) + (last,)


def the_days_of_a_month(amount: Money, *, month: YearMonth) -> tuple[Money, ...]:
    """`FCT-R23`: a month's amount as its days, one whole number of minor units each.

    The month's own length decides how many parts there are, so a leap February and a January are
    read the same way round and neither is special (`SPD-R01`).
    """
    return spread_over_the_days(amount, days=month.days_in_month)


def the_share_that_remains(amount: Money, *, period: Period) -> Money:
    """`FCT-R16`, `FCT-R23`: the share of a month the days still to come carry.

    A month that has not begun carries all of it and the month in progress carries the days it has
    left — summed from the month's own days (`the_days_of_a_month`), so what has gone and what is to
    come add up to exactly the month between them. A month with none of its days left carries
    nothing at all.
    """
    days = the_days_of_a_month(amount, month=period.month)
    return sum_money(days[period.days_elapsed :])


def kept_on_its_own_side(amount: Money, *, is_income: bool) -> Money:
    """`FCT-R17`: a subtraction that leaves nothing, or less than nothing, projects zero.

    A spending category's figure is negative and an income category's is positive (`SPD-R03`,
    `CAT-R31`), so a difference that comes out the other way round means the committed amount was
    more than the average and there is nothing left to project. Zero is the answer rather than a
    figure carrying the wrong sign into a total (`SPD-R21`).
    """
    wrong_way_round = amount.is_negative if is_income else not amount.is_negative
    return Money.from_minor(0) if wrong_way_round else amount


def the_projections(
    *,
    history: Sequence[MonthCategories],
    occurrences: Sequence[CommittedOccurrence],
    horizon: Horizon,
) -> tuple[ProjectedAmount, ...]:
    """`FCT-R15` to `FCT-R21`: what each period projects, and the figures every one was built from.

    `history` is one record per month `the_months_a_projection_is_modelled_from` names, in that
    order, and only the months something was counted in are months of history (`FCT-R18`) — so the
    average is over the months the household has rather than over months of noughts.
    `occurrences` is everything the household's bills expected, and what is taken out of a
    category's average is the dates of those same months that name that category (`FCT-R15`).

    One record per period, in the horizon's own order (`FCT-R01`), each carrying every category of
    the household's set. The set comes from the first month of history, because the set is the
    household's own and every month is answered for as it stands, nought and all (`CAT-R29`,
    `CAT-R11`).
    """
    months_used = tuple(one.month for one in history if one.counted > 0)
    the_set = history[0]
    projected: list[ProjectedAmount] = []
    for period in horizon.periods:
        spending = _the_projections_of_a_side(
            categories=the_set.spending,
            history=history,
            occurrences=occurrences,
            months_used=months_used,
            period=period,
            is_income=False,
        )
        income = _the_projections_of_a_side(
            categories=the_set.income,
            history=history,
            occurrences=occurrences,
            months_used=months_used,
            period=period,
            is_income=True,
        )
        projected.append(
            ProjectedAmount(
                month=period.month,
                months_used=months_used,
                spending=sum_money(one.amount for one in spending),
                income=sum_money(one.amount for one in income),
                categories=spending,
                income_categories=income,
            )
        )
    return tuple(projected)


def _the_projections_of_a_side(
    *,
    categories: Sequence[CategoryAmount],
    history: Sequence[MonthCategories],
    occurrences: Sequence[CommittedOccurrence],
    months_used: tuple[YearMonth, ...],
    period: Period,
    is_income: bool,
) -> tuple[CategoryProjection, ...]:
    """`FCT-R19`: one side of the month, category by category, by exactly the same arithmetic.

    The two sides are one loop rather than two, which is what `FCT-R19` means by "computed the same
    way": a projection of income cannot drift from a projection of spending, because there is one
    arithmetic and the side decides only which list of categories it is run over and which way round
    `FCT-R17` reads a difference.
    """
    return tuple(
        _the_projection_of(
            one,
            history=history,
            occurrences=occurrences,
            months_used=months_used,
            period=period,
            is_income=is_income,
        )
        for one in categories
    )


def _the_projection_of(
    category: CategoryAmount,
    *,
    history: Sequence[MonthCategories],
    occurrences: Sequence[CommittedOccurrence],
    months_used: tuple[YearMonth, ...],
    period: Period,
    is_income: bool,
) -> CategoryProjection:
    """`FCT-R15` to `FCT-R17`: one category's figure for one period, and the two parts behind it."""
    average = _the_average_over(
        [
            _the_figure_of(month, category.category_id, is_income=is_income)
            for month in history
            if month.month in months_used
        ],
        months=len(months_used),
    )
    committed = _the_average_over(
        [
            one.amount
            for one in occurrences
            if one.category_id == category.category_id
            and YearMonth.from_date(one.due_date) in months_used
        ],
        months=len(months_used),
    )
    return CategoryProjection(
        category_id=category.category_id,
        name=category.name,
        average=average,
        committed=committed,
        amount=the_share_that_remains(
            kept_on_its_own_side(average - committed, is_income=is_income), period=period
        ),
    )


def _the_figure_of(month: MonthCategories, category_id: str, *, is_income: bool) -> Money:
    """One category's figure for one month, or nought when that month does not hold it at all.

    A month that holds nothing of a category is a nought rather than a month that is missing: the
    household has the category and spent nothing in it, which is a different fact from having no
    history, and `FCT-R18` tells the two apart by what a month counted rather than by an absence
    here.
    """
    held = month.income if is_income else month.spending
    for one in held:
        if one.category_id == category_id:
            return one.amount
    return Money.from_minor(0)


def _the_average_over(amounts: Sequence[Money], *, months: int) -> Money:
    """`FCT-R15`: a total over so many months, as a whole number of minor units (`SPD-R01`).

    The divisor is how many months the figures are spread over and never how many figures there are,
    which is `FCT-R15`'s whole point about the committed side: a quarterly bill that falls due once
    in three months is a third of a month's commitment, not a whole month's, and a month whose
    category holds nothing is a nought among the months rather than a month missing from the sum.

    Half a minor unit goes away from zero, which is the project's own rounding rule for an amount
    that has to land on a whole one (`SPD-R02`, `ACC-R42`). No months at all is nought, which is
    what a household with no history comes to.
    """
    if months == 0:
        return Money.from_minor(0)
    total = sum(one.minor_units for one in amounts)
    whole, leftover = divmod(abs(total), months)
    if leftover * 2 >= months:
        whole += 1
    return Money.from_minor(-whole if total < 0 else whole)
