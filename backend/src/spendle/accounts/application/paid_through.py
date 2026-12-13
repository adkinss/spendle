"""Linking a purchase to its funding, unlinking it, and the pair a member is offered (`ACC-R72`).

Every act runs the same three steps in the same order as the transfers' acts do: the role (`ACC-R13`
— a Viewer reads and changes none), the rows scoped to the household and to what the viewer may see
(`ACC-R11`, `ACC-R12`), then the rule the act is about, which is in `domain/`. What these do is the
order and the transaction — a removal with its record as one act, and a dismissal with its own
(`SPD-R26`, `SPD-R28`).

**The account types come from the accounts area, and they are read here.** `ACC-R72`'s wallet
condition is a fact about the two *accounts* rather than about the rows, so each act reads the
account behind each row before it runs the pair's rules — the same read every other act on a row
already does, asked for the account's type rather than for its visibility. The suggestion read is
where the two are read together: it holds the accounts already (`visible_accounts`), so the map it
builds is the read's own rather than a second query per row.

**The press over several pairs is the transfers' own.** `ACC-R77` says these pairs are answered as
`ACC-R58` says of the transfer suggestions, so `AnswerSeveralTransferSuggestions` runs these two
acts, and `PAIR_REFUSALS` below is what it counts as a pair's own refusal rather than the press's —
which is why the tuple is stated here and not shared: the pairs' refusals are `ACC-R72`'s three and
the two the two kinds have in common, and the transfer's own set is not this one.

**Two decisions are the transfers' decisions taken again, and each is in this slice's note.** A
removal dismisses the pair it removes, so `ACC-R76` does not offer what a member has just undone;
and a link is not recorded in the trail, because the link is a row that is read and named on both of
the transactions it joins, and the act that removes it is the one that is recorded.
"""

from __future__ import annotations

from collections.abc import Sequence

from spendle.accounts.application.accounts import readable_account
from spendle.accounts.application.ports import Database, Repositories
from spendle.accounts.application.rows import readable_transaction
from spendle.accounts.domain.accounts import AccountType, Actor, require_a_writer
from spendle.accounts.domain.errors import (
    AccountNotFound,
    PaidThroughAmountsDiffer,
    PaidThroughLinkNotFound,
    PaidThroughNeedsAWallet,
    PaidThroughNeedsTwoAccounts,
    TransactionAlreadyLinked,
    TransactionNotFound,
)
from spendle.accounts.domain.paid_through import (
    PaidThroughDismissal,
    PaidThroughLink,
    PaidThroughPage,
    PaidThroughPair,
    a_page_of,
    new_dismissal,
    new_link,
    require_a_pair,
    suggestions,
    the_purchase_and_the_funding,
)
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.transfers import require_no_existing_link
from spendle.accounts.domain.visibility import visible_accounts
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `ACC-R75` and `ACC-R76`: the two acts of a pair the trail records.
PAID_THROUGH_UNLINKED_KIND = "paid_through_unlinked"
PAID_THROUGH_SUGGESTION_DISMISSED_KIND = "paid_through_suggestion_dismissed"

#: `ACC-R77` with `ACC-R58`: the refusals that are about one chosen pair rather than about the
#: press. `ACC-R72`'s three are here — a pair that is not two accounts, one that has no wallet or
#: two of them, and one whose amounts differ — beside the two the two kinds of pair share: a row
#: already linked (`ACC-R73`) and a row that is not there. A refusal that is not one of these is
#: about the press, and is raised before any pair is touched: a role that may not write
#: (`ACC-R13`).
PAIR_REFUSALS = (
    TransactionAlreadyLinked,
    PaidThroughNeedsTwoAccounts,
    PaidThroughNeedsAWallet,
    PaidThroughAmountsDiffer,
    TransactionNotFound,
)


def link_details(link: PaidThroughLink) -> dict[str, object]:
    """`ACC-R75`: what the trail keeps of a removed pair — the link, and the two rows it joined."""
    return {
        "link_id": link.id,
        "purchase_transaction_id": link.purchase_transaction_id,
        "funding_transaction_id": link.funding_transaction_id,
    }


def dismissal_details(dismissal: PaidThroughDismissal) -> dict[str, object]:
    """`ACC-R76`: what the trail keeps of a dismissal — the pair, and who answered about it."""
    return {
        "dismissal_id": dismissal.id,
        "transaction_a_id": dismissal.transaction_a_id,
        "transaction_b_id": dismissal.transaction_b_id,
        "dismissed_by_member_id": dismissal.dismissed_by_member_id,
    }


async def the_types_of(
    repositories: Repositories, *, viewer: Viewer, rows: Sequence[Transaction]
) -> dict[str, AccountType]:
    """`ACC-R72`: the type of each row's account, which the wallet condition is read from.

    Each account is read the way every act reads one (`ACC-R11`): an account the viewer may not see
    is answered as an account that is not there, so the refusal cannot be used to find out that it
    exists. Both rows are read here even though the rows themselves were read already, because the
    type belongs to the account and a transaction carries only the account it sits in.
    """
    types: dict[str, AccountType] = {}
    for row in rows:
        account = await readable_account(repositories, viewer=viewer, account_id=row.account_id)
        types[account.id] = account.type
    return types


class LinkPaidThrough:
    """`ACC-S76`, `ACC-S77`, `ACC-S78`, `ACC-R72`: two rows become one purchase and its funding."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, transaction_a_id: str, transaction_b_id: str
    ) -> PaidThroughLink:
        """The link as it was stored (`ACC-R72`).

        Each row is read the way every read of a row goes, so both are of this household and both
        are in accounts the viewer may see; the two accounts' types are read beside them, because
        the wallet condition is theirs; then the pair's own rules run, and the link is written only
        they pass — which is what makes `ACC-S77`'s refusal leave nothing stored rather than half of
        something.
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
            types = await the_types_of(repositories, viewer=viewer, rows=(first, second))
            require_a_pair(first, second, types=types)
            require_no_existing_link(first, second)
            purchase, funding = the_purchase_and_the_funding(first, second, types=types)
            link = new_link(id=new_id(self._clock), purchase=purchase, funding=funding, now=now)
            await repositories.paid_through.add(link)

        return link


class RemovePaidThroughLink:
    """`ACC-S79`, `ACC-R75`: the link goes, the funding counts again, and the act is recorded."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, link_id: str) -> None:
        """The link's removal, its record and the dismissal of the pair, in one transaction.

        The link is found by the viewer's household, and both of its ends are read the way a row is
        read: a link the viewer may not see is refused with the same answer a link id nobody holds
        gets (`ACC-R11`), which is why a row that comes back absent is translated rather than passed
        on. The dismissal is `ACC-R76`'s, written so the pair a member has just undone is not
        offered again — the transfers' own decision, taken here for the same reason.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            link = await repositories.paid_through.find(link_id, household_id=viewer.household_id)
            if link is None:
                raise PaidThroughLinkNotFound()
            purchase, funding = await _both_ends(repositories, viewer=viewer, link=link)
            await repositories.paid_through.remove(link.id)
            await repositories.paid_through.dismiss(
                new_dismissal(
                    id=new_id(self._clock),
                    first=purchase,
                    second=funding,
                    by_member_id=viewer.member_id,
                    now=now,
                )
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=PAID_THROUGH_UNLINKED_KIND,
                at=now,
                details=link_details(link),
            )


async def _both_ends(
    repositories: Repositories, *, viewer: Viewer, link: PaidThroughLink
) -> tuple[Transaction, Transaction]:
    """`ACC-R11`, `ACC-R79`: the link's two rows, or the refusal an absent link gets.

    Both refusals a row's own read can raise are translated, because both are the same answer by
    `ACC-R11`: a row that is not there, and a row whose *account* the viewer may not read — the
    visibility rules refuse an account as if it did not exist, and `ACC-R79` asks the read of a link
    to answer exactly as a link nobody holds. The removal answers with the same refusal, so the two
    acts on one link cannot be told apart by what they say about it.
    """
    try:
        purchase = await readable_transaction(
            repositories, viewer=viewer, transaction_id=link.purchase_transaction_id
        )
        funding = await readable_transaction(
            repositories, viewer=viewer, transaction_id=link.funding_transaction_id
        )
    except (TransactionNotFound, AccountNotFound) as absent:
        raise PaidThroughLinkNotFound() from absent
    return purchase, funding


class ReadPaidThroughLink:
    """`ACC-S84`, `ACC-R79`: one link with both of its ends, over the accounts a viewer may read."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, link_id: str) -> PaidThroughPair:
        """The link and its two rows, or the refusal an absent link gets (`ACC-R79`).

        The link is found by the viewer's household, and both of its ends are read the way every
        read of a row goes, so a link whose ends the viewer may not read is answered as a link that
        is not there (`ACC-R11`) — the same translation the removal makes, and no rule of its own.
        A Viewer reads this: `ACC-R13` is about the acts, and this is a read.
        """
        async with self._database.repositories() as repositories:
            link = await repositories.paid_through.find(link_id, household_id=viewer.household_id)
            if link is None:
                raise PaidThroughLinkNotFound()
            purchase, funding = await _both_ends(repositories, viewer=viewer, link=link)
        return PaidThroughPair(link=link, purchase=purchase, funding=funding)


class ReadPaidThroughSuggestions:
    """`ACC-S81`, `ACC-R76`, `ACC-R77`: the pairs to offer, over the accounts a viewer sees."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, page: int, per_page: int) -> PaidThroughPage:
        """`ACC-R77`: one page of the pairs worth offering, with the total behind it.

        Every live row of every account the viewer may read — `ACC-R09` and `ACC-R11` decide which
        accounts those are — with the type of the account each row sits in, because the wallet
        condition is read from it. The rule that pairs them is the domain's own, with the pairs this
        household has dismissed left out; what the page decides is which window of that one list is
        answered, and nothing is written by any of it (`ACC-R76`'s "never linked on its own").
        """
        async with self._database.repositories() as repositories:
            held = visible_accounts(
                await repositories.accounts.all_in(viewer.household_id),
                viewer_member_id=viewer.member_id,
                grants_by_account=await repositories.grants.by_account(viewer.household_id),
            )
            types = {account.id: account.type for account in held}
            rows = [
                row
                for account in held
                for row in await repositories.transactions.all_for(account.id)
            ]
            dismissed = await repositories.paid_through.dismissed_pairs(viewer.household_id)
        found = suggestions(rows, types=types, dismissed=dismissed)
        return a_page_of(found, page=page, per_page=per_page)


class DismissPaidThroughSuggestion:
    """`ACC-S82`, `ACC-R76`: a member's answer about one pair, stored and recorded."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, transaction_a_id: str, transaction_b_id: str
    ) -> PaidThroughDismissal:
        """The dismissal as it was stored, with the same role and scoping checks as any other act.

        Both rows are read first, so a member can only answer about a pair they may see, and the
        pair's rules are `ACC-R72`'s, because a pair that does not meet them is not a suggestion at
        all. The answer and its trail record are one act (`SPD-R26`), and a pair that is already
        linked is refused rather than answered both ways at once (`ACC-R73`).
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
            types = await the_types_of(repositories, viewer=viewer, rows=(first, second))
            require_a_pair(first, second, types=types)
            require_no_existing_link(first, second)
            dismissal = new_dismissal(
                id=new_id(self._clock),
                first=first,
                second=second,
                by_member_id=viewer.member_id,
                now=now,
            )
            await repositories.paid_through.dismiss(dismissal)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=PAID_THROUGH_SUGGESTION_DISMISSED_KIND,
                at=now,
                details=dismissal_details(dismissal),
            )

        return dismissal
