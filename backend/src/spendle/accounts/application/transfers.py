"""Linking two rows, removing the link, and the pair a member is offered (`ACC-R27`-`R30`).

Every act of the slice runs the same three steps in the same order as the acts on a transaction do:
the role (`ACC-R13` — a Viewer reads and changes none), the rows scoped to the household and to what
the viewer may see (`ACC-R11`, `ACC-R12`), then the rule the act is about, which is in `domain/`.
What these do is the order and the transaction — a removal with its record as one act, and a
dismissal with its own (`SPD-R26`, `SPD-R28`).

Three decisions are the slice's rather than the spec's, and each is in its note:

- **Removing a link dismisses the pair as well** (`ACC-R29`'s act answering `ACC-R30`'s question).
  `ACC-R29` returns both rows to ordinary spending and income, and `ACC-R30` would offer the very
  same pair again on the next read, because exact opposites within three days stay exact opposites
  within three days: a member who has just said "not a transfer" would be asked again. What the
  removal also writes is the dismissal, in the same transaction, and it is not a second act in the
  trail (`ACC-S27` asks for one record of the removal).
- **The link's own row is its record.** `ACC-R27` does not ask for a trail record of a link, and the
  link is not an act that has to be reconstructible: it is a row that is read, named on both of the
  transactions it joins, and removed by an act that *is* recorded.
- **A dismissal is recorded in the trail as well as stored** (`SPD-R28` with `IDN-R51`): the row
  says which pair and who, and the trail says when in the household's own history of acts.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from spendle.accounts.application.ports import Database, Repositories
from spendle.accounts.application.rows import readable_transaction
from spendle.accounts.domain.accounts import Actor, require_a_writer
from spendle.accounts.domain.errors import (
    TransactionAlreadyLinked,
    TransactionNotFound,
    TransferLinkNotFound,
    TransferNeedsTwoAccounts,
)
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.transfers import (
    SuggestionPage,
    TransferDismissal,
    TransferLink,
    a_page_of,
    new_dismissal,
    new_link,
    require_no_existing_link,
    require_two_accounts,
    suggestions,
)
from spendle.accounts.domain.visibility import visible_accounts
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import SpendleError
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `ACC-R29` and `ACC-R30`: the two acts of a transfer the trail records.
TRANSFER_UNLINKED_KIND = "transfer_unlinked"
TRANSFER_SUGGESTION_DISMISSED_KIND = "transfer_suggestion_dismissed"


def transfer_details(link: TransferLink) -> dict[str, object]:
    """`ACC-R29`: what the trail keeps of a removed link — the link, and the two rows it joined."""
    return {
        "link_id": link.id,
        "transaction_a_id": link.transaction_a_id,
        "transaction_b_id": link.transaction_b_id,
    }


class LinkTransfer:
    """`ACC-S25`, `ACC-S26`, `ACC-R27`: two rows of two accounts become one transfer."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, transaction_a_id: str, transaction_b_id: str
    ) -> TransferLink:
        """The link as it was stored (`ACC-R27`).

        Each row is read the way every read of a row goes, so both are of this household and both
        are in accounts the viewer may see; then the pair's own rules run, and the link is written
        only once they pass — which is what makes `ACC-S26`'s refusal leave the existing link
        untouched rather than half-changed.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            first = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_a_id
            )
            second = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_b_id
            )
            require_two_accounts(first, second)
            require_no_existing_link(first, second)
            link = new_link(id=new_id(self._clock), first=first, second=second, now=now)
            await repositories.transfers.add(link)

        return link


class RemoveTransferLink:
    """`ACC-S27`, `ACC-R29`: the link goes, both rows ordinary again, and the act is recorded."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, link_id: str) -> None:
        """The link's removal, its record and the dismissal of the pair, in one transaction.

        The link is found by the viewer's household, and both of its ends are read the way a row is
        read: a link the viewer may not see is refused with the same answer a link id nobody holds
        gets (`ACC-R11`), which is why a row that comes back absent is translated rather than passed
        on.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            link = await repositories.transfers.find(link_id, household_id=viewer.household_id)
            if link is None:
                raise TransferLinkNotFound()
            first, second = await _both_ends(repositories, viewer=viewer, link=link)
            await repositories.transfers.remove(link.id)
            # `ACC-R29` answers `ACC-R30`: the pair a member has just unlinked is not offered again.
            await repositories.transfers.dismiss(
                new_dismissal(
                    id=new_id(self._clock),
                    first=first,
                    second=second,
                    by_member_id=viewer.member_id,
                    now=now,
                )
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSFER_UNLINKED_KIND,
                at=now,
                details=transfer_details(link),
            )


class ReadTransferSuggestions:
    """`ACC-S28`, `ACC-R30`: the pairs worth offering, over the accounts a viewer may see."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, page: int, per_page: int) -> SuggestionPage:
        """`ACC-R57`: one page of the pairs worth offering, with the total behind it.

        The rule that finds the pairs is unchanged and whole: every live row of every account the
        viewer may read — `ACC-R09` and `ACC-R11` decide which accounts those are, so no account the
        viewer may not see contributes a row — and the rule that pairs them is the domain's own,
        with the pairs this household dismissed left out. What the page decides is which window of
        that one list is answered, so a member with thousands of pairs reads them a page at a time
        and nothing is written by any of it (`ACC-R30`'s "never linked on its own").
        """
        async with self._database.repositories() as repositories:
            held = visible_accounts(
                await repositories.accounts.all_in(viewer.household_id),
                viewer_member_id=viewer.member_id,
                grants_by_account=await repositories.grants.by_account(viewer.household_id),
            )
            rows = [
                row
                for account in held
                for row in await repositories.transactions.all_for(account.id)
            ]
            dismissed = await repositories.transfers.dismissed_pairs(viewer.household_id)
        return a_page_of(suggestions(rows, dismissed=dismissed), page=page, per_page=per_page)


class DismissTransferSuggestion:
    """`ACC-R30`: a member's answer about one pair, stored and recorded."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, transaction_a_id: str, transaction_b_id: str
    ) -> TransferDismissal:
        """The dismissal as it was stored, with the same role and scoping checks as any other act.

        Both rows are read first, so a member can only answer about a pair they may see, and the
        pair rules are `ACC-R27`'s, because a pair that is not two accounts of the household is not
        a suggestion at all. The answer and its trail record are one act (`SPD-R26`), and a pair
        that is already linked is refused rather than answered both ways at once.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            first = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_a_id
            )
            second = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_b_id
            )
            require_two_accounts(first, second)
            require_no_existing_link(first, second)
            dismissal = new_dismissal(
                id=new_id(self._clock),
                first=first,
                second=second,
                by_member_id=viewer.member_id,
                now=now,
            )
            await repositories.transfers.dismiss(dismissal)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSFER_SUGGESTION_DISMISSED_KIND,
                at=now,
                details=dismissal_details(dismissal),
            )

        return dismissal


def dismissal_details(dismissal: TransferDismissal) -> dict[str, object]:
    """`ACC-R30`: what the trail keeps of a dismissal — the pair, and who answered about it."""
    return {
        "dismissal_id": dismissal.id,
        "transaction_a_id": dismissal.transaction_a_id,
        "transaction_b_id": dismissal.transaction_b_id,
        "dismissed_by_member_id": dismissal.dismissed_by_member_id,
    }


async def _both_ends(
    repositories: Repositories, *, viewer: Viewer, link: TransferLink
) -> tuple[Transaction, Transaction]:
    """`ACC-R11`: the link's two transactions, or the refusal an absent link gets.

    A link whose ends the viewer may not read is answered as a link nobody holds, exactly as
    `ACC-R11` answers an account, so the refusal cannot be used to find out that the other exists.
    """
    try:
        first = await readable_transaction(
            repositories, viewer=viewer, transaction_id=link.transaction_a_id
        )
        second = await readable_transaction(
            repositories, viewer=viewer, transaction_id=link.transaction_b_id
        )
    except TransactionNotFound as absent:
        raise TransferLinkNotFound() from absent
    return first, second


#: `ACC-R58`: the two things a press does to the pairs a member chose.
LINK = "LINK"
DISMISS = "DISMISS"

#: `ACC-R58`: the refusals that are about one chosen pair rather than about the press itself.  These
#: three are the pair's own rules answering, so the press names the pair and carries on. A refusal
#: that is not one of them — a role that may not write (`ACC-R13`) — is about the press and is
#: raised before any pair is touched, which is what makes a Viewer's press a refusal rather than a
#: report of nothing done. The paid-through acts state their own set
#: (`spendle.accounts.application.paid_through`), because the pairs' own rules are not these three.
PAIR_REFUSALS: tuple[type[SpendleError], ...] = (
    TransactionAlreadyLinked,
    TransferNeedsTwoAccounts,
    TransactionNotFound,
)


@dataclass(frozen=True)
class ChosenPair:
    """`ACC-R58`: one pair a member chose, as the request named it."""

    transaction_a_id: str
    transaction_b_id: str

    @property
    def ids(self) -> frozenset[str]:
        """The pair, either way round."""
        return frozenset({self.transaction_a_id, self.transaction_b_id})


@dataclass(frozen=True)
class RefusedPair:
    """`ACC-R58`: one chosen pair an act refused, and why — named, so a member is told."""

    transaction_a_id: str
    transaction_b_id: str
    code: str
    message: str


@dataclass(frozen=True)
class BulkTransferAnswers:
    """`ACC-R58`: what one press did, pair by pair.

    `answered` holds the pairs that were answered and `refused` the pairs that were not, each named
    either way round, so a screen can say "Linked 11 · 1 refused: already in a transfer" without
    reading anything else.
    """

    action: str
    answered: tuple[ChosenPair, ...]
    refused: tuple[RefusedPair, ...]


class OnePairAct(Protocol):
    """`ACC-R27`, `ACC-R30`: one pair's own act, whichever of the two a press is making."""

    async def __call__(
        self, *, viewer: Viewer, transaction_a_id: str, transaction_b_id: str
    ) -> object: ...


class AnswerSeveralTransferSuggestions:
    """`ACC-R58`: several chosen pairs answered in one press, each pair by its own act.

    The press is a loop over the single-pair act — `ACC-R27`'s for a link, `ACC-R30`'s for a
    dismissal — and not a second implementation of it. Every iteration runs the same role check, the
    same scoped read of each of the two rows and the same pair rules that pressing that pair's own
    button runs, in its own transaction, which is what makes a refused pair a fact about *that*
    pair: the pairs after it are still answered, and a pair whose rows are gone or already linked
    cannot take the rest of a member's press down with it.
    """

    def __init__(
        self,
        *,
        act: OnePairAct,
        action: str,
        refusals: tuple[type[SpendleError], ...] = PAIR_REFUSALS,
    ) -> None:
        self._act = act
        self._action = action
        self._refusals = refusals

    async def __call__(self, *, viewer: Viewer, pairs: Sequence[ChosenPair]) -> BulkTransferAnswers:
        """`ACC-R58` with `ACC-R13`: the pairs answered and the pairs refused, each named.

        The role is checked once, before any pair is read, so a Viewer's press is refused as a whole
        (`ACC-S56`) and stores nothing. Only the pairs a member chose are answered, so `ACC-R30`'s
        "never linked on its own" is untouched by there being several of them.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        answered: list[ChosenPair] = []
        refused: list[RefusedPair] = []
        for pair in pairs:
            try:
                await self._act(
                    viewer=viewer,
                    transaction_a_id=pair.transaction_a_id,
                    transaction_b_id=pair.transaction_b_id,
                )
            except self._refusals as no:
                refused.append(
                    RefusedPair(
                        transaction_a_id=pair.transaction_a_id,
                        transaction_b_id=pair.transaction_b_id,
                        code=no.code,
                        message=no.message,
                    )
                )
            else:
                answered.append(pair)
        return BulkTransferAnswers(
            action=self._action, answered=tuple(answered), refused=tuple(refused)
        )
