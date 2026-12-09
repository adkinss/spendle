"""The refusals of the bills area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Slice 5.2 adds the nine the acts on a bill
and on a proposal raise: three for a row that is not there — a bill, a candidate, a dismissal —
and the refusals of the facts a bill holds: a description with nothing in it, an amount of nought,
a tolerance outside the room a matching rule can use, a match text with nothing in it, a kind or a
cadence the requirement does not name, a candidate a bill already came from, and a dismissal
restored twice. Slice 5.3 adds the pair `BIL-R21`'s state moves take: a bill paused twice, and one
resumed that was never paused. Slice 5.4 adds the pair `BIL-R26`'s unlink makes: a date that is
not there, and a date no transaction has paid. Slice 5.5 adds the pair `BIL-R30`'s skip takes: a
date a transaction has paid, and one a member has skipped already. Slice 5.6 adds the four the price
history and the hand link take: a transaction that is not there, a price entry that is not there,
one accepted twice, and a date a member has skipped that a link would pay.

Each refusal names the field a form marks where there is one, and the acts that are about a row
rather than about a value carry none — the same split phase 4 settled for a category (`CAT-R09`).
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, NotFound, ValidationFailed


class BillNotFound(NotFound):
    """A bill that is not there (`BIL-R10`, `BIL-R19`).

    The lookup is by the viewer's own household (`IDN-R49`), so an id that names another
    household's bill and an id that names nothing get the same sentence: a difference between them
    would say that a bill the member may not read exists.
    """

    code = "bill_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such bill.")


class CandidateNotFound(NotFound):
    """A candidate that is not there (`BIL-R11`, `BIL-R12`).

    A candidate is the household's own finding (`BIL-R09`), and a read that serves a member is
    scoped by the accounts they may read (`BIL-R36`), so the sentence is the same for another
    household's row and for nobody's.
    """

    code = "candidate_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such suggestion.")


class DismissalNotFound(NotFound):
    """A dismissal that is not there (`BIL-R12`)."""

    code = "dismissal_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such dismissal.")


class CandidateIsAlreadyABill(Conflict):
    """`BIL-R11`: a candidate a bill already came from is no longer a proposal.

    The two answers that requirement gives are alternatives: a candidate is confirmed, which makes
    a bill of it, or dismissed, which records that the household does not want it. A candidate
    that has already been confirmed is neither, and dismissing it would leave the bill `BIL-R10`
    says names the candidate pointing at a row the act had just removed — which the schema's key
    refuses as a failure rather than as a sentence (`SPD-R27`).
    """

    code = "candidate_is_already_a_bill"

    def __init__(self) -> None:
        super().__init__("This is already a bill. Edit or delete the bill instead.")


class DismissalAlreadyRestored(Conflict):
    """`BIL-R12`: this dismissal has been ended by hand already.

    Slice 5.2's own refusal rather than the spec's, and it has the shape phase 4 settled for an
    application undone twice (`CAT-R21`): restoring is one act, and a second one would either
    record an act that changed nothing or move the instant of a restore a member already made.
    """

    code = "dismissal_already_restored"

    def __init__(self) -> None:
        super().__init__("That dismissal has been restored already.")


class BillAlreadyPaused(Conflict):
    """`BIL-R21`: this bill is paused, and pausing it again says nothing new.

    Slice 5.3's own refusal, in the shape `DismissalAlreadyRestored` has: pausing stops a bill
    being counted as committed (`FCT-R09`), and a second pause would either report an act that
    changed nothing or record the same act twice in the trail (`BIL-R38`).
    """

    code = "bill_already_paused"

    def __init__(self) -> None:
        super().__init__("That bill is paused already.")


class BillNotPaused(Conflict):
    """`BIL-R21`: this bill is not paused, so there is nothing to resume.

    The other half of the pair above, and it covers the bill that is `CONFIRMED` and the one the
    requirement's third state holds (`BIL-R10`): only a paused bill is resumed.
    """

    code = "bill_not_paused"

    def __init__(self) -> None:
        super().__init__("That bill is not paused, so there is nothing to resume.")


class OccurrenceNotFound(NotFound):
    """A date of a bill that is not there (`BIL-R22`, `BIL-R26`).

    The lookup the act makes is scoped by the household of the bill the date belongs to
    (`IDN-R49`), so an id that names another household's date and an id that names nothing get the
    same sentence: a difference between them would say that a date the member may not read exists.
    """

    code = "bill_occurrence_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such due date.")


class OccurrenceIsNotPaid(Conflict):
    """`BIL-R26`: this date is not paid, so there is nothing to unlink from it.

    Slice 5.4's own refusal, in the shape `BillNotPaused` has: `BIL-R26` unlinks "a paid one", and
    an open date has no transaction to take off it — so the act that cannot mean anything is
    refused with a code rather than recorded as an act that changed nothing.
    """

    code = "bill_occurrence_not_paid"

    def __init__(self) -> None:
        super().__init__("That due date is not paid, so there is nothing to unlink.")


class OccurrenceAlreadyPaid(Conflict):
    """`BIL-R30`: this date is paid, so skipping it would say two things at once.

    A payment is a fact a member gave by linking it (`BIL-R22`), and `BIL-R26`'s unlink is the way
    back from it; a skip added on top would leave a date that is both paid and skipped, which
    `BIL-R29` has no state for.
    """

    code = "bill_occurrence_already_paid"

    def __init__(self) -> None:
        super().__init__("That due date is paid already: unlink the transaction to reopen it.")


class OccurrenceAlreadySkipped(Conflict):
    """`BIL-R30`: this date is skipped already, so a second skip says nothing new.

    Slice 5.5's own refusal, in the shape `BillAlreadyPaused` has: skipping is one act, and a
    second would either report an act that changed nothing or move the instant of a skip a member
    already made.
    """

    code = "bill_occurrence_already_skipped"

    def __init__(self) -> None:
        super().__init__("That due date is skipped already.")


class OccurrenceIsSkipped(Conflict):
    """`BIL-R26` with `BIL-R30`: a date a member has skipped is not one a link pays.

    A skip settles a date exactly as a payment does (`BIL-R20`, and `BIL-R29`'s two states are each
    an answer a member gave), so a link to a skipped date would make the row both — the pair slice
    5.5 refused from the other side, because `BIL-R29` has no state for it. The way back from a skip
    is nothing yet: `BIL-R30` names one act and no un-skip, and that gap is with the user as a
    proposed amendment rather than answered here.
    """

    code = "bill_occurrence_is_skipped"

    def __init__(self) -> None:
        super().__init__("That due date is skipped: a date is paid or skipped, never both.")


class TransactionNotFound(NotFound):
    """`BIL-R26` with `ACC-R12`: the transaction a link names is not one this member may reach.

    One sentence for an id nobody holds, an id that is not this household's, and a row on a private
    account the member may not read: a difference between them would tell a member that a row they
    may not see exists (`ACC-R11`), which is the same reason `readable_transaction` in the accounts
    area refuses the three alike.
    """

    code = "bill_transaction_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such transaction.")


class PriceChangeNotFound(NotFound):
    """`BIL-R35`: the price entry the member asked to accept is not there.

    The lookup is by the viewer's own household (`IDN-R49`), so an entry another household holds and
    an id that names nothing get the same sentence.
    """

    code = "bill_price_change_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such price change.")


class PriceAlreadyAccepted(Conflict):
    """`BIL-R35`: this entry has been accepted already, so accepting it again says nothing new.

    Slice 5.6's own refusal, in the shape `DismissalAlreadyRestored` and `BillAlreadyPaused` have:
    accepting is one act, and a second would either move the instant of one a member already made or
    record an act that changed nothing (`BIL-R38`).
    """

    code = "bill_price_already_accepted"

    def __init__(self) -> None:
        super().__init__("That price has been accepted already.")


class InvalidBillDescription(ValidationFailed):
    """`BIL-R10`: a bill's description is not a blank one (`ACC-R19`'s own rule for a typed one).

    The field keeps its API name, but the sentence says the word the screen does: a bill's own form
    asks for its **Name** (`docs/amendments/000-vision-plain-words-second-pass.md` section 6 keeps a
    field name out of what a member reads).
    """

    code = "invalid_bill_description"
    field = "description"

    def __init__(self) -> None:
        super().__init__("A bill needs a name of 1 to 200 characters.")


class InvalidBillMatchText(ValidationFailed):
    """`BIL-R10`, `BIL-R22`: a match text with nothing in it would match every transaction."""

    code = "invalid_bill_match_text"
    field = "match_text"

    def __init__(self) -> None:
        super().__init__("A bill needs a payment name to match, of 1 to 200 characters.")


class InvalidBillAmount(ValidationFailed):
    """`BIL-R10`, `SPD-R01`: an expected amount is minor units, and zero is not an amount.

    A bill expects money to leave an account, so the amount is signed and not zero — the same shape
    `ACC-R19` gives a transaction's own amount, where a row of zero is refused as well. The sentence
    is the one section 6 gives this refusal by name.
    """

    code = "invalid_bill_amount"
    field = "expected_amount_minor"

    def __init__(self) -> None:
        super().__init__("Enter an amount other than zero.")


class InvalidNextDueDate(ValidationFailed):
    """`BIL-R10`, `BIL-R19`: a change that names the next due date has to have sent one.

    A bill always has a date it falls due on next — it is what `BIL-R16` counts its twelve months
    of occurrences from — so unlike a bill's account or category there is no nothing for it to be
    set to.
    """

    code = "invalid_next_due_date"
    field = "next_due_date"

    def __init__(self) -> None:
        super().__init__("A bill needs a next due date.")


class InvalidAmountTolerance(ValidationFailed):
    """`BIL-R23`: the room around an expected amount is zero to a hundred per cent.

    Below zero is not a tolerance at all, and above a hundred would match every amount whatever it
    was — the two ends are the values that mean something, and an exact amount is the zero one. The
    sentence keeps the value that was sent as well as the range, because knowing which figure was
    refused is what tells a member what to fix (section 6 of the word sheet,
    `docs/amendments/000-vision-plain-words-second-pass.md`).
    """

    code = "invalid_amount_tolerance"
    field = "amount_tolerance_percent"

    def __init__(self, *, percent: int) -> None:
        self.percent = percent
        super().__init__(f"The amount may vary by 0% to 100%, and {percent}% is outside that.")


class UnknownBillKind(ValidationFailed):
    """`BIL-R10`: a kind outside the two — `BILL` or `SUBSCRIPTION`.

    A role is a word rather than a code, and so is this: the sentence names the two values as the
    form's own select draws them, which is section 6's rule for a value a member picks.
    """

    code = "unknown_bill_kind"
    field = "kind"

    def __init__(self, value: str) -> None:
        super().__init__("The type must be Bill or Subscription.")


class UnknownBillCadence(ValidationFailed):
    """`BIL-R02`, `BIL-R10`: a cadence outside the five the requirement names.

    The five are named as `cadences.ts` labels them, with `Annual` written as **Yearly** — section 2
    of the word sheet renames it and the two places have to agree.
    """

    code = "unknown_bill_cadence"
    field = "cadence"

    def __init__(self, value: str) -> None:
        super().__init__("How often must be Weekly, Every 2 weeks, Monthly, Quarterly or Yearly.")
