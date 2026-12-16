"""What a response tells a client about an account and its transactions (`ACC-R01`, `ACC-R18`).

Two conventions, both from the parent spec. Money crosses the wire in minor units with the currency
it is in (`SPD-R01`, `SPD-R07`): how an amount is *rendered* — symbol, thousands separators, two
decimals and an explicit sign (`SPD-R08`) — belongs to the screen, and a number sent already
formatted is a number a client has to parse back. Every instant is written in UTC with its offset,
so a client never has to guess a zone (`SPD-R05`), and every calendar date is a plain date, because
a transaction's date is a fact about the household's own day rather than about an instant
(`SPD-R04`).

`ACC-R16` is why the balance is not a bare number: it carries the time it was taken, and for a
linked account the date the snapshot belongs to and the time of the last sync, so a screen can say
what it is showing without asking a second route.

Slice 2.7's shapes are the list's answer and the month's. `TransactionsPageFacts` is a page of rows
with the count over every page and the month's figures beside them (`ACC-R35` to `ACC-R38`).
`MonthFiguresFacts` is that month alone, which `GET /api/months/{month}` answers with and the list
carries: one computation, two shapes, so a screen and the dashboard cannot show different numbers.

Slice 2.8's are the import's: `ImportPreviewFacts` is what a file's first rows would become, and
`ImportReportFacts` is what an import did row by row (`ACC-R41`, `ACC-R47`). Slice 2.9 adds the two
facts an OFX file states about itself — the account block it names and the currency it is in — to
both of them (`ACC-R49`), so one screen shows either format without a shape of its own.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel

from spendle.accounts.application.accounts import AccountWithBalance
from spendle.accounts.application.importing import ImportedFile, PreviewedFile
from spendle.accounts.application.listing import TransactionList
from spendle.accounts.application.tags import TagsOfATransaction
from spendle.accounts.application.transfers import BulkTransferAnswers
from spendle.accounts.domain.balances import AccountBalance
from spendle.accounts.domain.importing import MappedRow, Rejection
from spendle.accounts.domain.listing import Page
from spendle.accounts.domain.net_worth import NetWorth
from spendle.accounts.domain.paid_through import (
    PaidThroughDismissal,
    PaidThroughLink,
    PaidThroughPage,
    PaidThroughPair,
    PaidThroughSuggestion,
)
from spendle.accounts.domain.reporting import MonthFigures
from spendle.accounts.domain.splits import SplitPart
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.transfers import (
    SuggestionPage,
    TransferDismissal,
    TransferLink,
    TransferSuggestion,
)
from spendle.shared.domain.tagging import CarriedTag


class BalanceFacts(BaseModel):
    """`ACC-R16`: an amount with the time it was taken, and a linked account's last sync."""

    minor_units: int
    currency: str
    taken_at: str
    as_of: str | None
    last_synced_at: str | None


class AccountFacts(BaseModel):
    """`ACC-R01` with `ACC-R16`: one account, and the balance it is shown with."""

    id: str
    name: str
    #: `ACC-R64`: the name the connection last reported for a linked account (`SYN-R14`), and
    #: nothing for a manual account — a fact beside `name` rather than a second name to act on.
    reported_name: str | None
    type: str
    institution_name: str | None
    owner_member_id: str
    visibility: str
    status: str
    linked: bool
    opening_balance_minor: int
    created_at: str
    balance: BalanceFacts | None


class AccountsFacts(BaseModel):
    """`ACC-S09`: the account list, which holds only what the viewer may see."""

    accounts: list[AccountFacts]


class MadeAccountFacts(BaseModel):
    """`ACC-S01`: the account a create made, read back the way the list reads one."""

    account: AccountFacts


class NetWorthFacts(BaseModel):
    """`ACC-R17`: the total, the accounts it covers, and how many of those have no balance yet."""

    minor_units: int
    currency: str
    account_count: int
    without_a_balance: int


class NetWorthAnswer(BaseModel):
    """`ACC-R17`: net worth as one named field, so a screen reads one thing and not five."""

    net_worth: NetWorthFacts


class PaidThroughEndFacts(BaseModel):
    """`ACC-R78`: the paid-through link a row is an end of, and which end of it the row is.

    Two facts in one answer, as the domain hands them over: the link's id on its own would not say
    which of the two ends the row is, and `ACC-R74` leaves only one of them out of a figure. The
    name is the row's, beside `transfer_link_id`, and it is nothing on a row that is in no pair.
    """

    link_id: str
    is_funding: bool


class TransactionFacts(BaseModel):
    """`ACC-R18`, `ACC-R27`: one transaction, with the facts the requirement lists and no others.

    `transfer_link_id` is the one the schema keeps outside the row (`ACC-R27`): a link is about two
    transactions, so what the row carries is which link it is an end of — what a screen needs to say
    "linked as a transfer" and to offer the removal (`ACC-R29`). `paid_through` is the same fact for
    the other kind of link, with the end the row is (`ACC-R72`, `ACC-R78`).
    """

    id: str
    account_id: str
    posted_date: str
    amount_minor: int
    description: str
    payee: str | None
    note: str | None
    category_id: str | None
    origin: str
    source_id: str | None
    fingerprint: str | None
    excluded_from_reports: bool
    created_at: str
    deleted_at: str | None
    transfer_link_id: str | None
    paid_through: PaidThroughEndFacts | None
    import_file_name: str | None
    imported_by_member_id: str | None
    bank_mark: str | None
    bank_marked_at: str | None


class TransactionsFacts(BaseModel):
    """`ACC-R20`, `ACC-R35`: one account's live rows, newest posted first."""

    transactions: list[TransactionFacts]


class PageFacts(BaseModel):
    """`ACC-R35`, `ACC-R36`: where a page sits in the list, and how many pages the matches take.

    `rows` is what this page holds, `pages` is what the count makes of the whole list, and the two
    together are what a pager shows without reading anything else. `per_page` is the size the
    server decided (`ACC-R35`), which is why it is in the answer rather than in the request.
    """

    number: int
    per_page: int
    rows: int
    pages: int


class MonthFiguresFacts(BaseModel):
    """`ACC-R38`: a month's income, spending and net, with the rows that made them.

    The `month` and the household's `time_zone` are named because a month is the household's own
    calendar month (`SPD-R06`): a client that inferred the zone from anything else could label the
    figure with the wrong month, and the label is part of the figure. `spending_minor` is negative
    (`SPD-R03`) and `net_minor` is income added to spending, so no figure has to be re-signed by a
    reader (`SPD-R01`). `counted` is the rows the figures are made of, which is fewer than the rows
    a list may hold: `ACC-R23` and `ACC-R28` keep a flagged row and the two halves of a transfer in
    the list and out of these two numbers.
    """

    month: str
    time_zone: str
    currency: str
    counted: int
    income_minor: int
    spending_minor: int
    net_minor: int


class TransactionsPageFacts(BaseModel):
    """`ACC-R35` to `ACC-R38`: one page of the list, the count over every page, and the month.

    `total_count` is every match rather than the rows in hand, because that is what `ACC-R36` asks a
    response to report and it is what tells a client how many pages there are. `month` is nothing
    when the request named an explicit range instead of a month, because `ACC-R38`'s total is a
    month's and a range has named none.
    """

    transactions: list[TransactionFacts]
    page: PageFacts
    total_count: int
    month: MonthFiguresFacts | None


class MonthAnswer(BaseModel):
    """`ACC-R38` with `ACC-S35`: the month as one named field, so a client reads one thing."""

    month: MonthFiguresFacts


class TagOnATransactionFacts(BaseModel):
    """`TAG-R04`, `TAG-R09`: one tag on a transaction, drawn by its name and its colour together.

    Two facts and an id, which is the whole of what a pill says: a name a member reads and the
    palette slot it is drawn in. A colour alone never names a tag (`SPD-R34`), so this shape is
    never read for its colour without its name beside it.
    """

    id: str
    name: str
    color: str


class TransactionTagsFacts(BaseModel):
    """`TAG-R09`, `TAG-R13`, `TAG-R15`: the pills, the picker and the confirmation of one row.

    The three lists of the editor's Tags row, and each is one requirement: `TAG-R09`'s tags the row
    carries, in the order they were added; `TAG-R13`'s tags a member may add, by name; and
    `TAG-R15`'s tags a category the request named would take off, which is empty when it named none
    or named the row's own — so "nothing has changed yet" is a fact about the answer (`TAG-S19`).
    """

    transaction_id: str
    tags: list[TagOnATransactionFacts]
    addable: list[TagOnATransactionFacts]
    coming_off: list[TagOnATransactionFacts]


class MadeTransactionFacts(BaseModel):
    """`ACC-S18`, `ACC-S19`: the row a create, an edit or an undo leaves behind.

    `deleted_at` is why it is one shape for all three: after a delete the row is not in any list,
    and after an undo the answer says the mark is gone (`ACC-R20`).

    Slice 16.5 adds the tags it carries (`ACC-R67`, `TAG-R17`). They are beside the row rather than
    inside it because a tag is not a fact of a transaction: the row is `ACC-R18`'s shape and stays
    that shape wherever it is answered, and the tags travel beside it exactly as the parts of a
    split travel beside the row in `MadeSplitsFacts`.
    """

    transaction: TransactionFacts
    tags: list[TagOnATransactionFacts]


class GrantFacts(BaseModel):
    """`ACC-R10`: one grant, which is the pair of ids it is keyed by."""

    account_id: str
    member_id: str


class MadeGrantFacts(BaseModel):
    """`ACC-R10`: the grant a request made."""

    grant: GrantFacts


class GrantsFacts(BaseModel):
    """`ACC-R10`: the members one account is open to.

    A list of the pairs `account_grants` is keyed by, in the same shape a made grant has, so a
    screen reads one thing whether it has just made a grant or is listing the ones that stand.
    """

    grants: list[GrantFacts]


class TransferFacts(BaseModel):
    """`ACC-R27`: one transfer link, which is the two ids it joins and the time it was made."""

    id: str
    transaction_a_id: str
    transaction_b_id: str
    created_at: str


class MadeTransferFacts(BaseModel):
    """`ACC-S25`: the link a request made."""

    transfer: TransferFacts


class TransferSuggestionFacts(BaseModel):
    """`ACC-R30`: one suggested pair, named by both of its transactions in full.

    Both rows are sent whole rather than by id, because the panel that offers a suggestion shows
    each side's account, amount and date, and a second read for each would be three requests to say
    one thing. The earlier of the two is always `transaction_a`.
    """

    transaction_a: TransactionFacts
    transaction_b: TransactionFacts


class TransferSuggestionsFacts(BaseModel):
    """`ACC-R57`: one page of the pairs `ACC-R30` found, and the totals a pager needs.

    `page` is the shape of the page — which page, how big, how many rows it really holds and how
    many pages the count makes — and `total_count` is every pair the viewer may be offered rather
    than this page's alone, so a screen can say "Page 1 of 47" without reading the other forty-six.
    Both are `ACC-R35`'s shape for the transaction list, said of the pairs.
    """

    suggestions: list[TransferSuggestionFacts]
    page: PageFacts
    total_count: int


class ChosenPairFacts(BaseModel):
    """`ACC-R58`: one pair a press was about, in the two names the schema uses."""

    transaction_a_id: str
    transaction_b_id: str


class RefusedPairFacts(ChosenPairFacts):
    """`ACC-R58`: one pair a press refused, with the refusal's own code and its sentence.

    The two words are the pair's own refusal rather than the press's, which is what lets a screen
    mark the row it belongs to and leave the answered pairs standing.
    """

    code: str
    message: str


class BulkTransferAnswersFacts(BaseModel):
    """`ACC-R58`: what one press did, pair by pair — the pairs answered and the pairs refused."""

    action: str
    answered: list[ChosenPairFacts]
    refused: list[RefusedPairFacts]


class TransferDismissalFacts(BaseModel):
    """`ACC-R30`: one member's answer about one pair."""

    id: str
    transaction_a_id: str
    transaction_b_id: str
    dismissed_by_member_id: str
    dismissed_at: str


class MadeTransferDismissalFacts(BaseModel):
    """`ACC-R30`: the dismissal a request stored."""

    dismissal: TransferDismissalFacts


class SplitPartFacts(BaseModel):
    """`ACC-R31`: one part of a split — a category, an amount, and the row it is a part of."""

    id: str
    transaction_id: str
    category_id: str
    amount_minor: int


class SplitsFacts(BaseModel):
    """`ACC-R31`: the parts of one transaction, which is the whole of its split.

    The order is the read's own and not a fact about the split: the schema gives a part no position
    and no creation time, so what a client gets is a set it can group by category and add up.
    """

    transaction_id: str
    parts: list[SplitPartFacts]


class MadeSplitsFacts(BaseModel):
    """`ACC-S29`: the split a request set, beside the transaction it is of.

    The transaction is here as well as the parts because `ACC-R33`'s clearing is part of the same
    act: setting a split clears the row's own category, and the row in this body is where a client
    sees it.
    """

    transaction: TransactionFacts
    splits: SplitsFacts


def account_facts(held: AccountWithBalance) -> AccountFacts:
    """`ACC-R01`, `ACC-R16`: one account as a client is told about it."""
    account = held.account
    return AccountFacts(
        id=account.id,
        name=account.name,
        reported_name=held.reported_name,
        type=account.type.value,
        institution_name=account.institution_name,
        owner_member_id=account.owner_member_id,
        visibility=account.visibility.value,
        status=account.status.value,
        linked=account.is_linked,
        opening_balance_minor=account.opening_balance.minor_units,
        created_at=instant(account.created_at),
        balance=balance_facts(held.balance),
    )


def balance_facts(balance: AccountBalance | None) -> BalanceFacts | None:
    """`ACC-R16`: the amount and its times, or nothing when no balance is known at all."""
    if balance is None:
        return None
    return BalanceFacts(
        minor_units=balance.amount.minor_units,
        currency=balance.amount.currency.value,
        taken_at=instant(balance.taken_at),
        as_of=None if balance.as_of is None else balance.as_of.isoformat(),
        last_synced_at=(
            None if balance.last_synced_at is None else instant(balance.last_synced_at)
        ),
    )


def net_worth_facts(worth: NetWorth) -> NetWorthFacts:
    """`ACC-R17`: the total with the count of accounts it covers, and of those with no balance."""
    return NetWorthFacts(
        minor_units=worth.total.minor_units,
        currency=worth.total.currency.value,
        account_count=worth.account_count,
        without_a_balance=worth.without_a_balance,
    )


def page_facts(page: Page) -> PageFacts:
    """`ACC-R35`, `ACC-R36`: where the page sits in the list, and how many there are."""
    return PageFacts(number=page.number, per_page=page.per_page, rows=page.rows, pages=page.pages)


def month_figures_facts(figures: MonthFigures, *, time_zone: str) -> MonthFiguresFacts:
    """`ACC-R38`: one month's income, spending and net, in minor units, for the month's own zone."""
    return MonthFiguresFacts(
        month=str(figures.month),
        time_zone=time_zone,
        currency=figures.income.currency.value,
        counted=figures.counted,
        income_minor=figures.income.minor_units,
        spending_minor=figures.spending.minor_units,
        net_minor=figures.net.minor_units,
    )


def transactions_page_facts(held: TransactionList, *, time_zone: str) -> TransactionsPageFacts:
    """`ACC-R35` to `ACC-R38`: a page of the list, the count over every page, and the month."""
    return TransactionsPageFacts(
        transactions=[transaction_facts(row) for row in held.rows],
        page=page_facts(held.page),
        total_count=held.total,
        month=(
            None if held.month is None else month_figures_facts(held.month, time_zone=time_zone)
        ),
    )


def transaction_facts(row: Transaction) -> TransactionFacts:
    """`ACC-R18`, `ACC-R20`, `ACC-R27`, `ACC-R78`: one transaction as a client is told about it.

    The paid-through link travels with the row and names which end the row is, because the two ends
    of that link are not equal halves: a screen marks both (`ACC-R78`) and only the funding is left
    out of a figure (`ACC-R74`).
    """
    return TransactionFacts(
        id=row.id,
        account_id=row.account_id,
        posted_date=row.posted_date.isoformat(),
        amount_minor=row.amount.minor_units,
        description=row.description,
        payee=row.payee,
        note=row.note,
        category_id=row.category_id,
        origin=row.origin.value,
        source_id=row.source_id,
        fingerprint=row.fingerprint,
        excluded_from_reports=row.excluded_from_reports,
        created_at=instant(row.created_at),
        deleted_at=None if row.deleted_at is None else instant(row.deleted_at),
        transfer_link_id=row.transfer_link_id,
        paid_through=(
            None
            if row.paid_through is None
            else PaidThroughEndFacts(
                link_id=row.paid_through.link_id, is_funding=row.paid_through.is_funding
            )
        ),
        import_file_name=row.import_file_name,
        imported_by_member_id=row.imported_by_member_id,
        bank_mark=row.bank_mark,
        bank_marked_at=None if row.bank_marked_at is None else instant(row.bank_marked_at),
    )


def tag_on_a_transaction_facts(one: CarriedTag) -> TagOnATransactionFacts:
    """`TAG-R04`: one tag of a transaction, as a client is told about it."""
    return TagOnATransactionFacts(id=one.id, name=one.name, color=one.color)


def tags_of_a_transaction_facts(
    *, transaction_id: str, held: TagsOfATransaction
) -> TransactionTagsFacts:
    """`TAG-R09`, `TAG-R13`, `TAG-R15`: the three lists the editor's Tags row is drawn from.

    Each list keeps the order its own read gave it, because each order means something: the pills
    are in the order the tags were added, and the picker is by name (`TAG-S11`, `TAG-R13`).
    """
    return TransactionTagsFacts(
        transaction_id=transaction_id,
        tags=[tag_on_a_transaction_facts(one) for one in held.carried],
        addable=[tag_on_a_transaction_facts(one) for one in held.addable],
        coming_off=[tag_on_a_transaction_facts(one) for one in held.coming_off],
    )


def transfer_facts(link: TransferLink) -> TransferFacts:
    """`ACC-R27`, `ACC-S25`: one link as a client is told about it."""
    return TransferFacts(
        id=link.id,
        transaction_a_id=link.transaction_a_id,
        transaction_b_id=link.transaction_b_id,
        created_at=instant(link.created_at),
    )


def suggestion_facts(found: TransferSuggestion) -> TransferSuggestionFacts:
    """`ACC-R30`, `ACC-S28`: one suggested pair, both rows in full."""
    return TransferSuggestionFacts(
        transaction_a=transaction_facts(found.transaction_a),
        transaction_b=transaction_facts(found.transaction_b),
    )


def suggestions_page_facts(held: SuggestionPage) -> TransferSuggestionsFacts:
    """`ACC-R57`: one page of the suggestions, with the page's shape and the total behind it."""
    return TransferSuggestionsFacts(
        suggestions=[suggestion_facts(one) for one in held.suggestions],
        page=PageFacts(
            number=held.number, per_page=held.per_page, rows=held.rows, pages=held.pages
        ),
        total_count=held.total,
    )


def bulk_transfer_answers_facts(answers: BulkTransferAnswers) -> BulkTransferAnswersFacts:
    """`ACC-R58`: one press's answer as a client reads it — what it did, and what it could not."""
    return BulkTransferAnswersFacts(
        action=answers.action,
        answered=[
            ChosenPairFacts(
                transaction_a_id=one.transaction_a_id, transaction_b_id=one.transaction_b_id
            )
            for one in answers.answered
        ],
        refused=[
            RefusedPairFacts(
                transaction_a_id=one.transaction_a_id,
                transaction_b_id=one.transaction_b_id,
                code=one.code,
                message=one.message,
            )
            for one in answers.refused
        ],
    )


def split_part_facts(part: SplitPart) -> SplitPartFacts:
    """`ACC-R31`: one part of a split as a client is told about it."""
    return SplitPartFacts(
        id=part.id,
        transaction_id=part.transaction_id,
        category_id=part.category_id,
        amount_minor=part.amount.minor_units,
    )


def splits_facts(*, transaction_id: str, parts: Sequence[SplitPart]) -> SplitsFacts:
    """`ACC-R31`: the parts of one transaction, in the order they were read."""
    return SplitsFacts(
        transaction_id=transaction_id,
        parts=[split_part_facts(part) for part in parts],
    )


def dismissal_facts(dismissal: TransferDismissal) -> TransferDismissalFacts:
    """`ACC-R30`: one member's answer about one pair."""
    return TransferDismissalFacts(
        id=dismissal.id,
        transaction_a_id=dismissal.transaction_a_id,
        transaction_b_id=dismissal.transaction_b_id,
        dismissed_by_member_id=dismissal.dismissed_by_member_id,
        dismissed_at=instant(dismissal.dismissed_at),
    )


class PaidThroughFacts(BaseModel):
    """`ACC-R72`: one paid-through link, which is the purchase, the funding and the time.

    The two ends are named for what they are rather than as a pair, because that is what the schema
    holds and what a screen says: *Paid with Everyday Checking* of one and *Paid through PayPal* of
    the other.
    """

    id: str
    purchase_transaction_id: str
    funding_transaction_id: str
    created_at: str


class MadePaidThroughFacts(BaseModel):
    """`ACC-S76`: the link a request made."""

    paid_through: PaidThroughFacts


class PaidThroughPairFacts(BaseModel):
    """`ACC-R79`: one link, the instant it was made, and its two ends as whole rows.

    `paid_through` is the link itself, the shape a link's own act answers with; the two rows are
    named by their role, because that is what `ACC-R72` makes of them, and each carries the facts a
    transaction's own read gives one (`ACC-R18`) — which is what a page of the pair draws.
    """

    paid_through: PaidThroughFacts
    purchase: TransactionFacts
    funding: TransactionFacts


class PaidThroughSuggestionFacts(BaseModel):
    """`ACC-R76`: one suggested pair, the purchase and the funding each named in full.

    Both rows are sent whole, as a transfer suggestion's are, because the panel that offers a
    suggestion shows each side's account, amount and date, and a second read for each would be three
    requests to say one thing.
    """

    purchase: TransactionFacts
    funding: TransactionFacts


class PaidThroughSuggestionsFacts(BaseModel):
    """`ACC-R77`: one page of the pairs `ACC-R76` found, and the totals a pager needs.

    The shape is `ACC-R57`'s said of these pairs, as the requirement says it: `page` is which page
    this is and how many the count makes, and `total_count` is every pair the viewer may be offered
    rather than this page's alone.
    """

    suggestions: list[PaidThroughSuggestionFacts]
    page: PageFacts
    total_count: int


class PaidThroughDismissalFacts(BaseModel):
    """`ACC-R76`: one member's answer about one pair."""

    id: str
    transaction_a_id: str
    transaction_b_id: str
    dismissed_by_member_id: str
    dismissed_at: str


class MadePaidThroughDismissalFacts(BaseModel):
    """`ACC-R76`: the dismissal a request stored."""

    dismissal: PaidThroughDismissalFacts


def paid_through_facts(link: PaidThroughLink) -> PaidThroughFacts:
    """`ACC-R72`: one link as a client is told about it."""
    return PaidThroughFacts(
        id=link.id,
        purchase_transaction_id=link.purchase_transaction_id,
        funding_transaction_id=link.funding_transaction_id,
        created_at=instant(link.created_at),
    )


def paid_through_pair_facts(pair: PaidThroughPair) -> PaidThroughPairFacts:
    """`ACC-R79`: one link with both of its ends, as a client is told about it."""
    return PaidThroughPairFacts(
        paid_through=paid_through_facts(pair.link),
        purchase=transaction_facts(pair.purchase),
        funding=transaction_facts(pair.funding),
    )


def paid_through_suggestion_facts(found: PaidThroughSuggestion) -> PaidThroughSuggestionFacts:
    """`ACC-R76`, `ACC-S81`: one suggested pair, the purchase and the funding both in full."""
    return PaidThroughSuggestionFacts(
        purchase=transaction_facts(found.purchase),
        funding=transaction_facts(found.funding),
    )


def paid_through_suggestions_page_facts(held: PaidThroughPage) -> PaidThroughSuggestionsFacts:
    """`ACC-R77`: one page of the suggestions, with the page's shape and the total behind it."""
    return PaidThroughSuggestionsFacts(
        suggestions=[paid_through_suggestion_facts(one) for one in held.suggestions],
        page=PageFacts(
            number=held.number, per_page=held.per_page, rows=held.rows, pages=held.pages
        ),
        total_count=held.total,
    )


def paid_through_dismissal_facts(dismissal: PaidThroughDismissal) -> PaidThroughDismissalFacts:
    """`ACC-R76`: one member's answer about one pair."""
    return PaidThroughDismissalFacts(
        id=dismissal.id,
        transaction_a_id=dismissal.transaction_a_id,
        transaction_b_id=dismissal.transaction_b_id,
        dismissed_by_member_id=dismissal.dismissed_by_member_id,
        dismissed_at=instant(dismissal.dismissed_at),
    )


class ImportPreviewRowFacts(BaseModel):
    """`ACC-R41`: one row of a file as it would be stored, or the reason it would not be.

    A row that would be refused carries its reason in `refused` and no parsed facts, which is what a
    preview shows in the row's own place: nothing about a rejected row is guessed (`ACC-R40`).
    """

    line: int
    as_the_file_reads: str
    posted_date: str | None
    amount_minor: int | None
    description: str | None
    payee: str | None
    note: str | None
    refused: str | None


class ImportPreviewFacts(BaseModel):
    """`ACC-R41` with `ACC-R46`: the first rows of a file, the counts, and what would be stored.

    `rows` is the first twenty rows of the file, a refused one in its place. The counts are of every
    row the file holds, so `will_be_stored` is the number the import will store — the figure
    `ACC-R45`'s all-or-nothing promise is made visible by before it is applied.

    `file_account_id` and `file_currency` are what an OFX file states about itself (`ACC-R49`), and
    both are nothing for a CSV: one screen shows either format, so one shape carries what either of
    them says.
    """

    file_name: str
    account_id: str
    rows_in_the_file: int
    shown: int
    rows: list[ImportPreviewRowFacts]
    accepted: int
    duplicates: int
    restored: int
    rejected: int
    will_be_stored: int
    file_account_id: str | None = None
    file_currency: str | None = None


class RejectedRowFacts(BaseModel):
    """`ACC-R47`: a row that was not stored, with its line, its reason and the row it read."""

    line: int
    as_the_file_reads: str
    reason: str


class DuplicateRowFacts(BaseModel):
    """`ACC-R46`, `ACC-R47`: a row this account already holds, and the line it came from.

    `already_stored` is the row as every other read hands one over, because a report names *which*
    row a duplicate already is. It is nothing in the one case only two imports at once can make: the
    row that won was written between this import's read and its own write.
    """

    line: int
    as_the_file_reads: str
    already_stored: TransactionFacts | None


class RestoredRowFacts(BaseModel):
    """`ACC-R56`, `ACC-R47`: a row a file brought back, and the line it came from.

    `restored` is the row as every other read hands one over — the row whose delete the file lifted,
    which is live again now — and it is never nothing: the row was read as deleted, so it exists.
    """

    line: int
    as_the_file_reads: str
    restored: TransactionFacts


class ImportReportFacts(BaseModel):
    """`ACC-R47` with `ACC-R48`: what became of every row of a file, and who imported it.

    `account_id` is the account the member chose, and `file_account_id` is the account the file
    itself names — a bank's number rather than a Spendle id, which the report shows and nothing
    compares (the slice's decision, in its note).
    """

    file_name: str
    account_id: str
    imported_at: str
    imported_by_member_id: str
    rows_in_the_file: int
    imported: int
    restored: int
    duplicates: int
    rejected: int
    rejected_rows: list[RejectedRowFacts]
    restored_rows: list[RestoredRowFacts]
    duplicate_rows: list[DuplicateRowFacts]
    file_account_id: str | None = None
    file_currency: str | None = None


class MadeImportFacts(BaseModel):
    """`ACC-R47`: the report an import ends with, as one named field."""

    report: ImportReportFacts


def preview_facts(previewed: PreviewedFile) -> ImportPreviewFacts:
    """`ACC-R41`, `ACC-R46`: a file's first rows, its counts, and the duplicates it would skip."""
    return ImportPreviewFacts(
        file_name=previewed.file_name,
        account_id=previewed.account_id,
        rows_in_the_file=previewed.rows_in_the_file,
        shown=len(previewed.rows),
        rows=[_preview_row(row) for row in previewed.rows],
        accepted=previewed.accepted,
        duplicates=previewed.duplicates,
        restored=previewed.restored,
        rejected=len(previewed.rejected),
        will_be_stored=previewed.will_be_stored,
        file_account_id=previewed.file_account_id,
        file_currency=previewed.file_currency,
    )


def import_report_facts(imported: ImportedFile) -> ImportReportFacts:
    """`ACC-R47`: what an import did, row by row, with the file and the member it came from."""
    return ImportReportFacts(
        file_name=imported.file_name,
        account_id=imported.account_id,
        imported_at=instant(imported.imported_at),
        imported_by_member_id=imported.imported_by_member_id,
        rows_in_the_file=imported.rows_in_the_file,
        imported=len(imported.imported),
        restored=len(imported.restored),
        duplicates=len(imported.duplicates),
        rejected=len(imported.rejected),
        rejected_rows=[
            RejectedRowFacts(
                line=refusal.line,
                as_the_file_reads=refusal.as_the_file_reads,
                reason=refusal.reason,
            )
            for refusal in imported.rejected
        ],
        restored_rows=[
            RestoredRowFacts(
                line=row.line,
                as_the_file_reads=row.as_the_file_reads,
                restored=transaction_facts(row.restored),
            )
            for row in imported.restored
        ],
        duplicate_rows=[
            DuplicateRowFacts(
                line=duplicate.line,
                as_the_file_reads=duplicate.as_the_file_reads,
                already_stored=(
                    None
                    if duplicate.already_stored is None
                    else transaction_facts(duplicate.already_stored)
                ),
            )
            for duplicate in imported.duplicates
        ],
        file_account_id=imported.file_account_id,
        file_currency=imported.file_currency,
    )


def _preview_row(row: MappedRow | Rejection) -> ImportPreviewRowFacts:
    """`ACC-R41`: one row of a preview, mapped into the facts a screen shows or refused.

    A refusal still carries what the row *could* read, so a preview shows a rejected row in place
    with its own amount and description and the reason where the fact it could not read would be
    (`ACC-R40` with the mock's preview).
    """
    if isinstance(row, Rejection):
        return ImportPreviewRowFacts(
            line=row.line,
            as_the_file_reads=row.as_the_file_reads,
            posted_date=None if row.posted_date is None else row.posted_date.isoformat(),
            amount_minor=None if row.amount is None else row.amount.minor_units,
            description=row.description,
            payee=None,
            note=None,
            refused=row.reason,
        )
    return ImportPreviewRowFacts(
        line=row.line,
        as_the_file_reads=row.as_the_file_reads,
        posted_date=row.posted_date.isoformat(),
        amount_minor=row.amount.minor_units,
        description=row.description,
        payee=row.payee,
        note=row.note,
        refused=None,
    )


def instant(value: datetime) -> str:
    """An instant as the client reads it: UTC, with the offset that says so (`SPD-R05`)."""
    return value.isoformat()
