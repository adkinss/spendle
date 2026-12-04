"""The refusals of the insights area, each with a code a client can branch on.

One so far, added by slice 7.4a: an act a member makes on a finding that is not in their household.
It is a `NotFound` from `shared/domain` like every other area's, so the API layer translates it in
one place rather than it becoming an accidental 500 (`SPD-R27`).


The sentence an id that names another household's finding and one that names nothing get is the
same, for the reason `BillNotFound` gives: a difference between them would say that a finding the
member may not read exists (`INS-R13`).
"""

from __future__ import annotations

from spendle.shared.domain.errors import NotFound, ValidationFailed


class InsightNotFound(NotFound):
    """A finding that is not there, in the viewer's own household (`INS-R22`)."""

    code = "insight_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such insight.")


class InvalidSnoozeWindow(ValidationFailed):
    """`INS-R24`: a snooze lasts at least a day and at most ninety.

    The window is refused where the act is made rather than at the row: the table's own check
    refuses a window of nought and one longer than ninety as well, and a member whose request the
    database refused would read a failure rather than a sentence about the number they sent. The
    field is the days, because that is the one thing about this act a form can mark.


    The limit is passed in rather than named here, because the rule that owns the number lives in
    `spendle.insights.domain.states` and this module would then import it — and that module raises
    this one, so the two would import each other.
    """

    code = "invalid_snooze_window"
    field = "days"

    def __init__(self, most_days: int) -> None:
        super().__init__(f"A snooze lasts between one day and {most_days} days.")


class UnknownInsightFilter(ValidationFailed):
    """`INS-R28`: the list's filters are the vocabulary's own words, and a third word is refused.

    A state filter is one of the three states and a rule filter one of the six rules, and each is a
    word this application already has (`spendle.insights.domain.states.State`,
    `spendle.insights.domain.insight.RuleName`). A word outside them is refused rather than ignored,
    because a client that asked to narrow the list and was handed the whole of it would have no way
    to tell that its filter did nothing — and the field is named so a form can mark the control that
    sent it.
    """

    code = "unknown_insight_filter"

    def __init__(self, *, field: str, word: str) -> None:
        super().__init__(f"There is nothing to filter by called {word!r}.")
        self.field = field
