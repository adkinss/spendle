# An amendment to `002-accounts-transactions.md`: the `WALLET` type, and one purchase paid through a wallet

**Status: drafted on 2026-12-12 for phase 22 of `PLAN.md`, and awaiting the user's approval.** Nothing in
`specs/` changes until it is approved. The drawing of it is `docs/mocks/phase-22-paid-through/`, and the
decision it carries is **D67** of `PLAN.md` section 1. It amends six child specifications besides `002`,
each only where that specification already names the transfer exclusion this change widens: `004`,
`005`, `006`, `007`, `009`, `011` and `012`.

---

## 1. The request, and the two answers behind it

D66 of 2026-12-12 named "the 'paid through' link" as phase 22 and put PayPal, Venmo and the `WALLET` type
in the phases after it. Nothing on file said what the link does. The user answered two questions on
2026-12-12:

1. **What the link is:** *one purchase seen twice.* A card or a bank account pays for a PayPal or a
   Venmo purchase, so the bank shows `PAYPAL *INST XFER` and the wallet shows the merchant. The two rows
   are one purchase. The link joins them, the wallet's row counts as the spending, and the bank's row is
   left out, so the purchase counts once. **With suggestions**: Spendle offers the likely pairs for a
   member to accept or dismiss, the way it offers transfers.
2. **Which row is the purchase:** *the row in the wallet.* The `WALLET` account type moves from phase 23
   into this phase, so the rule is a fact of the accounts rather than a member's choice for each pair.
   Only a pair with exactly one row in a wallet is suggested or linked.

## 2. Why a transfer link is not enough

A transfer (`ACC-R27`, `ACC-R28`) joins two rows of **opposite** amounts and leaves **both** out of
income and spending, because the money only moved between the household's own accounts. A purchase paid
through a wallet is two rows of the **same** amount, and one of them is real spending. A transfer link
over them would leave the purchase out of every figure, so the household would spend $25 at Coffee Co and
every report would say it spent nothing. The new link counts one side and leaves out the other.

**The two kinds of pair never meet.** A transfer pair has opposite amounts and a paid-through pair has
equal amounts, so no pair is ever offered both ways. When a wallet's own file shows the money coming in
from the bank as a row of its own, that row and the bank's row are an ordinary transfer, and they are
offered as one.

## 3. The behaviour

**The type.** An account may be of type `WALLET`: an account at a payment service, such as PayPal or
Venmo, that holds a balance and pays for purchases. A negative balance of a wallet is not money owed,
the same as a checking account.

**The link.** A paid-through link joins two transactions of the household:

- the **purchase**: the row in an account of type `WALLET`, which names the merchant;
- the **funding**: the row in an account of any other type, which paid for it.

The two rows have the same amount with the same sign, so a refund pair links the same way as a
purchase. The two accounts are different, and exactly one of them is a wallet. A transaction is an end
of one link at most, of either kind, so a row that is part of a transfer takes no paid-through link and
the opposite.

**What counts.** The purchase counts as ordinary spending or income, with its own category. The funding
is left out of every income and spending figure, and of every reading that leaves a transfer out today:
the category totals, bill detection, the forecast's actual figures and the insight rules. Both rows stay
in their accounts' lists and balances, because the money did leave the bank and did reach the merchant.

**Suggestions.** Spendle suggests a pair when the two rows meet the link's rules and their dates are
within 3 days of each other, the same window as a transfer. A member links or dismisses one pair, or
several at once. A dismissal is stored and the pair is not offered again. The suggestions are read a
page at a time, in the same five sizes as the transfer suggestions, and a Viewer reads them and answers
none. Spendle never links a pair on its own.

**Removal.** Unlinking asks first, is recorded in the audit trail, and returns the funding to ordinary
spending or income. A row that is an end of a link is not deleted until the link is removed, and an
account that holds a link is not archived or deleted, as with a transfer.

**Where a member meets it.** The review of suggestions at `/accounts/review` holds a second table under
the transfers, and the Accounts item's count and the guide's step 5 count both kinds of pair. The
transaction list marks the two ends of a link and offers *Open pair* and *Unlink* on each, as it does
for a transfer. The account form offers *Wallet* among the types.

**What this phase does not do.** It reads no service: a wallet's rows arrive by hand or through the CSV,
OFX and QFX imports of today, until phases 23 (PayPal) and 24 (Venmo). It models one funding row for one
purchase, so a purchase paid partly from the wallet's balance and partly by a card is not linked. A
purchase paid wholly from the wallet's balance has no funding row and needs no link. And there is no
screen that picks two rows by hand: a link is made from a suggestion, or through the API, as a transfer
is today.

---

## 4. The requirements, as they would read in the specs

### 4.1 `specs/002-accounts-transactions.md`

**Restated**

```diff
- - **ACC-R02** An account's type SHALL be one of `CHECKING`, `SAVINGS`, `CREDIT_CARD`, `CASH`, `LOAN`
-   or `OTHER`. For `CREDIT_CARD` and `LOAN`, a negative balance means money owed (`SPD-R03`).
+ - **ACC-R02** An account's type SHALL be one of `CHECKING`, `SAVINGS`, `CREDIT_CARD`, `CASH`, `LOAN`,
+   `WALLET` or `OTHER`. For `CREDIT_CARD` and `LOAN`, a negative balance means money owed (`SPD-R03`).
+   A `WALLET` is an account at a payment service that holds a balance and pays for purchases, and it is
+   the purchase side of a paid-through link (`ACC-R72`).

- - **ACC-R08** An account SHALL NOT be deleted or archived while it holds a transfer link (`ACC-R27`);
-   the refusal SHALL name the count of links that block it.
+ - **ACC-R08** An account SHALL NOT be deleted or archived while it holds a transfer link (`ACC-R27`) or
+   a paid-through link (`ACC-R72`); the refusal SHALL name the count of links that block it, both kinds
+   counted together.
```

`ACC-R71` gains one clause, so the act that removes the new link asks first, like the transfer's:

```diff
-   first and SHALL name the member; and unlinking a transfer SHALL ask first and SHALL name the act
-   (`ACC-R27`). A cancelled confirmation SHALL send nothing.
+   first and SHALL name the member; and unlinking a transfer or a paid-through pair SHALL ask first and
+   SHALL name the act (`ACC-R27`, `ACC-R75`). A cancelled confirmation SHALL send nothing.
```

**Added, in a new §3.5a *Purchases paid through a wallet***

- **ACC-R72** Two transactions of the household SHALL be linkable as **one purchase paid through a
  wallet** when the two are in different accounts, exactly one of the two accounts is of type `WALLET`,
  and the two amounts are equal, sign included. The row in the `WALLET` account is the **purchase** and
  the other row is the **funding**. A pair that does not meet all three conditions SHALL be refused, and
  the refusal SHALL name the condition it fails.
- **ACC-R73** A transaction SHALL be an end of one link at most, whether a transfer (`ACC-R27`) or a
  paid-through link (`ACC-R72`). A request that would make a row an end of a second link of either kind
  SHALL be refused, and the existing link SHALL be unchanged.
- **ACC-R74** The funding of a paid-through link SHALL be excluded from income and spending totals and
  from every reading that excludes a transfer (`ACC-R28`), and SHALL still appear in its account's list
  and balance. The purchase SHALL count as ordinary income or spending, with its own category, so the
  purchase is counted once.
- **ACC-R75** Removing a paid-through link SHALL return the funding to ordinary income or spending and
  SHALL be recorded in the audit trail (`SPD-R28`). A transaction that is an end of a paid-through link
  SHALL NOT be deleted until the link is removed, as with a transfer.
- **ACC-R76** The system SHALL suggest a paid-through link when two transactions meet `ACC-R72` and
  their dates are within 3 days of each other. A suggestion SHALL be accepted or dismissed by a member —
  one pair at a time, or several chosen at once — and SHALL never be linked on its own. A dismissed pair
  SHALL NOT be offered again. A row that is an end of a link of either kind, and a row whose delete is in
  force, SHALL NOT be offered.
- **ACC-R77** The paid-through suggestions SHALL be read and answered as `ACC-R57` and `ACC-R58` say of
  the transfer suggestions: page by page in a stable order with the most recent pair first, at a page
  size of 10, 20, 50, 100 or 500 and 20 when none is named, with the total over the whole scope of
  accounts the viewer may read; several pairs answered at once, each pair's act its own and recorded as
  its own, a refused pair named with its refusal without stopping the others; and a `VIEWER` SHALL
  answer none (`ACC-R13`).

**Added scenarios, in §4.5**

- **ACC-S75** *(R02)* GIVEN a member, WHEN they create a manual account of type `WALLET` named "PayPal"
  with a 0 opening balance, THEN the account exists with that type, and WHEN its balance is −1500, THEN
  the balance is not read as money owed.
- **ACC-S76** *(R72, R74)* GIVEN a purchase of −2500 "Coffee Co" in the wallet "PayPal" and a funding of
  −2500 "PAYPAL *INST XFER" in "Everyday Checking", WHEN the two are linked, THEN both still appear in
  their account lists and balances, the month's spending holds −2500 once, and that −2500 is the
  purchase, in its own category.
- **ACC-S77** *(R72)* GIVEN two rows of −2500 in "Everyday Checking" and "Rewards Card", neither a
  wallet, WHEN they are linked as paid through, THEN the request is refused naming the wallet condition;
  and GIVEN a row of −2500 in "PayPal" and a row of +2500 in "Everyday Checking", WHEN they are linked as
  paid through, THEN the request is refused naming the amount condition; and in both cases nothing is
  stored.
- **ACC-S78** *(R73)* GIVEN a row of "Everyday Checking" already linked as a transfer, WHEN it is linked
  as the funding of a paid-through pair, THEN the request is refused and the transfer is unchanged; and
  GIVEN a row already the funding of a paid-through pair, WHEN it is linked as a transfer, THEN that is
  refused too.
- **ACC-S79** *(R75, R71)* GIVEN a linked paid-through pair, WHEN *Unlink* is pressed on either row,
  THEN a confirmation names the act and nothing is sent, WHEN the confirmation is cancelled, THEN the
  link is unchanged, and WHEN it is confirmed, THEN the funding counts as spending again and the audit
  trail holds one record of the removal.
- **ACC-S80** *(R75, R08)* GIVEN a linked paid-through pair, WHEN the funding is deleted, THEN the
  request is refused and the row is unchanged, and WHEN the wallet account is archived, THEN the request
  is refused naming 1 link.
- **ACC-S81** *(R76)* GIVEN a purchase of −4299 in "PayPal" on 2026-11-04 and a funding of −4299 in
  "Rewards Card" on 2026-11-02, WHEN the paid-through suggestions are read, THEN one suggestion names
  the pair with the purchase and the funding each said, and until a member accepts it neither row is
  linked; and GIVEN the same pair five days apart, THEN no suggestion is offered.
- **ACC-S82** *(R77, R76, R13)* GIVEN three suggested paid-through pairs, one of which has a row a member
  has just linked as a transfer, WHEN the three are linked at once, THEN the two still-linkable pairs are
  linked, the refused pair is named with its refusal, and no other transaction changes; and WHEN a member
  dismisses a fourth pair, THEN it is not offered on the next read and the dismissal is recorded as its
  own act; and WHEN a `VIEWER` answers any pair, THEN it is refused and nothing is stored.


### 4.2 The readings that leave a transfer out, in `004`, `005`, `006` and `007`

Each of these four already names the transfer exclusion. Each is restated to name the funding of a
paid-through link beside it, and gains one scenario. The code reads them in two places (section 6), and
a test of `ACC-R74` alone would not prove that each reading follows it.

```diff
- - **CAT-R30** A category's monthly spending SHALL exclude the parts of a transfer (`ACC-R28`) and
-   every transaction marked "leave out of reports" (`ACC-R23`), and SHALL be computed in the
+ - **CAT-R30** A category's monthly spending SHALL exclude the parts of a transfer (`ACC-R28`), the
+   funding of a paid-through link (`ACC-R74`) and every transaction marked "leave out of reports"
+   (`ACC-R23`), and SHALL be computed in the
    household's time zone (`SPD-R06`).

- - **BIL-R08** A transaction that is part of a transfer (`ACC-R28`) or is marked "leave out of reports"
-   (`ACC-R23`) SHALL NOT take part in detection.
+ - **BIL-R08** A transaction that is part of a transfer (`ACC-R28`), is the funding of a paid-through
+   link (`ACC-R74`) or is marked "leave out of reports" (`ACC-R23`) SHALL NOT take part in detection.

- - **FCT-R07** An actual figure SHALL exclude transfers and transactions marked "leave out of reports",
-   because the category totals already do (`CAT-R30`).
+ - **FCT-R07** An actual figure SHALL exclude transfers, the funding of a paid-through link (`ACC-R74`)
+   and transactions marked "leave out of reports", because the category totals already do (`CAT-R30`).

- - **INS-R21** A rule SHALL NOT raise an insight about a transaction marked "leave out of reports", a
-   transfer, a skipped occurrence or a paused bill (`ACC-R23`, `ACC-R28`, `BIL-R21`, `BIL-R31`).
+ - **INS-R21** A rule SHALL NOT raise an insight about a transaction marked "leave out of reports", a
+   transfer, the funding of a paid-through link, a skipped occurrence or a paused bill (`ACC-R23`,
+   `ACC-R28`, `ACC-R74`, `BIL-R21`, `BIL-R31`).
```

- **CAT-S42** *(R30)* GIVEN a purchase of −2500 in "PayPal" categorized Dining and its funding of −2500
  in "Everyday Checking" categorized Shopping, linked as paid through, WHEN the month's spending is
  read, THEN Dining holds −2500, Shopping holds nothing from the funding, and the month's spending holds
  the −2500 once.
- **BIL-S40** *(R08)* GIVEN three monthly fundings of −1599 "PAYPAL *INST XFER" in "Everyday Checking",
  each linked as paid through to a monthly purchase of −1599 "Streamly" in "PayPal", WHEN detection
  runs, THEN the purchases are a candidate and the fundings are not.
- **FCT-S39** *(R07)* GIVEN a purchase and its funding linked as paid through inside the current month,
  WHEN the forecast's actual figure is read, THEN it holds the purchase once and not the funding.
- **INS-S40** *(R21)* GIVEN a household whose Shopping spending this month is made of fundings linked
  as paid through, WHEN the rules run, THEN no rule raises a finding about those fundings.


### 4.3 The export, in `009`

```diff
- - **OPS-R27** ... as a ZIP of CSV files: accounts, balance snapshots, transactions, splits, transfer
-   links, categories, rules, tags, the tags a transaction carries, bills, occurrences and price history.
+ - **OPS-R27** ... as a ZIP of CSV files: accounts, balance snapshots, transactions, splits, transfer
+   links, paid-through links, categories, rules, tags, the tags a transaction carries, bills, occurrences
+   and price history. *(Amended on 2026-12-12 by
+   `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`: the paid-through links are
+   the sixth file, and a member's export holds thirteen files.)*
```

`OPS-S21` is restated to name the thirteen files in the same order. It gains no new scenario: the file is
one more name in a list the scenario already checks. `OPS-R28`'s scope rule covers it as it covers the
transfer links, so a link is exported only when the member may read both of its rows.

**The dismissed pairs are not exported**, exactly as the transfer dismissals are not today. Both are a
member's answers about a suggestion rather than data the household entered (`SPD-R20`), and a backup
(`OPS-R17`) holds them.

### 4.4 The review and the guide, in `011` and `012`

```diff
- - **NAV-R06** The **To review** item of the Accounts area SHALL carry the number of suggested pairs the
-   viewer may be offered, drawn as a figure ...
+ - **NAV-R06** The **To review** item of the Accounts area SHALL carry the number of suggested pairs the
+   viewer may be offered, transfers (`ACC-R30`) and paid-through pairs (`ACC-R76`) counted together,
+   drawn as a figure ...

- - **NAV-R08** The review of the pairs `ACC-R30` proposes SHALL be the second item of the Accounts area
-   and SHALL NOT be drawn on the Transactions screen. Everything the table does ...
+ - **NAV-R08** The review of the pairs `ACC-R30` and `ACC-R76` propose SHALL be the second item of the
+   Accounts area and SHALL NOT be drawn on the Transactions screen. It SHALL hold two tables, the
+   transfers first and the paid-through pairs under them, each titled with its own count, and each
+   paged and answered on its own (`ACC-R57`, `ACC-R77`). Everything the transfers' table does ...
```

`NAV-R07`'s title **Transfers to review** is kept: a paid-through pair moves money between two accounts
of the household too, and the subtitle says that the page holds both kinds. **If the review wants a
title that names both**, this is the one line to change, with `NAV-S05`.

In `GST-R01`, step 5 is restated: its words become **Link the pairs between your accounts**, and it is
done when no suggested pair of either kind is left to answer (`ACC-R30`, `ACC-R76`). `GST-S01`'s
"step 5 reads **To do** with 214 named" holds as written, because that household has no wallet.

- **NAV-S14** *(R06, R08)* GIVEN 214 suggested transfers and 3 suggested paid-through pairs the viewer
  may be offered, WHEN the Accounts area is drawn, THEN the **To review** item reads 217, and the review
  page holds the transfers' table titled with 214 and the paid-through table titled with 3.
- **GST-S14** *(R01)* GIVEN a household with no suggested transfer and 3 suggested paid-through pairs,
  WHEN the guide is opened, THEN step 5 reads **To do** with 3 named, and WHEN the 3 are answered, THEN
  it reads **Done**.


---

## 5. The choices this draft makes, each one the review may move

1. **The window is 3 days**, the transfer's own (`ACC-R30`). A wallet often records a purchase on the day
   it is made and the bank a day or two later, and 3 days covers that without offering pairs from
   different weeks.
2. **One page, two tables.** Both kinds of pair are judged on `/accounts/review`, transfers first, and the
   Accounts item and the guide's step 5 each carry one count of both. A second item would put two counts
   beside one area for one kind of work.
3. **The funding still waits for a category.** A row that is part of a transfer waits in *Transactions to
   review* today (`CAT-R24` names no exclusion), and this draft keeps the funding the same, so the queue
   reads the same way for both links. **If the review wants a linked funding out of the queue**, it is one
   clause of `CAT-R24` and one more scenario.
4. **The words on a row.** The purchase reads *Paid with Everyday Checking*, the funding reads *Paid
   through PayPal*, and each carries the pill **Paid through**. The drawing shows them in place.
5. **A row's two acts are icons that carry their words** (`SPD-R37`): the chain link is *Link as a
   transfer* or *Link as paid through*, the cross is *Dismiss*. **This is not a new choice** — the
   amendment of 2026-12-07 (`docs/amendments/000-vision-an-icon-carries-its-words.md`) asked for it in the
   user's own words — but it **changes the transfers' table as phase 13 drew it**, which drew those two
   acts as text presses. The bar over the table keeps its text presses (*Link 2*, *Dismiss 2*), because
   `SPD-R37` keeps the words of a control whose label carries a count. The drawing is
   `docs/mocks/phase-22-paid-through/review.html`.

---

## 6. What the change touches, and the tests that move with it

**Specs.** `002` (`ACC-R02`, `ACC-R08` and `ACC-R71` restated; `ACC-R72` to `ACC-R77` and `ACC-S75` to
`ACC-S82` added), `004` (`CAT-R30`, `CAT-S42`), `005` (`BIL-R08`, `BIL-S40`), `006` (`FCT-R07`,
`FCT-S39`), `007` (`INS-R21`, `INS-S40`), `009` (`OPS-R27` and `OPS-S21` restated), `011` (`NAV-R06` and
`NAV-R08` restated, `NAV-S14`) and `012` (`GST-R01` step 5, `GST-S14`). The scenario total that
`backend/tests/unit/test_scripts.py` pins moves from 485 to 499: `ACC` from 74 to 82, and `CAT`, `BIL`,
`FCT`, `INS`, `NAV` and `GST` by one each. The vision (`000`) does not move: a wallet is an *account* in
its own words, and this phase makes no request to anyone.

**Backend.** Migration `0028` adds `WALLET` to the accounts' type check and two tables,
`paid_through_links` and `paid_through_dismissals`, shaped like the transfer's two. One deferred
constraint trigger holds `ACC-R73` over both link tables, because a unique index cannot reach across
two tables. The two places the code leaves a transfer out today are the ones that leave the funding out
too: `counted_in_figures` (`accounts/domain/reporting.py`), which the month figures, the category totals
and the insight rules read, and `part_of_a_transfer` (`shared/domain/recurrence.py`), which bill
detection and the forecast's schedule read. The routes are new, under `/api/paid-through`, in the shape
of `/api/transfers`: link, the bulk answer, the suggestions, their dismissal and the unlink.

**Tests that move, named now because each is an existing test being edited** (`.clinerules` section 4,
an approved change to the spec):

- `backend/tests/unit/accounts/test_accounts.py::test_ACC_R02_the_six_types_and_the_two_whose_negative_balance_is_owed`
  asserts that `parse_account_type("WALLET")` is refused. After, `WALLET` is the seventh type and the
  refused word is another one that is not a type.
- `backend/tests/integration/accounts/test_schema.py`, the `ACC-R02` test, stores six types and refuses
  `WALLET` among three words. After, it stores seven and refuses the other two.
- `backend/tests/integration/operations/test_the_export.py::test_OPS_S21_a_members_export_is_one_zip_of_twelve_csv_files`
  and `backend/tests/unit/test_exporting.py::test_OPS_R27_the_twelve_files_are_the_ones_the_requirement_names`
  name twelve files. After, thirteen, with `paid_through_links.csv` sixth.
- `backend/tests/integration/accounts/test_account_acts.py::test_ACC_S08_a_transfer_link_refuses_both_acts_and_names_the_count`
  keeps its assertions: the count it names is still that account's links, and it holds no wallet.
- The table registries the suites truncate and read (`TABLES` in `test_schema.py`, `ACCOUNTS_TABLES` in
  `test_migration.py`, and the three in `tests/integration/identity/`) gain the two new tables, because a
  table they do not name is a table a test leaves dirty.
- `frontend/src/features/getting-started/Guide.test.tsx` names step 5 by its words, **Link transfers
  between your accounts**. After, the restated words.
- `frontend/src/features/accounts/AccountsReviewScreen.test.tsx` and `AccountsArea.test.tsx` mount the
  review and its item with one read of the transfer suggestions. After, they answer the second read too,
  and every one of their assertions about the transfers' table is kept.

**Not in this change, and named so it is not discovered later:** a screen that links two rows chosen by
hand, a purchase with more than one funding row, a wallet's own sync or statement import (phases 23 and
24), and any change to the vision's data egress rule (phase 23).

---

## 7. The slices this lands in, once approved

22.1 this amendment applied to the eight specs, and the scenario pins moved; 22.2 the backend's domain and
schema; 22.3 its acts and routes, the refusals, the audit records and the export file; 22.4 the readings
that leave the funding out; 22.5 the frontend's `WALLET`, the rows' marks and the unlink's confirmation;
22.6 the second table on the review, the item's count and the guide's step 5; 22.7 the runbook where it
needs it, and the whole gate. Each slice is a RED run of its own tests and then the least code that
passes them.

