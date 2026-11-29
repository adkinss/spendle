"""The first-run setup page and its submission: `IDN-R01` to `IDN-R05`.

Two routes, and they are the whole of what an instance offers before it is set up. `GET /api/setup`
answers with what the page needs — the currency it may not change, the time zone to start from, and
the token the submission must carry back — and `POST /api/setup` performs the one write. Both refuse
themselves once a household exists, permanently (`IDN-R01`), and the gate of `identity/api/gate.py`
keeps everything else quiet in the meantime.

The response carries the session the requirement asks for: its cookie, and the per-session token the
screens after setup will send with every request that changes data (`IDN-R41`) — in the body, and in
a readable cookie beside the session's, so a tab that reloads still knows what to send.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.cookies import (
    SETUP_COOKIE,
    clear_setup_cookie,
    is_https,
    set_csrf_cookie,
    set_session_cookie,
    set_setup_cookie,
)
from spendle.identity.api.csrf import CSRF_HEADER, require_matching_token
from spendle.identity.api.facts import HouseholdFacts, MemberFacts, household_facts, member_facts
from spendle.identity.application.instance import InstanceState
from spendle.identity.application.setup import SetUpHousehold, SetupRequest
from spendle.identity.application.signed_in import SignedIn
from spendle.identity.domain.errors import AlreadySetUp
from spendle.identity.domain.households import CURRENCY
from spendle.identity.domain.tokens import new_token

#: `IDN-R02`: the setup submission is created, and the refusal of a second setup is the gate's.
CREATED = 201


class SetupPage(BaseModel):
    """What the setup page is told: it is open, the currency, the zone, and its token."""

    open: bool
    currency: str
    time_zone: str
    csrf_token: str


class SetupSubmission(BaseModel):
    """`IDN-R02`'s five facts. A currency is not among them, and offering one is refused."""

    model_config = ConfigDict(extra="forbid")

    household_name: str
    time_zone: str
    login_name: str
    display_name: str
    password: str


class SignedInFacts(BaseModel):
    """`IDN-R02`: the household, the Founder, and the token a later write must carry."""

    household: HouseholdFacts
    member: MemberFacts
    csrf_token: str


def setup_router(
    *, state: InstanceState, set_up: SetUpHousehold, default_time_zone: str
) -> APIRouter:
    """The router over the two routes setup has, and nothing else."""
    router = APIRouter()

    @router.get("/api/setup", response_model=None)
    async def the_setup_page(request: Request) -> Response:
        """`IDN-R01`: the page while it is still open. It refuses itself once a household exists."""
        if await state.is_set_up():
            raise AlreadySetUp()
        token = new_token()
        page = SetupPage(
            open=True, currency=CURRENCY, time_zone=default_time_zone, csrf_token=token
        )
        response = JSONResponse(page.model_dump())
        set_setup_cookie(response, token, secure=is_https(request))
        return response

    @router.post("/api/setup", response_model=None, status_code=CREATED)
    async def submit_setup(request: Request, submission: SetupSubmission) -> Response:
        """`IDN-R02`: the household, the Founder and one signed-in session, in one transaction.

        A refusal by `IDN-R05` happens before the transaction opens, so a refused setup has written
        nothing; and the household that arrives first settles a race between two submissions
        (`IDN-R04`), which the singleton index refuses here as `setup_already_done`.
        """
        if await state.is_set_up():
            raise AlreadySetUp()
        require_matching_token(
            cookie=request.cookies.get(SETUP_COOKIE),
            header=request.headers.get(CSRF_HEADER),
        )
        signed_in = await set_up(
            SetupRequest(
                household_name=submission.household_name,
                time_zone=submission.time_zone,
                login_name=submission.login_name,
                display_name=submission.display_name,
                password=submission.password,
            )
        )
        response = JSONResponse(_facts(signed_in).model_dump(), status_code=CREATED)
        set_session_cookie(response, signed_in.session_token, secure=is_https(request))
        set_csrf_cookie(response, signed_in.csrf_token, secure=is_https(request))
        clear_setup_cookie(response)
        return response

    return router


def _facts(signed_in: SignedIn) -> SignedInFacts:
    """What the client is told about a household just set up, with instants in UTC (`SPD-R05`)."""
    return SignedInFacts(
        household=household_facts(signed_in.household),
        member=member_facts(signed_in.member),
        csrf_token=signed_in.csrf_token,
    )
