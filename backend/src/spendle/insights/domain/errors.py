"""The refusals of the insights area, each with a code a client can branch on.

One so far, added by slice 7.4a: an act a member makes on a finding that is not in their household.
It is a `NotFound` from `shared/domain` like every other area's, so the API layer translates it in
one place rather than it becoming an accidental 500 (`SPD-R27`).

The sentence an id that names another household's finding and one that names nothing get is the
same, for the reason `BillNotFound` gives: a difference between them would say that a finding the
member may not read exists (`INS-R13`).
"""

from __future__ import annotations

from spendle.shared.domain.errors import NotFound


class InsightNotFound(NotFound):
    """A finding that is not there, in the viewer's own household (`INS-R22`)."""

    code = "insight_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such insight.")
