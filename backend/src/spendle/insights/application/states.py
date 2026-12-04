"""A member's act on a finding, and the read that answers for that member: `INS-R22` to `INS-R25`.

Slice 7.4a. Every rule is in `spendle.insights.domain.states`; what is here is the order and the
read — which finding the act is about, what is written with it, and what the member who asked sees
afterwards (`SPD-R26`). `INS-R30`'s freshness arrives with 7.4e, and all three of these answers
carry it: what a member sees of one finding is where the data behind it belongs, and an act that
answers with a finding is an answer about that finding.


**A `VIEWER` may act, and nothing here asks whether they may write.** Every other act in this
application is refused to a `VIEWER` before any data is read (`IDN-R50`), and `INS-R25` is explicit
that this one is not: a state is a preference about the member's own view rather than a change to
money data, so `require_can_write` is deliberately not called. What *is* scoped is the household:
the finding is looked for among the viewer's own, and one that is not there is refused exactly as
one that is nobody's (`INS-R13`'s account scope arrives with the list in 7.4c).


**The act is one commit.** The state row and the trail's record of the act (`IDN-R51`) are written
in the same transaction, so a member's answer is never half-recorded — and a refused act leaves
neither behind it.

"""

from __future__ import annotations

from datetime import datetime

from spendle.insights.application.ports import Database, Repositories
from spendle.insights.domain.errors import InsightNotFound
from spendle.insights.domain.insight import EvidenceKind, Insight
from spendle.insights.domain.states import (
    SeenInsight,
    dismissing,
    snoozing,
    the_state_a_member_sees,
)
from spendle.insights.domain.the_list import the_findings_in_reach, the_references
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`: the two acts this area adds to the trail, each under its own name.
INSIGHT_DISMISSED_KIND = "insight_dismissed"
INSIGHT_SNOOZED_KIND = "insight_snoozed"


class ReadOneInsight:
    """`INS-R22`: one finding, as the member asking sees it.

    The finding is the household's own record, so what is read is the household's insights and the
    id picks one out; the state is the member's, which is why two members reading one finding get
    two answers (`INS-R22`). A member who has not acted sees it `OPEN`, which is no row at all —
    so a read of a finding nobody has touched writes nothing.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, insight_id: str) -> SeenInsight:
        """The finding with this member's state of it, or the refusal that it is not there."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            insight = await _the_insight(repositories, viewer=viewer, insight_id=insight_id)
            act = await repositories.states.the_act_of(
                insight_id=insight.id, member_id=viewer.member_id
            )
            synced = await repositories.last_sync.the_last_successful_sync(viewer=viewer)
            return the_state_a_member_sees(insight=insight, act=act, now=now, synced=synced)


class DismissTheInsight:
    """`INS-S25`, `INS-R23`: a member says this finding is not for them, and it stays said.

    The act is set against the evidence as it stands now, because that is what the state means: the
    next run whose evidence has moved makes the finding a new one to this member (`INS-R23`), and a
    run that finds the same thing leaves their answer where it is. The reason is optional and is the
    words they gave (`INS-R22`).
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, insight_id: str, reason: str | None = None
    ) -> SeenInsight:
        """The finding as the member now sees it, with the act recorded behind it."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            insight = await _the_insight(repositories, viewer=viewer, insight_id=insight_id)
            act = dismissing(insight=insight, member_id=viewer.member_id, reason=reason, at=now)
            await repositories.states.set_the_act(insight_id=insight.id, act=act)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=INSIGHT_DISMISSED_KIND,
                at=now,
                details={"insight_id": insight.id, "rule": insight.rule.value},
            )
            synced = await repositories.last_sync.the_last_successful_sync(viewer=viewer)
            return the_state_a_member_sees(insight=insight, act=act, now=now, synced=synced)


class SnoozeTheInsight:
    """`INS-S27`, `INS-R24`: a member says not now, for a window of their own choosing.

    The window is at most ninety days and at least one, and the refusal for anything else comes from
    `spendle.insights.domain.states` before anything is written — so an act the database's own check
    would refuse is never attempted. Like dismissing, this asks nothing about writing (`INS-R25`),
    and it is set against the evidence as it stands now, which is why a finding whose evidence has
    moved while the window stands is one the member sees again (`INS-R23`).


    The window is recorded in the trail along with the rule, because `IDN-R51` keeps what was done
    rather than only that something was: a member reading their own trail can see how long they
    asked for without the state row, which holds only the window's end.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, insight_id: str, days: int, reason: str | None = None
    ) -> SeenInsight:
        """The finding as the member now sees it, with the window they set recorded behind it."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            insight = await _the_insight(repositories, viewer=viewer, insight_id=insight_id)
            act = snoozing(
                insight=insight, member_id=viewer.member_id, reason=reason, at=now, days=days
            )
            await repositories.states.set_the_act(insight_id=insight.id, act=act)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=INSIGHT_SNOOZED_KIND,
                at=now,
                details={
                    "insight_id": insight.id,
                    "rule": insight.rule.value,
                    "days": days,
                    "snoozed_until": _as_text(act.snoozed_until),
                },
            )
            synced = await repositories.last_sync.the_last_successful_sync(viewer=viewer)
            return the_state_a_member_sees(insight=insight, act=act, now=now, synced=synced)


def _as_text(instant: datetime | None) -> str | None:
    """A trail record holds text, so an instant goes in as the ISO form every record uses."""
    return None if instant is None else instant.isoformat()


async def _the_insight(repositories: Repositories, *, viewer: Viewer, insight_id: str) -> Insight:
    """`INS-R22`, `INS-R13`: the finding among this household's own, or the refusal there is none.

    A finding is looked for among the household's whole set rather than by a lookup of its own,
    because that is the read the run already makes and the one the list makes in 7.4c: an id is a
    key into the viewer's own findings, so an id naming another household's finding is refused with
    the same sentence as one that names nothing at all.


    `INS-R13` is applied here, to the one finding an act or a single read is about, because that
    requirement is about what a viewer is *returned*: a finding resting on an account they may not
    read is one they are not told of, by id no more than in a list — and an act that accepted one
    would say the account exists, which is the same leak. The two refusals are one sentence
    (`ACC-R12`, `IDN-R49`), so nothing about the difference can be read from the answer.
    """
    held = await repositories.insights.known_of_household(viewer.household_id)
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
    for insight in in_reach:
        if insight.id == insight_id:
            return insight
    raise InsightNotFound()
