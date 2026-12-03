"""The findings a member reads and answers: `BIL-S10`, `BIL-S11` and `BIL-S13` over HTTP.

Three routes. The read is the proposals no bill has come from yet (`BIL-R11`), scoped by `BIL-R36`
(`spendle.bills.application.candidates`), and the two acts are the alternatives that requirement
names: a confirmation, which makes a bill of the candidate, and a dismissal, which records the
household's no (`BIL-R12`).

**A confirmation carries the four prefills `BIL-R14` makes editable**, and nothing else — the
description, the expected amount, the cadence and the account. A member wanting to change a fact
`BIL-R19` names rather than one of those four changes the bill afterwards, which is the act that
requirement gives them; accepting those fields here would be a second route to the same write.
`model_fields_set` is again what says which of the four the request carried, so a confirmation that
sends nothing is `BIL-R14`'s four prefills and one that sends one of them corrects that one.

**Where a proposal comes from is not a route.** `BIL-R07` makes detection a repeatable computation
over stored transactions and `BIL-R09` says it proposes rather than writes, so there is no "look for
findings" route here: a run is the worker's or an import's (`PLAN.md` phase 5's open question, noted
where the phase ends). What this module serves is what a run left behind.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.bills.api.bills import (
    CREATED,
    THE_DOMAINS_NAME_OF,
    the_amount_a_request_sent,
)
from spendle.bills.api.facts import (
    CandidatesFacts,
    MadeBillFacts,
    MadeDismissalFacts,
    bill_facts,
    candidate_facts,
    made_dismissal_facts,
)
from spendle.bills.api.viewer import RequestViewer
from spendle.bills.application.bills import ConfirmCandidate, DismissCandidate
from spendle.bills.application.candidates import ReadCandidates
from spendle.bills.domain.bills import BillChanges
from spendle.shared.domain.clock import Clock

CANDIDATES_PATH = "/api/bill-candidates"


class CandidateConfirmation(BaseModel):
    """`BIL-R14`: the four prefills a member may correct while confirming a proposal.

    Every field is optional and the two that have no nothing — the amount and the date — are text
    the route parses, so a correction carries the same shape a member typed and a value that is not
    one is the domain's own refusal (`SPD-R27`). A field the request does not send is a prefill the
    member accepted as it stands.
    """

    model_config = ConfigDict(extra="forbid")

    description: str | None = None
    expected_amount: str | None = None
    cadence: str | None = None
    account_id: str | None = None

    def changes(self) -> BillChanges:
        """`BIL-R14`: the prefills this request corrected, and no others.

        The amount's name is the one that differs between the two sides, and it is translated the
        same way a change's own is (`spendle.bills.api.bills.THE_DOMAINS_NAME_OF`), so a corrected
        amount is a field the bill's rule moves rather than one it ignores.
        """
        return BillChanges(
            sent=frozenset(
                THE_DOMAINS_NAME_OF.get(field, field) for field in self.model_fields_set
            ),
            description=self.description,
            expected_amount_minor=the_amount_a_request_sent(self.expected_amount),
            cadence=self.cadence,
            account_id=self.account_id,
        )


def candidates_router(
    *,
    viewer_for: RequestViewer,
    read_candidates: ReadCandidates,
    confirm_candidate: ConfirmCandidate,
    dismiss_candidate: DismissCandidate,
    clock: Clock,
) -> APIRouter:
    """The router over the proposals, the confirmation that makes a bill and the dismissal.

    The clock is here for one fact: `BIL-R12`'s window. A dismissal's answer names the instant the
    group comes back on its own, which is the record's own six months read at the moment of the act
    — the same `as_shown` the dismissals list is built with, so the two cannot disagree.
    """
    router = APIRouter()

    @router.get(CANDIDATES_PATH, response_model=None)
    async def the_findings(request: Request) -> Response:
        """`BIL-S10`, `BIL-S13`, `BIL-R11`: the proposals no bill has come from yet."""
        viewer = await viewer_for(request)
        held = await read_candidates(viewer=viewer)
        return JSONResponse(
            CandidatesFacts(candidates=[candidate_facts(one) for one in held]).model_dump()
        )

    @router.post(f"{CANDIDATES_PATH}/{{candidate_id}}/confirm", response_model=None)
    async def confirm_a_candidate(
        request: Request, candidate_id: str, submission: CandidateConfirmation
    ) -> Response:
        """`BIL-S10`, `BIL-R11`, `BIL-R14`: the four prefills, and the bill they make."""
        viewer = await viewer_for(request, writes=True)
        made = await confirm_candidate(
            viewer=viewer, candidate_id=candidate_id, changes=submission.changes()
        )
        return JSONResponse(MadeBillFacts(bill=bill_facts(made)).model_dump(), status_code=CREATED)

    @router.post(f"{CANDIDATES_PATH}/{{candidate_id}}/dismiss", response_model=None)
    async def dismiss_a_candidate(request: Request, candidate_id: str) -> Response:
        """`BIL-S11`, `BIL-R11`, `BIL-R12`: the record of the household's no, for six months."""
        viewer = await viewer_for(request, writes=True)
        recorded = await dismiss_candidate(viewer=viewer, candidate_id=candidate_id)
        return JSONResponse(
            MadeDismissalFacts(
                dismissal=made_dismissal_facts(recorded, now=clock.now())
            ).model_dump(),
            status_code=CREATED,
        )

    return router
