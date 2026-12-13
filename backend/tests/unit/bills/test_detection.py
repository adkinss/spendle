"""What detection proposes, and what it refuses to: `BIL-R01` to `BIL-R09`, `BIL-S01` to `S09`.

Detection is a computation and nothing else (`BIL-R09`): it is handed the rows a read has already
selected — this household's, the member's scope, no row whose delete is still in force — and it
answers with the candidates those rows are. Nothing of it is stored here. The candidates table,
the dismissal that keeps a proposal away for six months (`BIL-R12`) and the single row a repeated
run must leave behind (`BIL-R07`) are slice 5.2's, the occurrences a confirmed bill computes are
5.3's and the scope a read selects in is 5.4's and 5.6's — so each scenario test below asserts the
answer, and its docstring names the slice that proves its storage half.

A row is the record `spendle.shared.domain.recurrence` names, which is what the accounts area's
read will hand over: one transaction's merchant as `ACC-R24` normalizes it, its account, its date,
its amount, and the three facts that take a row out of detection — a positive amount (`BIL-R01`
looks at expenses only) and the three `BIL-R08` names. Grouping is per merchant **and** account, and
a cadence is matched by the spacing of the group's own dates (`BIL-R02`, `BIL-R03`).
"""

from __future__ import annotations

from datetime import date

from spendle.bills.domain.detection import Cadence, Candidate, detect_candidates
from spendle.shared.domain.recurrence import RecurringRow

NETFLIX = "NETFLIX"
CHECKING = "account-checking"
SAVINGS = "account-savings"


def a_row(
    *,
    transaction_id: str = "transaction-1",
    account_id: str = CHECKING,
    merchant: str = NETFLIX,
    posted_date: date = date(2026, 10, 5),
    amount_minor: int = -1599,
    part_of_a_transfer: bool = False,
    funding_of_a_paid_through_pair: bool = False,
    left_out_of_reports: bool = False,
    categorised_as_income: bool = False,
) -> RecurringRow:
    """One transaction as a read hands it over: the two keys grouping uses, and the rest."""
    return RecurringRow(
        transaction_id=transaction_id,
        account_id=account_id,
        merchant=merchant,
        posted_date=posted_date,
        amount_minor=amount_minor,
        part_of_a_transfer=part_of_a_transfer,
        funding_of_a_paid_through_pair=funding_of_a_paid_through_pair,
        left_out_of_reports=left_out_of_reports,
        categorised_as_income=categorised_as_income,
    )


def a_group(
    dates: list[date],
    *,
    merchant: str = NETFLIX,
    account_id: str = CHECKING,
    amounts: list[int] | None = None,
    part_of_a_transfer: bool = False,
    funding_of_a_paid_through_pair: bool = False,
    left_out_of_reports: bool = False,
    categorised_as_income: bool = False,
) -> list[RecurringRow]:
    """The transactions of one merchant on one account, one per date, in the order given."""
    paid = amounts if amounts is not None else [-1599] * len(dates)
    assert len(paid) == len(dates), "a group names one amount for each of its dates"
    return [
        a_row(
            transaction_id=f"transaction-{index}",
            account_id=account_id,
            merchant=merchant,
            posted_date=posted,
            amount_minor=amount,
            part_of_a_transfer=part_of_a_transfer,
            funding_of_a_paid_through_pair=funding_of_a_paid_through_pair,
            left_out_of_reports=left_out_of_reports,
            categorised_as_income=categorised_as_income,
        )
        for index, (posted, amount) in enumerate(zip(dates, paid, strict=True), start=1)
    ]


def cadences_of(rows: list[RecurringRow]) -> list[Cadence]:
    """The cadences detection answered with, in the order it answered them."""
    return [candidate.cadence for candidate in detect_candidates(rows)]


def only_candidate(rows: list[RecurringRow]) -> Candidate:
    """The one candidate detection answered with, or a failure naming what it answered instead."""
    found = detect_candidates(rows)
    assert len(found) == 1, f"expected one candidate, got {len(found)}"
    return found[0]


def test_BIL_S01_three_netflix_payments_on_the_fifth_are_one_monthly_candidate() -> None:
    """`BIL-S01`, `BIL-R01`, `R02`, `R04`: one merchant, one account, one cadence.

    Slice 5.2 is where the answer is stored and read back; what this slice proves is the answer,
    and the three occurrences the scenario counts are the three rows of the group.
    """
    rows = a_group([date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)])
    candidate = only_candidate(rows)
    assert candidate.cadence is Cadence.MONTHLY
    assert candidate.merchant == NETFLIX
    assert candidate.account_id == CHECKING
    assert candidate.count == 3
    assert [row.transaction_id for row in candidate.transactions] == [
        "transaction-1",
        "transaction-2",
        "transaction-3",
    ]


def test_BIL_S02_a_day_the_month_cannot_hold_keeps_its_number() -> None:
    """`BIL-S02`, `BIL-R02`, `R03`: the 31st falls on the month's last day, and the day is kept.

    January's 31st, February's 28th, March's 31st and April's 30th are one monthly candidate whose
    day is 31: the month clamps the day, and `BIL-R03`'s three days of room allow the clamp. A
    group whose day really moves is refused, which `test_BIL_R03…` below holds. Slice 5.3 is where
    these dates become occurrences; here they are what the cadence is matched by.
    """
    rows = a_group([date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)])
    candidate = only_candidate(rows)
    assert candidate.cadence is Cadence.MONTHLY
    assert candidate.day == 31
    assert candidate.count == 4


def test_BIL_S03_a_monthly_pair_is_no_candidate_until_a_third_payment_appears() -> None:
    """`BIL-S03`, `BIL-R04`: three occurrences for a monthly cadence, and two are not three."""
    pair = a_group([date(2026, 10, 5), date(2026, 11, 5)], merchant="STREAMCO")
    assert detect_candidates(pair) == []

    third = a_group([date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)], merchant="STREAMCO")
    assert cadences_of(third) == [Cadence.MONTHLY]


def test_BIL_S04_one_steady_jump_is_one_price_step_and_keeps_the_candidate() -> None:
    """`BIL-S04`, `BIL-R05`: a rise the fifth does not allow is read as one step, not a refusal.

    The fourth payment is half again as large as the three before it, so the group is not one
    level — and `BIL-R05` reads one jump from one amount to the next as a price step, so the
    candidate keeps its four rows and stays one candidate. The amount it carries is the most
    recent of them, which is what `BIL-R14` prefills a confirmed bill with (`test_BIL_R05…` below
    holds the fifth's boundary).
    """
    dates = [date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5), date(2027, 1, 5)]
    candidate = only_candidate(
        a_group(dates, merchant="ELECTRIC", amounts=[-12000, -12100, -11950, -18000])
    )
    assert candidate.cadence is Cadence.MONTHLY
    assert candidate.count == 4
    assert candidate.expected_amount_minor == -18000


def test_BIL_S05_four_amounts_that_all_differ_are_no_candidate() -> None:
    """`BIL-S05`, `BIL-R06`: a fifth of the median is the room a group's amounts may move in.

    Four payments in one month, each more than a fifth from the median of the four — and no split
    of the four into a before and an after holds within a fifth either, so there is no one step to
    read as a price change. The cadence is no cadence as well, and the refusal that `BIL-R06`
    states is the one asserted here.
    """
    rows = a_group(
        [date(2026, 10, 3), date(2026, 10, 11), date(2026, 10, 18), date(2026, 10, 25)],
        merchant="CORNER SHOP",
        amounts=[-900, -1500, -400, -2300],
    )
    assert detect_candidates(rows) == []


def test_BIL_S06_detection_answers_the_same_candidate_however_often_it_runs() -> None:
    """`BIL-S06`, `BIL-R07`: one answer per merchant, account and cadence, run or run again.

    The same candidate however often detection runs is a property of the computation first: the
    answer is a function of the rows, and the order they arrive in cannot change it. That one row
    is *stored* however often it runs is slice 5.2's, over `bill_candidates`, and `SPD-R19`'s
    repeatability is what that test asserts.
    """
    rows = a_group([date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)])
    first = detect_candidates(rows)
    assert len(first) == 1
    assert first == detect_candidates(rows)
    assert first == detect_candidates(list(reversed(rows)))


def test_BIL_S07_a_transfer_pair_and_a_pair_left_out_of_reports_are_no_candidate() -> None:
    """`BIL-S07`, `BIL-R08`: the two exclusions, held against the same pairs without the flag.

    A transfer link joins two rows (`ACC-R27`, `ACC-R28`), so the only cadences such a pair could
    ever satisfy are the two that need two occurrences — which is exactly where the exclusion
    bites: dated three months apart, an unlinked pair *is* a quarterly candidate, and the link is
    what stops it. The same contrast holds the other flag a year apart, for the annual cadence. A
    pair a month apart is no candidate either way, because a monthly one needs three occurrences
    (`BIL-R04`, `BIL-S03`).
    """
    quarterly = [date(2026, 10, 5), date(2027, 1, 5)]
    assert cadences_of(a_group(quarterly, merchant="ACME")) == [Cadence.QUARTERLY]
    linked = a_group(quarterly, merchant="ACME", part_of_a_transfer=True)
    assert detect_candidates(linked) == []

    annual = [date(2026, 10, 5), date(2027, 10, 5)]
    assert cadences_of(a_group(annual, merchant="ANNUAL FEE")) == [Cadence.ANNUAL]
    left_out = a_group(annual, merchant="ANNUAL FEE", left_out_of_reports=True)
    assert detect_candidates(left_out) == []


def test_BIL_R08_the_funding_of_a_paid_through_pair_takes_no_part_either() -> None:
    """`BIL-R08`, `ACC-R74`: the third name, held against the same group without the flag.

    A funding is the row of the account that paid for a purchase in a wallet (`ACC-R72`), and the
    money left the household once, so the row repeats nothing. The group is the transfer's own shape
    above — two rows three months apart, which is a quarterly candidate until the flag is read — and
    the purchase beside it is the control: the purchase is the other end of the *same* pair and it
    is proposed, which is what `ACC-R74` means by the purchase counting once.
    """
    quarterly = [date(2026, 10, 5), date(2027, 1, 5)]
    assert cadences_of(a_group(quarterly, merchant="PAYPAL INST XFER")) == [Cadence.QUARTERLY]
    fundings = a_group(
        quarterly,
        merchant="PAYPAL INST XFER",
        funding_of_a_paid_through_pair=True,
    )
    assert detect_candidates(fundings) == []

    purchases = a_group(quarterly, merchant="STREAMLY", account_id="account-paypal")
    assert cadences_of(purchases) == [Cadence.QUARTERLY]


def test_BIL_S08_the_same_merchant_on_two_accounts_is_one_candidate_per_account() -> None:
    """`BIL-S08`, `BIL-R01`: the account is part of the group's key, so two accounts are two
    payments.

    The scenario's rows are three per account, which is what its sentence says since 2026-12-08. It
    read "two "NETFLIX" transactions on two different accounts" until then — a `THEN` that could not
    be reached, because `BIL-R04` requires three occurrences for a monthly cadence and one row per
    account reaches no candidate at all. The wording is the amendment's
    (`docs/amendments/005-bills-s08-and-s18.md`), approved and applied to the spec on 2026-12-08.
    The assertions below are the ones this test was written with and none was changed. The read's
    own half — that a member who may read one account gets one candidate — is slice 5.6's.
    """
    months = [date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)]
    rows = a_group(months, account_id=CHECKING) + a_group(months, account_id=SAVINGS)
    candidates = detect_candidates(rows)
    assert [candidate.account_id for candidate in candidates] == [CHECKING, SAVINGS]
    assert [candidate.count for candidate in candidates] == [3, 3]
    assert [candidate.cadence for candidate in candidates] == [Cadence.MONTHLY, Cadence.MONTHLY]


def test_BIL_S09_detection_proposes_a_candidate_and_changes_nothing() -> None:
    """`BIL-S09`, `BIL-R09`: the answer is a candidate, and the rows it read come back untouched.

    This slice has no table of bills and no table of occurrences, so "no bill and no due date"
    means here that the computation holds no store to write to and that the records it was handed
    are the records it still has, which is the frozen-value comparison below. Slice 5.2 asserts
    the stored half — that the bills and occurrences tables stand empty after detection — and
    slice 5.3 that computing a due date changes no transaction.
    """
    rows = a_group([date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)])
    untouched = list(rows)
    candidate = only_candidate(rows)
    assert rows == untouched
    assert candidate.transactions == tuple(untouched)


def test_BIL_R01_a_positive_amount_never_takes_part() -> None:
    """`BIL-R01`: detection looks for expenses, so a group of income is not a candidate.

    The two groups are the same merchant, the same months and the same size, and only the sign of
    the amount differs — which is what makes the refusal the sign's and not the spacing's.
    """
    months = [date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)]
    earned = a_group(months, merchant="SALARY", amounts=[159900] * 3)
    spent = a_group(months, merchant="SALARY", amounts=[-159900] * 3)
    assert detect_candidates(earned) == []
    assert cadences_of(spent) == [Cadence.MONTHLY]


def test_BIL_R02_each_cadence_is_matched_by_the_spacing_of_its_own_dates() -> None:
    """`BIL-R02`: the five cadences, and a group that matches none of them.

    Each group is one merchant's on one account, so the cadence is read from its own dates alone:
    this is the whole of the matching rule, and the fifth group's five-day gaps are inside none of
    the five tolerances.
    """
    weekly = a_group([date(2026, 10, 5), date(2026, 10, 12), date(2026, 10, 19)], merchant="BREAD")
    fortnightly = a_group(
        [date(2026, 10, 5), date(2026, 10, 19), date(2026, 11, 2)], merchant="LAWN"
    )
    monthly = a_group([date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)], merchant="NETFLIX")
    quarterly = a_group([date(2026, 10, 5), date(2027, 1, 5)], merchant="WATER")
    annual = a_group([date(2026, 10, 5), date(2027, 10, 5)], merchant="INSURANCE")

    assert cadences_of(weekly) == [Cadence.WEEKLY]
    assert cadences_of(fortnightly) == [Cadence.FORTNIGHTLY]
    assert cadences_of(monthly) == [Cadence.MONTHLY]
    assert cadences_of(quarterly) == [Cadence.QUARTERLY]
    assert cadences_of(annual) == [Cadence.ANNUAL]

    odd = a_group([date(2026, 10, 5), date(2026, 10, 10), date(2026, 10, 15)], merchant="ODD")
    assert detect_candidates(odd) == []


def test_BIL_R03_a_day_that_really_moves_is_no_monthly_candidate() -> None:
    """`BIL-R03`: three calendar days of room, and a group inside it keeps the day it started on.

    The first group's day wanders by two days and is a candidate whose day is the 8th; the
    second's third payment is five days off the day it started on, which is outside the room and
    refuses it.
    """
    inside = a_group([date(2026, 10, 8), date(2026, 11, 6), date(2026, 12, 8)], merchant="GYM")
    assert only_candidate(inside).day == 8

    beyond = a_group([date(2026, 10, 8), date(2026, 11, 5), date(2026, 12, 3)], merchant="GYM")
    assert detect_candidates(beyond) == []


def test_BIL_R04_the_least_number_of_occurrences_differs_by_cadence() -> None:
    """`BIL-R04`: three occurrences for weekly, fortnightly and monthly, and two for the last two.

    The pair that is no candidate and the pair that is one are both two rows on a monthly
    day-within three days; the cadence is what separates them, and nothing else about the groups
    does.
    """
    monthly_pair = a_group([date(2026, 10, 5), date(2026, 11, 5)], merchant="NETFLIX")
    assert detect_candidates(monthly_pair) == []
    weekly_pair = a_group([date(2026, 10, 5), date(2026, 10, 12)], merchant="BREAD")
    assert detect_candidates(weekly_pair) == []

    quarterly_pair = a_group([date(2026, 10, 5), date(2027, 1, 5)], merchant="WATER")
    assert cadences_of(quarterly_pair) == [Cadence.QUARTERLY]


def test_BIL_R05_the_room_is_a_fifth_of_the_group_s_own_median() -> None:
    """`BIL-R05`: every amount within a fifth of the median, or one step between amounts that hold.

    The first group's amounts move by half a fifth around their median, so it is one level and a
    candidate whose amount is the most recent of the three. The second's three amounts are each
    more than a fifth from the others, so neither the whole nor any split of it is a level — and
    `BIL-R05` allows one step, so two levels is the limit, not three.
    """
    dates = [date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)]
    within = a_group(dates, merchant="ELECTRIC", amounts=[-10000, -10500, -9500])
    assert only_candidate(within).expected_amount_minor == -9500

    beyond = a_group(dates, merchant="ELECTRIC", amounts=[-10000, -16000, -26000])
    assert detect_candidates(beyond) == []


def test_BIL_R06_a_group_a_member_has_categorised_as_income_is_no_candidate() -> None:
    """`BIL-R06`: an income group is no bill, and the exclusion is the group's, not one row's.

    All three rows income-categorised is a group a member has said is income, and it is refused;
    one row of the same three carrying it is not, because what the requirement excludes is a group
    of income rather than a group that contains one — the member still confirms or dismisses what
    detection proposes (`SPD-R21`).
    """
    months = [date(2026, 10, 5), date(2026, 11, 5), date(2026, 12, 5)]
    as_income = a_group(months, merchant="VENMO", categorised_as_income=True)
    assert detect_candidates(as_income) == []

    mostly_spending = a_group(months[:1], merchant="VENMO", categorised_as_income=True) + a_group(
        months[1:], merchant="VENMO"
    )
    assert cadences_of(mostly_spending) == [Cadence.MONTHLY]
