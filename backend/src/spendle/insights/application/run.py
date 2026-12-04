"""The run: the six rules over the household's own data, settled against what it already holds.

`INS-R07` to `INS-R14`. One run is four steps and one answer: the household it is for
(`IDN-R01`, through `TheHouseholdOfTheRun`), the survey the rules read (read once for the whole
run, `INS-R07`), the six rules asked over it, and the engine's answer written back as this
area's own rows. `INS-R09` has that happen after a sync, after an import, once a day and on
demand, so this use case is the one thing each of those four moments does, and the four triggers
are the entrypoints' business rather than this file's.

**Why the six are asked as one list, in the order they are written here.** Every rule of
`INS-R06` reads `spendle.insights.domain.survey.Survey` -- the whole of it, each taking the parts
it needs -- so `INS-R08`'s determinism is this order and nothing else: two runs over one
household ask the six in one order and answer with their findings in one order. The engine is
generic in the survey so that it need not know that type; a list of the six concrete rules is a
`Sequence[Rule[Survey]]` at the call, which is why nothing here needs an `Any`.

**The read and the write are one transaction.** `known_of_household` is read back out of the
store on every run rather than carried in memory (`INS-R11`, `INS-R12`), so `INS-S07`'s "no
third row appears" is about three separate runs, and `save` writes the answer in that same
transaction (`SPD-R26`), so a run that failed halfway leaves neither a half-written answer nor a
withdrawal behind.

**A household that is not set up answers nothing**, and a read with nothing to answer with is the
same: no run, and no row written (`IDN-R01`).

**Every run leaves its own record.** `INS-R10` has a rule's silence told apart from its having
said nothing, and `INS-R09`'s "once a day" is decided from the same rows, so this is where the
two meet: the run's reports are written in the transaction that holds its answer, whichever of
the four moments asked for the run.
"""

from __future__ import annotations

from spendle.insights.application.ports import Database, TheHouseholdOfTheRun
from spendle.insights.application.survey import ReadTheSurvey
from spendle.insights.domain.engine import (
    RuleReport,
    RunOutcome,
    run_the_rules,
    the_engine_run,
)
from spendle.insights.domain.rules.bank_fees import BankFees
from spendle.insights.domain.rules.bill_earlier_or_extra import BillEarlierOrExtra
from spendle.insights.domain.rules.category_above_usual import CategoryAboveUsual
from spendle.insights.domain.rules.duplicate_subscription import DuplicateSubscription
from spendle.insights.domain.rules.new_repeating_charge import NewRepeatingCharge
from spendle.insights.domain.rules.price_increased import PriceIncreased
from spendle.insights.domain.survey import Survey
from spendle.shared.domain.clock import Clock


class RunTheInsights:
    """`INS-R07` to `INS-R14`: one run -- the household read, the rules asked, the answer stored."""

    def __init__(
        self,
        *,
        household: TheHouseholdOfTheRun,
        survey: ReadTheSurvey,
        database: Database,
        clock: Clock,
    ) -> None:
        """`INS-R07`, `SPD-R26`: a run's parts -- who it is for, what it reads, where it writes."""
        self._household = household
        self._survey = survey
        self._database = database
        self._clock = clock

    async def __call__(self) -> RunOutcome | None:
        """`INS-R07` to `INS-R14`: the run's answer, or nothing where there is no run to make.

        `INS-R09`, `INS-R10`: the record of the run is written in the same transaction as its
        answer, so a run and the word that it happened commit together or not at all (`SPD-R26`) —
        and a run that failed leaves neither, which is what lets the day's job try it again.
        """
        found = await self._household.the_one()
        if found is None:
            return None
        household_id, _zone = found
        survey = await self._survey()
        if survey is None:
            return None
        async with self._database.repositories() as repositories:
            known = await repositories.insights.known_of_household(household_id)
            outcome = the_engine_run(
                household_id=household_id,
                reports=the_six_rules(survey),
                known=known,
                clock=self._clock,
            )
            await repositories.insight_runs.record(
                household_id=household_id, reports=outcome.reports
            )
            await repositories.insights.save(outcome)
        return outcome


def the_six_rules(survey: Survey) -> tuple[RuleReport, ...]:
    """`INS-R06`, `INS-R08`: the six rules of version 1, asked in one fixed order."""
    return run_the_rules(
        rules=[
            PriceIncreased(),
            DuplicateSubscription(),
            CategoryAboveUsual(),
            BillEarlierOrExtra(),
            NewRepeatingCharge(),
            BankFees(),
        ],
        survey=survey,
    )
