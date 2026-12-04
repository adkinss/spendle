"""The list a member reads: `INS-R13`, `INS-R26` to `INS-R29`.

Slices 7.4c to 7.4e. Every rule is in `spendle.insights.domain.the_list`; what is here is the order
and the read — which findings this member may be told of, what each one is to them, the page, the
totals, the counts per rule and the savings figure they read (`SPD-R26`).


**The reach comes before the states.** A finding out of reach (`INS-R13`) is dropped from the
household's list before any state is read, so it is absent from the page, from the open total and
from the counts of what is hidden — `ACC-R11`'s "as if it did not exist" is an absence from the
answer, and a total that mentioned one would be the answer it forbids.


**Two sets of ids, asked of the area that owns each row.** The question is about the rows a finding
cites, and a finding cites transactions, bills or months. A month is in no account, so it is never
asked about; the other two are asked of the accounts area and the bills area, which is why the ports
are two rather than one (`PLAN.md` section 3, and no adapter here reads another area's tables). What
arrives back is ids, and what leaves is a verdict about a finding — the rule stays in the domain.


**The savings figure follows the state and not the page.** `INS-R29` sums "the insights in the state
the viewer is looking at", so what is summed is the ordered list narrowed by the state alone:
7.4d's rule filter moves the page and leaves this number, which is what a screen's strip is for. The
freshness every row names (`INS-R30`) is one read of the sync area's answer, made once and given to
each row, because it is one household's instant rather than one per finding.

"""

from __future__ import annotations

from spendle.insights.application.ports import Database
from spendle.insights.domain.insight import EvidenceKind
from spendle.insights.domain.states import the_state_a_member_sees
from spendle.insights.domain.the_list import (
    NOTHING_ASKED_FOR,
    InsightFilters,
    TheList,
    the_counts_per_rule,
    the_findings_in_reach,
    the_order_of,
    the_references,
    the_rows_a_member_asked_for,
    the_savings_of,
    the_totals_of,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.pagination import paginate
from spendle.shared.domain.viewer import Viewer


class ReadTheList:
    """`INS-S29` to `INS-S31`, `INS-S13`: the findings a member may read, with their totals.

    The page is a window over the whole ordered list, and the totals are over the whole list as
    well, because `INS-R26`'s count is what a screen says above the page rather than about it.
    `limit` and `offset` are the caller's, which is what `spendle.shared.domain.pagination` asks of
    every list here: no requirement in `007` sets a page size, so this read does not invent one.

    `filters` defaults to nothing asked for, which is the whole list: `INS-R28` makes the filter
    optional in the sense a screen makes it optional — its "All" chip is no filter at all — so a
    caller with no filter to apply is the ordinary call rather than a second one.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        limit: int,
        offset: int,
        filters: InsightFilters = NOTHING_ASKED_FOR,
    ) -> TheList:
        """`INS-R26` to `INS-R29`: one page of the rows asked for, with the totals and counts."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            held = await repositories.insights.known_of_household(viewer.household_id)
            acts = await repositories.states.the_acts_of(
                household_id=viewer.household_id, member_id=viewer.member_id
            )
            synced = await repositories.last_sync.the_last_successful_sync(viewer=viewer)
            in_reach = the_findings_in_reach(
                held,
                readable_transactions=await repositories.readable_transactions.among(
                    the_references(held, EvidenceKind.TRANSACTION),
                    household_id=viewer.household_id,
                    member_id=viewer.member_id,
                ),
                readable_bills=await repositories.readable_bills.among(
                    the_references(held, EvidenceKind.BILL),
                    household_id=viewer.household_id,
                    member_id=viewer.member_id,
                ),
            )
        seen = [
            the_state_a_member_sees(insight=one, act=acts.get(one.id), now=now, synced=synced)
            for one in in_reach
        ]
        ordered = the_order_of(seen)
        looked_at = the_rows_a_member_asked_for(ordered, InsightFilters(state=filters.state))
        return TheList(
            page=paginate(
                the_rows_a_member_asked_for(ordered, filters), limit=limit, offset=offset
            ),
            totals=the_totals_of(ordered),
            savings=the_savings_of(looked_at),
            per_rule=the_counts_per_rule(ordered),
        )
