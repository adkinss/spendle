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
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, NotFound, ValidationFailed


class UnknownAccountType(ValidationFailed):
    """A type `ACC-R02` does not name, such as `WALLET` (`ACC-S02`)."""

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
    """An archive or a delete of an account that is an end of a transfer link (`ACC-R08`).

    `ACC-R08` asks the refusal to name the count of links that block it, so how many there are is
    part of the sentence: one blocking link and two read differently, and a member can act on both.
    """

    code = "account_has_transfer_links"

    def __init__(self, link_count: int) -> None:
        self.link_count = link_count
        plural = "link" if link_count == 1 else "links"
        super().__init__(
            f"This account is part of {link_count} transfer {plural}; remove them first."
        )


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
    """`ACC-R27`, `ACC-S26`: one of the two rows is already an end of a transfer link.

    The link is one-to-one, so this is the refusal rather than a second row in `transfer_links`:
    what already exists is left exactly as it is, which is what `ACC-S26` asks for.
    """

    code = "transaction_already_linked"

    def __init__(self) -> None:
        super().__init__("One of these transactions is already part of a transfer.")


class TransactionInTransfer(Conflict):
    """`ACC-R29` with `ACC-R08`'s shape: a row that is an end of a link is not deleted yet.

    The slice's decision, in its note: the link is removed by its own act, so that a link never
    outlives the lists and balances that could show it while `ACC-R08` still counts it.
    """

    code = "transaction_in_transfer"

    def __init__(self) -> None:
        super().__init__("This transaction is part of a transfer; remove the link first.")


class TransferLinkNotFound(NotFound):
    """`ACC-R29` with `ACC-R11`: a link that is not there, or one the viewer may not know is there.

    One refusal for both, as `AccountNotFound` is: a link whose ends the viewer may not read is
    answered exactly as a link id nobody holds is, and neither answer says whether the other exists.
    """

    code = "transfer_link_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such transfer link.")
