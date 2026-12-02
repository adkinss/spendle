"""The rule resource and the acts on it: `CAT-S10` to `CAT-S21` through HTTP.

Nine routes, and they are the four acts a rule has and the three that are about applying one. The
acts are a create, an edit, a state change and a delete; the editor's Save is the second of them,
which slice 4.7 adds because `CAT-R19` names "create, **change**, pause or delete a rule" and the
approved `rule-editor.html` had drawn the control for it. The other three are `CAT-R20`'s: the
report, which is the same request as the application with `confirm` absent, the application itself,
and the undo, which is addressed by the application the report named (`CAT-R21`).

Two shapes here are this layer's decision. The first is that **the report and the application are
one route with two answers** rather than two routes: `CAT-R20` makes the second request a *second
confirmation* of the first, so what a member confirmed is what the act does, and a route that did
both would have to hold a report between them. The second is that **the undo answers with what came
back** — the rows, and how many — because `CAT-R21` restores a set of categories and a screen that
had only a `204` could not say which.

Every route resolves the viewer before it does anything, and every write asks for the right one
(`writes=True`, `IDN-R41`): a Viewer reads the rules and hands none of the acts to a use case, each
of which asks the role for itself (`CAT-R19`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.categories.api.facts import (
    MadeRuleFacts,
    RuleApplicationAnswer,
    RulesFacts,
    rule_application_facts,
    rule_facts,
    undone_application_facts,
)
from spendle.categories.api.viewer import RequestViewer
from spendle.categories.application.applications import (
    ApplyRule,
    CreateRuleFromATransaction,
    UndoRuleApplication,
)
from spendle.categories.application.rules import (
    CreateRule,
    DeleteRule,
    EditRule,
    ReadOneRule,
    ReadRules,
    SetRuleState,
)
from spendle.categories.domain.rules import RuleConditions

#: `CAT-R12`: the rule resource, and every act this slice has on it.
CATEGORY_RULES_PATH = "/api/category-rules"
#: `CAT-R18`: the rule a transaction hands its own facts to.
RULE_FROM_TRANSACTION_PATH = f"{CATEGORY_RULES_PATH}/from-transaction"
#: `CAT-R19`: a deletion has nothing to say.
NO_CONTENT = 204
#: `CAT-R12`, `CAT-R18`: a rule was made, and the body is the rule it made.
CREATED = 201


class RuleSubmission(BaseModel):
    """`CAT-R12`, `CAT-R13`: a rule as a member writes one — its category, its priority, its tests.

    The conditions are the flat fields of `RuleConditions`, and the two halves of each pair are
    optional here rather than validated by the framework: a test with no text and a text with no
    test are refused by the domain (`RuleTestIsIncomplete`), which is what makes them the same kind
    of refusal as a taken priority (`SPD-R27`). What a save may not state is the rule's state: that
    is `CAT-R19`'s separate act, and a request that could set it would be a second way to pause a
    rule.
    """

    model_config = ConfigDict(extra="forbid")

    category_id: str
    priority: int
    description_test: str | None = None
    description_value: str | None = None
    payee_test: str | None = None
    payee_value: str | None = None
    amount_min_minor: int | None = None
    amount_max_minor: int | None = None
    account_id: str | None = None

    def conditions(self) -> RuleConditions:
        """The four alternatives as the domain reads them (`CAT-R13`)."""
        return RuleConditions(
            description_test=self.description_test,
            description_value=self.description_value,
            payee_test=self.payee_test,
            payee_value=self.payee_value,
            amount_min_minor=self.amount_min_minor,
            amount_max_minor=self.amount_max_minor,
            account_id=self.account_id,
        )


class StateSubmission(BaseModel):
    """`CAT-R19`: the state a rule is to hold — the two words, and nothing else."""

    model_config = ConfigDict(extra="forbid")

    state: str


class ApplicationSubmission(BaseModel):
    """`CAT-R20`: whether this request is the report or the application it reported."""

    model_config = ConfigDict(extra="forbid")

    confirm: bool = False


class RuleFromTransactionSubmission(BaseModel):
    """`CAT-R18`: the transaction a rule starts from, and the two facts a member states."""

    model_config = ConfigDict(extra="forbid")

    transaction_id: str
    category_id: str
    priority: int


def rules_router(
    *,
    viewer_for: RequestViewer,
    read_rules: ReadRules,
    read_one_rule: ReadOneRule,
    create_rule: CreateRule,
    edit_rule: EditRule,
    set_rule_state: SetRuleState,
    delete_rule: DeleteRule,
    create_rule_from_a_transaction: CreateRuleFromATransaction,
    apply_rule: ApplyRule,
    undo_application: UndoRuleApplication,
) -> APIRouter:
    """The router over the rules, the acts on one, and what applying one does."""
    router = APIRouter()

    @router.get(CATEGORY_RULES_PATH, response_model=None)
    async def the_rules(request: Request) -> Response:
        """`CAT-R12`, `CAT-R15`: the household's rules, in the order they are tried in."""
        viewer = await viewer_for(request)
        held = await read_rules(viewer=viewer)
        return JSONResponse(RulesFacts(rules=[rule_facts(one) for one in held]).model_dump())

    @router.post(CATEGORY_RULES_PATH, response_model=None)
    async def make_a_rule(request: Request, submission: RuleSubmission) -> Response:
        """`CAT-R12`, `CAT-R13`, `CAT-R19`: an active member writes a rule."""
        viewer = await viewer_for(request, writes=True)
        made = await create_rule(
            viewer=viewer,
            category_id=submission.category_id,
            priority=submission.priority,
            conditions=submission.conditions(),
        )
        return JSONResponse(MadeRuleFacts(rule=rule_facts(made)).model_dump(), status_code=CREATED)

    @router.post(RULE_FROM_TRANSACTION_PATH, response_model=None)
    async def make_a_rule_from_a_transaction(
        request: Request, submission: RuleFromTransactionSubmission
    ) -> Response:
        """`CAT-R18`, `CAT-S16`: the rule a transaction hands its own facts to."""
        viewer = await viewer_for(request, writes=True)
        made = await create_rule_from_a_transaction(
            viewer=viewer,
            transaction_id=submission.transaction_id,
            category_id=submission.category_id,
            priority=submission.priority,
        )
        return JSONResponse(MadeRuleFacts(rule=rule_facts(made)).model_dump(), status_code=CREATED)

    @router.get(f"{CATEGORY_RULES_PATH}/{{rule_id}}", response_model=None)
    async def one_rule(request: Request, rule_id: str) -> Response:
        """`CAT-R12`: one rule, which is what the editor is shown."""
        viewer = await viewer_for(request)
        held = await read_one_rule(viewer=viewer, rule_id=rule_id)
        return JSONResponse(MadeRuleFacts(rule=rule_facts(held)).model_dump())

    @router.patch(f"{CATEGORY_RULES_PATH}/{{rule_id}}", response_model=None)
    async def change_a_rule(request: Request, rule_id: str, submission: RuleSubmission) -> Response:
        """`CAT-R19`'s "change": the rule as it is to stand, under the id it always had."""
        viewer = await viewer_for(request, writes=True)
        saved = await edit_rule(
            viewer=viewer,
            rule_id=rule_id,
            category_id=submission.category_id,
            priority=submission.priority,
            conditions=submission.conditions(),
        )
        return JSONResponse(MadeRuleFacts(rule=rule_facts(saved)).model_dump())

    @router.post(f"{CATEGORY_RULES_PATH}/{{rule_id}}/state", response_model=None)
    async def set_a_rules_state(
        request: Request, rule_id: str, submission: StateSubmission
    ) -> Response:
        """`CAT-R19`, `CAT-S21`: a member pauses a rule, or resumes it."""
        viewer = await viewer_for(request, writes=True)
        moving = await set_rule_state(viewer=viewer, rule_id=rule_id, state=submission.state)
        return JSONResponse(MadeRuleFacts(rule=rule_facts(moving)).model_dump())

    @router.delete(f"{CATEGORY_RULES_PATH}/{{rule_id}}", response_model=None)
    async def delete_a_rule(request: Request, rule_id: str) -> Response:
        """`CAT-R19`: a member deletes a rule."""
        viewer = await viewer_for(request, writes=True)
        await delete_rule(viewer=viewer, rule_id=rule_id)
        return Response(status_code=NO_CONTENT)

    @router.post(f"{CATEGORY_RULES_PATH}/{{rule_id}}/applications", response_model=None)
    async def apply_a_rule(
        request: Request, rule_id: str, submission: ApplicationSubmission
    ) -> Response:
        """`CAT-R20` to `CAT-R23`: the report, which changes nothing, or the act it reported."""
        viewer = await viewer_for(request, writes=True)
        plan = await apply_rule(viewer=viewer, rule_id=rule_id, confirm=submission.confirm)
        return JSONResponse(
            RuleApplicationAnswer(application=rule_application_facts(plan)).model_dump()
        )

    @router.delete(
        f"{CATEGORY_RULES_PATH}/{{rule_id}}/applications/{{application_id}}", response_model=None
    )
    async def undo_an_application(request: Request, rule_id: str, application_id: str) -> Response:
        """`CAT-R21`, `CAT-S19`: one application undone, and the rows that came back with it.

        The rule is in the address because an application is a fact about one, and what the route
        does with it is nothing: `UndoRuleApplication` is asked about the application alone, and it
        refuses an id that names no application of this household (`CAT-R21`). The path names both
        ids so a client that has the report in hand can address the undo without holding a second
        fact, which is what the approved `apply-to-existing.html` draws.
        """
        viewer = await viewer_for(request, writes=True)
        restored = await undo_application(viewer=viewer, application_id=application_id)
        return JSONResponse(undone_application_facts(application_id, restored).model_dump())

    return router
