"""The bills themselves: the list, one bill, adding and changing, and the two state moves.

`BIL-S10` to `S18` and `BIL-S31` over HTTP. Four readings of the routes are worth saying out loud.

**The list answers more than the bills.** `GET /api/bills` answers each bill *with the state of the
date it falls due on next* (`BIL-R29`), which is the read the approved `bills.html` needed and no
use case gave before this slice: a member reading a list is deciding what to do about the next date,
and the figure that says which bill is urgent is that state. It is `null` for a bill whose every
date has been answered.

**The upcoming list is a route of its own**, registered before `/{bill_id}` so the static segment is
never read as a bill's id, and it is `BIL-R33`'s list rather than a filter of the one above: it
holds dates rather than bills, it stops at thirty days, and it leaves out what a member has
answered.

**A change names the fields it changes.** `PATCH` carries what the member moved and nothing else —
`model_fields_set` is the fields the request sent (`BIL-R19`, the shape `ACC-R22` gives a
transaction) — so a field left out is a field the bill keeps and the act's own record names only
what moved (`BIL-R38`). The amount and the date cross as the text a member typed and are parsed
here, the way `spendle.accounts.api.transactions` reads a transaction's own two: a date that is not
one and an amount that is not one are refusals with codes a form branches on, not the framework's
idea of a body.

**Nothing here writes a second time.** Every act is slices 5.2 to 5.6's use case, reached the way a
screen reaches it; this module decides the paths, the statuses and the shapes, and nothing else.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.bills.api.facts import (
    MadeBillFacts,
    OccurrencesFacts,
    PricesFacts,
    bill_facts,
    bills_with_next_dates_facts,
    price_change_facts,
    shown_occurrence_facts,
    upcoming_facts,
)
from spendle.bills.api.viewer import RequestViewer
from spendle.bills.application.bills import (
    AddBill,
    ChangeBill,
    PauseBill,
    ReadOneBill,
    ResumeBill,
)
from spendle.bills.application.prices import ReadPriceHistory
from spendle.bills.application.states import (
    ReadBillsWithNextDates,
    ReadOccurrenceStates,
    ReadUpcoming,
)
from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    BillChanges,
    check_kind,
    parse_next_due_date,
)
from spendle.shared.domain.money import Money

#: `BIL-R11`, `BIL-R13`: a bill was made, and the body is the bill the act made.
CREATED = 201

BILLS_PATH = "/api/bills"
#: `BIL-R33`: the next thirty days. A static segment, registered before `/{bill_id}`.
BILL_UPCOMING_PATH = f"{BILLS_PATH}/upcoming"


#: The one field whose name differs between a request and the record: a member types an amount and a
#: bill stores minor units, so a change that named `expected_amount` named `expected_amount_minor`.
THE_DOMAINS_NAME_OF: dict[str, str] = {"expected_amount": "expected_amount_minor"}


def the_amount_a_request_sent(value: str | None) -> int | None:
    """`BIL-R10`, `SPD-R01`: the amount text a request carried, as the minor units a bill stores."""
    return None if value is None else Money.parse(value).minor_units


def the_date_a_request_sent(value: str | None) -> date | None:
    """`BIL-R10`, `SPD-R04`: the date text a request carried, or nothing when it carried none."""
    return None if value is None else parse_next_due_date(value)


class BillSubmission(BaseModel):
    """`BIL-R13`: what a member fills in to add a bill by hand, including a one-off.

    The cadence is required and is `null` for a one-off, because those are the two things a bill can
    be; every other field is either one `BIL-R10` names with the value a member may leave out (the
    account, the category) or the default the requirement fixes (the kind, the tolerance, and the
    match text, which falls back to the description because `BIL-R10` requires one).
    """

    model_config = ConfigDict(extra="forbid")

    description: str
    expected_amount: str
    cadence: str | None
    next_due_date: str
    kind: str = "BILL"
    account_id: str | None = None
    category_id: str | None = None
    match_text: str | None = None
    amount_tolerance_percent: int = DEFAULT_AMOUNT_TOLERANCE_PERCENT


class BillEdit(BaseModel):
    """`BIL-R19`: what a member changes, and only what they send.

    Every field has a default, so `model_fields_set` is the fields the request carried: a form that
    changes the amount and the cadence sends those two, and the bill keeps everything else. A field
    sent as `null` where nothing is a value — the account, the category — is a member clearing it; a
    cadence sent as `null` is `BIL-R13`'s one-off; and a description, an amount or a date sent as
    `null` is refused by the domain, because those have no nothing to be set to.
    """

    model_config = ConfigDict(extra="forbid")

    description: str | None = None
    kind: str | None = None
    expected_amount: str | None = None
    cadence: str | None = None
    next_due_date: str | None = None
    account_id: str | None = None
    category_id: str | None = None
    match_text: str | None = None
    amount_tolerance_percent: int | None = None

    def changes(self) -> BillChanges:
        """The change this request carries, with the fields it named and no others (`BIL-R19`).

        The amount is the one field whose name differs between the two sides: a request sends
        `expected_amount` as the member typed it and the bill stores `expected_amount_minor`, so the
        domain's own name is what `sent` carries — a bill's field the request named, named as
        `spendle.bills.domain.bills` names it.
        """
        return BillChanges(
            sent=frozenset(
                THE_DOMAINS_NAME_OF.get(field, field) for field in self.model_fields_set
            ),
            description=self.description,
            # The domain's own check, so a kind outside the two is refused with the code and the
            # field `BIL-R10` names rather than here; a request that named none passes nothing on.
            kind=None if self.kind is None else check_kind(self.kind),
            expected_amount_minor=the_amount_a_request_sent(self.expected_amount),
            cadence=self.cadence,
            next_due_date=the_date_a_request_sent(self.next_due_date),
            account_id=self.account_id,
            category_id=self.category_id,
            match_text=self.match_text,
            amount_tolerance_percent=self.amount_tolerance_percent,
        )


def bills_router(
    *,
    viewer_for: RequestViewer,
    read_bills_with_next_dates: ReadBillsWithNextDates,
    read_one_bill: ReadOneBill,
    add_bill: AddBill,
    change_bill: ChangeBill,
    pause_bill: PauseBill,
    resume_bill: ResumeBill,
    read_states: ReadOccurrenceStates,
    read_upcoming: ReadUpcoming,
    read_prices: ReadPriceHistory,
) -> APIRouter:
    """The router over the bills, one bill, its dates and its prices."""
    router = APIRouter()

    @router.get(BILLS_PATH, response_model=None)
    async def the_bills(request: Request) -> Response:
        """`BIL-S13`, `BIL-R19`, `BIL-R29`: the bills, soonest due first, with each next date."""
        viewer = await viewer_for(request)
        listed = await read_bills_with_next_dates(viewer=viewer)
        return JSONResponse(bills_with_next_dates_facts(listed).model_dump())

    @router.post(BILLS_PATH, response_model=None)
    async def add_a_bill(request: Request, submission: BillSubmission) -> Response:
        """`BIL-S12`, `BIL-R13`: a member adds a bill by hand, including a one-off."""
        viewer = await viewer_for(request, writes=True)
        made = await add_bill(
            viewer=viewer,
            description=submission.description,
            expected_amount_minor=Money.parse(submission.expected_amount).minor_units,
            cadence=submission.cadence,
            next_due_date=parse_next_due_date(submission.next_due_date),
            kind=submission.kind,
            account_id=submission.account_id,
            category_id=submission.category_id,
            match_text=submission.match_text,
            amount_tolerance_percent=submission.amount_tolerance_percent,
        )
        return JSONResponse(MadeBillFacts(bill=bill_facts(made)).model_dump(), status_code=CREATED)

    @router.get(BILL_UPCOMING_PATH, response_model=None)
    async def the_next_thirty_days(request: Request) -> Response:
        """`BIL-S31`, `BIL-R33`: the dates coming in the next thirty days, in date order."""
        viewer = await viewer_for(request)
        return JSONResponse(upcoming_facts(await read_upcoming(viewer=viewer)).model_dump())

    @router.get(f"{BILLS_PATH}/{{bill_id}}", response_model=None)
    async def one_bill(request: Request, bill_id: str) -> Response:
        """`BIL-R10`, `BIL-R36`: one bill, in the viewer's own scope."""
        viewer = await viewer_for(request)
        held = await read_one_bill(viewer=viewer, bill_id=bill_id)
        return JSONResponse(MadeBillFacts(bill=bill_facts(held)).model_dump())

    @router.patch(f"{BILLS_PATH}/{{bill_id}}", response_model=None)
    async def change_a_bill(request: Request, bill_id: str, submission: BillEdit) -> Response:
        """`BIL-S14`, `BIL-R19`, `BIL-R20`: the facts a request named, and the dates recomputed."""
        viewer = await viewer_for(request, writes=True)
        changed = await change_bill(viewer=viewer, bill_id=bill_id, changes=submission.changes())
        return JSONResponse(MadeBillFacts(bill=bill_facts(changed)).model_dump())

    @router.post(f"{BILLS_PATH}/{{bill_id}}/pause", response_model=None)
    async def pause_a_bill(request: Request, bill_id: str) -> Response:
        """`BIL-S18`, `BIL-R21`: the bill stops being counted as committed, keeping its history."""
        viewer = await viewer_for(request, writes=True)
        stopped = await pause_bill(viewer=viewer, bill_id=bill_id)
        return JSONResponse(MadeBillFacts(bill=bill_facts(stopped)).model_dump())

    @router.post(f"{BILLS_PATH}/{{bill_id}}/resume", response_model=None)
    async def resume_a_bill(request: Request, bill_id: str) -> Response:
        """`BIL-S18`, `BIL-R21`: the bill is counted as committed again."""
        viewer = await viewer_for(request, writes=True)
        back = await resume_bill(viewer=viewer, bill_id=bill_id)
        return JSONResponse(MadeBillFacts(bill=bill_facts(back)).model_dump())

    @router.get(f"{BILLS_PATH}/{{bill_id}}/occurrences", response_model=None)
    async def the_bills_dates(request: Request, bill_id: str) -> Response:
        """`BIL-S15` to `S18`, `BIL-R29` to `R32`: the dates, each with the state it is in."""
        viewer = await viewer_for(request)
        shown = await read_states(viewer=viewer, bill_id=bill_id)
        return JSONResponse(
            OccurrencesFacts(
                occurrences=[shown_occurrence_facts(one) for one in shown]
            ).model_dump()
        )

    @router.get(f"{BILLS_PATH}/{{bill_id}}/prices", response_model=None)
    async def the_bills_prices(request: Request, bill_id: str) -> Response:
        """`BIL-S33`, `BIL-R34`: the price history, oldest first."""
        viewer = await viewer_for(request)
        held = await read_prices(viewer=viewer, bill_id=bill_id)
        return JSONResponse(
            PricesFacts(prices=[price_change_facts(one) for one in held]).model_dump()
        )

    return router
