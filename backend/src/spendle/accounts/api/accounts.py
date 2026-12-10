"""The account resource and the acts on it: `ACC-S01` to `ACC-S13` and `S16` through HTTP.

Eight routes, and one of them is not about a single account: `GET /api/net-worth` is the total over
the accounts the viewer may see (`ACC-R17`), which is a different question from the list's and is
asked for on its own so a screen can show it without guessing which accounts went into it.

Every route resolves the viewer before it does anything, and every write asks for the right one
(`writes=True`, `IDN-R41`): the account resource has no route that answers a request with no
identity and no route a Viewer may write through (`ACC-R13`).

What a route does not decide is anything a rule decides. The type, the visibility and the amount
are read as text and parsed by the domain, so an unknown type, an unknown visibility and an amount
that is not one are the same kind of refusal as a duplicate name — a `code` a client branches on
and a sentence a member reads — rather than the framework's own body shape (`SPD-R27`). A linked
account is not among the fields at all: its connection and source account id belong to a connection
this phase has not got (`ACC-R01`, `ACC-R05`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.accounts.api.facts import (
    AccountsFacts,
    GrantFacts,
    GrantsFacts,
    MadeAccountFacts,
    MadeGrantFacts,
    NetWorthAnswer,
    TransactionsFacts,
    account_facts,
    net_worth_facts,
    transaction_facts,
)
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.accounts import (
    ArchiveAccount,
    ChangeVisibility,
    CreateAccount,
    DeleteAccount,
    GrantAccess,
    ReadAccount,
    ReadAccounts,
    ReadAccountTransactions,
    ReadGrants,
    ReadNetWorth,
    RenameAccount,
    RevokeGrant,
)
from spendle.accounts.domain.accounts import AccountStatus, Visibility
from spendle.shared.domain.money import Money

#: `ACC-R07`: a deletion has nothing to say, and `204` is how it says that.
NO_CONTENT = 204
#: `ACC-R01`, `ACC-R10`: a create and a grant were made, and the body is the thing that was made.
CREATED = 201


class AccountSubmission(BaseModel):
    """`ACC-R01` to `ACC-R04`: what a member fills in to make a manual account.

    There is no owner among the fields: the member who makes an account owns it, and a request that
    could make an account somebody else's would be a rule the spec does not have.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    type: str
    opening_balance: str
    visibility: str = Visibility.SHARED.value
    institution_name: str | None = None


class GrantSubmission(BaseModel):
    """`ACC-R10`: the one member a grant is for."""

    model_config = ConfigDict(extra="forbid")

    member_id: str


class VisibilitySubmission(BaseModel):
    """`ACC-R04`: the visibility an account is to hold.

    Read as text and parsed by the domain, so an unknown visibility is the same kind of refusal as
    an unknown type — a code a client branches on and a sentence a member reads (`SPD-R27`) — rather
    than a difference in how the framework reads a body.
    """

    model_config = ConfigDict(extra="forbid")

    visibility: str


class RenameSubmission(BaseModel):
    """`ACC-R63`: the name an account is to be given.

    One field and nothing else: a rename changes what an account is called and no other fact, so a
    body that also named a type or a visibility would be a request the spec has no word for. The
    name itself is read as text and judged by `ACC-R03` in the domain, so a name that is empty,
    too long or already taken is a `code` a client branches on rather than the framework's own body
    shape (`SPD-R27`).
    """

    model_config = ConfigDict(extra="forbid")

    name: str


def accounts_router(
    *,
    viewer_for: RequestViewer,
    create_account: CreateAccount,
    read_accounts: ReadAccounts,
    read_account: ReadAccount,
    read_transactions: ReadAccountTransactions,
    read_net_worth: ReadNetWorth,
    read_grants: ReadGrants,
    archive_account: ArchiveAccount,
    delete_account: DeleteAccount,
    change_visibility: ChangeVisibility,
    rename_account: RenameAccount,
    grant_access: GrantAccess,
    revoke_grant: RevokeGrant,
) -> APIRouter:
    """The router over the accounts, their transactions, the net worth and the grants."""
    router = APIRouter()

    @router.post("/api/accounts", response_model=None)
    async def make_an_account(request: Request, submission: AccountSubmission) -> Response:
        """`ACC-S01` to `ACC-S04`, `ACC-R01` to `ACC-R05`: a member's manual account."""
        viewer = await viewer_for(request, writes=True)
        made = await create_account(
            viewer=viewer,
            name=submission.name,
            type=submission.type,
            opening_balance=Money.parse(submission.opening_balance),
            visibility=submission.visibility,
            institution_name=submission.institution_name,
        )
        return JSONResponse(
            MadeAccountFacts(account=account_facts(made)).model_dump(), status_code=CREATED
        )

    @router.get("/api/accounts", response_model=None)
    async def the_account_list(request: Request, status: str | None = None) -> Response:
        """`ACC-S05`, `ACC-S09`: the accounts the viewer may see, active ones by default."""
        viewer = await viewer_for(request)
        held = await read_accounts(
            viewer=viewer,
            status=AccountStatus.ACTIVE if status is None else AccountStatus(status),
        )
        return JSONResponse(
            AccountsFacts(accounts=[account_facts(one) for one in held]).model_dump()
        )

    @router.get("/api/net-worth", response_model=None)
    async def the_net_worth(request: Request) -> Response:
        """`ACC-S16`, `ACC-R17`: the total over the accounts the viewer may see, and their count."""
        viewer = await viewer_for(request)
        worth = await read_net_worth(viewer=viewer)
        return JSONResponse(NetWorthAnswer(net_worth=net_worth_facts(worth)).model_dump())

    @router.get("/api/accounts/{account_id}", response_model=None)
    async def one_account(request: Request, account_id: str) -> Response:
        """`ACC-S09`, `ACC-S10`: one account the viewer may read, refused as absent if not."""
        viewer = await viewer_for(request)
        held = await read_account(viewer=viewer, account_id=account_id)
        return JSONResponse(MadeAccountFacts(account=account_facts(held)).model_dump())

    @router.get("/api/accounts/{account_id}/transactions", response_model=None)
    async def one_accounts_transactions(request: Request, account_id: str) -> Response:
        """`ACC-S12`, `ACC-S13`: the rows of an account the viewer may read (`ACC-R20`, `R35`)."""
        viewer = await viewer_for(request)
        held = await read_transactions(viewer=viewer, account_id=account_id)
        return JSONResponse(
            TransactionsFacts(transactions=[transaction_facts(row) for row in held]).model_dump()
        )

    @router.post("/api/accounts/{account_id}/archive", response_model=None)
    async def archive_an_account(request: Request, account_id: str) -> Response:
        """`ACC-S05`, `ACC-S08`, `ACC-R06`, `ACC-R08`: the account is kept and hidden."""
        viewer = await viewer_for(request, writes=True)
        kept = await archive_account(viewer=viewer, account_id=account_id)
        return JSONResponse(MadeAccountFacts(account=account_facts(kept)).model_dump())

    @router.post("/api/accounts/{account_id}/visibility", response_model=None)
    async def change_an_accounts_visibility(
        request: Request, account_id: str, submission: VisibilitySubmission
    ) -> Response:
        """`ACC-R04`: the owning member changes who may see the account, and nobody else."""
        viewer = await viewer_for(request, writes=True)
        changed = await change_visibility(
            viewer=viewer, account_id=account_id, visibility=submission.visibility
        )
        return JSONResponse(MadeAccountFacts(account=account_facts(changed)).model_dump())

    @router.post("/api/accounts/{account_id}/rename", response_model=None)
    async def rename_an_account(
        request: Request, account_id: str, submission: RenameSubmission
    ) -> Response:
        """`ACC-S63`, `ACC-R63`: the name changes, and the act is recorded with both names.

        The answer is the account as the list and the one-account read would show it
        (`MadeAccountFacts`), so a screen reads one kind of body for every act on an account.
        """
        viewer = await viewer_for(request, writes=True)
        changed = await rename_account(viewer=viewer, account_id=account_id, name=submission.name)
        return JSONResponse(MadeAccountFacts(account=account_facts(changed)).model_dump())

    @router.get("/api/accounts/{account_id}/grants", response_model=None)
    async def the_grants_of_an_account(request: Request, account_id: str) -> Response:
        """`ACC-R10`: the members one account is open to, so a grant can be found and taken off."""
        viewer = await viewer_for(request)
        members = await read_grants(viewer=viewer, account_id=account_id)
        return JSONResponse(
            GrantsFacts(
                grants=[GrantFacts(account_id=account_id, member_id=one) for one in members]
            ).model_dump()
        )

    @router.delete("/api/accounts/{account_id}", response_model=None)
    async def delete_an_account(request: Request, account_id: str) -> Response:
        """`ACC-S06` to `ACC-S08`, `ACC-R07`: an account with nothing behind it goes."""
        viewer = await viewer_for(request, writes=True)
        await delete_account(viewer=viewer, account_id=account_id)
        return Response(status_code=NO_CONTENT)

    @router.post("/api/accounts/{account_id}/grants", response_model=None)
    async def grant_access_to_an_account(
        request: Request, account_id: str, submission: GrantSubmission
    ) -> Response:
        """`ACC-S11`, `ACC-R10`: one member is given access to a private account."""
        viewer = await viewer_for(request, writes=True)
        await grant_access(viewer=viewer, account_id=account_id, member_id=submission.member_id)
        made = GrantFacts(account_id=account_id, member_id=submission.member_id)
        return JSONResponse(MadeGrantFacts(grant=made).model_dump(), status_code=CREATED)

    @router.delete("/api/accounts/{account_id}/grants/{member_id}", response_model=None)
    async def revoke_access_to_an_account(
        request: Request, account_id: str, member_id: str
    ) -> Response:
        """`ACC-S11`, `ACC-R10`: the access is taken back."""
        viewer = await viewer_for(request, writes=True)
        await revoke_grant(viewer=viewer, account_id=account_id, member_id=member_id)
        return Response(status_code=NO_CONTENT)

    return router
