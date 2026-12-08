"""`INS-R19`: the `NEW_REPEATING_CHARGE` rule — a repeating charge nobody has answered.

`INS-R19` is one sentence and three facts: **a candidate detected in the last 60 days**,
**that no member has confirmed or dismissed** (`BIL-R01`), and a finding whose **estimate is
the candidate's monthly amount** and whose **evidence is the candidate's transactions**.
`INS-S21` is the first case — a candidate detected 10 days ago with its transactions named and
its monthly amount — and `INS-S22` the second — the same candidate answered, and nothing
raised.

**What "no member has answered it" leaves to the read, and what it leaves to the rule.** A
dismissal *removes* the proposal (`BIL-R12`, `spendle.bills.application.bills`), so a
dismissed group has no row for any rule to read; a confirmation *keeps* the row and puts the
candidate's id on the bill it made (`BIL-R11`), so the read crosses that one fact and the rule
checks it. The rule's own tests can therefore pin the confirmed half of `INS-S22` and the
dismissal half belongs to the read's own test, where a dismissal is a real thing and a
candidate row is really gone.

**The 60 days are counted back from the day the survey was read.** `INS-R19` needs a "now" and
the rules are otherwise functions of their rows alone, so the run's own day crosses as
`Survey.read_on`: a survey read without one cannot answer this rule at all and says so rather
than counting from nothing (`INS-R10` records the refusal as this rule's failure).

**The confidence is the folder's own drawn measure**: "four occurrences, all one amount"
(question 2 of `docs/mocks/phase-07-insights/README.md`, approved 2026-12-03), which the rule
reads as the rows the group has shown and whether they are all one amount — six or more of one
amount is `HIGH`, one amount is `MEDIUM`, and amounts that moved about are `LOW`. The severity
is the same folder's `WARNING` for an unconfirmed repeating charge (decision 13).
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.insights.domain.insight import (
    Confidence,
    EstimatePeriod,
    EvidenceKind,
    Finding,
    RuleName,
    Severity,
)
from spendle.insights.domain.rules.new_repeating_charge import NewRepeatingCharge
from spendle.insights.domain.survey import CandidateRow, SpendingRow, Survey

#: `INS-S21`, the approved folder's own charge: CLEANPRO, $95.00 a month on the 31st.
CLEANPRO_PAYMENT_MINOR = -9500
#: The day the folder's run reads: Wednesday 16 December 2026.
THE_READ_DAY = date(2026, 12, 16)
#: `INS-S21`: "a candidate detected 10 days ago".
TEN_DAYS_AGO = date(2026, 12, 6)


def a_transaction(
    *,
    transaction_id: str = "txn-cleanpro-july",
    amount_minor: int = CLEANPRO_PAYMENT_MINOR,
    posted_date: date = date(2026, 7, 31),
) -> SpendingRow:
    """One row of the candidate's own group."""
    return SpendingRow(
        transaction_id=transaction_id,
        label="CLEANPRO",
        posted_date=posted_date,
        amount_minor=amount_minor,
    )


def the_four_rows() -> tuple[SpendingRow, ...]:
    """The folder's four rows: one amount, monthly on the 31st, since July."""
    return (
        a_transaction(),
        a_transaction(transaction_id="txn-cleanpro-august", posted_date=date(2026, 8, 31)),
        a_transaction(transaction_id="txn-cleanpro-september", posted_date=date(2026, 9, 30)),
        a_transaction(transaction_id="txn-cleanpro-october", posted_date=date(2026, 10, 31)),
    )


def a_candidate(
    *,
    candidate_id: str = "candidate-cleanpro",
    label: str = "CLEANPRO",
    amount_minor: int = CLEANPRO_PAYMENT_MINOR,
    times_a_year: int = 12,
    detected_on: date = TEN_DAYS_AGO,
    confirmed: bool = False,
    transactions: tuple[SpendingRow, ...] | None = None,
) -> CandidateRow:
    """`INS-R19`: one proposal of a repeating charge, as the rules read it."""
    return CandidateRow(
        candidate_id=candidate_id,
        label=label,
        amount_minor=amount_minor,
        times_a_year=times_a_year,
        detected_on=detected_on,
        is_confirmed=confirmed,
        transactions=the_four_rows() if transactions is None else transactions,
    )


def a_survey(
    *,
    read_on: date | None = THE_READ_DAY,
    candidates: tuple[CandidateRow, ...] | None = None,
) -> Survey:
    """A survey of one day's reading, holding the candidate under test."""
    return Survey(
        read_on=read_on,
        candidates=(a_candidate(),) if candidates is None else candidates,
    )


def the_findings(survey: Survey) -> list[Finding]:
    """What `NEW_REPEATING_CHARGE` finds, which is the whole of what this file is about."""
    return list(NewRepeatingCharge().inspect(survey))


def test_INS_S21_a_candidate_nobody_answered_names_its_rows_and_its_monthly_amount() -> None:
    """`INS-S21`, `INS-R19`: one insight, its transactions, its monthly amount."""
    findings = the_findings(a_survey())

    assert len(findings) == 1
    found = findings[0]
    assert found.rule is RuleName.NEW_REPEATING_CHARGE
    assert found.severity is Severity.WARNING
    assert found.evidence
    assert {one.kind for one in found.evidence} == {EvidenceKind.TRANSACTION}
    assert {one.reference for one in found.evidence} == {
        "txn-cleanpro-july",
        "txn-cleanpro-august",
        "txn-cleanpro-september",
        "txn-cleanpro-october",
    }
    assert found.estimate is not None
    assert found.estimate.amount.minor_units == abs(CLEANPRO_PAYMENT_MINOR)
    assert found.estimate.period is EstimatePeriod.MONTH
    assert set(found.explanation.rests_on()) <= set(found.evidence)
    read = found.explanation.reads_as()
    assert "CLEANPRO" in read
    assert "95.00" in read
    assert "four times" in read
    assert "July" in read


def test_INS_S22_a_candidate_a_bill_came_from_raises_nothing() -> None:
    """`INS-S22`, `BIL-R11`: a confirmed candidate is one a member has answered."""
    assert the_findings(a_survey(candidates=(a_candidate(confirmed=True),))) == []


def test_a_candidate_detected_more_than_sixty_days_ago_raises_nothing() -> None:
    """`INS-R19`: the charge is new only while its detection is inside the last 60 days."""
    assert the_findings(a_survey(candidates=(a_candidate(detected_on=date(2026, 10, 1)),))) == []


def test_a_candidate_detected_exactly_sixty_days_ago_is_still_new() -> None:
    """`INS-R19`: "in the last 60 days" takes the sixtieth day in, at either end."""
    sixty_days_ago = date(2026, 10, 17)
    assert (THE_READ_DAY - sixty_days_ago).days == 60

    findings = the_findings(a_survey(candidates=(a_candidate(detected_on=sixty_days_ago),)))

    assert len(findings) == 1


def test_a_survey_read_without_its_own_day_refuses_rather_than_guessing() -> None:
    """`INS-R07`, `INS-R19`, `INS-R10`: there is no 60 days to count from without a day."""
    with pytest.raises(ValueError, match="60 days"):
        the_findings(a_survey(read_on=None))


def test_the_estimate_is_a_month_of_the_candidates_own_cadence() -> None:
    """`INS-R04`, `INS-R19`: a weekly charge's own amount, as what it comes to in a month."""
    weekly = a_candidate(times_a_year=52)
    expected = (abs(CLEANPRO_PAYMENT_MINOR) * 52 + 6) // 12

    findings = the_findings(a_survey(candidates=(weekly,)))

    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == expected


def test_the_candidates_rows_answer_in_one_order_however_they_arrive() -> None:
    """`INS-R08`, `SPD-R36`: one set of rows answers one sentence, whoever reads them."""
    in_order = the_findings(a_survey())
    reversed_rows = the_findings(
        a_survey(candidates=(a_candidate(transactions=tuple(reversed(the_four_rows()))),))
    )

    assert in_order[0].dedup_key == reversed_rows[0].dedup_key
    assert in_order[0].explanation.reads_as() == reversed_rows[0].explanation.reads_as()


def test_six_rows_of_one_amount_are_the_surer_reading() -> None:
    """`INS-R05`, `INS-R19`: the longer a charge has repeated at one amount, the surer."""
    six = tuple(
        a_transaction(
            transaction_id=f"txn-cleanpro-{month}",
            posted_date=date(2026, month, 28),
        )
        for month in (5, 6, 7, 8, 9, 10)
    )

    findings = the_findings(a_survey(candidates=(a_candidate(transactions=six),)))
    four = the_findings(a_survey())

    assert findings[0].confidence is Confidence.HIGH
    assert four[0].confidence is Confidence.MEDIUM
    assert "the same amount" in findings[0].confidence_measure


def test_amounts_that_moved_about_are_the_weaker_reading() -> None:
    """`INS-R05`, `INS-R19`: rows that are not all one amount are not one repeating charge."""
    one_moved = (
        *the_four_rows()[:-1],
        a_transaction(
            transaction_id="txn-cleanpro-october",
            amount_minor=-4500,
            posted_date=date(2026, 10, 31),
        ),
    )

    findings = the_findings(a_survey(candidates=(a_candidate(transactions=one_moved),)))

    assert len(findings) == 1
    assert findings[0].confidence is Confidence.LOW
    assert "the same amount" not in findings[0].confidence_measure


def test_a_candidate_with_no_rows_is_not_a_finding_at_all() -> None:
    """`INS-R02`, `INS-R06`: a finding with no evidence is one the engine would refuse."""
    assert the_findings(a_survey(candidates=(a_candidate(transactions=()),))) == []


def test_two_candidates_are_two_findings_with_two_keys() -> None:
    """`INS-R19`, `SPD-R19`: one finding per proposal, each with its own key."""
    findings = the_findings(
        a_survey(
            candidates=(
                a_candidate(),
                a_candidate(candidate_id="candidate-other", label="OTHER SERVICE"),
            )
        )
    )

    assert len(findings) == 2
    assert len({one.dedup_key for one in findings}) == 2
