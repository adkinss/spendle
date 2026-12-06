"""The payload: the one body a narration sends, built from summary figures and nothing else.

`LLM-R12` makes this one function's answer, `LLM-R15` makes it the same answer for the same figures
and the same reference date, `LLM-R14` makes it the exact body an Owner is shown before turning
narration on, and `LLM-R13` lists the text it may never carry. All four are decided here, over the
records the areas that own the figures answered with — no database, no clock, no provider, and no
reading of another area's tables.

**The body is the shape the approved folder draws** (`docs/mocks/phase-10-narration/preview.html`,
`D30`'s amendment): the reference date and the month, the month's category totals each with the
category's own name, the forecast's period figures each with its label, each bill's category, amount
and due date, and each open insight's rule, severity and figures. Two of those lists are
deliberately *not* what the screens draw — a bill carries no name and an insight carries no
sentence — because a bill's name is prefilled from the merchant and two rules' sentences begin with
it (`D30`).

**Amounts are written as decimals, not as a screen writes them.** `Money.as_a_decimal` is the
rendering a file uses (`ACC-R55`): a sign and two decimals, with no symbol and no thousands
separator. That is what makes `LLM-R19`'s check exact — every amount a narration names has to equal
one of these strings — and it is why the body is the one place in this application where money is
not written for a person (`SPD-R08`).

**An insight's figures are the amounts its own sentence prints**, and they are magnitudes: `INS-R03`
reads a figure as what was spent, never as a minus, so a price rise's two amounts are `15.99` and
`18.00` and not their signed counterparts. They are the *whole* of what a summary may name for that
insight (`LLM-R19`), which is why the payload carries them rather than the rows behind them: a
sentence that says what its own finding came to would otherwise be thrown away for naming a figure
nobody sent.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import date

from spendle.shared.domain.forecast_figures import CashFlowFigures, MonthFigures
from spendle.shared.domain.summary import InsightForASummary
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthCategories
from spendle.shared.domain.upcoming import UpcomingBill

#: `LLM-R16`, `LLM-S12`: the requirements text sent to the provider beside the body, which tells it
#: to use no figure other than the body's own. It is written out rather than assembled, because
#: every clause is a thing `LLM-R19`'s check will hold the answer to: no figure of its own, plain
#: prose, and no account, institution, person or merchant — none of which is in the body
#: (`LLM-R13`, `D30`).
THE_INSTRUCTION = (
    "You are writing a short summary of one household's month.\n"
    "Use only the figures in the JSON body below. Do not add, estimate,\n"
    "round or work out any figure of your own: every amount you write must\n"
    "appear in the body, exactly as it appears there. Write plain prose of\n"
    "three to six sentences. Name no account, institution, person or\n"
    "merchant, because none of them is in the body."
)

#: `CAT-R33`, `DSH-R20`: what the money no category holds is called in the body, which is the row
#: the approved Categorized Spending panel draws it as.
UNCATEGORIZED = "Uncategorized"
#: The two spaces `json.dumps` indents with, and the one separator it puts after a colon: the body
#: the folder draws, so what an Owner approves and what a provider receives are the same text.
INDENT = 2
#: `INS-R03`, `SPD-R05`: the months as the body's labels write them, January first.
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
#: `SPD-R05`: the same months abbreviated, which is how a pay period's two ends are named.
MONTHS_ABBREVIATED = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
#: The dash between a pay period's two ends, which is the one the folder draws.
THE_DASH = "\u2013"


def the_payload(
    *,
    month: YearMonth,
    as_of: date,
    categories: MonthCategories,
    month_figures: MonthFigures | None,
    cash_flow: CashFlowFigures,
    bills: Sequence[UpcomingBill],
    category_names: Mapping[str, str],
    insights: Sequence[InsightForASummary],
) -> str:
    """`LLM-R12`, `LLM-R15`: the exact body, built from the figures it is made of.

    `as_of` is the reference date the figures were read at, in the household's own zone, and it is
    part of the body because `LLM-R15` makes the body reproducible from it: the same figures read on
    the same day are the same body, and a day later they are a body of their own.

    `month_figures` is the payload's month as the forecast answered it, or nothing when the horizon
    holds no such month — a figure nobody has is left out rather than sent as a nought (`SPD-R25`),
    which is the same reading `LLM-R12` takes of a month with no forecast part at all.
    """
    body: dict[str, object] = {
        "as_of": as_of.isoformat(),
        "month": str(month),
        "categories": the_category_rows(categories),
        "forecast": the_forecast_rows(month=month, figures=month_figures, cash_flow=cash_flow),
        "bills": the_bill_rows(bills=bills, category_names=category_names),
        "insights": the_insight_rows(insights),
    }
    return json.dumps(body, indent=INDENT, ensure_ascii=False)


def the_fingerprint(payload: str) -> str:
    """`D34`, `LLM-R24`: the body's SHA-256, which is what a preview answers with.

    `D34` makes turning narration on carry this back and makes the server build the body again to
    check it, so the digest is the whole of what an Owner's confirmation is; `LLM-R24` records the
    same digest on every call, which is how a body that has moved since it was approved is visible
    without the body ever being stored.
    """
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def the_category_rows(categories: MonthCategories) -> list[dict[str, object]]:
    """`LLM-R12`, `DSH-R20`, `CAT-R33`: the month's spending, largest first, uncategorized last.

    The rows are the categories area's own figures, in the order the approved Categorized Spending
    panel draws them — largest first, and the money no category holds as a row of its own rather
    than folded into a category that does not name it. A category that spent nothing keeps its row
    with a nought in it, because `CAT-R29` answers the whole set rather than the categories that
    happened to move (`SPD-R25`).
    """
    rows: list[dict[str, object]] = [
        {"name": one.name, "spent": one.amount.as_a_decimal()}
        for one in sorted(
            categories.spending, key=lambda one: abs(one.amount.minor_units), reverse=True
        )
    ]
    rows.append({"name": UNCATEGORIZED, "spent": categories.uncategorized.as_a_decimal()})
    return rows


def the_forecast_rows(
    *, month: YearMonth, figures: MonthFigures | None, cash_flow: CashFlowFigures
) -> list[dict[str, object]]:
    """`LLM-R12`, `FCT-R26`, `FCT-R35`: the month's three figures, and the pay period's low point.

    Each of the month's figures is labelled with the kind of figure it is (`FCT-R06`, `FCT-R08`,
    `FCT-R15`) rather than with a word a reader has to trust, and a figure the forecast does not
    have is left out. The pay period's low point is a period's own figure and carries the day it
    falls on beside it, which is the one figure in the body whose date matters as much as its
    amount.
    """
    rows: list[dict[str, object]] = []
    if figures is not None:
        for kind, amount in (
            ("actual", figures.spending_actual),
            ("committed", figures.spending_committed),
            ("projected", figures.spending_projected),
        ):
            if amount is not None:
                rows.append(
                    {
                        "label": f"{the_month_in_words(month)}, {kind}",
                        "amount": amount.as_a_decimal(),
                    }
                )
    if cash_flow.period_first_day is not None and cash_flow.low_point is not None:
        first = cash_flow.period_first_day
        last = cash_flow.period_last_day or first
        period = f"{the_day_in_words(first)} {THE_DASH} {the_day_in_words(last)}"
        rows.append(
            {
                "label": f"Pay period {period}, low point",
                "amount": cash_flow.low_point.as_a_decimal(),
                "on": (cash_flow.low_point_on or first).isoformat(),
            }
        )
    return rows


def the_bill_rows(
    *, bills: Sequence[UpcomingBill], category_names: Mapping[str, str]
) -> list[dict[str, object]]:
    """`LLM-R12`, `D30`, `LLM-R13`: each bill's category, amount and due date, and no name.

    A bill's category is sent as the name the household gave it, resolved from the id the row is
    keyed by — an id is one of the things `LLM-R13` forbids, and so is the bill's own description,
    which is prefilled from the merchant (`BIL-R14`). A bill that names no category sends nothing
    there rather than its description, which is `D30`'s reading of the amendment.

    The rows arrive in the order the bills area's own read answers them, which is by date
    (`BIL-R33`): the same figures are the same body (`LLM-R15`), so nothing is sorted here.
    """
    return [
        {
            "category": None if one.category_id is None else category_names.get(one.category_id),
            "amount": one.amount.as_a_decimal(),
            "due": one.due_date.isoformat(),
        }
        for one in bills
    ]


def the_insight_rows(insights: Sequence[InsightForASummary]) -> list[dict[str, object]]:
    """`LLM-R12`, `LLM-R13`, `D30`: each open insight's rule, severity and figures, and no sentence.

    The figures are the amounts the insight's own sentence prints, as `INS-R03` prints them — what
    was spent, so positive — and they are the whole of what a narration may name for that insight
    (`LLM-R19`). The sentence itself stays where it belongs: on the Insights screen, which is where
    a member reads it, and out of the body because two rules' sentences begin with a merchant.
    """
    return [
        {
            "rule": one.rule,
            "severity": one.severity,
            "figures": [amount.as_a_decimal() for amount in one.figures],
        }
        for one in insights
    ]


def the_month_in_words(month: YearMonth) -> str:
    """`INS-R03`: a month as a label writes it — `November 2026`, which is the folder's own."""
    return f"{MONTHS_IN_WORDS[month.month - 1]} {month.year}"


def the_day_in_words(day: date) -> str:
    """`SPD-R05`: a day as a label writes it — `25 Oct`, which is how the folder names a period."""
    return f"{day.day} {MONTHS_ABBREVIATED[day.month - 1]}"
