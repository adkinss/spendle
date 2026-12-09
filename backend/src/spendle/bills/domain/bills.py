"""A bill: the record `BIL-R10` names, the facts it is prefilled with, and the checks that shape it.

A bill is what a member commits to: the description they read, the amount they expect to leave,
the cadence it repeats on, the date it next falls due, the account and category it belongs to, and
the text a payment is matched by (`BIL-R22`). `BIL-R10` names every one of them, and this module
is that list as one record rather than as a table.

**What a confirmed bill is prefilled with** is `BIL-R14`, and each of the four facts is editable
in the act that confirms the candidate: a change carrying what a request sent, which is the same
shape `BIL-R19` gives a bill that already exists. The kind defaults to a `BILL`, the category is a
member's own choice and is prefilled from nothing, and the match text is the merchant — the only
text the candidate holds, and the one `BIL-R22` will look for — because `BIL-R10` requires one.

**The next due date** is the first date the bill falls due on, counted from the group's most
recent row by the cadence's own step. A month that cannot hold the day clamps to its last one,
which is `BIL-R17`'s arithmetic: a bill dated the 31st falls due on 30 April and 28 February.
Slice 5.3 counts the twelve months of occurrences forward from this date, so the clamp is written
once, here, and read there.

**Pausing is a state a member moves, not a change to a bill's facts** (`BIL-R21`). `paused` and
`resumed` move the one fact, and `counts_as_committed` is what the forecast reads to leave a paused
bill out of its committed figure (`FCT-R08`, `FCT-R09`) while every date it holds stays where it is.
Slice 5.3 holds those two acts; the occurrences `BIL-R16` works out are
`spendle.bills.domain.occurrences`.

**Three readings this slice takes, each reversible.** A description and a match text are 1 to 200
characters, which is `ACC-R19`'s cap on a description a member types: what a file wrote is kept
whole (`ACC-R24`), and this is the field a member is shown and edits. An expected amount is signed
and not nought, like a transaction's own amount (`ACC-R19`). And the tolerance is nought to a
hundred per cent, because those are the two ends that mean something: nought is an exact match
(`BIL-R23`).
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum

from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.detection import SPACING, Cadence
from spendle.bills.domain.errors import (
    BillAlreadyPaused,
    BillNotPaused,
    InvalidAmountTolerance,
    InvalidBillAmount,
    InvalidBillDescription,
    InvalidBillMatchText,
    InvalidNextDueDate,
    UnknownBillCadence,
    UnknownBillKind,
)
from spendle.shared.domain.errors import InvalidDate

#: `BIL-R23`: how far an amount may sit from the expected one, as a per cent of it, unless a
#: member sets the bill to require an exact match.
DEFAULT_AMOUNT_TOLERANCE_PERCENT = 10
#: `BIL-R23`: "a bill SHALL be able to require an exact match", which is nought per cent of room.
EXACT_MATCH_PERCENT = 0
#: The room a tolerance may take, at either end of which it means something.
LEAST_AMOUNT_TOLERANCE_PERCENT = 0
MOST_AMOUNT_TOLERANCE_PERCENT = 100
#: `ACC-R19`'s caps on a description and a payee a member types, which `BIL-R10`'s two texts
#: follow: the match text is the member's own text as well, and `BIL-R22` matches a transaction
#: against it.
DESCRIPTION_MAX_LENGTH = 200
MATCH_TEXT_MAX_LENGTH = 200
#: What a change that names a numeric field and sends no number is read as: outside every range,
#: so the refusal is that field's own. A member cannot reach this — a request that names a field
#: and sends nothing for it contradicts itself — and it is here so the contradiction is a sentence
#: (`SPD-R27`).
UNSENT_NUMBER = -1


class BillKind(StrEnum):
    """`BIL-R10`: a bill is a bill or a subscription, and the two are drawn differently."""

    BILL = "BILL"
    SUBSCRIPTION = "SUBSCRIPTION"


class BillState(StrEnum):
    """`BIL-R10`: the three states a bill may hold.

    `DISMISSED` is a state of a bill a member has dismissed rather than of a proposal: `BIL-R11`
    dismisses a *candidate*, and that act records a dismissal of its own (`BIL-R12`) and leaves no
    bill behind. Nothing in `005` moves a confirmed bill to `DISMISSED` yet, so the member is in
    the record because the requirement names it — a second member the schema's own check holds.
    """

    CONFIRMED = "CONFIRMED"
    PAUSED = "PAUSED"
    DISMISSED = "DISMISSED"


@dataclass(frozen=True)
class Bill:
    """`BIL-R10`: a bill, with exactly the facts the requirement lists."""

    id: str
    household_id: str
    description: str
    kind: BillKind
    #: `SPD-R01`: signed minor units, the sign being the direction the money goes.
    expected_amount_minor: int
    #: `BIL-R02`: the cadence it repeats on, and nothing at all for a one-off (`BIL-R13`).
    cadence: Cadence | None
    #: `BIL-R10`'s first due date, and the date `BIL-R19` names as the next one after that.
    next_due_date: date
    #: `BIL-R10`: optional, because a bill may be one a member tracks without an account.
    account_id: str | None
    category_id: str | None
    #: `BIL-R22`: the text a transaction's merchant or description is matched against.
    match_text: str
    #: `BIL-R23`: the room around the expected amount, in per cent, nought meaning an exact match.
    amount_tolerance_percent: int
    state: BillState
    #: `BIL-R10`: the candidate it came from, when it came from one, and nothing when a member
    #: made it.
    candidate_id: str | None
    created_at: datetime
    created_by_member_id: str

    @property
    def is_one_off(self) -> bool:
        """`BIL-R13`: a one-off carries no cadence, and that is what tells it from a bill."""
        return self.cadence is None

    @property
    def counts_as_committed(self) -> bool:
        """`BIL-R21`, `FCT-R08`: whether the forecast counts this bill's dates as committed money.

        A paused bill contributes nothing and keeps every date it holds (`FCT-R09`), which is what
        makes pausing different from deleting: it is the state the figure is read through.
        """
        return self.state is BillState.CONFIRMED


@dataclass(frozen=True)
class BillChanges:
    """`BIL-R19`: what a request asks to change, and which fields it named.

    `sent` is the fields the request carried, so a field left out is a field the bill keeps and a
    field sent as nothing is a member clearing it — the shape `ACC-R21` gives a transaction's own
    edit, and the reason a cadence sent as nothing means "this is a one-off now" rather than
    "leave it as it was".
    """

    sent: frozenset[str] = frozenset()
    description: str | None = None
    kind: BillKind | None = None
    expected_amount_minor: int | None = None
    cadence: Cadence | str | None = None
    next_due_date: date | None = None
    account_id: str | None = None
    category_id: str | None = None
    match_text: str | None = None
    amount_tolerance_percent: int | None = None


#: A change that names nothing, which every act that takes one defaults to. It is frozen, so the one
#: instance below cannot be changed by a caller that is handed it.
NO_CHANGES = BillChanges()


def check_description(description: str) -> str:
    """`BIL-R10`: a description is 1 to 200 characters with something in it.

    The text is stored as it will be compared, trimmed the way `ACC-R19` trims a description a
    member types, so a description of whitespace is refused here rather than stored for a screen
    to draw blank.
    """
    trimmed = description.strip()
    if not 1 <= len(trimmed) <= DESCRIPTION_MAX_LENGTH:
        raise InvalidBillDescription()
    return trimmed


def check_match_text(match_text: str) -> str:
    """`BIL-R10`, `BIL-R22`: a match text is 1 to 200 characters with something in it.

    A match text is what a payment is looked for by, so an empty one would match every transaction
    of the account rather than the ones this bill is about.
    """
    trimmed = match_text.strip()
    if not 1 <= len(trimmed) <= MATCH_TEXT_MAX_LENGTH:
        raise InvalidBillMatchText()
    return trimmed


def check_amount(expected_amount_minor: int) -> int:
    """`BIL-R10`, `SPD-R01`: an amount of minor units, and not nought (`ACC-R19`'s own rule)."""
    if expected_amount_minor == 0:
        raise InvalidBillAmount()
    return expected_amount_minor


def check_tolerance(percent: int) -> int:
    """`BIL-R23`: the room around an expected amount, from an exact match to a hundred per cent."""
    if not LEAST_AMOUNT_TOLERANCE_PERCENT <= percent <= MOST_AMOUNT_TOLERANCE_PERCENT:
        raise InvalidAmountTolerance(percent=percent)
    return percent


def check_kind(kind: BillKind | str | None) -> BillKind:
    """`BIL-R10`: a kind is one of the two, and a word outside them is refused with a code."""
    if kind is None:
        raise UnknownBillKind("nothing")
    try:
        return BillKind(kind)
    except ValueError as refused:
        raise UnknownBillKind(kind) from refused


def check_cadence(cadence: Cadence | str | None) -> Cadence | None:
    """`BIL-R10`: a cadence is one of the five, or nothing at all for a one-off (`BIL-R13`).

    Nothing is the one value that is not a cadence and is still allowed, which is what makes a
    bill a one-off: `BIL-R13` says such a bill carries no cadence and exactly one due date.
    """
    if cadence is None:
        return None
    try:
        return Cadence(cadence)
    except ValueError as refused:
        raise UnknownBillCadence(cadence) from refused


def the_next_expected_date(*, after: date, cadence: Cadence, day: int | None) -> date:
    """`BIL-R10`, `BIL-R17`: the date after `after` that this cadence expects.

    A weekly or fortnightly bill steps by its days, and a monthly, quarterly or annual one by its
    months. A month that cannot hold the day — the 31st in February — takes that month's last day
    instead, which is `BIL-R17` read forward: the day a family keeps is the largest its rows show,
    and every later month clamps it, exactly as `spendle.bills.domain.detection` keeps one.
    """
    spacing = SPACING[cadence]
    if not spacing.months:
        return after + timedelta(days=spacing.days)
    kept = after.day if day is None else day
    return _in_the_month_after(after, months=spacing.months, day=kept)


def _in_the_month_after(after: date, *, months: int, day: int) -> date:
    """`BIL-R17`: this many months on from `after`, with the day clamped to that month's last."""
    counted = after.month - 1 + months
    year = after.year + counted // 12
    month = counted % 12 + 1
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def bill_added_by_hand(
    *,
    id: str,
    household_id: str,
    member_id: str,
    now: datetime,
    description: str,
    expected_amount_minor: int,
    cadence: Cadence | str | None,
    next_due_date: date,
    kind: BillKind | str = BillKind.BILL,
    account_id: str | None = None,
    category_id: str | None = None,
    match_text: str | None = None,
    amount_tolerance_percent: int = DEFAULT_AMOUNT_TOLERANCE_PERCENT,
) -> Bill:
    """`BIL-R13`: a member's own bill, including the one-off that carries no cadence.

    Every fact `BIL-R10` names is written as the member gave it, and the match text is given one
    when the member gave none: `BIL-R10` requires one, the description is the only text a member
    has written, and that is what a payment is looked for by until it is changed (`BIL-R22`).
    """
    return _checked_bill(
        id=id,
        household_id=household_id,
        created_by_member_id=member_id,
        created_at=now,
        description=description,
        expected_amount_minor=expected_amount_minor,
        cadence=cadence,
        next_due_date=next_due_date,
        kind=kind,
        account_id=account_id,
        category_id=category_id,
        match_text=description if match_text is None else match_text,
        amount_tolerance_percent=amount_tolerance_percent,
        state=BillState.CONFIRMED,
        candidate_id=None,
    )


def bill_confirmed_from(
    candidate: StoredCandidate,
    *,
    id: str,
    household_id: str,
    member_id: str,
    now: datetime,
    changes: BillChanges = NO_CHANGES,
) -> Bill:
    """`BIL-R11`, `BIL-R14`: the bill a member's confirmation makes of a candidate.

    The four prefills are the candidate's own — the merchant as the description, the group's most
    recent amount, the cadence and the account — and each of them is overridden by a change that
    names it, which is `BIL-R14`'s "every one of those SHALL be editable". The kind is a `BILL`,
    the state is `CONFIRMED`, the category is a member's own choice rather than a prefill, and the
    match text is the merchant, which is what `BIL-R22` will look for. The bill names the
    candidate it came from (`BIL-R10`), and the next due date is the date its cadence expects
    after the group's last row.
    """
    prefilled = _checked_bill(
        id=id,
        household_id=household_id,
        created_by_member_id=member_id,
        created_at=now,
        description=candidate.merchant,
        expected_amount_minor=candidate.expected_amount_minor,
        cadence=candidate.cadence,
        next_due_date=the_next_expected_date(
            after=candidate.last_posted_date, cadence=candidate.cadence, day=candidate.day
        ),
        kind=BillKind.BILL,
        account_id=candidate.account_id,
        category_id=None,
        match_text=candidate.merchant,
        amount_tolerance_percent=DEFAULT_AMOUNT_TOLERANCE_PERCENT,
        state=BillState.CONFIRMED,
        candidate_id=candidate.id,
    )
    return prefilled if not changes.sent else changed(prefilled, changes)


def changed(bill: Bill, changes: BillChanges) -> Bill:
    """`BIL-R19`: the bill as it now stands, with the facts a request named and the others as they
    were.

    A change that *names* a fact has to have sent one, and each refusal is that field's own: a
    description named as nothing is not a description, an amount named as nothing is not an
    amount, and a next due date named as nothing is refused by name. Naming the cadence and
    sending nothing is the one case that means something rather than a mistake — `BIL-R13`'s
    one-off — which is why the cadence is the one field whose nothing is a value.

    Nothing here is about the occurrences: `BIL-R19` recomputes them from the change, and that is
    slice 5.3's arithmetic over the bill this returns.
    """
    return Bill(
        id=bill.id,
        household_id=bill.household_id,
        description=(
            check_description(changes.description or "")
            if "description" in changes.sent
            else bill.description
        ),
        kind=check_kind(changes.kind) if "kind" in changes.sent else bill.kind,
        expected_amount_minor=(
            check_amount(changes.expected_amount_minor or 0)
            if "expected_amount_minor" in changes.sent
            else bill.expected_amount_minor
        ),
        cadence=check_cadence(changes.cadence) if "cadence" in changes.sent else bill.cadence,
        next_due_date=(
            checked_next_due_date(changes.next_due_date)
            if "next_due_date" in changes.sent
            else bill.next_due_date
        ),
        account_id=(changes.account_id if "account_id" in changes.sent else bill.account_id),
        category_id=(changes.category_id if "category_id" in changes.sent else bill.category_id),
        match_text=(
            check_match_text(changes.match_text or "")
            if "match_text" in changes.sent
            else bill.match_text
        ),
        amount_tolerance_percent=(
            check_tolerance(
                UNSENT_NUMBER
                if changes.amount_tolerance_percent is None
                else changes.amount_tolerance_percent
            )
            if "amount_tolerance_percent" in changes.sent
            else bill.amount_tolerance_percent
        ),
        state=bill.state,
        candidate_id=bill.candidate_id,
        created_at=bill.created_at,
        created_by_member_id=bill.created_by_member_id,
    )


def checked_next_due_date(next_due_date: date | None) -> date:
    """`BIL-R19`: a next due date a change named, which a change that names one has to have sent."""
    if next_due_date is None:
        raise InvalidNextDueDate()
    return next_due_date


def parse_next_due_date(value: str) -> date:
    """`SPD-R04`, `BIL-R10`: a next due date as a request carries one, or a refusal naming it.

    The same reading `spendle.accounts.domain.transactions.parse_posted_date` takes of a
    transaction's date, and for the same reason: a date that is not one is a `code` a client
    branches on and a sentence a member reads (`SPD-R27`) rather than the framework's own idea of a
    body. A date the request *omitted*, or named as nothing on a change, is the refusal
    `checked_next_due_date` makes — a bill always has a next date, so there is no nothing for it to
    be set to. The sentence names the shape a member has to type rather than the value that was
    refused, which is section 6's rule for a refusal a member can act on.
    """
    try:
        return date.fromisoformat(value)
    except ValueError as refused:
        raise InvalidDate("Enter the date as YYYY-MM-DD.") from refused


def paused(bill: Bill) -> Bill:
    """`BIL-R21`: the same bill, stopped being counted as committed, with its history kept.

    Nothing else moves: the dates it holds, the dates it falls due on next, the amount it expects
    and the moment it was made are the bill's own, and pausing is a state a member can leave
    (`resumed`). A second pause is refused rather than recorded, so the trail says what happened
    once for each act (`BIL-R38`).
    """
    if bill.state is BillState.PAUSED:
        raise BillAlreadyPaused()
    return replace(bill, state=BillState.PAUSED)


def resumed(bill: Bill) -> Bill:
    """`BIL-R21`: the same bill, counted as committed again, which moves no date either.

    Resuming is not a change to a bill's facts, so `BIL-R19`'s recomputation has nothing to do
    here: the dates the bill holds while it is paused are the dates it holds when it comes back.
    """
    if bill.state is not BillState.PAUSED:
        raise BillNotPaused()
    return replace(bill, state=BillState.CONFIRMED)


def _checked_bill(
    *,
    id: str,
    household_id: str,
    description: str,
    kind: BillKind | str,
    expected_amount_minor: int,
    cadence: Cadence | str | None,
    next_due_date: date,
    account_id: str | None,
    category_id: str | None,
    match_text: str,
    amount_tolerance_percent: int,
    state: BillState,
    candidate_id: str | None,
    created_at: datetime,
    created_by_member_id: str,
) -> Bill:
    """One bill, with every fact of `BIL-R10` put through the check that shapes it.

    Both constructors above go through here, so a hand-made bill and a confirmed one cannot be
    checked differently: what a member typed and what a candidate carried are held to the same
    rules.
    """
    return Bill(
        id=id,
        household_id=household_id,
        description=check_description(description),
        kind=check_kind(kind),
        expected_amount_minor=check_amount(expected_amount_minor),
        cadence=check_cadence(cadence),
        next_due_date=next_due_date,
        account_id=account_id,
        category_id=category_id,
        match_text=check_match_text(match_text),
        amount_tolerance_percent=check_tolerance(amount_tolerance_percent),
        state=state,
        candidate_id=candidate_id,
        created_at=created_at,
        created_by_member_id=created_by_member_id,
    )
