"""`INS-R19`: `NEW_REPEATING_CHARGE` — a repeating charge nobody has answered.

One requirement, read as five decisions.

**The charge has to be new.** 60 days back from the day the survey was read, the sixtieth day
included: a proposal detected before that is one the household has had time to answer, and the
proposal is still on the review screen for them to answer (`BIL-R11`). The rule counts from
the day in `Survey.read_on`, and a survey read without one refuses rather than counting from
nothing — a refusal the engine records against this rule (`INS-R10`) rather than a silence a
member could read as nothing found.

**Nobody may have answered it.** A dismissal removes the proposal outright (`BIL-R12`), so it
is no row at all; a confirmation keeps the row and puts the candidate on the bill it made
(`BIL-R11`), so the fact crosses on the row (`is_confirmed`) and is checked here.

**The estimate is the candidate's monthly amount.** The candidate's own amount is the group's
most recent one and its cadence falls due `times_a_year` times, so `the_monthly_amount` of
`spendle.insights.domain.rates` is what the amount comes to in a month — a saving, so
positive, and a rate a month, so `EstimatePeriod.MONTH` (`INS-R04`).

**The evidence is the group's own rows**, in the day-and-id order every rule settles its rows
in, so one set of transactions answers one sentence whoever reads them (`INS-R08`, `SPD-R36`).
A proposal with no rows at all is no finding rather than a finding with nothing to show,
because `INS-R02` would have the engine refuse it (`INS-R06`).

**The confidence is the folder's own drawn measure.** `INS-R05` names no measure for this rule
(question 2 of `docs/mocks/phase-07-insights/README.md`, approved 2026-12-03), whose rules
page draws "four occurrences, all one amount" beside a `MEDIUM`. The rule therefore reads the
two facts a repeating charge is worth believing on: how many rows the group has shown, and
whether they are all one amount — six or more of one amount is `HIGH`, one amount is `MEDIUM`,
amounts that moved about are `LOW`. The severity is the same folder's `WARNING` (decision 13),
which `INS-R19` leaves unsaid.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Evidence,
    Figure,
    Finding,
    RuleName,
    Severity,
    the_dedup_key,
    the_sentence,
    transaction_evidence,
)
from spendle.insights.domain.rates import the_monthly_amount
from spendle.insights.domain.rules.wording import (
    the_count_in_words,
    the_month_in_words,
    the_times_in_words,
)
from spendle.insights.domain.survey import CandidateRow, SpendingRow, Survey
from spendle.shared.domain.money import Money

#: `INS-R19`: how long a proposal is a *new* repeating charge, counted back from the read day.
DETECTED_WITHIN_DAYS = 60
#: `INS-R05`, `INS-R19`: the rows of one amount that make the charge a half-year-long pattern.
ROWS_FOR_THE_SURER_READING = 6


class NewRepeatingCharge:
    """`INS-R19`, `INS-S21`: a charge nobody has answered and that is still new, one finding
    each."""

    #: `INS-R01`: the rule every finding it answers with is attributed to.
    name = RuleName.NEW_REPEATING_CHARGE

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R07`: every unanswered proposal detected inside the last 60 days, in row order."""
        if survey.read_on is None:
            raise ValueError(
                "a survey read without the day it was read cannot count INS-R19's 60 days"
            )
        findings: list[Finding] = []
        for row in survey.candidates:
            # `INS-R02`, `INS-R06`: a proposal with no rows at all has nothing to show a member, so
            # it is no finding rather than one the engine would refuse.
            if not row.transactions:
                continue
            if _is_unanswered_and_new(row=row, read_on=survey.read_on):
                findings.append(_the_finding(row=row))
        return findings


def _is_unanswered_and_new(*, row: CandidateRow, read_on: date) -> bool:
    """`INS-R19`, `BIL-R11`: whether this proposal is one to raise a finding about.

    `INS-R19`'s two conditions, both of them: no member has confirmed it, and it was detected
    inside the last 60 days. A detection on a day the read has not reached yet is fewer than
    60 days back and is new, which is the lenient side of a row that cannot exist.
    """
    return not row.is_confirmed and (read_on - row.detected_on).days <= DETECTED_WITHIN_DAYS


def _the_rows(*, row: CandidateRow) -> tuple[SpendingRow, ...]:
    """`INS-R08`, `SPD-R36`: the group's rows in one settled order, by day and then by id."""
    return tuple(sorted(row.transactions, key=lambda one: (one.posted_date, one.transaction_id)))


def _the_evidence(*, rows: Sequence[SpendingRow]) -> tuple[Evidence, ...]:
    """`INS-R19`, `INS-R02`: the group's transactions, which is the evidence it names."""
    return tuple(
        transaction_evidence(
            transaction_id=one.transaction_id,
            label=one.label,
            on=one.posted_date,
            amount=Money.from_minor(one.amount_minor),
        )
        for one in rows
    )


def _the_finding(*, row: CandidateRow) -> Finding:
    """`INS-R01`, `INS-R19`: one unanswered new repeating charge, as the store keeps it."""
    rows = _the_rows(row=row)
    amount = Figure(
        amount=Money.from_minor(
            the_monthly_amount(amount_minor=row.amount_minor, times_a_year=row.times_a_year)
        ),
        from_evidence=_the_evidence(rows=rows),
    )
    return Finding(
        rule=RuleName.NEW_REPEATING_CHARGE,
        severity=Severity.WARNING,
        confidence=_the_confidence_of(rows=rows),
        confidence_measure=(
            f"{the_count_in_words(len(rows))} occurrences, {_the_amounts_in_words(rows=rows)}"
        ),
        explanation=the_sentence(
            row.label,
            " has charged ",
            amount,
            " a month ",
            the_times_in_words(len(rows)),
            f" since {the_month_in_words(rows[0].posted_date.month)}, ",
            "and no member has answered it.",
        ),
        evidence=_the_evidence(rows=rows),
        dedup_key=the_dedup_key(rule=RuleName.NEW_REPEATING_CHARGE, identifies=[row.candidate_id]),
        estimate=Estimate(
            amount=Money.from_minor(abs(amount.amount.minor_units)),
            period=EstimatePeriod.MONTH,
        ),
    )


def _the_amounts_in_words(*, rows: Sequence[SpendingRow]) -> str:
    """`INS-R05`, `INS-R19`: whether the group's rows are all one amount, as the measure says it."""
    amounts = {one.amount_minor for one in rows}
    return "all one amount" if len(amounts) == 1 else "amounts that moved about"


def _the_confidence_of(*, rows: Sequence[SpendingRow]) -> Confidence:
    """`INS-R05`, `INS-R19`: how many rows, and whether they are all one amount."""
    one_amount = len({one.amount_minor for one in rows}) == 1
    if not one_amount:
        return Confidence.LOW
    if len(rows) >= ROWS_FOR_THE_SURER_READING:
        return Confidence.HIGH
    return Confidence.MEDIUM
