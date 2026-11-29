"""The first-run setup page and its submission: `IDN-R01` to `IDN-R05`.

Two routes, and they are the whole of what an instance offers before it is set up. `GET /api/setup`
answers with what the page needs — the currency it may not change, the time zone to start from, and
the token the submission must carry back — and `POST /api/setup` performs the one write. Both refuse
themselves once a household exists, permanently (`IDN-R01`), and the gate of `identity/api/gate.py`
keeps everything else quiet in the meantime.

The response carries the session the requirement asks for: its cookie, and the per-session token the
screens after setup will send with every request that changes data (`IDN-R41`).
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.cookies import (
    SETUP_COOKIE,
    clear_setup_cookie,
    is_https,
    set_session_cookie,
    set_setup_cookie,
)
from spendle.identity.api.csrf import require_matching_token
from spendle.identity.application.instance import InstanceState
from spendle.identity.application.setup import SetUpHousehold, SetupRequest, SignedIn
from spendle.identity.domain.errors import AlreadySetUp
from spendle.identity.domain.households import CURRENCY
from spendle.identity.domain.tokens import new_token

CSRF_HEADER = "X-CSRF-Token"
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


class HouseholdFacts(BaseModel):
    """The household as the client is told about it."""

    id: str
    name: str
    currency: str
    time_zone: str
    created_at: str


class MemberFacts(BaseModel):
    """The Founder as the client is told about it. The password hash is not among these."""

    id: str
    login_name: str
    display_name: str
    role: str
    status: str
    created_at: str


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
        clear_setup_cookie(response)
        return response

    return router


def _facts(signed_in: SignedIn) -> SignedInFacts:
    """What the client is told about a household just set up, with instants in UTC (`SPD-R05`)."""
    return SignedInFacts(
        household=HouseholdFacts(
            id=signed_in.household.id,
            name=signed_in.household.name,
            currency=signed_in.household.currency,
            time_zone=signed_in.household.time_zone,
            created_at=_instant(signed_in.household.created_at),
        ),
        member=MemberFacts(
            id=signed_in.member.id,
            login_name=signed_in.member.login_name,
            display_name=signed_in.member.display_name,
            role=signed_in.member.role.value,
            status=signed_in.member.status.value,
            created_at=_instant(signed_in.member.created_at),
        ),
        csrf_token=signed_in.csrf_token,
    )


def _instant(value: datetime) -> str:
    """An instant as the client reads it: UTC, with the offset that says so (`SPD-R05`)."""
    return value.isoformat()
