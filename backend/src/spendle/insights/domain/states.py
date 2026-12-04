"""What one member sees of one finding, and the one act this slice adds (`INS-R22` to `INS-R25`).

**Three words, one of them not stored.** `INS-R22` names `OPEN`, `DISMISSED` and `SNOOZED`, and the
table of `0015` keeps only the two a member reaches by an act: open is no row at all, which is why a
finding nobody has acted on costs nothing to hold. `State` is the one list of the three, and the
adapter's check takes the two stored ones from it rather than writing them again.

**A state is a reading, not a column.** `the_state_a_member_sees` is `INS-R23` and `INS-R24` in one
place, and both are the same idea: a row is a member's answer *to the evidence they were shown*, so
a finding whose evidence has moved is a different finding to them and is open again, and a snooze
whose window has passed is no longer hidden. Nothing here writes: a run over data that changed
leaves the member's row where it is, and the row is simply not what the member sees any more.

**A reason is the words they gave.** `INS-R22` records the reason with the member and the time, and
the table refuses text that is only whitespace (`0015`'s checks), so a member who typed spaces
gave none: the trimming happens here, where the fact is made, rather than at the row that would
refuse it.


**The data behind a finding travels with what the member sees of it.** `INS-R30` has every insight
name when the data behind it was last refreshed, and `INS-S33`'s read is the read of *one* insight —
so the freshness is part of `SeenInsight` rather than a fact about a list, and the same record every
other crossing of this area names crosses here too (`spendle.shared.domain.syncing`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from spendle.insights.domain.errors import InvalidSnoozeWindow
from spendle.insights.domain.insight import Insight
from spendle.shared.domain.syncing import SyncedData


class State(StrEnum):
    """`INS-R22`: the three states of one member's view of one finding."""

    OPEN = "OPEN"
    DISMISSED = "DISMISSED"
    SNOOZED = "SNOOZED"


#: `INS-R22`: the two states a member reaches by an act, which are the only two a row holds.
STORED_STATES: tuple[State, ...] = tuple(one for one in State if one is not State.OPEN)

#: `INS-R24`: the longest a snooze may last, in days. The limit is written here, where the rule is,
#: and the table's own check on the window takes its seconds from this number rather than naming
#: ninety again — so a rule and a constraint that disagreed would be one edit rather than two.
THE_MOST_DAYS_OF_A_SNOOZE = 90


@dataclass(frozen=True)
class Act:
    """`INS-R22`: one member's act on one finding, as the row the table holds keeps it.

    The member whose view it is, the word they set, the reason they gave where they gave any, the
    instant it was set, the window a snooze carries and nothing else does, and the fingerprint of
    the evidence they acted against — the one fact that makes `INS-R23`'s return possible.
    """

    member_id: str
    state: State
    reason: str | None
    set_at: datetime
    snoozed_until: datetime | None
    evidence_fingerprint: str


@dataclass(frozen=True)
class SeenInsight:
    """`INS-R22`, `INS-R30`: a finding as one member sees it — its state, and the data behind it.

    The insight is the household's own record, which every member sees the same facts of; what
    differs between two members is this record's state and the words that came with it.

    `synced` is `INS-R30`'s other half: when the data behind the finding was last written. It is one
    instant for every finding of one household — the household's last successful sync — and it is
    carried on the row rather than on a list's answer because the requirement is about *the
    insight*, and because the read of one finding answers with this same record. A household nothing
    has ever synced for has nothing to name, which is the absence and not an age of nought.
    """

    insight: Insight
    state: State
    synced: SyncedData
    reason: str | None = None
    set_at: datetime | None = None
    snoozed_until: datetime | None = None

    @property
    def severity_text(self) -> str:
        """`INS-R31`, `SPD-R34`: the severity as the words a screen shows it in.

        An insight is readable as text, so the words come from the severity itself rather than from
        a screen that would otherwise invent them (`SPD-R21`). The glyph and the card's edge the
        approved sheet draws beside them are the sheet's own — the division `BIL-R31` settled for a
        bill's state, and the reason `INS-S34`'s rendering half is proven where the screens are.
        """
        return self.insight.severity.in_words


def the_reason_they_gave(reason: str | None) -> str | None:
    """`INS-R22`: the words a member gave, or nothing at all when they gave none."""
    if reason is None:
        return None
    trimmed = reason.strip()
    return trimmed or None


def dismissing(*, insight: Insight, member_id: str, reason: str | None, at: datetime) -> Act:
    """`INS-S25`, `INS-R22`: the act of dismissing, set against the evidence as it stands now.

    The fingerprint is read off the insight rather than passed in, so an act can only ever be set
    against the evidence the member is being shown.
    """
    return Act(
        member_id=member_id,
        state=State.DISMISSED,
        reason=the_reason_they_gave(reason),
        set_at=at,
        snoozed_until=None,
        evidence_fingerprint=insight.evidence_fingerprint,
    )


def snoozing(
    *, insight: Insight, member_id: str, reason: str | None, at: datetime, days: int
) -> Act:
    """`INS-S27`, `INS-R24`: the act of snoozing, with the window it is set for.

    The window is the instant plus the days the member asked for, and the days are refused here
    when they are fewer than one or more than `THE_MOST_DAYS_OF_A_SNOOZE`: a window of nought days
    is a snooze that hides nothing, and the table's own check refuses it as well, so the refusal a
    member reads comes from the rule rather than from a constraint they could never act on.

    Like `dismissing`, the fingerprint is read off the insight, so the act is always set against the
    evidence the member is being shown — which is what makes a finding whose evidence has moved
    visible to them again even while their window stands (`INS-R23`).
    """
    if days < 1 or days > THE_MOST_DAYS_OF_A_SNOOZE:
        raise InvalidSnoozeWindow(THE_MOST_DAYS_OF_A_SNOOZE)
    return Act(
        member_id=member_id,
        state=State.SNOOZED,
        reason=the_reason_they_gave(reason),
        set_at=at,
        snoozed_until=at + timedelta(days=days),
        evidence_fingerprint=insight.evidence_fingerprint,
    )


def the_state_a_member_sees(
    *, insight: Insight, act: Act | None, now: datetime, synced: SyncedData
) -> SeenInsight:
    """`INS-R23`, `INS-R24`, `INS-R30`: the finding, as this member sees it at this instant.

    Three ways a member sees a finding open: they have never acted on it, its evidence has moved
    since they did (`INS-R23`), or their snooze has run out (`INS-R24`). Otherwise the words are
    theirs: the state of their row, with the reason and the instants the row recorded. Whichever way
    it comes out, the finding names the data behind it (`INS-R30`), which is the same instant for
    every finding of the household — so no branch of this decides anything about it.
    """
    if act is None or act.evidence_fingerprint != insight.evidence_fingerprint:
        return SeenInsight(insight=insight, state=State.OPEN, synced=synced)
    if act.state is State.SNOOZED and act.snoozed_until is not None and now >= act.snoozed_until:
        return SeenInsight(insight=insight, state=State.OPEN, synced=synced)
    return SeenInsight(
        insight=insight,
        state=act.state,
        synced=synced,
        reason=act.reason,
        set_at=act.set_at,
        snoozed_until=act.snoozed_until,
    )
