"""The transaction resource: entered, changed, deleted and brought back (`ACC-R19` to `ACC-R23`).

Four routes. The account-scoped *read* of the same collection —
`GET /api/accounts/{id}/transactions` — is `spendle.accounts.api.accounts`'s, written in slice 2.3;
everything that changes a row, and the entering of one into an account, is here, so the acts of
`ACC-R20` sit together.

Where the line between a route and a rule falls is the line 2.3's routes drew: the date text, the
amount text and the description are read as text and parsed by the domain, so a date that is not one
and an amount that is not one are the same kind of refusal as an amount of zero — a `code` a client
branches on and a sentence a member reads (`SPD-R27`). The request models are only shapes.

What a request omits is what the row keeps, which is what `model_fields_set` is for: a patch names
the fields the member changed rather than sending the whole row back as it should be. A member's
field sent as `null` is a member clearing it (`ACC-R22`); a source's field sent as `null` says
nothing about it, because a date and an amount have no nothing to be set to.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.accounts.api.facts import (
    MadeTransactionFacts,
    tag_on_a_transaction_facts,
    transaction_facts,
)
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.transactions import (
    CreateTransaction,
    DeleteTransaction,
    EditTransaction,
    ReadTransaction,
    RestoreTransaction,
)
from spendle.accounts.domain.transactions import TransactionChanges, parse_posted_date
from spendle.shared.domain.money import Money

#: `ACC-R19`: a transaction was entered, and the body is the row that was made.
CREATED = 201
#: `ACC-R20`: a delete has nothing to say, and `204` is how it says that.
NO_CONTENT = 204


class TransactionSubmission(BaseModel):
    """`ACC-R18`, `ACC-R19`: what a member fills in to enter a manual transaction."""

    model_config = ConfigDict(extra="forbid")

    posted_date: str
    amount: str
    description: str
    payee: str | None = None
    note: str | None = None
    category_id: str | None = None
    excluded_from_reports: bool = False


class TransactionEdit(BaseModel):
    """`ACC-R21`, `ACC-R22`: what a member changes, and only what they send.

    Every field has a default, so `model_fields_set` is the fields the request carried: a form that
    sends four of them changes four, and a form that sends one changes one. The source's three are
    among them because a form shows them, and the domain refuses a change to one of them on a row a
    source gave (`ACC-R21`).
    """

    model_config = ConfigDict(extra="forbid")

    posted_date: str | None = None
    amount: str | None = None
    description: str | None = None
    payee: str | None = None
    note: str | None = None
    category_id: str | None = None
    excluded_from_reports: bool | None = None


def changes_of(submission: TransactionEdit) -> TransactionChanges:
    """What a request asked to change, parsed where it carries a value and named either way.

    The two texts are parsed here (`SPD-R04`, `SPD-R01`) so the domain receives values rather than
    strings, and the fields are named from `model_fields_set`, so a field the request left out is a
    field the row keeps.
    """
    return TransactionChanges(
        sent=frozenset(submission.model_fields_set),
        posted_date=(
            None if submission.posted_date is None else parse_posted_date(submission.posted_date)
        ),
        amount=None if submission.amount is None else Money.parse(submission.amount),
        description=submission.description,
        payee=submission.payee,
        note=submission.note,
        category_id=submission.category_id,
        excluded_from_reports=submission.excluded_from_reports,
    )


def transactions_router(
    *,
    viewer_for: RequestViewer,
    create_transaction: CreateTransaction,
    read_transaction: ReadTransaction,
    edit_transaction: EditTransaction,
    delete_transaction: DeleteTransaction,
    restore_transaction: RestoreTransaction,
) -> APIRouter:
    """The router over one transaction's own resource, and the account it is entered into."""
    router = APIRouter()

    @router.get("/api/transactions/{transaction_id}", response_model=None)
    async def one_transaction(request: Request, transaction_id: str) -> Response:
        """`ACC-R20`, `ACC-R22`, `ACC-R67`: one row and its tags, which is what the editor opens.

        A read of the row's own resource, refused the way absence is refused when the viewer may not
        see the account behind it (`ACC-R11`, `ACC-R12`) — the same refusal a row nobody holds gets.
        """
        viewer = await viewer_for(request)
        held = await read_transaction(viewer=viewer, transaction_id=transaction_id)
        return JSONResponse(
            MadeTransactionFacts(
                transaction=transaction_facts(held.transaction),
                tags=[tag_on_a_transaction_facts(one) for one in held.tags],
            ).model_dump()
        )

    @router.post("/api/accounts/{account_id}/transactions", response_model=None)
    async def make_a_transaction(
        request: Request, account_id: str, submission: TransactionSubmission
    ) -> Response:
        """`ACC-S18`, `ACC-R19`: a transaction entered by a member who may see the account."""
        viewer = await viewer_for(request, writes=True)
        made = await create_transaction(
            viewer=viewer,
            account_id=account_id,
            posted_date=parse_posted_date(submission.posted_date),
            amount=Money.parse(submission.amount),
            description=submission.description,
            payee=submission.payee,
            note=submission.note,
            category_id=submission.category_id,
            excluded_from_reports=submission.excluded_from_reports,
        )
        return JSONResponse(
            MadeTransactionFacts(
                transaction=transaction_facts(made.transaction),
                tags=[tag_on_a_transaction_facts(one) for one in made.tags],
            ).model_dump(),
            status_code=CREATED,
        )

    @router.patch("/api/transactions/{transaction_id}", response_model=None)
    async def change_a_transaction(
        request: Request, transaction_id: str, submission: TransactionEdit
    ) -> Response:
        """`ACC-S20`, `ACC-R21`, `ACC-R22`, `ACC-R69`: the member's own fields, and no others."""
        viewer = await viewer_for(request, writes=True)
        changed = await edit_transaction(
            viewer=viewer, transaction_id=transaction_id, changes=changes_of(submission)
        )
        return JSONResponse(
            MadeTransactionFacts(
                transaction=transaction_facts(changed.transaction),
                tags=[tag_on_a_transaction_facts(one) for one in changed.tags],
            ).model_dump()
        )

    @router.delete("/api/transactions/{transaction_id}", response_model=None)
    async def delete_a_transaction(request: Request, transaction_id: str) -> Response:
        """`ACC-S19`, `ACC-R20`: the row is marked deleted, and the act is recorded."""
        viewer = await viewer_for(request, writes=True)
        await delete_transaction(viewer=viewer, transaction_id=transaction_id)
        return Response(status_code=NO_CONTENT)

    @router.post("/api/transactions/{transaction_id}/restore", response_model=None)
    async def restore_a_transaction(request: Request, transaction_id: str) -> Response:
        """`ACC-S19`, `ACC-R20`: the undo of a delete, every value as it was."""
        viewer = await viewer_for(request, writes=True)
        back = await restore_transaction(viewer=viewer, transaction_id=transaction_id)
        return JSONResponse(
            MadeTransactionFacts(
                transaction=transaction_facts(back.transaction),
                tags=[tag_on_a_transaction_facts(one) for one in back.tags],
            ).model_dump()
        )

    return router
