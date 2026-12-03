"""The acts on one of a bill's dates: `BIL-S24`, `S29` and `S33` over HTTP.

Four routes, all addressed by the date rather than by the bill, because a date is what a member is
looking at when they act: a skip (`BIL-R30`), a link and the unlink that takes it back (`BIL-R26`),
and the read of the payments near that date that did not pay it (`BIL-R22`, and `BIL-R34`'s second
way into a price change).

**A link names the transaction, and the route checks nothing about it.** Which rows may be tied to a
date is the act's own decision (`spendle.bills.application.prices.LinkTransaction`): the date has to
be one nobody has answered, the row has to be one the member may read (`ACC-R12`), and the price
entry is written only when the amount is outside the tolerance (`BIL-R34`). This module passes the
id on and answers with the date as it stands.

**The unlink is a `DELETE` on the same address**, which is what it is: the payment taken off the
date, with the refusal recorded so the rule leaves that pair alone from then on (`BIL-R27`) and the
act in the trail (`BIL-R38`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.bills.api.facts import (
    LinkCandidatesFacts,
    MadeOccurrenceFacts,
    link_candidate_facts,
    occurrence_facts,
)
from spendle.bills.api.viewer import RequestViewer
from spendle.bills.application.matching import ReadLinkCandidates, UnlinkTransaction
from spendle.bills.application.prices import LinkTransaction
from spendle.bills.application.states import SkipOccurrence

OCCURRENCES_PATH = "/api/bill-occurrences"


class LinkSubmission(BaseModel):
    """`BIL-R26`: the transaction a member ties to a date, and nothing else."""

    model_config = ConfigDict(extra="forbid")

    transaction_id: str


def occurrences_router(
    *,
    viewer_for: RequestViewer,
    read_link_candidates: ReadLinkCandidates,
    link_transaction: LinkTransaction,
    unlink_transaction: UnlinkTransaction,
    skip_occurrence: SkipOccurrence,
) -> APIRouter:
    """The router over one date: its link, its skip, and the rows near it that did not pay it."""
    router = APIRouter()

    @router.get(f"{OCCURRENCES_PATH}/{{occurrence_id}}/link-candidates", response_model=None)
    async def the_rows_near_a_date(request: Request, occurrence_id: str) -> Response:
        """`BIL-S33`, `BIL-R22`, `BIL-R34`: the payments near this date, and what each failed."""
        viewer = await viewer_for(request)
        near = await read_link_candidates(viewer=viewer, occurrence_id=occurrence_id)
        return JSONResponse(
            LinkCandidatesFacts(candidates=[link_candidate_facts(one) for one in near]).model_dump()
        )

    @router.post(f"{OCCURRENCES_PATH}/{{occurrence_id}}/link", response_model=None)
    async def link_a_transaction(
        request: Request, occurrence_id: str, submission: LinkSubmission
    ) -> Response:
        """`BIL-S33`, `BIL-R26`, `BIL-R34`: the payment tied to the date, and its price entry."""
        viewer = await viewer_for(request, writes=True)
        paid = await link_transaction(
            viewer=viewer, occurrence_id=occurrence_id, transaction_id=submission.transaction_id
        )
        return JSONResponse(MadeOccurrenceFacts(occurrence=occurrence_facts(paid)).model_dump())

    @router.delete(f"{OCCURRENCES_PATH}/{{occurrence_id}}/link", response_model=None)
    async def unlink_a_transaction(request: Request, occurrence_id: str) -> Response:
        """`BIL-S24`, `BIL-R26`, `BIL-R27`: the date opens, and the pair is left alone after."""
        viewer = await viewer_for(request, writes=True)
        opened = await unlink_transaction(viewer=viewer, occurrence_id=occurrence_id)
        return JSONResponse(MadeOccurrenceFacts(occurrence=occurrence_facts(opened)).model_dump())

    @router.post(f"{OCCURRENCES_PATH}/{{occurrence_id}}/skip", response_model=None)
    async def skip_a_date(request: Request, occurrence_id: str) -> Response:
        """`BIL-S29`, `BIL-R30`: the date a member marks as one not to expect or count."""
        viewer = await viewer_for(request, writes=True)
        skipped = await skip_occurrence(viewer=viewer, occurrence_id=occurrence_id)
        return JSONResponse(MadeOccurrenceFacts(occurrence=occurrence_facts(skipped)).model_dump())

    return router
