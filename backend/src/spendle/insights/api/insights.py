"""The four routes of this area: the list, one finding, and the two acts under it.

`INS-S29` to `S34` over HTTP, and `INS-S28`'s first half. Four readings of the routes are worth
saying out loud.



**The list is one route with a window and two filters.** `INS-R27` makes it pageable and `INS-R28`
makes it filterable, so `GET /api/insights` takes `limit`, `offset`, `state` and `rule`. The window
is the caller's, because no requirement sets a page size (`spendle.shared.domain.pagination`), and
a window that cannot mean anything is refused by the rule that pages rather than by a route that
invented a second opinion about it. The two filters are optional and are the vocabulary's own words.



**Nothing asks a role, because neither act is a role's.** `INS-R25` makes dismissing and snoozing
open to a `VIEWER`: they are preferences about a member's own view of the money data rather than
changes to it. So both `POST`s pass `writes=True` for the session's own token (`IDN-R41`) and
nothing passes a role — the use cases do not ask one and the routes do not either.



**One finding and an act on it answer with the same record.** `ReadOneInsight`, `DismissTheInsight`
and `SnoozeTheInsight` all answer with what the member now sees (`INS-R22`, `INS-R30`), so the three
routes are told to a client in one shape and a card redrawn after an act is drawn from the answer
that act gave.



**Nothing here runs the engine except one route, and that route says what a run is.** `INS-R09`'s
first three moments are events another act knows about — a sync, an import, a new day — and each of
those is 7.4g2's business beside the act that owns it, not this file's. The fourth is an ask, so
this is where it lives: `POST /api/insights/run` recomputes and answers `204`, because a run's own
answers are served nowhere yet and a response shape no requirement names would be one this area
invented.
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.insights.api.facts import seen_finding_facts, the_list_facts
from spendle.insights.api.viewer import RequestViewer
from spendle.insights.application.on_demand import RunTheInsightsOnDemand
from spendle.insights.application.states import (
    DismissTheInsight,
    ReadOneInsight,
    SnoozeTheInsight,
)
from spendle.insights.application.the_list import ReadTheList
from spendle.insights.domain.errors import UnknownInsightFilter
from spendle.insights.domain.insight import RuleName
from spendle.insights.domain.states import State
from spendle.insights.domain.the_list import InsightFilters

#: `INS-R27`, `INS-R28`: the one address a screen reads findings from. One finding and the two acts
#: on it hang under it, which is the shape the bills area gives a bill and its state moves.
INSIGHTS_PATH = "/api/insights"
#: `INS-R09`, `IDN-R41`: the one address a member asks for a recomputation at. It hangs under the
#: list, because it is about the household's findings rather than about one of them.
THE_RUN_PATH = f"{INSIGHTS_PATH}/run"
#: An act that changed something and has nothing to hand back (`POST /api/me/password`'s answer).
ENDED = 204


def the_state_a_request_asked_for(word: str | None) -> State | None:
    """`INS-R28`: the state filter as one of the three states, or nothing asked for."""
    if word is None:
        return None
    try:
        return State(word)
    except ValueError as refused:
        raise UnknownInsightFilter(field="state", word=word) from refused


def the_rule_a_request_asked_for(word: str | None) -> RuleName | None:
    """`INS-R28`: the rule filter as one of the six rules, or nothing asked for."""
    if word is None:
        return None
    try:
        return RuleName(word)
    except ValueError as refused:
        raise UnknownInsightFilter(field="rule", word=word) from refused


class Dismissal(BaseModel):
    """`INS-R22`: what a dismissal carries — the reason a member gave, where they gave one."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = None


class Snooze(BaseModel):
    """`INS-R24`: a snooze's window, and the reason the member gave, if they gave one."""

    model_config = ConfigDict(extra="forbid")

    days: int
    reason: str | None = None


def insights_router(
    *,
    viewer_for: RequestViewer,
    read_the_list: ReadTheList,
    read_one_insight: ReadOneInsight,
    dismiss_the_insight: DismissTheInsight,
    snooze_the_insight: SnoozeTheInsight,
    run_the_insights_on_demand: RunTheInsightsOnDemand,
) -> APIRouter:
    """The router over the findings a member reads, the two acts one has and the ask for a run."""
    router = APIRouter()

    @router.get(INSIGHTS_PATH, response_model=None)
    async def the_insights(
        request: Request,
        limit: int,
        offset: int,
        state: str | None = Query(None),
        rule: str | None = Query(None),
    ) -> Response:
        """`INS-S29` to `S34`, `INS-R26` to `R31`: one page of the findings this member may read."""
        viewer = await viewer_for(request)
        read = await read_the_list(
            viewer=viewer,
            limit=limit,
            offset=offset,
            filters=InsightFilters(
                state=the_state_a_request_asked_for(state),
                rule=the_rule_a_request_asked_for(rule),
            ),
        )
        return JSONResponse(the_list_facts(read).model_dump())

    @router.get(f"{INSIGHTS_PATH}/{{insight_id}}", response_model=None)
    async def one_finding(request: Request, insight_id: str) -> Response:
        """`INS-R22`, `INS-R30`: one finding as this member sees it."""
        viewer = await viewer_for(request)
        seen = await read_one_insight(viewer=viewer, insight_id=insight_id)
        return JSONResponse(seen_finding_facts(seen).model_dump())

    @router.post(f"{INSIGHTS_PATH}/{{insight_id}}/dismiss", response_model=None)
    async def dismiss_a_finding(
        request: Request, insight_id: str, submission: Dismissal
    ) -> Response:
        """`INS-S25`, `INS-S28`, `INS-R22`, `INS-R25`: the member's answer, and what they gave."""
        viewer = await viewer_for(request, writes=True)
        seen = await dismiss_the_insight(
            viewer=viewer, insight_id=insight_id, reason=submission.reason
        )
        return JSONResponse(seen_finding_facts(seen).model_dump())

    @router.post(f"{INSIGHTS_PATH}/{{insight_id}}/snooze", response_model=None)
    async def snooze_a_finding(request: Request, insight_id: str, submission: Snooze) -> Response:
        """`INS-S27`, `INS-R24`, `INS-R25`: hidden from this member until the window ends."""
        viewer = await viewer_for(request, writes=True)
        seen = await snooze_the_insight(
            viewer=viewer,
            insight_id=insight_id,
            days=submission.days,
            reason=submission.reason,
        )
        return JSONResponse(seen_finding_facts(seen).model_dump())

    @router.post(THE_RUN_PATH, response_model=None, status_code=ENDED)
    async def run_the_engine(request: Request) -> Response:
        """`INS-R09`, `IDN-R50`: the recomputation a member asks for, and nothing to answer it with.

        `writes=True` because a run writes this area's rows, so the session's own token is asked for
        (`IDN-R41`); the *role* is the use case's to check (`SPD-R10`, `IDN-R50`) and not a route's,
        which is the division `spendle.insights.application.states` records for the two acts
        `INS-R25` opens to a `VIEWER`. The answer is `204`: a run's own report and its failures are
        served nowhere yet, and a body invented here would be a shape nothing asked for.
        """
        viewer = await viewer_for(request, writes=True)
        await run_the_insights_on_demand(viewer=viewer)
        return Response(status_code=ENDED)

    return router
