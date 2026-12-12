"""What a response tells a client about a category, a rule, the queue and a month's figures.

The conventions are the parent spec's, and the same ones `spendle.accounts.api.facts` follows: money
crosses the wire in minor units with the currency it is in (`SPD-R01`, `SPD-R07`), and every instant
is written in UTC (`SPD-R05`). What a screen *does* with a figure — the symbol, the separators, the
explicit sign (`SPD-R08`) — belongs to the screen, so nothing here is sent already formatted.

Two shapes are worth saying out loud. A category's colour crosses as the token's own name
(`chart-3`), not as a hex value: `CAT-R05` says a colour comes from the project's chart palette, and
a client that received `#f472b6` would have to know which token that is to draw the rest of the
palette beside it. And a month's figures name every category of the set, a category with nothing in
the month among them (`CAT-R32`), so a screen shows the set rather than the month's activity.
"""

from __future__ import annotations

from pydantic import BaseModel

from spendle.categories.application.queue import BulkQueueAnswers
from spendle.categories.domain.acts import CategoryUsage
from spendle.categories.domain.applications import (
    ApplicationPlan,
    AppliedChange,
    Skipped,
)
from spendle.categories.domain.categories import Category
from spendle.categories.domain.queue import ReviewQueue
from spendle.categories.domain.rules import Rule
from spendle.categories.domain.totals import MonthlyTotals
from spendle.shared.domain.categorisation import WaitingTransaction


class CategoryFacts(BaseModel):
    """`CAT-R01`: one category, with exactly the facts the requirement lists."""

    id: str
    name: str
    kind: str
    color: str
    created_at: str


class CategoriesFacts(BaseModel):
    """`CAT-R11`: the set every member reads, in the household's own order."""

    categories: list[CategoryFacts]


class MadeCategoryFacts(BaseModel):
    """The category a create, a rename or a recolour leaves behind (`CAT-R06`)."""

    category: CategoryFacts


class CategoryUsageFacts(BaseModel):
    """`CAT-R08`: what names a category, which is what a delete would move."""

    transactions: int
    split_parts: int
    rules: int
    bills: int


class OneCategoryFacts(BaseModel):
    """`CAT-R08`: one category and what it would take to delete it.

    The two are one answer because they are one question: the delete panel of the approved
    `categories.html` says "It names 12 transactions, 2 split parts, 1 rule condition and 3 bills
    today" beside the control that deletes it, so a screen that had to ask twice could show a count
    for a category it had already read as something else.
    """

    category: CategoryFacts
    usage: CategoryUsageFacts


def category_facts(category: Category) -> CategoryFacts:
    """`CAT-R01`: one category as a client is told about it."""
    return CategoryFacts(
        id=category.id,
        name=category.name,
        kind=category.kind.value,
        color=category.color.value,
        created_at=category.created_at.isoformat(),
    )


def usage_facts(usage: CategoryUsage) -> CategoryUsageFacts:
    """`CAT-R08`: what a delete would move, as a client is told about it."""
    return CategoryUsageFacts(
        transactions=usage.transactions,
        split_parts=usage.split_parts,
        rules=usage.rules,
        bills=usage.bills,
    )


class CategoryFigureFacts(BaseModel):
    """`CAT-R29`, `CAT-R31`: one category's month, with the kind that says how to read it.

    The figure is the rows' own sum in minor units and its sign is theirs (`SPD-R03`); the kind is
    what says which side of the month it is on, which is why a refund in an expense category is a
    smaller spend rather than a bigger income.
    """

    category_id: str
    name: str
    kind: str
    amount_minor: int


class UncategorizedFacts(BaseModel):
    """`CAT-R33`: the money no category holds, reported on its own and counted with it.

    `amount_minor` is the money going out and `income_minor` the money coming in, never netted
    (`CAT-R31`); `counted` is every row with no category, either side.
    """

    amount_minor: int
    income_minor: int
    counted: int


class MonthlyTotalsFacts(BaseModel):
    """`CAT-R29` to `CAT-R35`: one month's category figures, and everything they are made of.

    Every fact `CAT-R32` asks an answer to name is here: the month, the household's own zone it was
    measured in (`SPD-R06`), how many transactions the figures cover, and the accounts the figure
    could not be made of. `spending_minor` and `income_minor` are the two sides of the month
    (`CAT-R31`), added up as integers (`SPD-R01`) and never netted against each other; the
    uncategorized money is *not* part of `spending_minor`, because `CAT-R33` reports it separately
    and a reader that wants the month's whole spend should add it deliberately.
    """

    month: str
    time_zone: str
    currency: str
    counted: int
    income_minor: int
    spending_minor: int
    categories: list[CategoryFigureFacts]
    uncategorized: UncategorizedFacts
    accounts_without_rows: list[str]


def monthly_totals_facts(totals: MonthlyTotals) -> MonthlyTotalsFacts:
    """`CAT-R34`: the month's figures, in the one shape the three readers of them share."""
    return MonthlyTotalsFacts(
        month=str(totals.month),
        time_zone=totals.time_zone,
        # The one currency `SPD-R07` gives a household, taken from the figure itself so a report
        # cannot name a currency its own amounts are not in.
        currency=totals.spending.currency.value,
        counted=totals.counted,
        income_minor=totals.income.minor_units,
        spending_minor=totals.spending.minor_units,
        categories=[
            CategoryFigureFacts(
                category_id=one.category_id,
                name=one.name,
                kind=one.kind.value,
                amount_minor=one.amount.minor_units,
            )
            for one in totals.categories
        ],
        uncategorized=UncategorizedFacts(
            amount_minor=totals.uncategorized.amount.minor_units,
            income_minor=totals.uncategorized.income.minor_units,
            counted=totals.uncategorized.counted,
        ),
        accounts_without_rows=list(totals.accounts_without_rows),
    )


class WaitingTransactionFacts(BaseModel):
    """`CAT-R24`: one transaction waiting for a category, as the queue draws it.

    `posted_date` is a plain date rather than an instant, because a transaction's date is a fact
    about the household's own day (`SPD-R04`), and `origin` is where the row came from (`ACC-R18`),
    which the queue shows so a member can tell a synced row from one they typed.
    """

    id: str
    posted_date: str
    description: str
    account_id: str
    account_name: str
    amount_minor: int
    origin: str


class QueuePageFacts(BaseModel):
    """`CAT-R38`: where a page of the queue sits, and how many pages the narrowing takes.

    The four numbers of `spendle.accounts.api.facts.PageFacts`, which the transaction list and the
    suggestions answer with as well, so the same shape crosses the wire and a screen's pager is one
    control rather than three. Two areas may not import one another's modules (`PLAN.md` section 3),
    so the shape is stated here rather than imported, and the integration test that reads a page of
    the queue holds the two answers to the same keys.
    """

    number: int
    per_page: int
    rows: int
    pages: int


class ReviewQueueFacts(BaseModel):
    """`CAT-R24`, `CAT-R26`, `CAT-R38`: one page of the queue, its total, and the queue's count.

    Two figures travel beside the page and they answer two different questions. `count` is
    `CAT-R26`'s and it is over the *whole* scope: it is the figure a screen's nav item shows, and it
    does not move when a member narrows the queue or turns a page (`CAT-R38`). `total_count` is what
    the narrowing holds, which is what tells a pager how many pages there are — `ACC-R36`'s own name
    for that figure, said of the queue.
    """

    transactions: list[WaitingTransactionFacts]
    page: QueuePageFacts
    total_count: int
    count: int


def waiting_transaction_facts(row: WaitingTransaction) -> WaitingTransactionFacts:
    """`CAT-R24`: one waiting row as a client is told about it."""
    return WaitingTransactionFacts(
        id=row.transaction_id,
        posted_date=row.posted_date.isoformat(),
        description=row.description,
        account_id=row.account_id,
        account_name=row.account_name,
        amount_minor=row.amount_minor,
        origin=row.origin,
    )


def review_queue_facts(queue: ReviewQueue) -> ReviewQueueFacts:
    """`CAT-R26`, `CAT-R38`: one page of the queue, the narrowing's total, and the scope's count."""
    return ReviewQueueFacts(
        transactions=[waiting_transaction_facts(one) for one in queue.rows],
        page=QueuePageFacts(
            number=queue.number,
            per_page=queue.per_page,
            rows=len(queue.rows),
            pages=queue.pages,
        ),
        total_count=queue.total,
        count=queue.count,
    )


class RefusedRowFacts(BaseModel):
    """`CAT-R40`: one chosen row a press refused, with the refusal's own code and its sentence.

    The two words are the *row's* own refusal rather than the press's, which is what lets a screen
    mark the row it belongs to and leave the answered rows standing.
    """

    transaction_id: str
    code: str
    message: str


class BulkQueueAnswersFacts(BaseModel):
    """`CAT-R40`: what one press did, row by row — the rows answered and the rows refused."""

    action: str
    answered: list[str]
    refused: list[RefusedRowFacts]


def bulk_queue_answers_facts(answers: BulkQueueAnswers) -> BulkQueueAnswersFacts:
    """`CAT-R40`: one press's answer as a client reads it — what it did, and what it could not."""
    return BulkQueueAnswersFacts(
        action=answers.action,
        answered=list(answers.answered),
        refused=[
            RefusedRowFacts(transaction_id=one.transaction_id, code=one.code, message=one.message)
            for one in answers.refused
        ],
    )


class RuleFacts(BaseModel):
    """`CAT-R12`, `CAT-R13`: one rule, with exactly the facts the requirements list.

    The conditions cross flat rather than nested, because that is what they are: four alternatives,
    each optional, with the two halves of a pair moving together. The editor draws them as fields
    and sends them back as fields, and a screen that had to know which of them was the odd one out
    would be reading a structure this requirement does not have.
    """

    id: str
    category_id: str
    priority: int
    state: str
    created_at: str
    description_test: str | None
    description_value: str | None
    payee_test: str | None
    payee_value: str | None
    amount_min_minor: int | None
    amount_max_minor: int | None
    account_id: str | None


class RulesFacts(BaseModel):
    """`CAT-R15`: the household's rules, in the order they are tried in."""

    rules: list[RuleFacts]


class MadeRuleFacts(BaseModel):
    """The rule a create, an edit or a state change leaves behind (`CAT-R12`, `CAT-R19`)."""

    rule: RuleFacts


def rule_facts(rule: Rule) -> RuleFacts:
    """`CAT-R12`: one rule as a client is told about it."""
    return RuleFacts(
        id=rule.id,
        category_id=rule.category_id,
        priority=rule.priority,
        state=rule.state.value,
        created_at=rule.created_at.isoformat(),
        description_test=None if rule.description_test is None else rule.description_test.value,
        description_value=rule.description_value,
        payee_test=None if rule.payee_test is None else rule.payee_test.value,
        payee_value=rule.payee_value,
        amount_min_minor=rule.amount_min_minor,
        amount_max_minor=rule.amount_max_minor,
        account_id=rule.account_id,
    )


class SkippedFacts(BaseModel):
    """`CAT-R22`: one row an application matched and may not change, and the reason it may not.

    One reason per row, and the reason is the enum's own word rather than a sentence: `CAT-R22` asks
    the report to name the reasons it skipped for, and the approved `apply-to-existing.html` draws a
    "Because" beside each row — the sentence a member reads belongs to the screen, which can write
    it once for each reason.
    """

    transaction_id: str
    reason: str
    category_id: str | None


class RuleApplicationFacts(BaseModel):
    """`CAT-R20` to `CAT-R23`: what an application would change, or what it did.

    `application_id` is the one fact that says which of the two an answer is: the report names none,
    because nothing was written, and the act that ran names the one `CAT-R21`'s undo is asked about.
    `changed` and the three skip counts are the lengths of the lists they describe rather than
    figures of their own, so a number and the rows behind it cannot drift apart.
    """

    rule_id: str
    category_id: str
    accounts_looked_at: int
    changed: int
    skipped: list[SkippedFacts]
    skipped_a_member_set: int
    skipped_a_split: int
    #: `TAG-R19`: the third reason `CAT-R22` names, which is a row carrying a tag tied elsewhere.
    skipped_a_tag_of_another_category: int
    already_carried: list[str]
    application_id: str | None


class RuleApplicationAnswer(BaseModel):
    """`CAT-R20`: the report as one named field, so a client reads one thing."""

    application: RuleApplicationFacts


class UndoneApplicationFacts(BaseModel):
    """`CAT-R21`: the undo's answer — the application, and the rows that came back."""

    application_id: str
    restored: int
    transactions: list[str]


def skipped_facts(skipped: Skipped) -> SkippedFacts:
    """`CAT-R22`: one skipped row as a client is told about it, with the reason it names."""
    return SkippedFacts(
        transaction_id=skipped.transaction_id,
        reason=skipped.reason.value,
        category_id=skipped.category_id,
    )


def rule_application_facts(plan: ApplicationPlan) -> RuleApplicationFacts:
    """`CAT-R20` to `CAT-R23`: a plan or an application, in the one shape both answers have."""
    return RuleApplicationFacts(
        rule_id=plan.rule_id,
        category_id=plan.category_id,
        accounts_looked_at=plan.accounts_looked_at,
        changed=plan.changed,
        skipped=[skipped_facts(one) for one in plan.skipped],
        skipped_a_member_set=plan.skipped_a_member_set,
        skipped_a_split=plan.skipped_a_split,
        skipped_a_tag_of_another_category=plan.skipped_a_tag_of_another_category,
        already_carried=list(plan.already_carried),
        application_id=plan.application_id,
    )


def undone_application_facts(
    application_id: str, changes: tuple[AppliedChange, ...]
) -> UndoneApplicationFacts:
    """`CAT-R21`: what the undo restored, which is every row the application had changed."""
    return UndoneApplicationFacts(
        application_id=application_id,
        restored=len(changes),
        transactions=[one.transaction_id for one in changes],
    )
