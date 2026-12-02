"""The rules of a bill and a dismissal, without a database: slice 5.2 of `PLAN.md`.

These are the decisions the acts apply, held here where a failure names the rule rather than a
row: what a confirmed bill is prefilled with and which of those facts an edit may override
(`BIL-R14`), what a one-off is (`BIL-R13`), what a bill has to hold to be one at all (`BIL-R10`),
how wide the matching tolerance is (`BIL-R23`), how long a dismissal lasts and what takes it away
(`BIL-R12`), and the date the next occurrence falls on, which is the arithmetic `BIL-R17` clamps
in slice 5.3.

The rows here are the record `spendle.shared.domain.recurrence` names, as slice 5.1's own tests
hand them over, so a candidate in this file is one detection really found rather than one written
by hand.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    EXACT_MATCH_PERCENT,
    Bill,
    BillChanges,
    BillKind,
    BillState,
    bill_added_by_hand,
    bill_confirmed_from,
    changed,
    the_next_expected_date,
)
from spendle.bills.domain.candidates import StoredCandidate, stored_candidate
from spendle.bills.domain.detection import Cadence, Candidate, detect_candidates
from spendle.bills.domain.dismissals import (
    dismissal_of,
    in_force,
    keys_in_force,
    restored,
)
from spendle.bills.domain.errors import (
    DismissalAlreadyRestored,
    InvalidAmountTolerance,
    InvalidBillAmount,
    InvalidBillDescription,
    UnknownBillKind,
)
from spendle.shared.domain.recurrence import RecurringRow

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
MEMBER = "member-alex"
HOUSEHOLD = "household-smiths"
CHECKING = "account-checking"


def a_row(
    *,
    transaction_id: str = "transaction-1",
    posted_date: date = date(2026, 10, 5),
    amount_minor: int = -1599,
    merchant: str = "NETFLIX",
    account_id: str = CHECKING,
) -> RecurringRow:
    """One transaction as a read hands it over (`BIL-R01`)."""
    return RecurringRow(
        transaction_id=transaction_id,
        account_id=account_id,
        merchant=merchant,
        posted_date=posted_date,
        amount_minor=amount_minor,
    )


def the_netflix_candidate() -> Candidate:
    """`BIL-S01`'s group, found by detection rather than written out by hand."""
    found = detect_candidates(
        [
            a_row(transaction_id=f"transaction-{number}", posted_date=date(2026, month, 5))
            for number, month in enumerate((10, 11, 12), start=1)
        ]
    )
    assert len(found) == 1, "the three rows of BIL-S01 are one candidate"
    return found[0]


def made(
    *,
    id: str = "bill-1",
    description: str = "Rent",
    expected_amount_minor: int = -180000,
    cadence: Cadence | None = Cadence.MONTHLY,
    next_due_date: date = date(2027, 1, 1),
    kind: BillKind | str = BillKind.BILL,
    account_id: str | None = CHECKING,
    category_id: str | None = None,
    match_text: str | None = None,
    amount_tolerance_percent: int = DEFAULT_AMOUNT_TOLERANCE_PERCENT,
) -> Bill:
    """A bill made by hand, the way `BIL-R13`'s act makes one."""
    return bill_added_by_hand(
        id=id,
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
        description=description,
        expected_amount_minor=expected_amount_minor,
        cadence=cadence,
        next_due_date=next_due_date,
        kind=kind,
        account_id=account_id,
        category_id=category_id,
        match_text=match_text,
        amount_tolerance_percent=amount_tolerance_percent,
    )


def a_stored_candidate() -> StoredCandidate:
    """`BIL-S01`'s candidate as the store keeps one: the group, with the id a run gave it."""
    return stored_candidate(
        the_netflix_candidate(), id="candidate-1", household_id=HOUSEHOLD, at=NOW
    )


def test_BIL_R14_a_confirmed_bill_takes_its_four_facts_from_the_candidate() -> None:
    """`BIL-R14`, `BIL-R10`: the merchant, the amount, the cadence and the account, prefilled.

    The four are the candidate's own, the kind is a bill's, the state is `CONFIRMED`, the match
    text is the merchant `BIL-R22` will look for, and the bill names the candidate it came from.
    The next due date is the one its cadence expects next, counted from the group's last row.
    """
    confirmed = bill_confirmed_from(
        a_stored_candidate(),
        id="bill-1",
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
    )

    assert confirmed.description == "NETFLIX"
    assert confirmed.expected_amount_minor == -1599
    assert confirmed.cadence is Cadence.MONTHLY
    assert confirmed.account_id == CHECKING
    assert (confirmed.kind, confirmed.state) == (BillKind.BILL, BillState.CONFIRMED)
    assert confirmed.match_text == "NETFLIX"
    assert confirmed.candidate_id == "candidate-1"
    assert confirmed.amount_tolerance_percent == DEFAULT_AMOUNT_TOLERANCE_PERCENT
    assert confirmed.next_due_date == date(2027, 1, 5)
    assert (confirmed.created_at, confirmed.created_by_member_id) == (NOW, MEMBER)
    assert not confirmed.is_one_off


def test_BIL_R14_a_change_names_the_facts_it_overrides_and_leaves_the_others_alone() -> None:
    """`BIL-R14`: "every one of those SHALL be editable", and an edit is the fact it names.

    Two of the four are sent — the amount and the cadence — and the description and the account
    stay the candidate's, which is what a change carrying only what a request sent means
    (`BIL-R19` is the same shape for a bill that already exists).
    """
    candidate = a_stored_candidate()
    confirmed = bill_confirmed_from(
        candidate,
        id="bill-1",
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
        changes=BillChanges(
            sent=frozenset({"expected_amount_minor", "cadence"}),
            expected_amount_minor=-1799,
            cadence=Cadence.QUARTERLY,
        ),
    )

    assert confirmed.expected_amount_minor == -1799
    assert confirmed.cadence is Cadence.QUARTERLY
    assert confirmed.description == candidate.merchant
    assert confirmed.account_id == candidate.account_id


def test_BIL_R13_a_one_off_is_a_bill_with_no_cadence() -> None:
    """`BIL-R13`: "including a one-off, which carries no cadence and exactly one due date"."""
    one_off = made(cadence=None, next_due_date=date(2027, 2, 1), description="Passport renewal")

    assert one_off.cadence is None
    assert one_off.is_one_off
    assert one_off.next_due_date == date(2027, 2, 1)
    assert not made().is_one_off


def test_BIL_R10_a_bill_has_to_hold_a_description_and_an_amount_that_means_something() -> None:
    """`BIL-R10`: a description, and an expected amount in minor units.

    Both refusals name the field a form marks: a description of whitespace is not one (`ACC-R19`'s
    own rule for a description a member types, which this field inherits), and nought is not an
    amount a bill can expect.
    """
    with pytest.raises(InvalidBillDescription) as blank:
        made(description="   ")
    with pytest.raises(InvalidBillAmount) as nought:
        made(expected_amount_minor=0)

    assert (blank.value.code, blank.value.field) == ("invalid_bill_description", "description")
    assert (nought.value.code, nought.value.field) == (
        "invalid_bill_amount",
        "expected_amount_minor",
    )
    assert made(description="x" * 200).description == "x" * 200, "the cap is ACC-R19's 200"


def test_BIL_R23_the_tolerance_is_a_tenth_by_default_and_exact_when_it_is_set() -> None:
    """`BIL-R23`: "SHALL default to 10 per cent ... and a bill SHALL be able to require an exact
    one".

    An exact match is nought per cent, which is what makes `BIL-R22`'s "within the tolerance" a
    difference of nothing. A tolerance outside nought to a hundred is refused rather than stored,
    because it would match every amount or none of them.
    """
    assert made().amount_tolerance_percent == DEFAULT_AMOUNT_TOLERANCE_PERCENT == 10
    assert made(amount_tolerance_percent=EXACT_MATCH_PERCENT).amount_tolerance_percent == 0

    for wrong in (-1, 101):
        with pytest.raises(InvalidAmountTolerance) as refused:
            made(amount_tolerance_percent=wrong)
        assert refused.value.field == "amount_tolerance_percent"
        assert str(wrong) in refused.value.message


def test_BIL_R10_a_kind_the_record_does_not_name_is_refused_with_a_code() -> None:
    """`BIL-R10`: two kinds, and a word outside them is refused by the domain, not by the column.

    The parse is the domain's own, so a member's `MEMBERSHIP` is a refusal with a code and a
    sentence (`SPD-R27`) rather than a check violation the API layer has to explain afterwards.
    """
    with pytest.raises(UnknownBillKind) as refused:
        made(kind="MEMBERSHIP")

    assert refused.value.code == "unknown_bill_kind"
    assert refused.value.field == "kind"
    assert made(kind=BillKind.SUBSCRIPTION).kind is BillKind.SUBSCRIPTION


def test_BIL_R12_a_dismissal_is_in_force_for_six_months_and_a_restored_one_never_is() -> None:
    """`BIL-R12`: "SHALL NOT be proposed again for 6 months", and a restore ends that at any time.

    Six months exactly is when the window has closed, and the months are calendar months: a
    dismissal on the first of December is in force until the first of June, whatever the months'
    lengths are.
    """
    dismissal = dismissal_of(a_stored_candidate(), id="dismissal-1", member_id=MEMBER, now=NOW)

    assert in_force(dismissal, now=datetime(2027, 5, 31, 23, 59, tzinfo=UTC))
    assert not in_force(dismissal, now=datetime(2027, 6, 1, 12, 0, tzinfo=UTC))
    ended = restored(dismissal, member_id=MEMBER, now=datetime(2027, 1, 4, 9, 0, tzinfo=UTC))
    assert (ended.restored_at, ended.restored_by_member_id) == (
        datetime(2027, 1, 4, 9, 0, tzinfo=UTC),
        MEMBER,
    )
    assert not in_force(ended, now=datetime(2027, 1, 5, tzinfo=UTC))
    assert keys_in_force([dismissal], now=NOW) == {dismissal.key}
    assert keys_in_force([ended], now=NOW) == frozenset()


def test_BIL_R12_a_dismissal_names_the_merchant_the_account_and_the_cadence() -> None:
    """`BIL-R11`: the three facts a dismissal is recorded against, which are a candidate's identity.

    The record is of the act rather than of the row: it holds who dismissed it and when, so a
    candidate that has moved on since is still kept away by the same three facts.
    """
    candidate = a_stored_candidate()
    dismissal = dismissal_of(candidate, id="dismissal-1", member_id=MEMBER, now=NOW)

    assert dismissal.key == ("NETFLIX", CHECKING, Cadence.MONTHLY)
    assert dismissal.merchant == candidate.merchant
    assert (dismissal.account_id, dismissal.cadence) == (CHECKING, Cadence.MONTHLY)
    assert (dismissal.dismissed_by_member_id, dismissal.dismissed_at) == (MEMBER, NOW)
    assert dismissal.restored_at is None
    assert dismissal.restored_by_member_id is None


def test_BIL_R12_a_dismissal_that_has_been_restored_cannot_be_restored_again() -> None:
    """`BIL-R12`: "restore it by hand at any time" is one act, and a second one changes nothing.

    The refusal is this slice's rather than the spec's, and it has the shape phase 4 settled for
    an application undone twice (`CAT-R21`): a second undo would report an act that did nothing.
    """
    dismissal = dismissal_of(a_stored_candidate(), id="dismissal-1", member_id=MEMBER, now=NOW)
    ended = restored(dismissal, member_id=MEMBER, now=NOW)

    with pytest.raises(DismissalAlreadyRestored) as refused:
        restored(ended, member_id=MEMBER, now=NOW)

    assert refused.value.code == "dismissal_already_restored"
    assert ended == restored(dismissal, member_id=MEMBER, now=NOW), "one act, one answer"


def test_BIL_R19_changing_the_cadence_to_nothing_makes_a_one_off_of_a_bill() -> None:
    """`BIL-R19` with `BIL-R13`: a cadence is a fact a change may name, and nothing is one.

    A field the change does not name is a field the bill keeps, which is what makes a request that
    sends one fact safe to send.
    """
    monthly = made()
    as_one_off = changed(monthly, BillChanges(sent=frozenset({"cadence"}), cadence=None))
    amount_only = changed(
        monthly,
        BillChanges(sent=frozenset({"expected_amount_minor"}), expected_amount_minor=-190000),
    )

    assert as_one_off.cadence is None
    assert as_one_off.is_one_off
    assert as_one_off.description == monthly.description
    assert amount_only.cadence is Cadence.MONTHLY
    assert amount_only.expected_amount_minor == -190000
    assert (amount_only.id, amount_only.created_at) == (monthly.id, monthly.created_at)


def test_BIL_R16_the_next_due_date_is_the_next_one_the_cadence_expects() -> None:
    """`BIL-R10`'s first due date, counted from the group's last row by the cadence's own step.

    A month that cannot hold the day clamps to its last one, which is `BIL-R17`'s arithmetic
    written once here and read by the occurrences slice 5.3 computes.
    """
    assert the_next_expected_date(
        after=date(2026, 12, 5), cadence=Cadence.WEEKLY, day=None
    ) == date(2026, 12, 12)
    assert the_next_expected_date(
        after=date(2026, 12, 5), cadence=Cadence.FORTNIGHTLY, day=None
    ) == date(2026, 12, 19)
    assert the_next_expected_date(after=date(2026, 12, 5), cadence=Cadence.MONTHLY, day=5) == date(
        2027, 1, 5
    )
    assert the_next_expected_date(after=date(2027, 1, 31), cadence=Cadence.MONTHLY, day=31) == date(
        2027, 2, 28
    )
    assert the_next_expected_date(
        after=date(2026, 12, 5), cadence=Cadence.QUARTERLY, day=None
    ) == date(2027, 3, 5)
    assert the_next_expected_date(
        after=date(2026, 12, 5), cadence=Cadence.ANNUAL, day=None
    ) == date(2027, 12, 5)


def test_BIL_R07_a_candidate_holds_the_group_the_run_found_and_when_it_first_saw_it() -> None:
    """`BIL-R07`: the row a repeated run leaves, as the computation hands it over.

    What the store preserves across runs is `first_seen_at` — the candidate was found the first
    time — and what a run moves is `last_seen_at`, so both instants are the record's own. The
    group's own facts travel with it, including the last date it was posted on, which is where
    `BIL-R16` counts the next due date from.
    """
    stored = stored_candidate(
        the_netflix_candidate(), id="candidate-1", household_id=HOUSEHOLD, at=NOW
    )

    assert (stored.merchant, stored.account_id) == ("NETFLIX", CHECKING)
    assert (stored.cadence, stored.day) == (Cadence.MONTHLY, 5)
    assert (stored.occurrences, stored.expected_amount_minor) == (3, -1599)
    assert stored.last_posted_date == date(2026, 12, 5)
    assert (stored.first_seen_at, stored.last_seen_at) == (NOW, NOW)
    assert stored.household_id == HOUSEHOLD
