"""The engine: asking every rule, and settling what they found against what is already stored.

`INS-R07` to `INS-R12`. Two steps and one answer. `run_the_rules` asks each rule what it finds
in the rows read once for the whole run (`INS-R07`) and records a rule that failed instead of
letting its silence pass for having nothing to say (`INS-R10`); a finding the engine could
never raise — one with no evidence (`INS-R02`), or one whose explanation names a row outside
its own evidence (`INS-R03`) — is that rule's failure too, and its whole answer is refused
rather than part of it stored. `the_engine_run` settles those findings against the insights
the household holds: one insight per deduplication key (`SPD-R19`), a key already held keeping
its id and its raised time and being updated only when its evidence has moved (`INS-R11`), and
a key nothing found this run withdrawn with the withdrawal kept on the row (`INS-R12`).

**The engine reads no row and writes no row.** What crosses into it is a run's findings and
the insights already stored, and what comes out is what the store should now hold: the three
tables, the reads that gather the survey and the persistence of this answer are slice 7.2's,
so this whole slice is a function of records and needs no database to be tested at all
(`PLAN.md` section 4).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Protocol

from spendle.insights.domain.insight import (
    Finding,
    Insight,
    RuleName,
    the_evidence_fingerprint,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id

#: `INS-R07`: what a rule reads. What six rules need from the household's rows is the rules' own
#: business, so the engine is generic in it and hands it over without reading a row itself.


class Rule[Survey](Protocol):
    """`INS-R06`: one named, separately tested computation that produces zero or more findings.

    It is a port the six rules of `007` section 3.3 satisfy: a name, and one method that
    answers with the findings its own thresholds allow and with nothing at all when they are
    not met. It is not `runtime_checkable`, because a port with a type parameter cannot be
    asked at runtime and nothing here asks it of a rule.
    """

    #: `INS-R01`: the rule a finding is attributed to, which is half of every deduplication key.
    name: RuleName

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R07`: what this rule finds in the rows read once for the whole run."""
        ...


@dataclass(frozen=True)
class RuleFailure:
    """`INS-R10`: a rule that failed, recorded so its silence is never read as nothing to say."""

    rule: str
    reason: str


@dataclass(frozen=True)
class RuleReport:
    """`INS-R10`, `INS-R28`: one rule's own run — what it found, or why it said nothing at all."""

    rule: str
    findings: tuple[Finding, ...]
    failure: RuleFailure | None = None


@dataclass(frozen=True)
class RunOutcome:
    """`INS-R07`, `INS-R10` to `INS-R12`: one run's answer, as the store should now hold it."""

    reports: tuple[RuleReport, ...]
    raised: tuple[Insight, ...]
    updated: tuple[Insight, ...]
    unchanged: tuple[Insight, ...]
    withdrawn: tuple[Insight, ...]

    @property
    def failures(self) -> tuple[RuleFailure, ...]:
        """`INS-R10`: every rule that failed, in the order the rules were asked."""
        return tuple(report.failure for report in self.reports if report.failure is not None)

    @property
    def insights(self) -> tuple[Insight, ...]:
        """Every insight the household holds after this run, the withdrawn ones included.

        The found groups are in the order the rules reached their findings, which is the run's
        own order rather than the store's, so two runs over one household answer with their
        rows in one order (`INS-R08`); the withdrawn rows follow, as the store held them.
        """
        return (*self.raised, *self.updated, *self.unchanged, *self.withdrawn)


def run_the_rules[Survey](
    *, rules: Sequence[Rule[Survey]], survey: Survey
) -> tuple[RuleReport, ...]:
    """`INS-R07`, `INS-R10`: every rule asked, in the order given, with what it found or why not.

    One rule's failure is its own: the rules after it are still asked, and the failure is
    recorded against that rule so its silence cannot be read as having nothing to say. A
    finding with no evidence (`INS-R02`), or one whose explanation names a row that is not its
    evidence (`INS-R03`), is a failure of the same kind — the rule answered with something no
    member could weigh — so the reason is recorded and none of that rule's findings are
    raised.
    """
    reports: list[RuleReport] = []
    for rule in rules:
        name = str(rule.name)
        try:
            findings = tuple(rule.inspect(survey))
        except Exception as exc:  # a rule's failure is exactly what INS-R10 is about
            reports.append(
                RuleReport(
                    rule=name,
                    findings=(),
                    failure=RuleFailure(rule=name, reason=f"{type(exc).__name__}: {exc}"),
                )
            )
            continue
        problem = _why_these_findings_cannot_be_raised(findings)
        if problem is not None:
            reports.append(
                RuleReport(rule=name, findings=(), failure=RuleFailure(rule=name, reason=problem))
            )
            continue
        reports.append(RuleReport(rule=name, findings=findings))
    return tuple(reports)


def _why_these_findings_cannot_be_raised(findings: Sequence[Finding]) -> str | None:
    """`INS-R02`, `INS-R03`: the reason not one of these findings may be stored, or `None`.

    One bad finding refuses the rule's whole answer rather than the bad row alone, because a
    rule that answers with something a member could not weigh has answered wrongly, and its
    good rows would then be read as the whole of what it found.
    """
    for finding in findings:
        if not finding.evidence:
            return "a finding with no evidence a person can read (INS-R02)"
        if not set(finding.explanation.rests_on()) <= set(finding.evidence):
            return "a finding whose explanation names a row that is not its evidence (INS-R03)"
    return None


def the_engine_run(
    *,
    household_id: str,
    reports: Sequence[RuleReport],
    known: Sequence[Insight],
    clock: Clock,
) -> RunOutcome:
    """`INS-R07`, `INS-R11`, `INS-R12`: what the rules found, set against what is already stored.

    One insight per deduplication key (`SPD-R19`): the first finding to reach a key is the one
    that answers for it, so two rules reaching one finding leave one row. A key the household
    already holds keeps its id and the instant it was raised, and is updated when its evidence
    has moved (`INS-R11`), when the rule now says something the row does not say — a reworded
    sentence, a different severity, a new estimate — or when it had been withdrawn and its finding
    is back (`INS-R11`, `INS-S35`); a finding found again is one a member reads again, and
    `SPD-R19` forbids raising a second row under the same key. A key nothing found this run is
    withdrawn, and a row already withdrawn whose finding is still not found is left as it is rather
    than restamped every run (`INS-R12`).
    """
    now = clock.now()
    held = {one.dedup_key: one for one in known}
    raised: list[Insight] = []
    updated: list[Insight] = []
    unchanged: list[Insight] = []
    reached: set[str] = set()
    for report in reports:
        for finding in report.findings:
            if finding.dedup_key in reached:
                continue
            reached.add(finding.dedup_key)
            existing = held.get(finding.dedup_key)
            if existing is None:
                raised.append(
                    _a_new_insight(household_id=household_id, finding=finding, now=now, clock=clock)
                )
            elif existing.is_open and _is_as_the_rule_renders_it(
                existing=existing, finding=finding
            ):
                unchanged.append(existing)
            else:
                updated.append(_the_updated_insight(existing=existing, finding=finding, now=now))
    withdrawn: list[Insight] = []
    for insight in known:
        if insight.dedup_key in reached:
            continue
        if insight.is_open:
            withdrawn.append(replace(insight, withdrawn_at=now))
        else:
            unchanged.append(insight)
    return RunOutcome(
        reports=tuple(reports),
        raised=tuple(raised),
        updated=tuple(updated),
        unchanged=tuple(unchanged),
        withdrawn=tuple(withdrawn),
    )


def run_the_engine[Survey](
    *,
    household_id: str,
    rules: Sequence[Rule[Survey]],
    survey: Survey,
    known: Sequence[Insight],
    clock: Clock,
) -> RunOutcome:
    """`INS-R07` to `INS-R12`: one whole run — the rules asked, then their findings settled."""
    return the_engine_run(
        household_id=household_id,
        reports=run_the_rules(rules=rules, survey=survey),
        known=known,
        clock=clock,
    )


def _is_as_the_rule_renders_it(*, existing: Insight, finding: Finding) -> bool:
    """`INS-R11`, `INS-S35`: whether a stored row already says exactly what the rule says now.

    The evidence is the first thing compared, and the fingerprint is how: two readings of the same
    rows answer with one fingerprint. What the row *says* about them is the rest — the severity, the
    certainty and the measure behind it, the sentence, the estimate — because a rule whose wording
    was rewritten by an amendment must reach a finding already stored, or a household would go on
    reading the sentence the rule no longer says. Everything compared here is outside the
    fingerprint a member's dismissal or snooze is keyed to (`states.py`), so a row updated for its
    words alone stays dismissed for whoever hid it.
    """
    if the_evidence_fingerprint(finding.evidence) != existing.evidence_fingerprint:
        return False
    return (
        existing.severity == finding.severity
        and existing.confidence == finding.confidence
        and existing.confidence_measure == finding.confidence_measure
        and existing.explanation == finding.explanation.reads_as()
        and existing.estimate == finding.estimate
    )


def _a_new_insight(*, household_id: str, finding: Finding, now: datetime, clock: Clock) -> Insight:
    """`INS-R01`, `INS-R07`: a finding the household has never held, as the row to store."""
    return Insight(
        id=new_id(clock),
        household_id=household_id,
        rule=finding.rule,
        severity=finding.severity,
        confidence=finding.confidence,
        confidence_measure=finding.confidence_measure,
        explanation=finding.explanation.reads_as(),
        evidence=finding.evidence,
        estimate=finding.estimate,
        dedup_key=finding.dedup_key,
        evidence_fingerprint=the_evidence_fingerprint(finding.evidence),
        raised_at=now,
        updated_at=now,
    )


def _the_updated_insight(*, existing: Insight, finding: Finding, now: datetime) -> Insight:
    """`INS-R11`: the same insight, with the finding's new rows, sentence and figures.

    Its id, its deduplication key and the instant it was raised are the row's identity and
    stay; what the rule says now replaces what it said before, and the instant it was updated
    moves. A row that had been withdrawn comes back open by the same change, whether its
    evidence moved or its finding was simply found again.
    """
    return replace(
        existing,
        severity=finding.severity,
        confidence=finding.confidence,
        confidence_measure=finding.confidence_measure,
        explanation=finding.explanation.reads_as(),
        evidence=finding.evidence,
        estimate=finding.estimate,
        evidence_fingerprint=the_evidence_fingerprint(finding.evidence),
        updated_at=now,
        withdrawn_at=None,
    )
