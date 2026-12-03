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

**A count of nothing is said rather than drawn.** With no history to average, the statement says so
(`FCT-R18`), because "0 months" is not a fact a reader can act on; no bills counted is said as "no
bills" for the same reason.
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
        """`FCT-R28`: the rule's own sentence, built from these figures rather than beside them."""
        counted = f"{_a_count(self.bills_counted, 'bill')} ({self.committed_total.format()})"
        months = self.months_averaged
        if not months:
            return f"{counted}. There is no history yet to project variable spending from."
        return (
            f"{counted} plus your {len(months)}-month average of variable spending across "
            f"{_a_count(self.categories_counted, 'category', plural='categories')} "
            f"({self.projected_total.format()}), "
            f"from the {_a_count(len(months), 'month')} {the_months_in_words(months)}. "
            f"Income is projected from the same {_a_count(len(months), 'month')}."
        )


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
    """`FCT-R28`: a count as the sentence reads, with no plural of nought and none of one.

    A noun whose plural is not its singular plus an `s` is passed its own, because the sentence is
    read by a member: `categories` and not `categorys`. One of a thing takes the singular, and none
    of it reads as `no ...` rather than as a nought, which a reader would have to work out.
    """
    many = f"{noun}s" if plural is None else plural
    if count == 0:
        return f"no {many}"
    return f"{count} {noun if count == 1 else many}"
