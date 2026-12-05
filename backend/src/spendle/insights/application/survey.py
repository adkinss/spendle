"""The one read of a run: the household's rows, gathered into a `Survey`: `INS-R07`, `INS-R21`.

`INS-R07` has the engine compute every rule over the household's stored data, read once for the
whole run, and this is that read. It asks the crossings the area declares (there is no table of this
area's that a rule reads), works out the spans `INS-R17`'s baselines, `INS-R19`'s sixty days and
`INS-R20`'s ninety are counted in, and turns the records that come back into the survey's own — the
records a rule then reads, in the shapes `spendle.insights.domain.survey` names.

**The day is the household's own, and the spans are counted from it.** `SPD-R05` makes the run's
instant a day where the household is, so `read_on` is `to_local(clock.now(), zone).date()`; the
survey carries it (`Survey.read_on`) because the two rules that need a "now" take it from their
rows, and `INS-R10` has a rule refuse rather than guess when it is missing.

**One reading, one span.** Everything the survey needs of the transactions is inside two days: the
three complete months behind the read day, from the first of the oldest of them, and the ninety days
`INS-R20` reads, which never reach further back than that first (three months are ninety-odd days at
most). So the accounts crossing is asked once, and the survey's own months are cut out of what came
back — a month is read from its 1st to the same day of the month as the read day, capped at that
month's own length, because February has no 30th (`INS-R17`).

**What is dropped here, and why.** A row that carries no category, or one naming a category this
household does not hold, is money no finding can name and is not a row of any category; and a row of
`INS-R21`'s excluded kinds never arrives at all, because the area that owns the column leaves it out
before it crosses (`spendle.insights.application.ports`). Nothing in this file decides an exclusion.
"""

from __future__ import annotations

from datetime import date, timedelta

from spendle.insights.application.ports import (
    BillsReader,
    Database,
    SiftedTransactionsReader,
    TheCategoriesOfTheHousehold,
    TheHouseholdOfTheRun,
)
from spendle.insights.domain.rules.bank_fees import THE_WINDOW_IN_DAYS
from spendle.insights.domain.survey import (
    BillRow,
    CandidateRow,
    CategoryRow,
    FeeRow,
    MonthOfSpending,
    PaymentRow,
    RecordedPrice,
    SpendingRow,
    Survey,
    WindowOfPayments,
)
from spendle.shared.domain.billing import (
    BillAsRead,
    BillsAsRead,
    CandidateAsRead,
    DueDateAsRead,
    PaymentAsRead,
    PriceAsRecorded,
    SpendingAsRead,
)
from spendle.shared.domain.categorisation import SiftedTransaction
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.timezone import YearMonth, to_local

#: `INS-R17`: how many complete months behind the read day a baseline is averaged over.
MONTHS_OF_BASELINE = 3
#: `CAT-R03`, `INS-R20`: the name setup gives the fees category, which is how the rule finds it.
THE_FEES_NAME = "Fees"


class ReadTheSurvey:
    """`INS-R07`: the household's rows, read once, as the survey every rule of the run reads.

    Every crossing is a constructor argument rather than an attribute found later, because what this
    read is made of is exactly what `spendle.insights.application.ports` declares and the
    composition root hands in. The database is this area's own and is used for the one thing that is
    a *lookup* rather than a reading: the category setup recorded as "Fees" (`CAT-R37`), read in a
    transaction of this area's (`SPD-R26`) so a run asks for it in the same reading it asks for
    everything else.
    """

    def __init__(
        self,
        *,
        household: TheHouseholdOfTheRun,
        bills: BillsReader,
        transactions: SiftedTransactionsReader,
        categories: TheCategoriesOfTheHousehold,
        database: Database,
        clock: Clock,
    ) -> None:
        self._household = household
        self._bills = bills
        self._transactions = transactions
        self._categories = categories
        self._database = database
        self._clock = clock

    async def __call__(self) -> Survey | None:
        """`INS-R07`, `INS-R10`: the survey of the household a run is for, or nothing to run on.

        An instance still to be set up has no household (`IDN-R01`) and so nothing to read, which is
        the state `IDN-R10` has the application answer with setup rather than with findings.
        """
        found = await self._household.the_one()
        if found is None:
            return None
        household_id, zone = found
        read_on = to_local(self._clock.now(), zone).date()
        month = YearMonth.from_date(read_on)
        months = [month]
        for _ in range(MONTHS_OF_BASELINE):
            months.insert(0, months[0].previous())
        bills = await self._bills.all_for_the_insights(household_id=household_id, zone=zone)
        rows = await self._transactions(
            household_id=household_id,
            since=min(months[0].first_day(), read_on - timedelta(days=THE_WINDOW_IN_DAYS)),
            until=read_on,
        )
        named_by = await self._categories.all_of_household(household_id=household_id)
        return Survey(
            bills=tuple(_the_bill(one) for one in bills.bills),
            prices=tuple(_the_price(one) for one in bills.prices),
            payments=_the_payments(bills),
            categories=the_category_rows(
                rows=rows, named_by=dict(named_by), months=months[:-1], read_on=read_on
            ),
            windows=tuple(_the_window(one) for one in bills.due_dates),
            candidates=tuple(_the_candidate(one) for one in bills.candidates),
            fees=await self._the_fees(household_id=household_id, rows=rows),
            read_on=read_on,
        )

    async def _the_fees(self, *, household_id: str, rows: list[SiftedTransaction]) -> FeeRow | None:
        """`INS-R20`, `CAT-R37`: the fees category and its own rows, or nothing where there is none.

        The category is found by the name setup recorded (`CAT-R37`), which is what keeps the rule
        working after a rename, and the name it has now is what a sentence calls it. A household
        that has deleted it has no row here at all, which is the silence `INS-R20` asks for.

        The rows are the whole span's rows of that category rather than only the last ninety days:
        `INS-R20`'s window is the *rule's* arithmetic, and `spendle.insights.domain.rules.bank_fees`
        keeps the ones inside it, so the number is written in one place.
        """
        async with self._database.repositories() as repositories:
            found = await repositories.fees_categories.find_by_default_name(
                THE_FEES_NAME, household_id=household_id
            )
        if found is None:
            return None
        category_id, label = found
        held = [
            spending
            for one in rows
            for named, spending in _the_spending_rows(one)
            if named == category_id
        ]
        return FeeRow(
            category_id=category_id, label=label, transactions=tuple(sorted(held, key=_the_order))
        )


def _the_bill(one: BillAsRead) -> BillRow:
    """`INS-R07`: one `BIL-R10` bill, as the survey's own record of it."""
    return BillRow(
        bill_id=one.bill_id,
        label=one.label,
        expected_amount_minor=one.expected_amount_minor,
        is_confirmed=one.is_confirmed,
        times_a_year=one.times_a_year,
        category_id=one.category_id,
        is_a_subscription=one.is_a_subscription,
    )


def _the_price(one: PriceAsRecorded) -> RecordedPrice:
    """`INS-R15`: one `BIL-R34` entry of a bill's history, as the survey's own record of it."""
    return RecordedPrice(
        bill_id=one.bill_id,
        previous_amount_minor=one.previous_amount_minor,
        new_amount_minor=one.new_amount_minor,
        changed_on=one.changed_on,
        transaction_id=one.transaction_id,
        is_accepted=one.is_accepted,
        merchant=one.merchant,
    )


def _the_payment(bill_id: str, one: PaymentAsRead) -> PaymentRow:
    """`INS-R15`, `INS-R18`: one payment of a bill, with the bill it paid named on it."""
    return PaymentRow(
        bill_id=bill_id,
        transaction_id=one.transaction_id,
        amount_minor=one.amount_minor,
        posted_date=one.posted_date,
        merchant=one.merchant,
    )


def _the_payments(bills: BillsAsRead) -> tuple[PaymentRow, ...]:
    """`INS-R15`: every payment of every bill, each occurrence of a bill counted once.

    The payments arrive attached to the due dates they fell inside (`BIL-R18`), and a bill's own
    windows can overlap, so the same row can be attached to two of them. `INS-R15` counts
    *occurrences seen*, so a payment of a bill is one here however many of its dates hold it.
    """
    seen: dict[tuple[str, str], PaymentRow] = {}
    for due in bills.due_dates:
        for one in due.payments:
            seen.setdefault((due.bill_id, one.transaction_id), _the_payment(due.bill_id, one))
    return tuple(seen.values())


def _the_window(one: DueDateAsRead) -> WindowOfPayments:
    """`INS-R18`: one due date, its window and the payments that fell inside it."""
    return WindowOfPayments(
        bill_id=one.bill_id,
        label=one.label,
        due_date=one.due_date,
        starts_on=one.starts_on,
        ends_on=one.ends_on,
        payments=tuple(_the_payment(one.bill_id, each) for each in one.payments),
    )


def _the_candidate(one: CandidateAsRead) -> CandidateRow:
    """`INS-R19`: one proposal detection left, with the rows of its group."""
    return CandidateRow(
        candidate_id=one.candidate_id,
        label=one.label,
        amount_minor=one.amount_minor,
        times_a_year=one.times_a_year,
        detected_on=one.detected_on,
        is_confirmed=one.is_confirmed,
        transactions=tuple(_the_spending(each) for each in one.transactions),
    )


def _the_spending(one: SpendingAsRead) -> SpendingRow:
    """`INS-R19`: one row of a candidate's group, as the survey's own record of it."""
    return SpendingRow(
        transaction_id=one.transaction_id,
        label=one.label,
        posted_date=one.posted_date,
        amount_minor=one.amount_minor,
    )


def _the_order(one: SpendingRow) -> tuple[date, str]:
    """`INS-R08`, `SPD-R36`: the day and then the id, so one set of rows answers one sentence."""
    return (one.posted_date, one.transaction_id)


def _the_spending_rows(one: SiftedTransaction) -> tuple[tuple[str, SpendingRow], ...]:
    """`CAT-R33`, `CAT-R29`: what a row counts to — its own category, or one row per part.

    A row carries a category by id (`CAT-R33`) or, where a member split it, carries none and names
    its categories in its parts (`CAT-R29`, `ACC-R33`). A row with neither is money nothing here can
    name, so it is not a row of any category at all.
    """
    if one.parts:
        return tuple(
            (
                part.category_id,
                SpendingRow(
                    transaction_id=one.transaction_id,
                    label=one.description,
                    posted_date=one.posted_date,
                    amount_minor=part.amount_minor,
                ),
            )
            for part in one.parts
        )
    if one.category_id is None:
        return ()
    return (
        (
            one.category_id,
            SpendingRow(
                transaction_id=one.transaction_id,
                label=one.description,
                posted_date=one.posted_date,
                amount_minor=one.amount_minor,
            ),
        ),
    )


def the_category_rows(
    *,
    rows: list[SiftedTransaction],
    named_by: dict[str, str],
    months: list[YearMonth],
    read_on: date,
) -> tuple[CategoryRow, ...]:
    """`INS-R17`: the household's categories that have rows, in the household's own order.

    A category the read found no row for is not a row of the survey: `INS-R17` is about a category
    whose month is above its usual, and there is nothing to measure where nothing was spent. A
    category with rows only in its baselines is a row all the same — the rule drops it, because a
    month with no spending is not above anything.

    Public because a second read of this area needs the same grouping rather than its own: the
    dashboard's panel is served by `spendle.insights.application.above_usual`, which reads the same
    rows over the same spans and must see the same rows `INS-R17` would (`DSH-R10`, `DSH-R20`).
    """
    grouped: dict[str, list[SpendingRow]] = {one: [] for one in named_by}
    for row in rows:
        for named, spending in _the_spending_rows(row):
            if named in grouped:
                grouped[named].append(spending)
    answered = []
    for category_id, label in named_by.items():
        held = grouped[category_id]
        if not held:
            continue
        answered.append(
            CategoryRow(
                category_id=category_id,
                label=label,
                transactions=_the_month(held, month=YearMonth.from_date(read_on), read_on=read_on),
                baseline_months=tuple(
                    MonthOfSpending(
                        month=one,
                        amount_minor=_the_total(_the_month(held, month=one, read_on=read_on)),
                    )
                    for one in months
                ),
            )
        )
    return tuple(answered)


def _the_month(
    rows: list[SpendingRow], *, month: YearMonth, read_on: date
) -> tuple[SpendingRow, ...]:
    """`INS-R17`: one month of a category's rows, its 1st up to the read day's own day of it.

    The end is capped at the month's own length, so a February baseline is read to its 28th or 29th
    rather than to a day it does not have; a month with no rows inside is nought rather than absent,
    which is what the caller's total makes of it.
    """
    last = min(read_on.day, month.days_in_month)
    inside = [
        one
        for one in rows
        if month.first_day() <= one.posted_date <= date(month.year, month.month, last)
    ]
    return tuple(sorted(inside, key=_the_order))


def _the_total(rows: tuple[SpendingRow, ...]) -> int:
    """`INS-R17`, `SPD-R01`: what a month's rows come to, signed as every amount is."""
    return sum(one.amount_minor for one in rows)
