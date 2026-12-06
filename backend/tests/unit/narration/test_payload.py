"""The body one function builds, and the instruction sent with it: `LLM-S11`, `S12` (slice 10.3).

`LLM-R12` makes the payload one function's answer from summary figures, `LLM-R15` makes it the same
answer for the same figures and the same reference date, `LLM-R16` makes the instruction sent beside
it tell the model to use no figure of its own, and `LLM-R13` keeps a list of text out of it. Three
of those are facts about a pure function, so they are held here, over figures a test hands in: no
database, no route and no provider is involved in any test in this file.

**The text `LLM-R13` forbids is in the records on purpose.** A body that named a bill, a merchant or
an account would be a body built from the records rather than from their summary figures, so the
records here carry a description, a state sentence, an account and a category id — every one of them
something `LLM-R13` forbids — and the last test reads the body back looking for each of them.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any

from spendle.narration.domain.payload import THE_INSTRUCTION, the_fingerprint, the_payload
from spendle.shared.domain.forecast_figures import CashFlowFigures, MonthFigures
from spendle.shared.domain.money import Money
from spendle.shared.domain.summary import InsightForASummary
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import CategoryAmount, MonthCategories
from spendle.shared.domain.upcoming import UpcomingBill

NOVEMBER = YearMonth(2026, 11)
#: `LLM-R15`: the reference date every body in this file is built at, so two builds are comparable.
THE_DAY = date(2026, 11, 15)
#: The name a bill's category is read by, which is what `LLM-R12` sends and `LLM-R13` allows: a
#: category's own name, and never the id the row is keyed by.
UTILITIES_ID = "8c1a5f7e-6b2d-4a91-9f3c-5d0e7a2b4c68"
THE_NAMES = {UTILITIES_ID: "Utilities"}


def a_month(*, groceries_minor: int = -28614, uncategorized_minor: int = -8000) -> MonthCategories:
    """`CAT-R29`, `CAT-R33`: one month taken apart, in the set's own order (`CAT-R11`)."""
    return MonthCategories(
        month=NOVEMBER,
        counted=9,
        spending=(
            CategoryAmount(
                category_id="1f0b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
                name="Dining",
                amount=Money.from_minor(-14890),
            ),
            CategoryAmount(
                category_id="2a1b3c4d-5e6f-4a7b-8c8d-9e0f1a2b3c5e",
                name="Groceries",
                amount=Money.from_minor(groceries_minor),
            ),
            CategoryAmount(
                category_id="3b2c4d5e-6f7a-4b8c-9d9e-0f1a2b3c4d6f",
                name="Transportation",
                amount=Money.from_minor(0),
            ),
        ),
        income=(),
        uncategorized=Money.from_minor(uncategorized_minor),
    )


def the_months_figures() -> MonthFigures:
    """`FCT-R26`: the month the body is about, with the three spending figures it is made of."""
    return MonthFigures(
        month=NOVEMBER,
        income_actual=None,
        income_projected=Money.from_minor(420000),
        spending_actual=Money.from_minor(-81247),
        spending_committed=Money.from_minor(-196849),
        spending_projected=Money.from_minor(-115200),
        has_enough_history_to_project_from=True,
    )


def the_period() -> CashFlowFigures:
    """`FCT-R33`, `FCT-R35`: the pay period in progress, and the low point it falls to."""
    return CashFlowFigures(
        has_a_pay_schedule=True,
        period_first_day=date(2026, 10, 25),
        period_last_day=date(2026, 11, 24),
        next_pay_day=date(2026, 11, 25),
        low_point_on=date(2026, 11, 24),
        low_point=Money.from_minor(-6420),
        is_shortfall=True,
        account_id="4c3d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e70",
        account_name="Everyday Checking",
        balance_it_starts_from=Money.from_minor(40230),
        has_enough_history_to_project_from=True,
        bills_without_an_account=0,
    )


def the_bills() -> tuple[UpcomingBill, ...]:
    """`BIL-R33`: two of the next thirty days, each with the text a screen shows for it."""
    return (
        UpcomingBill(
            bill_id="5d4e6f7a-8b9c-4d0e-9f1a-2b3c4d5e6f81",
            description="Broadband",
            occurrence_id="6e5f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a92",
            due_date=date(2026, 11, 19),
            amount=Money.from_minor(-6450),
            state="DUE_SOON",
            state_text="Due soon \u00b7 19 Nov 2026",
            account_id="4c3d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e70",
            category_id=UTILITIES_ID,
        ),
        UpcomingBill(
            bill_id="7f6a8b9c-0d1e-4f2a-9b3c-4d5e6f7a8b03",
            description="Rent",
            occurrence_id="8a7b9c0d-1e2f-4a3b-8c4d-5e6f7a8b9c14",
            due_date=date(2026, 12, 1),
            amount=Money.from_minor(-165000),
            state="UPCOMING",
            state_text="Upcoming \u00b7 1 Dec 2026",
            account_id="4c3d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e70",
            category_id=None,
        ),
    )


def the_insights() -> tuple[InsightForASummary, ...]:
    """`LLM-R12`: two open insights, each with the amounts its own sentence prints."""
    return (
        InsightForASummary(
            rule="PRICE_INCREASED",
            severity="WARNING",
            figures=(Money.from_minor(1599), Money.from_minor(1800), Money.from_minor(201)),
        ),
        InsightForASummary(rule="BANK_FEES", severity="INFO", figures=(Money.from_minor(9000),)),
    )


def the_body(
    *,
    categories: MonthCategories | None = None,
    insights: tuple[InsightForASummary, ...] | None = None,
) -> str:
    """The one body these tests read, built the way the preview builds it (`LLM-R14`)."""
    return the_payload(
        month=NOVEMBER,
        as_of=THE_DAY,
        categories=a_month() if categories is None else categories,
        month_figures=the_months_figures(),
        cash_flow=the_period(),
        bills=the_bills(),
        category_names=THE_NAMES,
        insights=the_insights() if insights is None else insights,
    )


def as_json(body: str) -> dict[str, Any]:
    """The body read back as the object a provider parses, so a test reads keys and not text."""
    read: dict[str, Any] = json.loads(body)
    return read


def test_the_body_is_the_months_figures_in_the_shape_the_preview_draws() -> None:
    """`LLM-R12`, `LLM-R14`: the reference date, the month, and the four lists of figures."""
    body = as_json(the_body())

    assert list(body) == ["as_of", "month", "categories", "forecast", "bills", "insights"]
    assert body["as_of"] == "2026-11-15"
    assert body["month"] == "2026-11"
    # `DSH-R20`: the rows the dashboard's panel draws, largest first, with the money no category
    # holds as a row of its own and last (`CAT-R33`).
    assert body["categories"] == [
        {"name": "Groceries", "spent": "-286.14"},
        {"name": "Dining", "spent": "-148.90"},
        {"name": "Transportation", "spent": "0.00"},
        {"name": "Uncategorized", "spent": "-80.00"},
    ]
    # `LLM-R12`: the forecast's period figures, each with its own label, and the pay period's low
    # point with the day it falls on.
    assert body["forecast"] == [
        {"label": "November 2026, actual", "amount": "-812.47"},
        {"label": "November 2026, committed", "amount": "-1968.49"},
        {"label": "November 2026, projected", "amount": "-1152.00"},
        {
            "label": "Pay period 25 Oct \u2013 24 Nov, low point",
            "amount": "-64.20",
            "on": "2026-11-24",
        },
    ]
    # `LLM-R12`, `D30`: a bill's category, its amount and its due date — never its name.
    assert body["bills"] == [
        {"category": "Utilities", "amount": "-64.50", "due": "2026-11-19"},
        {"category": None, "amount": "-1650.00", "due": "2026-12-01"},
    ]
    # `LLM-R12`: an insight's rule, its severity and the amounts its sentence prints.
    assert body["insights"] == [
        {"rule": "PRICE_INCREASED", "severity": "WARNING", "figures": ["15.99", "18.00", "2.01"]},
        {"rule": "BANK_FEES", "severity": "INFO", "figures": ["90.00"]},
    ]


def test_a_month_with_nothing_uncategorized_still_carries_the_row() -> None:
    """`CAT-R33`: the money no category holds is a figure of the month, a nought included."""
    body = as_json(the_body(categories=a_month(uncategorized_minor=0)))

    assert body["categories"][-1] == {"name": "Uncategorized", "spent": "0.00"}


def test_an_insight_whose_sentence_prints_no_amount_carries_no_figure() -> None:
    """`LLM-R12`: an insight with no figure is its rule and its severity, and an empty list."""
    body = as_json(
        the_body(insights=(InsightForASummary(rule="BANK_FEES", severity="INFO", figures=()),))
    )

    assert body["insights"] == [{"rule": "BANK_FEES", "severity": "INFO", "figures": []}]


def test_a_month_the_forecast_has_no_figures_for_carries_only_the_low_point() -> None:
    """`LLM-R12`, `SPD-R25`: a figure nobody has is left out rather than sent as a nought."""
    body = as_json(
        the_payload(
            month=NOVEMBER,
            as_of=THE_DAY,
            categories=a_month(),
            month_figures=None,
            cash_flow=the_period(),
            bills=(),
            category_names=THE_NAMES,
            insights=(),
        )
    )

    assert [one["label"] for one in body["forecast"]] == [
        "Pay period 25 Oct \u2013 24 Nov, low point"
    ]
    assert body["bills"] == []
    assert body["insights"] == []


def test_LLM_S11_the_same_figures_and_the_same_reference_date_give_the_same_body() -> None:
    """`LLM-S11`, `LLM-R15`: one body for one set of figures, so what was sent can be read again."""
    assert the_body() == the_body()

    # And a figure that moved is a body that moved: the same month, one amount different.
    assert the_body(categories=a_month(groceries_minor=-28615)) != the_body()


def test_LLM_S12_the_instruction_tells_the_model_to_use_no_figure_of_its_own() -> None:
    """`LLM-S12`, `LLM-R16`: the requirements text, and what it asks of the model in it."""
    assert THE_INSTRUCTION == (
        "You are writing a short summary of one household's month.\n"
        "Use only the figures in the JSON body below. Do not add, estimate,\n"
        "round or work out any figure of your own: every amount you write must\n"
        "appear in the body, exactly as it appears there. Write plain prose of\n"
        "three to six sentences. Name no account, institution, person or\n"
        "merchant, because none of them is in the body."
    )


def test_the_body_holds_none_of_the_text_LLM_R13_forbids() -> None:
    """`LLM-R13`, `D30`: no description, payee, account, member, internal id or credential.

    The records the body is built from carry all of it — a bill's description, the sentence a screen
    shows for its date, the account it sits on, the ids behind the rows — so a body that leaked any
    of it is caught here rather than by a provider.
    """
    body = the_body()

    for forbidden in (
        "Broadband",
        "Rent",
        "Due soon",
        "Upcoming",
        "Everyday Checking",
        UTILITIES_ID,
        "5d4e6f7a-8b9c-4d0e-9f1a-2b3c4d5e6f81",
        "4c3d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e70",
    ):
        assert forbidden not in body, f"the body carries {forbidden!r}"


def test_the_fingerprint_is_the_digest_of_the_body_and_of_nothing_else() -> None:
    """`D34`, `LLM-R24`: what the preview answers with, and what turning it on has to carry back."""
    body = the_body()

    assert the_fingerprint(body) == hashlib.sha256(body.encode("utf-8")).hexdigest()
    assert the_fingerprint(body) == the_fingerprint(the_body())
    assert the_fingerprint(body) != the_fingerprint(body + " ")
