"""What applying a rule to rows that already exist would change: `CAT-R20` to `CAT-R23`.

An application is the second act a rule has (`CAT-R20`): a rule applies by itself when a transaction
is made (`CAT-R16`), and giving it to the rows already stored is explicit, reported before it
happens, and undoable as one act (`CAT-R21`). This module is the decision those three requirements
are made of, and it is pure: `plan_application` is handed the household's rules, the rule being
applied and the rows the accounts area selected, and answers with what would change and the reasons
the rest would not.

Three readings are this module's rather than the spec's, and each is in slice 4.4's note:

- **Only the rows this rule is the winner for are planned** (`CAT-R15`). A row a higher-priority
  rule matches is one that rule already decided (`CAT-S12`), and a row no rule matches is not this
  rule's business either; an application changes the rows the engine would give this rule today, so
  what is stored and what the engine would say cannot disagree afterwards. A paused rule wins
  nothing, so applying one plans no changes at all — it is passed over (`CAT-R15`), which is not a
  refusal.
- **A row already carrying the rule's category is counted apart from the skips**, because
  `CAT-R22`'s reasons to skip are a member's own category, a split and — since slice 16.6 — a tag
  tied elsewhere, and "it already says what you asked for" is none of them: nothing was left undone
  about it.
- **The previous category is kept for every change** (`CAT-R21`), which for a row a rule had
  categorized earlier is a category rather than an absence.

**The third reason is checked last, and it is the only one whose fact is not a row's own.**
`TAG-R19` is a fact about the tags a row carries, which are the tags area's rows rather than columns
of this one, so it arrives as the set of rows the caller read it for
(`carrying_a_tag_of_another_category`) and the rule that made it is that area's own
(`spendle.tags.domain.tags.is_tied_elsewhere`). A row that is two things at once is reported as the
earlier reason, and the note of slice 16.6 says so; in practice the last two cannot overlap, because
a split row carries no category and `TAG-R16` has already taken its category tags off.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from spendle.categories.domain.rules import Candidate, Rule, matching_rule
from spendle.shared.domain.categorisation import CategorisableRow, CategorySource


class SkipReason(StrEnum):
    """`CAT-R22`: why a row an application matched is left exactly as it is."""

    #: `CAT-R17`: a member set this category, and a rule never overwrites one.
    A_MEMBER_SET_IT = "A_MEMBER_SET_IT"
    #: `ACC-R31`, `ACC-R33`: a split row carries no category and takes none.
    IT_CARRIES_A_SPLIT = "IT_CARRIES_A_SPLIT"
    #: `TAG-R19`: the row carries a tag tied to a category other than the rule's own.
    IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY = "IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY"


@dataclass(frozen=True)
class PlannedChange:
    """`CAT-R20`, `CAT-R21`: one row the application would change, and what it must be given
    back."""

    transaction_id: str
    #: `CAT-R21`: what the undo of this application restores, which is nothing at all for a row no
    #: rule had categorized before.
    previous_category_id: str | None


@dataclass(frozen=True)
class Skipped:
    """`CAT-R22`: one row the application matched and may not change, and the reason it may not."""

    transaction_id: str
    reason: SkipReason
    #: The category the row keeps, which is the member's own for the first reason, nothing for the
    #: second — a split row carries none — and whatever it had for the third, because a tag of
    #: another category stands in the way of a row that may carry a category of its own.
    category_id: str | None


@dataclass(frozen=True)
class ApplicationPlan:
    """`CAT-R20`: what an application would do, before anything is written.

    The counts a report shows are the lengths of the three collections rather than counters of their
    own, so a figure and the list it explains cannot drift apart. `application_id` is named once the
    act has run, and it is what the undo of `CAT-R21` is asked about.
    """

    rule_id: str
    category_id: str
    accounts_looked_at: int
    changes: tuple[PlannedChange, ...] = ()
    skipped: tuple[Skipped, ...] = ()
    already_carried: tuple[str, ...] = ()
    application_id: str | None = None

    @property
    def changed(self) -> int:
        """`CAT-R20`: how many transactions the application would change, or has."""
        return len(self.changes)

    @property
    def skipped_a_member_set(self) -> int:
        """`CAT-R22`: how many were left alone because a member had set their category."""
        return _count_of(self.skipped, SkipReason.A_MEMBER_SET_IT)

    @property
    def skipped_a_split(self) -> int:
        """`CAT-R22`: how many were left alone because they carry a split."""
        return _count_of(self.skipped, SkipReason.IT_CARRIES_A_SPLIT)

    @property
    def skipped_a_tag_of_another_category(self) -> int:
        """`CAT-R22`, `TAG-R19`: how many were left alone because a tag is tied elsewhere."""
        return _count_of(self.skipped, SkipReason.IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY)


def plan_application(
    *,
    the_rule: Rule,
    held: Sequence[Rule],
    rows: Sequence[CategorisableRow],
    accounts_looked_at: int,
    carrying_a_tag_of_another_category: Collection[str] = (),
) -> ApplicationPlan:
    """`CAT-R15`, `CAT-R20` to `CAT-R23`: the decision, for the rows the accounts area selected.

    `rows` are the transactions of the accounts the acting member may see (`CAT-R23`) — the
    selection itself is the accounts area's, because which accounts a member may read is that area's
    rule (`ACC-R09`, `ACC-R11`) — and `held` is the household's rules as they stand, the rule being
    applied among them. The plan is in the order the rows came in, so a test and a screen read it
    as the list they were given.

    `carrying_a_tag_of_another_category` is `TAG-R19`'s fact, and it is passed in rather than read
    from a row because it is not one: which tags a row carries and what each is tied to are the tags
    area's, reached through the port the caller used, and the rule that turns a tag's scope into an
    answer is that area's own. A row is in it as soon as one of its tags is tied to a category other
    than this rule's.
    """
    changes: list[PlannedChange] = []
    skipped: list[Skipped] = []
    already: list[str] = []
    for row in rows:
        winner = matching_rule(
            held,
            Candidate(
                account_id=row.account_id,
                description=row.description,
                amount_minor=row.amount_minor,
                payee=row.payee,
            ),
        )
        # `CAT-R15`: the first match wins, so this rule is applied where it is that match and
        # nowhere else — a paused rule is never the match, which is why applying one plans nothing.
        if winner is None or winner.id != the_rule.id:
            continue
        if row.category_id == the_rule.category_id:
            already.append(row.transaction_id)
            continue
        if row.a_member_set_it:
            skipped.append(Skipped(row.transaction_id, SkipReason.A_MEMBER_SET_IT, row.category_id))
            continue
        if row.carries_a_split:
            skipped.append(
                Skipped(row.transaction_id, SkipReason.IT_CARRIES_A_SPLIT, row.category_id)
            )
            continue
        # `TAG-R19`: the third reason, and it comes after the two the spec already had — so a row
        # that is two things at once is reported as the earlier one.
        if row.transaction_id in carrying_a_tag_of_another_category:
            skipped.append(
                Skipped(
                    row.transaction_id,
                    SkipReason.IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY,
                    row.category_id,
                )
            )
            continue
        changes.append(PlannedChange(row.transaction_id, row.category_id))
    return ApplicationPlan(
        rule_id=the_rule.id,
        category_id=the_rule.category_id,
        accounts_looked_at=accounts_looked_at,
        changes=tuple(changes),
        skipped=tuple(skipped),
        already_carried=tuple(already),
    )


@dataclass(frozen=True)
class AppliedChange:
    """`CAT-R20`, `CAT-R21`: one row an application changed, as the record of it holds the fact.

    A row of this per changed transaction is what makes the undo one act: the id every one of them
    shares names the application, `previous_category_id` is what the undo puts back, and `undone_at`
    is when that happened — nothing at all while the application still stands.
    """

    id: str
    application_id: str
    household_id: str
    rule_id: str
    transaction_id: str
    category_id: str
    previous_category_id: str | None
    applied_by_member_id: str
    applied_at: datetime
    undone_at: datetime | None = None

    @property
    def the_source_it_had(self) -> CategorySource | None:
        """`CAT-R36`: whose the previous category was, which the undo writes with it.

        A category a member set is never one an application changed (`CAT-R17`, `CAT-R22`), so what
        this row's application overwrote was either nothing at all or a rule's own — and a row with
        no category has no source. That is why the columns do not carry a second source: there is
        only one answer the previous value could have had.
        """
        return None if self.previous_category_id is None else CategorySource.RULE


def _count_of(skipped: Sequence[Skipped], reason: SkipReason) -> int:
    """How many of these skips are of that reason."""
    return sum(1 for one in skipped if one.reason is reason)
