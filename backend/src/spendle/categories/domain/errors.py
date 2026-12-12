"""The refusals of the categories area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Slice 4.1 adds the five the set's own rules
raise: a kind that is neither of the two, a colour outside the palette, a name that is not one to 40
characters, a name another category of the household already holds, and the hundred-and-first
category. Slice 4.2 adds the five the acts on a category raise: one for a row that is not there, and
four for the delete's target — none given (`CAT-R09`), the category being deleted, one of the other
kind (`CAT-R07`), and uncategorized while a split part or a rule still names the category. The
slices that follow add theirs where they are written. Slice 4.3 adds the nine a rule raises: a rule
that is not there, a rule with no condition at all (`CAT-R12`), a priority the household already
holds (`CAT-R12`, `CAT-S21`), a test that is not one of the three (`CAT-R13`), a test with half of
its pair, a text with nothing in it, a range the wrong way round (`CAT-R13`), a state that is
neither of the two (`CAT-R12`), and an account the household does not hold (`CAT-R13`). Slice 4.4
adds the three a rule's application raises: one for an application that is not there, one for an
application undone already, and one for the transaction a rule is to be made from. Slice 4.5 adds
the one the review queue's act raises: a transaction that already carries a category. D39 adds the
two the queue's answer over several rows raises: a chosen row whose value is in its parts (`CAT-R40`
with `ACC-R31`, which is a row the queue never held) and a press that sets a category and named none
(`CAT-R40`).

`CategoryLimitReached` carries no field, deliberately: what is refused is the household's state
rather than the value a member typed, so a form marks the act rather than an input, and the sentence
names the limit (`CAT-R04`). The four the delete meets carry none either, which is what phase 4's
mock decision 11 settled: they are drawn as banners beside the form, not against a field.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spendle.shared.domain.errors import Conflict, NotFound, ValidationFailed

if TYPE_CHECKING:
    # `CAT-R07`'s refusal names both kinds, and the kinds are the domain's own. The import is for
    # the annotation only: `spendle.categories.domain.categories` imports this module, so a runtime
    # import here would be a cycle.
    from spendle.categories.domain.categories import CategoryKind


class UnknownCategoryKind(ValidationFailed):
    """A kind `CAT-R01` does not name, such as `BOTH` (`CAT-S03`)."""

    code = "unknown_category_kind"
    field = "kind"

    def __init__(self) -> None:
        super().__init__("The kind must be Income or Expense.")


class UnknownCategoryColor(ValidationFailed):
    """A colour outside the project's chart palette (`CAT-R05`)."""

    code = "unknown_category_color"
    field = "color"

    def __init__(self) -> None:
        super().__init__("The colour must be one of the eight in the palette.")


class InvalidCategoryName(ValidationFailed):
    """A name that is not one to 40 characters (`CAT-R02`)."""

    code = "invalid_category_name"
    field = "name"

    def __init__(self) -> None:
        super().__init__("A category name needs 1 to 40 characters.")


class DuplicateCategoryName(Conflict):
    """A name the household's categories already hold (`CAT-R02`, `CAT-S02`).

    The comparison spans both kinds (`CAT-R02`): the name is what a member reads in a picker, so an
    income category holds it against an expense one too.
    """

    code = "duplicate_category_name"
    field = "name"

    def __init__(self, name: str) -> None:
        super().__init__(f"You already have a category named {name!r}.")


class CategoryLimitReached(Conflict):
    """`CAT-R04`: a household holds at most 100 categories, and this one is full.

    The sentence names the limit, because a member who has to delete a category before this one can
    exist needs to know which number they have reached.
    """

    code = "category_limit_reached"

    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"A household holds at most {limit} categories.")


class CategoryNotFound(NotFound):
    """A category that is not there (`CAT-R08`, `CAT-R09`).

    A category is household configuration every member reads (`CAT-R11`), so no fact has to be kept
    back and the sentence is the same whether the id belongs to another household or to nobody.
    """

    code = "category_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such category.")


class NoDeleteTargetGiven(ValidationFailed):
    """`CAT-R09`: a delete says where its rows go, and this one said nothing.

    Saying nothing is refused rather than guessed, and the sentence names both answers a caller has.
    The refusal belongs to the act rather than to a field, which is what phase 4's mock decision 11
    settled for every refusal the delete meets: it marks the act, not an input.
    """

    code = "no_delete_target_given"

    def __init__(self) -> None:
        super().__init__(
            "Say where the transactions should go: another category of the same kind, or"
            " uncategorized."
        )


class TargetIsTheDeletedCategory(Conflict):
    """`CAT-R08`: a delete whose target is the category being deleted.

    Slice 4.2's own refusal rather than the spec's: `CAT-R08` says the target is *another* category,
    and a delete that names itself is a mistake no later rule can repair. Refusing it here is also
    what keeps it from reaching the database as a key violation, which would be a 500 rather than a
    sentence a member can act on (`SPD-R27`).
    """

    code = "target_is_the_deleted_category"

    def __init__(self) -> None:
        super().__init__("Choose a different category: a category cannot take its own rows.")


class TargetOfAnotherKind(Conflict):
    """`CAT-R07`, `CAT-R09`: a target of the other kind, naming both kinds.

    Both kinds are in the sentence because that is the whole content of the refusal: the member has
    to see that the two categories are different sorts of thing, not that an id was mistyped.
    """

    code = "target_of_another_kind"

    def __init__(self, category_kind: CategoryKind, target_kind: CategoryKind) -> None:
        self.category_kind = category_kind
        self.target_kind = target_kind
        super().__init__("Kinds must match. Choose a category of the same kind, or uncategorized.")


class UncategorizedTargetNotAllowed(Conflict):
    """`CAT-R09` read with `ACC-R31` and `CAT-R12`: a split part or a rule still names the category.

    Uncategorized is a target `CAT-R08` allows, but a split part (`ACC-R31`, `ACC-R33`) and a rule
    (`CAT-R12`) each have to name a category: neither can be moved to nowhere, so the act is refused
    rather than guessed at. Both counts travel with the refusal, so a screen can say what is in the
    way instead of only that something is.
    """

    code = "uncategorized_target_not_allowed"

    def __init__(self, *, split_parts: int, rules: int) -> None:
        self.split_parts = split_parts
        self.rules = rules
        super().__init__(
            "A split part and a rule have to name a category, so this one cannot be deleted to"
            " uncategorized: choose another category of the same kind, or clear them first."
        )


class RuleNotFound(NotFound):
    """A rule that is not there (`CAT-R19`).

    A rule is household configuration every member reads (`CAT-R19` names the role that may change
    one), so the sentence is the same whether the id belongs to another household or to nobody.
    """

    code = "rule_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such rule.")


class RuleNeedsACondition(ValidationFailed):
    """`CAT-R12`: a rule with no condition at all is not a rule.

    The four conditions of `CAT-R13` are alternatives and at least one of them is required, so the
    sentence names all four rather than the one that is missing — a member who has written none of
    them has to choose one.
    """

    code = "rule_needs_a_condition"

    def __init__(self) -> None:
        super().__init__("A rule needs a condition.")


class UnknownRuleTest(ValidationFailed):
    """`CAT-R13`: a test that is not one of the three — `CONTAINS`, `EQUALS`, `STARTS_WITH`."""

    code = "unknown_rule_test"

    def __init__(self, field: str) -> None:
        self.field = field
        super().__init__("The test must be Contains, Starts with or Equals.")


class RuleTestIsIncomplete(ValidationFailed):
    """`CAT-R13`: a test and the text it compares against move together, and one of them is missing.

    The schema holds the same rule (`(description_test IS NULL) = (description_value IS NULL)` in
    `spendle.categories.adapters.tables`), so a rule that reached the table in this state would be
    refused there as a failure rather than as a sentence (`SPD-R27`).
    """

    code = "rule_test_is_incomplete"

    def __init__(self, field: str) -> None:
        self.field = field
        super().__init__(f"A {field.replace('_', ' ')} needs both a test and the text it compares.")


class RuleTextIsEmpty(ValidationFailed):
    """`CAT-R13`: a description or a payee test with no text to compare against."""

    code = "rule_text_is_empty"

    def __init__(self, field: str) -> None:
        self.field = field
        super().__init__(f"A {field.replace('_', ' ')} cannot be empty.")


class RuleRangeIsBackwards(ValidationFailed):
    """`CAT-R13`: an amount range whose minimum is above its maximum.

    Either bound may be left out, and the one that is not has no partner to be compared with, so
    only a range that states both can be the wrong way round.
    """

    code = "rule_range_is_backwards"

    def __init__(self, *, minimum: int, maximum: int) -> None:
        self.minimum = minimum
        self.maximum = maximum
        self.field = "amount_min_minor"
        super().__init__("The minimum is above the maximum. Swap them.")


class RulePriorityTaken(Conflict):
    """`CAT-R12`, `CAT-S21`: one priority, one rule, and this one belongs to a rule already.

    The priority is the order rules are tried in (`CAT-R15`), so a household holding two rules at
    one priority would have no order at all. The refusal quotes the number, because the member's
    next act is to choose another one.
    """

    code = "rule_priority_taken"
    field = "priority"

    def __init__(self, priority: int) -> None:
        self.priority = priority
        super().__init__(f"Order {priority} is taken. Choose another.")


class UnknownRuleState(ValidationFailed):
    """`CAT-R12`: a state that is neither `ACTIVE` nor `PAUSED`."""

    code = "unknown_rule_state"
    field = "state"

    def __init__(self) -> None:
        super().__init__("The status must be Active or Paused.")


class UnknownRuleAccount(ValidationFailed):
    """`CAT-R13`: the account a rule's condition names is not one this household holds.

    A rule's account condition is read against the account a transaction sits in (`CAT-R13`), so an
    id that names no account of the household could never match anything — and the key that holds
    the column to a real account (`0011`) would refuse the row as a failure rather than as a
    sentence (`SPD-R27`).
    """

    code = "unknown_rule_account"
    field = "account_id"

    def __init__(self) -> None:
        super().__init__("There is no such account in this household.")


class UnknownRuleTransaction(NotFound):
    """`CAT-R18`, `CAT-R27`: a transaction this member may read is not there.

    Slice 4.4's refusal, and the queue's act of slice 4.5 answers with it too: both read one row by
    its id in the member's own scope. One refusal for absence and for another member's private
    account, on purpose — the two are one answer wherever a row is read that way (`ACC-R12`), and a
    difference here would tell a member that a row they may not see exists (`ACC-R11`).
    """

    code = "unknown_rule_transaction"

    def __init__(self) -> None:
        super().__init__("There is no such transaction.")


class ApplicationNotFound(NotFound):
    """`CAT-R21`: there is no such application of a rule to undo.

    The lookup is by the viewer's own household, like every read of money data (`IDN-R49`), so an
    application of another household is not found rather than found and refused.
    """

    code = "application_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such application of a rule.")


class RuleApplicationAlreadyUndone(Conflict):
    """`CAT-R21`: this application has been undone already, and its rows are as they were before it.

    Slice 4.4's own refusal rather than the spec's: an application is undoable *as one act*, and a
    second undo of it would put back categories that other acts may have moved since — or, worse,
    put back one and report a second act that changed nothing. Refusing it is what makes "one act"
    true, in the same way slice 4.2 refused a delete whose target was itself.
    """

    code = "rule_application_already_undone"

    def __init__(self) -> None:
        super().__init__("That application has been undone already.")


class RowCarriesACategory(Conflict):
    """`CAT-R27` with `CAT-R17`: the act is about a row that carries no category, and this one does.

    "Leave this uncategorized" is not a way to clear a category. The category the row carries was
    set by a member (`ACC-R22`) or given by a rule (`CAT-R16`, `CAT-R20`), and this act names
    neither, so a row that carries one is refused rather than emptied — the same protection a rule
    owes a category a member set (`CAT-R17`), owed here by an act of the queue's own.
    """

    code = "row_carries_a_category"

    def __init__(self) -> None:
        super().__init__("That transaction already carries a category: change or clear it there.")


class AChosenRowsTagWasRefused(Conflict):
    """`TAG-R23` with `TAG-R09`, `TAG-R11`: a tag the press carries that this row may not take.

    The code and the sentence are the tags area's, because the rules that refuse a tag are that
    area's; they cross this area's port as `spendle.shared.domain.tagging.RefusedTag` rather than
    as an error of that area's, which this area owns none of (`PLAN.md` section 3). What this class
    adds is the **raise**: the row's own transaction ends here, so the category the press was
    setting is not written either, and a row is never answered by half (`CAT-R40`).
    """

    def __init__(self, *, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class RowCarriesASplit(Conflict):
    """`CAT-R40` with `ACC-R31`: a chosen row whose value is in its parts, so it is not a queue row.

    The queue holds rows that carry no category and take one (`CAT-R24`), and a split row's whole
    carries no category *and takes none*: its parts are its categorisation (`CAT-R29`), so a press
    that set one on the whole would write a value nothing reads, and a press that left it alone
    would record an act about a row the queue never held. A row's own controls cannot reach this
    state — the queue never offers such a row — so this refusal is the plural's, and it is one row's
    rather than the press's: the rows after it are still answered (`CAT-R40`).
    """

    code = "row_carries_a_split"

    def __init__(self) -> None:
        super().__init__(
            "That transaction's amount is in its parts: set each part's category there."
        )


class NoCategoryToSet(ValidationFailed):
    """`CAT-R40`: a press that sets a category and named none, which is a press with nothing to do.

    The one request a press cannot obey: `SET_CATEGORY` *is* the category it sets, so a request that
    names none is refused rather than answered with a report of nothing (`SPD-R27`).
    """

    code = "no_category_to_set"
    field = "category_id"

    def __init__(self) -> None:
        super().__init__("Say which category to set, or leave the rows uncategorized instead.")
