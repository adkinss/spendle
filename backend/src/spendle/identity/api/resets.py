"""An Owner's reset links, the requests they answer, and the ask: `IDN-R27` and `IDN-R31`.

Four routes. Three are an active Owner's, and all three are refused by role before anything is read
(`IDN-R50`): a reset link is a way into the household, and who may get in is membership.

- `POST /api/members/{id}/reset-link` is `IDN-R27`: a link for any member, whose token is in the
  answer exactly once.
- `GET /api/reset-requests` is the pending asks an Owner sees (`IDN-R31`), and
  `POST /api/reset-requests/{id}/link` is one of them answered.
- `POST /api/reset-asks` is the odd one out: it answers to *nobody* signed in, because the member
  asking cannot sign in (`IDN-R31`), which is why it carries no session cookie and no per-session
  token. It answers with one sentence and one status whatever happened — a login name that exists,
  one that does not, a request already pending, and an ask refused by the three-an-hour limit are
  one answer — so nothing in the response can be used to learn whether a member exists.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.asking import asking_for
from spendle.identity.api.client import client_address
from spendle.identity.api.facts import (
    MadeResetFacts,
    ResetAskFacts,
    ResetRequestsFacts,
    reset_facts,
    reset_request_facts,
)
from spendle.identity.application.resets import (
    AskForReset,
    CreateResetLink,
    FulfilResetRequest,
    ReadResetRequests,
)
from spendle.identity.application.who_is_asking import WhoIsAsking

#: `IDN-R27`: a reset link is made, and its one showing of the token is in the answer.
CREATED = 201
#: `IDN-R31`: the answer an ask gets, and the status it gets it with, whatever happened.
ASKED = 200
#: `IDN-R31`: the sentence of the approved `sign-in.html`, word for word (`docs/mocks/phase-01`).
RESET_ASK_ANSWER = (
    "If that login name belongs to a member of this household, an Owner can create a reset link for"
    " them. Spendle sends no email, so ask an Owner directly if nothing arrives."
)


class ResetAskSubmission(BaseModel):
    """`IDN-R31`: the login name the member believes is theirs, and nothing else."""

    model_config = ConfigDict(extra="forbid")

    login_name: str


def resets_router(
    *,
    who: WhoIsAsking,
    create_reset_link: CreateResetLink,
    read_reset_requests: ReadResetRequests,
    fulfil_reset_request: FulfilResetRequest,
    ask_for_reset: AskForReset,
) -> APIRouter:
    """The router over an Owner's reset links, the requests, and the ask that needs no session."""
    router = APIRouter()

    @router.post("/api/members/{member_id}/reset-link", response_model=None, status_code=CREATED)
    async def make_a_reset_link(request: Request, member_id: str) -> Response:
        """`IDN-R27`: a one-hour, single-use link for this member, shown exactly once."""
        asking = await asking_for(request, who=who, writes=True)
        made = await create_reset_link(asking=asking, member_id=member_id)
        return JSONResponse(
            MadeResetFacts(reset=reset_facts(made.reset), token=made.token).model_dump(),
            status_code=CREATED,
        )

    @router.get("/api/reset-requests", response_model=None)
    async def the_reset_requests(request: Request) -> Response:
        """`IDN-R31`: the pending asks an Owner has not answered yet."""
        asking = await asking_for(request, who=who)
        held = await read_reset_requests(asking)
        return JSONResponse(
            ResetRequestsFacts(requests=[reset_request_facts(one) for one in held]).model_dump()
        )

    @router.post("/api/reset-requests/{request_id}/link", response_model=None, status_code=CREATED)
    async def answer_a_reset_request(request: Request, request_id: str) -> Response:
        """`IDN-R31`: one pending request becomes the link its member follows."""
        asking = await asking_for(request, who=who, writes=True)
        made = await fulfil_reset_request(asking=asking, request_id=request_id)
        return JSONResponse(
            MadeResetFacts(reset=reset_facts(made.reset), token=made.token).model_dump(),
            status_code=CREATED,
        )

    @router.post("/api/reset-asks", response_model=None)
    async def ask_for_one(request: Request, submission: ResetAskSubmission) -> Response:
        """`IDN-R31`: the one answer, whatever the login name was and whatever came of it."""
        await ask_for_reset(
            login_name=submission.login_name, client_address=client_address(request)
        )
        return JSONResponse(
            ResetAskFacts(status="asked", message=RESET_ASK_ANSWER).model_dump(),
            status_code=ASKED,
        )

    return router
