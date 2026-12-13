"""The refusals of the accounts area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). The ones of slices 2.1 and 2.2 are the
refusals `ACC-S02` and `ACC-S04` name — a type that is not one of the six, a name another active
account holds, a member who is not the account's owner changing what belongs to them — and slice 2.3
adds the ones its own rules raise: a visibility that is not one of the two, an account that is not
there or may not be known to be (`ACC-R11`), the two things that stop an account going (`ACC-R06` to
`R08`), a grant that is not there, and a member id that names nobody.

`AccountNotFound` is deliberately one refusal for two situations — an id nobody holds and an account
the viewer may not see — because `ACC-R11` says the second is answered "as if it did not exist".
`TransferLinkNotFound` is the same shape in slice 2.5, and `TransferNeedsTwoAccounts`,
`TransactionAlreadyLinked` and `TransactionInTransfer` are the transfer rules' own: a pair that is
not two accounts, a row that is already an end of a link (`ACC-R27`, `ACC-S26`), and a row whose
link stands in the way of its delete (`ACC-R29`, in `ACC-R08`'s shape).

Slice 2.6 adds the split rules' five: a count outside `ACC-R31`'s two to twenty, a part with no
category, a part of nothing, a set of parts that is not the whole they are parts of (`ACC-R32`), and
the one state `ACC-R33` forbids — a transaction with a category and splits at once, which is the
schema's backstop read back in the domain's words.

Slice 2.7 adds the list's three, and they live in `spendle.shared.domain.errors` rather than here:
D39 gave the review queue the same window and the same narrowings, so a page below the first and two
filters that cannot stand together (`CAT-R38`, `CAT-R39`) earn the same refusal as the list's, and
the two reads answer one `code` and one sentence instead of stating one each. A source the origin
filter does not know, a page below the first, and filters that cannot stand together — a month
beside a range, a range that ends before it starts, an amount range the wrong way round (`ACC-R35`,
`ACC-R36`).

Slice 2.8 adds the import's ten: the two limits a file is refused whole for breaking (`ACC-R44`),
the two ways a file is not a file of rows at all (`ACC-R45`), the five ways a mapping cannot be used
— a column the file does not hold, nothing to read an amount from, two fields that cannot both be
right, a category column with nothing to store it in, and a word that is not a format or an order
(`ACC-R39`, `ACC-R40`). A *row* that cannot be read is not among them: `ACC-R43` keeps the rest of
the file importing, so a refused row is a report's entry rather than a refusal of the act.

Slice 2.9 adds the two an OFX or QFX file is refused whole by: a file that is malformed, or that
names no account, and a file whose amounts are in another currency (`ACC-R51`, `ACC-R52`). Both are
the whole act rather than a row, because what is wrong is what the file *is*: amounts that would
compare wrongly (`SPD-R07`), or a statement whose shape is not one. A transaction of such a file
that cannot be read is a report's entry, exactly as a CSV row's is.
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, NotFound, ValidationFailed
from spendle.shared.domain.money import Money


class UnknownAccountType(ValidationFailed):
    """A type `ACC-R02` does not name, such as `BROKERAGE` (`ACC-S02`).

    `WALLET` was the word this docstring used until 2026-12-12, when `ACC-R02` gained it as the
    seventh type (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67).
    """

    code = "unknown_account_type"
    field = "type"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no account type {value!r}")


class UnknownVisibility(ValidationFailed):
    """A visibility `ACC-R04` does not name, such as `SECRET`."""

    code = "unknown_visibility"
    field = "visibility"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no account visibility {value!r}")


class MemberNotFound(NotFound):
    """A member id that names nobody (`ACC-R10`).

    A grant names one member and one account (`ACC-R10`), and the key over the two is what makes the
    pair unique. A member id nobody holds is refused rather than stored, so a request cannot make a
    grant to a member this household has never had.
    """

    code = "member_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such member.")


class InvalidAccountName(ValidationFailed):
    """A name that is not one to 64 characters (`ACC-R03`)."""

    code = "invalid_account_name"
    field = "name"

    def __init__(self) -> None:
        super().__init__("An account name needs 1 to 64 characters.")


class DuplicateAccountName(Conflict):
    """A name one of the household's active accounts already holds (`ACC-R03`, `ACC-S02`).

    Only the active ones are counted, because `ACC-R06` keeps an archived account in the record
    without keeping its name in the way of a new one.
    """

    code = "duplicate_account_name"
    field = "name"

    def __init__(self, name: str) -> None:
        super().__init__(f"You already have an account named {name!r}.")


class NotAccountOwner(Conflict):
    """A member who does not own the account changing its visibility (`ACC-R04`, `ACC-R11`).

    An Owner of the household gets this refusal too: `ACC-R04` gives the act to the owning
    member and to nobody else, and `ACC-R11` says an Owner has no exception to a member's
    own account.
    """

    code = "not_account_owner"

    def __init__(self) -> None:
        super().__init__("Only the member who owns an account can change its visibility.")


class CannotRenameThisAccount(Conflict):
    """`ACC-R63`: a member who is neither the account's owner nor an Owner of the household.

    The act goes to the owning member or to an `OWNER`, which is `ACC-R10`'s rule for a grant rather
    than `ACC-R04`'s owner-only visibility. A Viewer never reaches this refusal: the role is refused
    first (`ACC-R13`), so what is left here is the one Member who owns neither the account nor the
    household.
    """

    code = "cannot_rename_this_account"

    def __init__(self) -> None:
        super().__init__(
            "Only the member who owns an account, or an Owner of the household, can rename it."
        )


class ArchivedAccountCannotBeRenamed(Conflict):
    """`ACC-R63` with `ACC-R06`: an archived account keeps the name it was archived with.

    `ACC-R06` keeps an archived account as it was, and its name is part of what is kept. The
    refusal is the whole of the rule — an archived account is not renamed — and nothing about the
    account moves.
    """

    code = "archived_account_cannot_be_renamed"

    def __init__(self) -> None:
        super().__init__("An archived account keeps the name it was archived with.")


class AccountNotFound(NotFound):
    """An account that is not there, or one the viewer may not know is there (`ACC-R11`, `ACC-R12`).

    One refusal for both, deliberately: `ACC-R11` says a request for another member's private
    account is refused "as if it did not exist", so the code, the message and the status are exactly
    what an id nobody holds is answered with. Anything else would answer the question the refusal is
    written not to answer.
    """

    code = "account_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such account.")


class AccountHasTransactions(Conflict):
    """A delete of an account that holds a transaction (`ACC-R06`, `ACC-R07`)."""

    code = "account_has_transactions"

    def __init__(self) -> None:
        super().__init__("This account holds transactions, so it is archived rather than deleted.")


class AccountHasTransferLinks(Conflict):
    """An archive or a delete of an account that is an end of a link (`ACC-R08`).

    `ACC-R08` asks the refusal to name the count of links that block it, so how many there are is
    part of the sentence: one blocking link and two read differently, and a member can act on both.
    Since 2026-12-12 the count is both kinds together — a transfer's link and a paid-through pair
    (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67) — and the sentence
    says *links* rather than one kind's, because a wallet blocked by a pair and a bank blocked by a
    transfer are told the same thing. The `code` keeps its own history: it is what a client branches
    on, and no requirement asked for a second one.
    """

    code = "account_has_transfer_links"

    def __init__(self, link_count: int) -> None:
        self.link_count = link_count
        plural = "link" if link_count == 1 else "links"
        super().__init__(f"This account is part of {link_count} {plural}; remove them first.")


class LinkedAccountNotDeletable(Conflict):
    """A delete of an account a connection feeds (`ACC-R07`, read with `ACC-R06` and `003`).

    `ACC-R07` is written for a manual account and the spec settles nothing about a linked one. What
    a linked account's row is, is what a connection's mapping points at, so the delete is refused
    and the archive of `ACC-R06` is the way it stops being used.
    """

    code = "linked_account_not_deletable"

    def __init__(self) -> None:
        super().__init__(
            "This account is fed by a connection, so it is archived rather than deleted."
        )


class InvalidTransactionDescription(ValidationFailed):
    """A description that says nothing, or one longer than `ACC-R19` allows (`ACC-S18`)."""

    code = "invalid_transaction_description"
    field = "description"

    def __init__(self, message: str) -> None:
        super().__init__(message)


class ZeroTransactionAmount(ValidationFailed):
    """`ACC-R19`, `ACC-R26`: a transaction of nothing is not a transaction.

    One refusal for the two places the same rule is stated: a manual entry whose amount is zero, and
    a parsed row whose amount comes to zero after parsing. Both are refused at entry, so nothing is
    stored for either — which is what `ACC-R26` means by "with the reason recorded": the reason is
    the refusal, and the report that names it belongs to the importer.
    """

    code = "zero_transaction_amount"
    field = "amount"

    def __init__(self) -> None:
        super().__init__("A transaction needs an amount that is not zero.")


class UnknownTransactionField(ValidationFailed):
    """A field no route may change (`ACC-R21`), such as the source id a source gave."""

    code = "unknown_transaction_field"

    def __init__(self, name: str) -> None:
        super().__init__(f"{name} is not a field of a transaction a request may change.")
        self.field = name


class TransactionNotFound(NotFound):
    """A transaction that is not there, or one the viewer may not know is there (`ACC-R12`, `R20`).

    One refusal for three situations, and deliberately: an id nobody holds, a row whose account the
    viewer may not see (which `ACC-R11` answers "as if it did not exist"), and a row whose delete is
    still in force — the last of which the undo is the only act that looks past, so a second delete
    is this refusal rather than a second act.
    """

    code = "transaction_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such transaction.")


class AccountArchived(Conflict):
    """`ACC-R06`: an archived account is kept and hidden from new entries (`ACC-S05`)."""

    code = "account_archived"

    def __init__(self) -> None:
        super().__init__("This account is archived, so it takes no new entries.")


class LinkedAccountTakesNoManualEntry(Conflict):
    """`ACC-R14`, `ACC-R19`: a manual transaction belongs to a manual account.

    A linked account's balance is the snapshots its connection reported (`ACC-R14`), so a
    hand-entered row would be in its list, in no balance and in no figure — a row a member could
    never reconcile. The slice's note records the decision; what a linked account takes is what its
    connection sends.
    """

    code = "linked_account_takes_no_manual_entry"

    def __init__(self) -> None:
        super().__init__(
            "This account is fed by a connection, so its transactions come from that connection."
        )


class SourceFieldsNotEditable(Conflict):
    """`ACC-R21`: the date, the amount or the description of a `SYNC` or `IMPORT` row changed.

    The refusal names the field, because a form shows three of them and a member needs to know which
    one it cannot change. Repeating a value is not a change and is not refused: a whole-form
    submission sends all three, and on a synced row it sends them as they are.
    """

    code = "source_fields_not_editable"

    def __init__(self, name: str) -> None:
        super().__init__(f"{name} came from the source, so it is not ours to change.")
        self.field = name


class GrantNotFound(NotFound):
    """A grant that is not there to remove (`ACC-R10`)."""

    code = "no_such_grant"

    def __init__(self) -> None:
        super().__init__("That member has no access to this account.")


class TransferNeedsTwoAccounts(ValidationFailed):
    """`ACC-R27`: two rows of one account are not a transfer, and neither is one row twice."""

    code = "transfer_needs_two_accounts"
    field = "transaction_b_id"

    def __init__(self) -> None:
        super().__init__("A transfer is between two transactions of two different accounts.")


class TransactionAlreadyLinked(Conflict):
    """`ACC-R27`, `ACC-R73`, `ACC-S26`, `ACC-S78`: one of the two rows is already an end of a link.

    The link is one-to-one, so this is the refusal rather than a second row in `transfer_links`:
    what already exists is left exactly as it is, which is what `ACC-S26` asks for. Since
    2026-12-12 the rule spans both kinds of link (`ACC-R73`,
    `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67), so the sentence
    names the link the row is really in: the rule that reads the row knows which it found, and the
    repository — which translates a refusal the *schema's* trigger made, and cannot know — leaves it
    at the general one.
    """

    code = "transaction_already_linked"

    def __init__(self, kind: str = "link") -> None:
        self.kind = kind
        super().__init__(f"One of these transactions is already part of a {kind}.")


class TransactionInTransfer(Conflict):
    """`ACC-R29`, `ACC-R75`: a row that is an end of a link is not deleted until the link goes.

    The slice's decision, in its note: the link is removed by its own act, so that a link never
    outlives the lists and balances that could show it while `ACC-R08` still counts it. Since
    2026-12-12 the rule spans both kinds of link (`ACC-R75`), so the sentence names the one the row
    is really in, exactly as `TransactionAlreadyLinked`'s does.
    """

    code = "transaction_in_transfer"

    def __init__(self, kind: str = "link") -> None:
        self.kind = kind
        super().__init__(f"This transaction is part of a {kind}; remove the link first.")


class PaidThroughLinkNotFound(NotFound):
    """`ACC-R75` with `ACC-R11`: a link that is not there, or one the viewer may not know is there.

    One refusal for both, as `TransferLinkNotFound` is: a link whose ends the viewer may not read is
    answered exactly as a link id nobody holds is, and neither answer says whether the other exists.
    """

    code = "paid_through_link_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such paid-through link.")


class TransferLinkNotFound(NotFound):
    """`ACC-R29` with `ACC-R11`: a link that is not there, or one the viewer may not know is there.

    One refusal for both, as `AccountNotFound` is: a link whose ends the viewer may not read is
    answered exactly as a link id nobody holds is, and neither answer says whether the other exists.
    """

    code = "transfer_link_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such transfer link.")


class PaidThroughNeedsTwoAccounts(ValidationFailed):
    """`ACC-R72`: two rows of one account are not a purchase and its funding.

    The first of the three conditions, and the refusal names it as the requirement asks: the two are
    in different accounts, so money reached a wallet's payee from somewhere else.
    """

    code = "paid_through_needs_two_accounts"
    field = "transaction_b_id"

    def __init__(self) -> None:
        super().__init__(
            "A purchase paid through a wallet is between two transactions of two accounts."
        )


class PaidThroughNeedsAWallet(ValidationFailed):
    """`ACC-R72`: exactly one of the two accounts is a wallet, and this pair has none or two.

    The second condition, named as the requirement asks. `ACC-S77` is the pair of two plain
    accounts; two wallets break the same condition from the other side, and both are told the same
    thing.
    """

    code = "paid_through_needs_a_wallet"
    field = "transaction_b_id"

    def __init__(self) -> None:
        super().__init__(
            "Exactly one of the two accounts must be a wallet for a purchase to be paid through it."
        )


class PaidThroughAmountsDiffer(ValidationFailed):
    """`ACC-R72`: the two amounts are equal, sign included, and this pair's are not.

    The third condition, named as the requirement asks: equal amounts are what makes the two rows
    one purchase, and a refund pair is equal too rather than opposite (`ACC-R72`).
    """

    code = "paid_through_amounts_differ"
    field = "transaction_b_id"

    def __init__(self) -> None:
        super().__init__("The two amounts must be equal, sign included.")


class SplitPartCountNotAllowed(ValidationFailed):
    """`ACC-R31`, `ACC-S31`: a split of fewer than two parts or more than twenty.

    The sentence names both ends of the range and the count that was sent, because `ACC-S31` asks
    the refusal to name the 20-part limit: a member who split a row into twenty-one has one part too
    many and has to be told which way to come back.
    """

    code = "split_part_count_not_allowed"
    field = "parts"

    def __init__(self, count: int) -> None:
        super().__init__(f"A split holds between 2 and 20 parts; this one has {count}.")


class SplitPartNeedsACategory(ValidationFailed):
    """`ACC-R31`: a part of a split with no category of its own.

    The position is the part's, 1-based, because a form holds up to twenty and the refusal has to
    mark the one a member has to fix.
    """

    code = "split_part_needs_a_category"
    field = "parts"

    def __init__(self, position: int) -> None:
        super().__init__(f"Part {position} of a split needs a category.")


class ZeroSplitPartAmount(ValidationFailed):
    """`ACC-R31`: a part of a split of nothing, which is not a part of anything.

    It is not `ZeroTransactionAmount`: that rule is about the transaction a member entered, and this
    one is about a line of a split into which a whole is divided.
    """

    code = "zero_split_part_amount"
    field = "parts"

    def __init__(self, position: int) -> None:
        super().__init__(f"Part {position} of a split needs an amount that is not zero.")


class SplitPartsDoNotSum(ValidationFailed):
    """`ACC-R32`: the parts of a split and the transaction they are parts of disagree.

    One refusal for the rule's two sides, because it is one rule: a request that sends parts the row
    does not add up to, and an edit that moves the row's amount away from the parts that stand. The
    field is the side the request carried — the parts, or the amount — and the sentence names both
    figures, so a member can see which of the two to change.
    """

    code = "split_parts_do_not_sum"
    field = "splits"

    def __init__(self, total: Money, whole: Money, *, field: str = "splits") -> None:
        super().__init__(
            f"The parts of a split add up to {total.format()}, and the transaction is"
            f" {whole.format()}."
        )
        self.field = field


class TransactionIsBothCategorisedAndSplit(Conflict):
    """`ACC-R33`, and the schema's own backstop for it: a row is counted one way and not two.

    The application never meets this: setting a split clears the category and setting a category
    clears the parts. It is raised when the migration's deferred constraint trigger refuses a write
    anyway — a writer that overtook one of those two reads — so that the refusal is a code rather
    than a 500 (`SPD-R27`).
    """

    code = "transaction_categorised_and_split"
    field = "category_id"

    def __init__(self) -> None:
        super().__init__(
            "This transaction has a category and splits; a transaction is counted one way, not two."
        )


class FileTooLarge(ValidationFailed):
    """`ACC-R44`: a file over the size an import reads, refused whole with the limit it broke."""

    code = "file_too_large"
    field = "file"

    def __init__(self, *, limit_in_bytes: int, size_in_bytes: int) -> None:
        super().__init__(
            f"A file is at most {limit_in_bytes} bytes, and this one is {size_in_bytes} bytes."
        )
        self.limit_in_bytes = limit_in_bytes
        self.size_in_bytes = size_in_bytes


class TooManyRows(ValidationFailed):
    """`ACC-R44`: a file over the rows an import takes, refused whole with the limit it broke."""

    code = "too_many_rows"
    field = "file"

    def __init__(self, *, limit: int, rows: int) -> None:
        super().__init__(f"A file is at most {limit} rows, and this one holds {rows}.")
        self.limit = limit
        self.rows = rows


class FileCannotBeRead(ValidationFailed):
    """`ACC-R45`: a file that cannot be read to its end, refused whole at the line it stopped on."""

    code = "file_cannot_be_read"
    field = "file"

    def __init__(self, line: int, problem: str) -> None:
        super().__init__(f"The file cannot be read to its end at line {line}: {problem}.")


class FileIsNotText(ValidationFailed):
    """`ACC-R45`: a file that is not text at all, so there is no row in it to read."""

    code = "file_is_not_text"
    field = "file"

    def __init__(self) -> None:
        super().__init__("The file is not text; an import reads a file written in UTF-8.")


class OfxFileCannotBeRead(ValidationFailed):
    """`ACC-R52`: a file that is not an OFX statement, refused whole with the reason.

    One refusal for what a file *is* rather than what a row of it says: a file that does not
    announce itself, a tag that is never closed or closes nothing, and an account block that names
    no account or no currency are all the same answer to a member — this is not a file to import —
    and the sentence beside the code says which one it was (`SPD-R27`).
    """

    code = "ofx_file_cannot_be_read"
    field = "file"

    def __init__(self, problem: str) -> None:
        super().__init__(f"The OFX file cannot be read: {problem}.")


class FileCurrencyIsNotTheHouseholds(ValidationFailed):
    """`ACC-R51` with `SPD-R07`: a file whose amounts are in another currency, refused whole.

    The refusal names the file's currency and the household's, because a member who imported a
    statement from a foreign account needs to know which of the two was unexpected. Nothing of the
    file is stored: amounts in one currency compared with amounts in another would be figures that
    are wrong rather than missing, which is what `ACC-R51` refuses rather than converts.
    """

    code = "file_currency_is_not_the_households"
    field = "file"

    def __init__(self, *, currency: str, household_currency: str) -> None:
        super().__init__(
            f"This file is in {currency}, and this household's amounts are in {household_currency}."
        )
        self.currency = currency
        self.household_currency = household_currency


class UnknownColumnInTheFile(ValidationFailed):
    """`ACC-R39`: a mapping that names a column the file does not hold."""

    code = "unknown_column_in_the_file"

    def __init__(self, column: str, *, field: str) -> None:
        super().__init__(f"There is no column {column!r} in the file.")
        self.field = field
        self.column = column


class IncompleteColumnMapping(ValidationFailed):
    """`ACC-R39`: a mapping with nothing to read an amount from, or half of a pair."""

    code = "incomplete_column_mapping"

    def __init__(self, message: str, *, field: str) -> None:
        super().__init__(message)
        self.field = field


class ContradictoryColumnMapping(ValidationFailed):
    """`ACC-R39`, `ACC-R40`: two parts of a mapping that cannot both be right."""

    code = "contradictory_column_mapping"

    def __init__(self, message: str, *, field: str) -> None:
        super().__init__(message)
        self.field = field


class CategoryColumnNotSupported(ValidationFailed):
    """`ACC-R39` with `004`: a category column, which this phase has nothing to store it in.

    The slice's decision, in its note: a category is a row of an area phase 2 has not got, so a
    mapping that names one is refused rather than accepted with its values dropped.
    """

    code = "category_column_not_supported"
    field = "category_column"

    def __init__(self) -> None:
        super().__init__(
            "A category column cannot be read yet: the categories are phase 4's, and a column that"
            " stored nothing from what you mapped would be worse than one that says so."
        )


class UnknownDateFormat(ValidationFailed):
    """`ACC-R40`: a date format that is not one of the three a mapping names."""

    code = "unknown_date_format"
    field = "date_format"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no date format {value!r}")


class UnknownDateOrder(ValidationFailed):
    """`ACC-R40`: a date order that is neither month first nor day first."""

    code = "unknown_date_order"
    field = "date_order"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no date order {value!r}")
