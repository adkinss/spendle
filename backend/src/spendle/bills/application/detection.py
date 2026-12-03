"""One run of detection over what is stored: `BIL-R07`, `BIL-R09`.

`spendle.bills.domain.detection` is the computation over rows; this is the run around it — the
three reads a run is made of, in one transaction (`SPD-R26`), and the one write it makes.

**Three reads, each another area's answer.** The rows that take part are read through the accounts
area's port (`BIL-R01`), the ids of the income categories through the categories area's
(`BIL-R06`), and the dismissals that still hold are this area's own (`BIL-R12`). The mark a group
is refused by is made in this area's domain from the ids rather than by a join written here, so
what "income" means stays where the kind is defined.

**The run is the household's, not a member's.** Detection is a computation and a proposal
(`BIL-R09`), so it takes a household and a clock and no viewer: `BIL-R07` asks for one candidate
per merchant, account and cadence however often detection runs, and two members' runs answering
differently would break exactly that. The scope a *read* is limited to — which bills a member may
see — is `BIL-R36`, applied where the read is served (`spendle.bills.application.readable`); this
run has none, because a proposal is not a read.

**What a run does not do.** It creates no bill, no due date and no change to any transaction
(`BIL-R09`): the only table it writes is the candidates one, and the only rows it touches there
are the groups it found. A group a dismissal still keeps away is not written at all, so a proposal
a member refused does not come back on the next run — and a group whose window has run out is
proposed again, which is the same code path with a different answer from `BIL-R12`.
"""

from __future__ import annotations

from spendle.bills.application.ports import Database
from spendle.bills.domain.candidates import StoredCandidate, stored_candidate
from spendle.bills.domain.detection import detect_candidates, with_the_income_mark
from spendle.bills.domain.dismissals import keys_in_force
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id


class RunDetection:
    """`BIL-S06`, `BIL-R07` to `R09`: what repeats among the household's transactions, stored."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, household_id: str) -> list[StoredCandidate]:
        """`BIL-R07`: the candidates this run found, each written as the one row for its group.

        The answer is what the store now holds for the groups this run found, whether each was
        written for the first time or found again — the store's `store` keeps the id and
        `first_seen_at` of a row already there, and a run has no view of which of the two
        happened.
        """
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            rows = await repositories.recurring.rows_of_household(household_id)
            income = await repositories.income_categories.income_category_ids(
                household_id=household_id
            )
            away = keys_in_force(
                await repositories.dismissals.all_of_household(household_id), now=now
            )
            stored: list[StoredCandidate] = []
            for found in detect_candidates(with_the_income_mark(rows, income_category_ids=income)):
                if (found.merchant, found.account_id, found.cadence) in away:
                    continue
                stored.append(
                    await repositories.candidates.store(
                        stored_candidate(
                            found, id=new_id(self._clock), household_id=household_id, at=now
                        )
                    )
                )
        return stored
