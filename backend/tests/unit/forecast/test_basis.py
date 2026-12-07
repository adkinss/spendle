"""The statement a forecast carries about itself: `FCT-R28`, `FCT-R29`, `FCT-R17`, `FCT-R18`.

The rules are `spendle.forecast.domain.basis`, and this file drives them with figures rather than
with a database: what a statement says is a fact about the records it is generated from, so the
records are built here and the sentence is read off them.
`backend/tests/integration/forecast/test_basis.py` is the other half — the same statement generated
from a real household's own answer.

The household the figures describe is the approved `basis.html` one: four bills committing
1,968.49 in the month, eleven categories of variable spending whose three-month average comes to
2,160.00, and a twelfth category whose whole average is a bill and which therefore projects nothing.
"""

from __future__ import annotations

from datetime import date

from spendle.forecast.domain.basis import (
    BasisStatement,
    the_basis_statement,
    the_months_in_words,
)
from spendle.forecast.domain.committed import CommittedAmount
from spendle.forecast.domain.projected import CategoryProjection, ProjectedAmount
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth

AUGUST = YearMonth(2026, 8)
SEPTEMBER = YearMonth(2026, 9)
OCTOBER = YearMonth(2026, 10)
NOVEMBER = YearMonth(2026, 11)
DECEMBER = YearMonth(2026, 12)
THE_MONTHS = (AUGUST, SEPTEMBER, OCTOBER)


def money(minor: int) -> Money:
    """One amount, in the minor units every figure in this file is written in (`SPD-R01`)."""
    return Money.from_minor(minor)


def a_bill(*, amount_minor: int, due_day: int, description: str = "RENT") -> CommittedOccurrence:
    """One date a bill commits in November, which is what a statement counts by (`FCT-R13`)."""
    return CommittedOccurrence(
        bill_id=f"bill-{description}",
        description=description,
        category_id="cat-1",
        occurrence_id=f"occ-{description}-{due_day}",
        due_date=date(2026, 11, due_day),
        amount=money(amount_minor),
    )


def the_four_bills() -> tuple[CommittedOccurrence, ...]:
    """Four bills committing 1,968.49 in the month, as the approved `basis.html` draws them."""
    return (
        a_bill(amount_minor=-160000, due_day=1, description="RENT"),
        a_bill(amount_minor=-24000, due_day=5, description="INSURANCE"),
        a_bill(amount_minor=-9599, due_day=15, description="SUBSCRIPTIONS"),
        a_bill(amount_minor=-3250, due_day=25, description="WATER"),
    )


def a_category(
    name: str,
    *,
    average_minor: int,
    committed_minor: int = 0,
    category_id: str | None = None,
) -> CategoryProjection:
    """One category's monthly figure, and the two parts it was worked out from (`FCT-R15`)."""
    return CategoryProjection(
        category_id=category_id or f"cat-{name.lower()}",
        name=name,
        average=money(average_minor),
        committed=money(committed_minor),
        amount=money(average_minor - committed_minor),
    )


def the_eleven_categories() -> tuple[CategoryProjection, ...]:
    """Eleven categories whose monthly amounts come to 2,160.00, and one that comes to nothing.

    The twelfth is `FCT-R17`'s case: its whole average is the bill that sits on it, so the
    subtraction leaves nothing and it is not one of the categories the statement counts.
    """
    return (
        a_category("Groceries", average_minor=-62000),
        a_category("Subscriptions", average_minor=-9599, committed_minor=-1599),
        a_category("Utilities", average_minor=-20950, committed_minor=-6450),
        a_category("Transport", average_minor=-21000),
        a_category("Dining", average_minor=-9500),
        a_category("Health", average_minor=-13000),
        a_category("Insurance", average_minor=-24000),
        a_category("Rent", average_minor=-16000),
        a_category("Water", average_minor=-7500),
        a_category("Internet", average_minor=-30500),
        a_category("Phone", average_minor=-10000),
        a_category("Housing", average_minor=-6450, committed_minor=-6450),
    )


def the_figures(
    *,
    occurrences: tuple[CommittedOccurrence, ...] | None = None,
    categories: tuple[CategoryProjection, ...] | None = None,
    months: tuple[YearMonth, ...] = THE_MONTHS,
) -> tuple[CommittedAmount, ProjectedAmount]:
    """The two records a statement is generated from (`FCT-R28`, `FCT-R29`)."""
    counted = occurrences if occurrences is not None else the_four_bills()
    held = categories if categories is not None else the_eleven_categories()
    committed = CommittedAmount(
        month=NOVEMBER,
        amount=money(sum(one.amount.minor_units for one in counted)),
        occurrences=counted,
    )
    projected = ProjectedAmount(
        month=NOVEMBER,
        months_used=months,
        spending=money(sum(one.amount.minor_units for one in held)),
        income=money(0),
        categories=held,
        income_categories=(),
    )
    return committed, projected


def the_statement(
    *,
    occurrences: tuple[CommittedOccurrence, ...] | None = None,
    categories: tuple[CategoryProjection, ...] | None = None,
    months: tuple[YearMonth, ...] = THE_MONTHS,
) -> BasisStatement:
    """`FCT-R28`: the statement, generated from those figures and nothing else."""
    committed, projected = the_figures(
        occurrences=occurrences, categories=categories, months=months
    )
    return the_basis_statement(committed=committed, projected=projected)


def test_FCT_R28_the_statement_names_the_bills_counted_and_the_months_averaged() -> None:
    """`FCT-R28`: four bills, their total, the three months, the eleven categories and their total.

    Every one of the five facts the rule names is carried as a figure of its own and as words in
    the sentence, because a statement is read by a member rather than by a program: the counts, the
    two totals and the months are what "naming the bills counted and the months averaged" comes to.
    """
    statement = the_statement()

    assert statement.bills_counted == 4
    assert statement.committed_total == money(-196849)
    assert statement.months_averaged == THE_MONTHS
    assert statement.categories_counted == 11
    assert statement.projected_total == money(-216000)

    words = statement.as_words()
    assert "4 bills" in words
    assert "$1,968.49" in words
    assert "over the last 3 months" in words
    assert "11 categories" in words
    assert "$2,160.00" in words
    assert "August to October 2026" in words


def test_FCT_R29_the_statement_is_generated_from_the_figures_it_describes() -> None:
    """`FCT-R29`: a figure that moves moves the sentence with it, and no amount is made up.

    The same figures are stated twice with one bill and one category changed between them, and every
    amount in the second statement is the second answer's own figure. A sentence written beside a
    total rather than from it is exactly what the rule exists to prevent.
    """
    changed = (*the_four_bills(), a_bill(amount_minor=-5000, due_day=28, description="GYM"))
    fewer = the_eleven_categories()[:-2]

    first = the_statement()
    second = the_statement(occurrences=changed, categories=fewer)

    assert second.bills_counted == 5
    assert second.committed_total == money(-201849)
    assert second.categories_counted == 10
    assert second.projected_total == money(sum(one.amount.minor_units for one in fewer))
    assert "5 bills" in second.as_words()
    assert "$2,018.49" in second.as_words()
    assert "10 categories" in second.as_words()
    assert first.as_words() != second.as_words()


def test_FCT_R17_a_category_with_nothing_to_project_is_not_one_of_the_counted() -> None:
    """`FCT-R17`, `FCT-R29`: the twelfth category is carried and projects nothing, so uncounted.

    A category whose whole average is the bill that sits on it is a nought in the answer rather than
    an absence — the answer carries every category of the set — and the statement counts the
    categories with something to project, which is the eleven the approved `projected.html` draws.
    """
    statement = the_statement()
    committed, projected = the_figures()

    assert len(projected.categories) == 12
    assert [one.name for one in projected.categories if one.amount.is_zero] == ["Housing"]
    assert statement.categories_counted == 11
    assert statement.projected_total.minor_units == sum(
        one.amount.minor_units for one in projected.categories if not one.amount.is_zero
    )
    assert statement.committed_total == committed.amount


def test_FCT_R18_a_statement_with_no_history_says_there_is_none() -> None:
    """`FCT-R18`: with no months to average, the statement says so rather than naming none.

    The bills are still counted — they are committed money whatever the history is — and the part
    that could not be modelled is stated in words instead of being drawn as a nought. A household
    with no history has nought averages rather than no categories, which is why the figures here are
    noughts: the categories are carried (`CAT-R29`) and there is nothing to project in them.
    """
    nothing = tuple(
        a_category(one.name, average_minor=0, committed_minor=0, category_id=one.category_id)
        for one in the_eleven_categories()
    )
    statement = the_statement(months=(), categories=nothing)

    assert statement.months_averaged == ()
    assert statement.bills_counted == 4
    assert statement.committed_total == money(-196849)
    assert statement.categories_counted == 0
    assert statement.projected_total == money(0)
    assert "There isn't a full month of history yet" in statement.as_words()


def test_FCT_S37_a_month_with_no_bills_and_no_history_is_said_in_plain_sentences() -> None:
    """`FCT-S37`, `FCT-R28`: no bills and no history, and no count of nothing in the words.

    Both parts of the statement are empty, so each is said as a sentence of its own: no bill falls
    due, and there is no full month to estimate from. "no bills" and "no categories" are counts of
    nothing, which the amended rule forbids.
    """
    nothing = tuple(
        a_category(one.name, average_minor=0, committed_minor=0, category_id=one.category_id)
        for one in the_eleven_categories()
    )
    words = the_statement(occurrences=(), months=(), categories=nothing).as_words()

    assert words == (
        "No bills are due this month. There isn't a full month of history yet, so other spending"
        " and income can't be estimated."
    )
    assert "no bills" not in words
    assert "no categories" not in words


def test_FCT_R28_the_statement_reads_as_the_approved_sentence() -> None:
    """`FCT-R28`: the four bills and the eleven categories, in the approved words of 2026-12-07."""
    assert the_statement().as_words() == (
        "4 bills are due this month (-$1,968.49). Other spending averages -$2,160.00 a month"
        " across 11 categories, over the last 3 months (August to October 2026). Income is"
        " estimated from the same months."
    )


def test_FCT_R28_one_bill_one_category_and_one_month_are_said_in_the_singular() -> None:
    """`FCT-R28`: one of a thing is said as one, and one month is "the last month"."""
    one_bill = (a_bill(amount_minor=-1599, due_day=20, description="NETFLIX"),)
    one_category = (a_category("Groceries", average_minor=-33000),)

    words = the_statement(occurrences=one_bill, categories=one_category, months=(OCTOBER,))

    assert words.as_words() == (
        "1 bill is due this month (-$15.99). Other spending averages -$330.00 a month across"
        " 1 category, over the last month (October 2026). Income is estimated from the same"
        " months."
    )


def test_FCT_R28_history_with_nothing_else_spent_in_it_says_so() -> None:
    """`FCT-R28`, `FCT-R17`: two months of history, and every category nets to nothing.

    The categories are there and project nought, so the statement says nothing else was spent
    rather than "across no categories".
    """
    nothing = tuple(
        a_category(one.name, average_minor=0, committed_minor=0, category_id=one.category_id)
        for one in the_eleven_categories()
    )
    words = the_statement(categories=nothing, months=(SEPTEMBER, OCTOBER)).as_words()

    assert words == (
        "4 bills are due this month (-$1,968.49). Nothing else was spent over the last 2 months"
        " (September and October 2026), so no other spending is estimated. Income is estimated"
        " from the same months."
    )
    assert "no categories" not in words


def test_the_months_are_named_in_words() -> None:
    """`FCT-R28`: the months averaged are named as a member writes them, across years included."""
    assert the_months_in_words(THE_MONTHS) == "August to October 2026"
    assert the_months_in_words((SEPTEMBER, OCTOBER)) == "September and October 2026"
    assert the_months_in_words((OCTOBER,)) == "October 2026"
    assert the_months_in_words((NOVEMBER, DECEMBER, YearMonth(2027, 1))) == (
        "November 2026 to January 2027"
    )
