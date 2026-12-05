"""`INS-R17`, `DSH-R20`, `DSH-S11`: which of this month's categories are past the household's usual.

The dashboard's Categorized Spending panel draws *over its usual* against a row of its own
(`DSH-R10`, `DSH-R20`), and the fact behind that mark is this area's: `INS-R17` is the rule that
decides it and the categories area's month carries no baseline at all. So this is the read the
dashboard is handed, and it is this area's own use case over this area's own rule rather than a
second implementation of it — a row is grouped by `the_category_rows` and decided by
`the_above_usual_of`.

**The month is the one in progress, and that is the rule's reading.** `INS-R17` reads *this month
to the day* and the three complete months behind it the same way, so the day is taken from the clock
in the household's own zone exactly as `ReadTheSurvey` takes it, and the answer is about the month
that day falls in. No month crosses here: a caller with a month asks only when it is this one,
because the rule has nothing to say about a month already lived (`SPD-R22`).

**The rows are read in the viewer's own scope.** `DSH-R11` makes a panel show the accounts its
reader may read and say nothing about any other, so the rows are read with the member named and the
scope is `ACC-R09`'s rule, made where it lives — before any month is totalled. A baseline built from
an account the reader may not read would be a figure about money they cannot see, and a mark made
from it would name the category that money was spent in (`SPD-R12`).
"""

from __future__ import annotations

from spendle.insights.application.ports import (
    SiftedTransactionsReader,
    TheCategoriesOfTheHousehold,
    TheHouseholdOfTheRun,
)
from spendle.insights.application.survey import MONTHS_OF_BASELINE, the_category_rows
from spendle.insights.domain.rules.category_above_usual import the_above_usual_of
from spendle.shared.domain.above_usual import AboveItsUsual
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.timezone import YearMonth, to_local
from spendle.shared.domain.viewer import Viewer


class ReadTheCategoriesAboveTheirUsual:
    """`INS-R17`, `DSH-R20`: this month's categories past the household's own usual, one each."""

    def __init__(
        self,
        *,
        household: TheHouseholdOfTheRun,
        transactions: SiftedTransactionsReader,
        categories: TheCategoriesOfTheHousehold,
        clock: Clock,
    ) -> None:
        self._household = household
        self._transactions = transactions
        self._categories = categories
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> tuple[AboveItsUsual, ...]:
        """`INS-R17`: every category of this month past the usual, in the household's own order.

        An instance still to be set up has no household and so nothing to read, which is the state
        `IDN-R10` answers with setup rather than with findings (`INS-R07`'s own reading of the
        survey). The spans are this area's: the month in progress from its first day to the day of
        the read, and the three complete months before it read the same way, each capped at its own
        length by `the_category_rows`.
        """
        found = await self._household.the_one()
        if found is None:
            return ()
        household_id, zone = found
        read_on = to_local(self._clock.now(), zone).date()
        months = [YearMonth.from_date(read_on)]
        for _ in range(MONTHS_OF_BASELINE):
            months.insert(0, months[0].previous())
        rows = await self._transactions(
            household_id=household_id,
            since=months[0].first_day(),
            until=read_on,
            member_id=viewer.member_id,
        )
        named_by = await self._categories.all_of_household(household_id=household_id)
        answered: list[AboveItsUsual] = []
        for row in the_category_rows(
            rows=rows, named_by=dict(named_by), months=months[:-1], read_on=read_on
        ):
            held = the_above_usual_of(row=row)
            if held is not None:
                answered.append(
                    AboveItsUsual(
                        category_id=row.category_id,
                        usual=held.usual.amount,
                        excess=held.excess.amount,
                        in_whole_percent=held.percent,
                    )
                )
        return tuple(answered)
