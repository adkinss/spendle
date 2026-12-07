"""What a forecast says about itself: `FCT-R28` and `FCT-R29`.

`FCT-R28` asks every forecast to carry a statement in plain words naming the bills counted and the
months averaged, and `FCT-R29` asks it to be *generated from the figures it describes*, so the
sentence and the totals beside it can never drift apart. Both are why this module takes two records
rather than a household: the bills counted are the committed figure's own evidence, the months and
the categories are the projection's, and nothing here reads a row.

**The statement is about the month the forecast is read in.** The approved `basis.html` draws a
2,293.49 commitment beside a 1,100.00 average, and both are the period in progress's own figures:
the bills falling due in it, and the categories' monthly amounts. The months named are the ones the
projection was modelled from (`FCT-R15`), so a household with two of them says two.

**An empty part is a plain sentence, never a count of nothing** (the amendment of 2026-12-07). No
bill due is "No bills are due this month.", no history is said in so many words (`FCT-R18`), and
history with nothing else spent in it says that. "no bills" and "no categories" are what the rule
forbids.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.forecast.domain.committed import CommittedAmount
from spendle.forecast.domain.projected import ProjectedAmount, kept_on_its_own_side
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth

#: `FCT-R28`: the months as the sentence writes them. The screens render their own instants
#: (`SPD-R05`), so this is not a second rendering of a stored value: it is the wording of the prose
#: the rule asks for, and every month named is the projection's own figure.
MONTHS_IN_WORDS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass(frozen=True)
class BasisStatement:
    """`FCT-R28`, `FCT-R29`: what a forecast counted and averaged, and the figures it names."""

    bills_counted: int
    committed_total: Money
    months_averaged: tuple[YearMonth, ...]
    categories_counted: int
    projected_total: Money

    def as_words(self) -> str:
        """`FCT-R28`: the rule's own sentences, built from these figures rather than beside them.

        Each part is its own short sentence, and an empty part is said plainly rather than as a
        count of nothing: the approved wording of 2026-12-07.
        """
        return " ".join((self._the_bills(), *self._the_history()))

    def _the_bills(self) -> str:
        """`FCT-R28`: the bills due in the month and their total, or that none is due."""
        if self.bills_counted == 0:
            return "No bills are due this month."
        verb = "is" if self.bills_counted == 1 else "are"
        return (
            f"{_a_count(self.bills_counted, 'bill')} {verb} due this month "
            f"({self.committed_total.format()})."
        )

    def _the_history(self) -> tuple[str, ...]:
        """`FCT-R28`, `FCT-R18`, `FCT-R19`: what the other spending averages, and income with it."""
        months = self.months_averaged
        if not months:
            return (
                "There isn't a full month of history yet, so other spending and income can't be"
                " estimated.",
            )
        over = "over the last month" if len(months) == 1 else f"over the last {len(months)} months"
        named = f"{over} ({the_months_in_words(months)})"
        if self.categories_counted == 0:
            spending = f"Nothing else was spent {named}, so no other spending is estimated."
        else:
            spending = (
                f"Other spending averages {self.projected_total.format()} a month across "
                f"{_a_count(self.categories_counted, 'category', plural='categories')}, {named}."
            )
        return spending, "Income is estimated from the same months."


def the_basis_statement(
    *, committed: CommittedAmount, projected: ProjectedAmount
) -> BasisStatement:
    """`FCT-R28`, `FCT-R29`: the statement of one period of an answer, and nothing else.

    `committed` is the period in progress's own record and `projected` is the same period's, so the
    bills counted and their total are that period's committed figure and the dates behind it.

    The variable total is a *month's* worth rather than the period's scaled figure, which is what
    `FCT-R28`'s own example names — "your 3-month average of variable spending". So the categories'
    monthly amounts are summed here: the figures the record carries, before the days remaining are
    taken out (`FCT-R16`), on each category's own side (`FCT-R17`). A category that projects nothing
    is not one of the counted (`FCT-R17`), which is the difference between the eleven the approved
    `projected.html` draws and the twelve the household's set holds.
    """
    monthly = [
        kept_on_its_own_side(one.average - one.committed, is_income=False)
        for one in projected.categories
    ]
    counted = [one for one in monthly if not one.is_zero]
    return BasisStatement(
        bills_counted=len({one.bill_id for one in committed.occurrences}),
        committed_total=committed.amount,
        months_averaged=projected.months_used,
        categories_counted=len(counted),
        projected_total=sum_money(counted),
    )


def the_months_in_words(months: Sequence[YearMonth]) -> str:
    """`FCT-R28`: the months averaged, as a member writes them — across a year end included.

    One month is named, two are joined, and anything longer is a range, which is how the rule's own
    example reads ("from the 3 months August to October 2026"). The order is the projection's own,
    so a range's two ends are its first and its last months.
    """
    first, last = months[0], months[-1]
    if first == last:
        return f"{MONTHS_IN_WORDS[first.month - 1]} {first.year}"
    if len(months) == 2 and first.year == last.year:
        return (
            f"{MONTHS_IN_WORDS[first.month - 1]} and {MONTHS_IN_WORDS[last.month - 1]} {last.year}"
        )
    if first.year == last.year:
        return (
            f"{MONTHS_IN_WORDS[first.month - 1]} to {MONTHS_IN_WORDS[last.month - 1]} {last.year}"
        )
    return (
        f"{MONTHS_IN_WORDS[first.month - 1]} {first.year} to "
        f"{MONTHS_IN_WORDS[last.month - 1]} {last.year}"
    )


def _a_count(count: int, noun: str, *, plural: str | None = None) -> str:
    """`FCT-R28`: a count as the sentence reads, in the singular for one.

    A noun whose plural is not its singular plus an `s` is passed its own, because the sentence is
    read by a member: `categories` and not `categorys`. A count of nothing is never said: the
    sentences that would carry one say the empty part in words instead.
    """
    many = f"{noun}s" if plural is None else plural
    return f"{count} {noun if count == 1 else many}"
