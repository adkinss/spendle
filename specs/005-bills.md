# Child Specification 005: Bills & Subscriptions

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `BIL`
- **Status:** draft for the user's approval, 2026-11-28.
- **Owns:** finding recurring payments among transactions, confirming or dismissing them as bills and
  subscriptions, adding one by hand, working out their due dates, matching payments to those dates,
  the states a due date can be in, and the price history a change creates.

---

## 1. Scope

This specification covers committed payments: findings that repeat, the record a member confirms, the
dates they fall due, and which transaction paid which date. It does not cover the transactions
themselves (002), categories (004), the forecast that reads these (006), the insights that a price
change feeds (007), or the dashboard's composition (008).

**Out of scope:** paying a bill, cancelling a subscription, contacting a provider, statements and
invoices, and loyalty-point or credit balances.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Candidate** — a group of two or more transactions that look like one repeating payment, before a
  member has confirmed it. A candidate is a proposal and has no due dates yet.
- **Occurrence** — one expected date of a confirmed bill, with an expected amount, its own status and
  an optional transaction that paid it.
- **Window** — how far either side of an occurrence's date a transaction may pay it, set per cadence.

---

## 3. Requirements

### 3.1 Detecting a repeating payment

- **BIL-R01** Spendle SHALL look for candidates among transactions whose amount is negative, grouped
  by the normalized merchant of `ACC-R24` and by account, and a candidate's transactions SHALL all be
  of one account.
- **BIL-R02** A group SHALL be a candidate of a cadence when its gaps match that cadence: weekly
  (7 days, within 1), fortnightly (14, within 2), monthly (the same day of the month, within 3
  calendar days), quarterly (3 months, within 5), or annual (12 months, within 7).
- **BIL-R03** A monthly candidate SHALL keep its day of the month, and a group whose day moves by more
  than 3 days in either direction SHALL NOT be a monthly candidate.
- **BIL-R04** A candidate SHALL require 3 occurrences for weekly, fortnightly and monthly, and 2 for
  quarterly and annual.
- **BIL-R05** Every amount in a candidate SHALL be within 20 per cent of the group's median absolute
  amount, except that one steady jump from one amount to another SHALL be read as one price step and
  SHALL NOT be excluded.
- **BIL-R06** A group whose amounts are each different by more than 20 per cent SHALL NOT become a
  candidate, and a group of transactions that a member has explicitly categorized as one of the
  `INCOME` categories SHALL NOT become one either.
- **BIL-R07** Detection SHALL be a repeatable computation over stored transactions and SHALL create
  exactly one candidate per merchant, account and cadence, however often it runs (`SPD-R19`).
- **BIL-R08** A transaction that is part of a transfer (`ACC-R28`), is the funding of a paid-through
  link (`ACC-R74`) or is marked "leave out of reports" (`ACC-R23`) SHALL NOT take part in detection.
  *(Amended on 2026-12-12 by `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **BIL-R09** Detection SHALL NOT create a bill, a due date or a change to any transaction. It SHALL
  only propose candidates for a member to act on (`SPD-R21`).

### 3.2 Confirming, dismissing and adding a bill

- **BIL-R10** A bill SHALL have: an id, the household id, a description, a kind (`BILL` |
  `SUBSCRIPTION`), an expected amount in minor units, a cadence, a first due date, an optional
  account, an optional category, a match text, an amount tolerance, a state (`CONFIRMED` | `PAUSED` |
  `DISMISSED`), and the candidate it came from when it came from one (`SPD-R05`).
- **BIL-R11** A member SHALL confirm a candidate, which creates a bill and works out its due dates
  (`BIL-R16`), or dismiss it, which records the dismissal against that merchant, account and cadence.
- **BIL-R12** A dismissed candidate SHALL NOT be proposed again for 6 months, and a member SHALL be
  able to restore it by hand at any time.
- **BIL-R13** A member SHALL be able to add a bill by hand, including a one-off, which carries no
  cadence and exactly one due date.
- **BIL-R14** A bill confirmed from a candidate SHALL prefill its description from the merchant, its
  expected amount from the group's most recent amount, its cadence from the candidate and its account
  from the group, and every one of those SHALL be editable.
- **BIL-R15** A `VIEWER` SHALL read bills and SHALL NOT confirm, dismiss, add or change one
  (`IDN-R12`).

### 3.3 Due dates

- **BIL-R16** A confirmed bill SHALL work out its occurrences from its first due date forward for 12
  months, and SHALL mark the ones already past.
- **BIL-R17** A monthly bill whose day is later than the last day of a month SHALL fall due on that
  month's last day, and a bill dated the 31st SHALL therefore fall on 30 April and 28 February, or 29
  in a leap year.
- **BIL-R18** The window in which a transaction may pay an occurrence SHALL be 7 days before and 7
  days after its date for monthly, quarterly and annual bills, and 2 days for weekly and fortnightly
  ones.
- **BIL-R19** A member SHALL be able to change a bill's cadence, its expected amount, its account, its
  category, its next due date and its kind, and its occurrences SHALL be recomputed from that change.
- **BIL-R20** Changing a bill's next due date SHALL keep the occurrences that are already paid and
  SHALL recompute only the ones that are not.
- **BIL-R21** A bill SHALL be pausable, which stops it being counted as committed by the forecast
  (`006`) while keeping its history, and SHALL be resumable.

### 3.4 Matching a payment to a due date

- **BIL-R22** A transaction SHALL pay an occurrence of a bill when they are of the same account, the
  transaction's amount is within the bill's amount tolerance of the occurrence's expected amount, the
  transaction's merchant or description matches the bill's match text, the transaction's date is
  inside the occurrence's window, the occurrence is not yet paid, and the transaction is not marked
  "leave out of reports" (`ACC-R23`). An amount outside the tolerance SHALL NEVER pay an occurrence
  on its own; a member may link it by hand (`BIL-R26`) or accept it as a price change (`BIL-R34`).
- **BIL-R23** The amount tolerance SHALL default to 10 per cent of the occurrence's expected amount,
  and a bill SHALL be able to be set to require an exact match.
- **BIL-R24** When two occurrences of one bill could both be paid by the same transaction, the nearer
  occurrence SHALL be paid and the other SHALL stay open, and when two transactions could pay one
  occurrence the earlier one SHALL pay it, so a match is always one-to-one (`SPD-R21`).
- **BIL-R25** Matching SHALL run when a transaction is created, at a sync or an import, and when a
  bill's due dates are recomputed (`BIL-R16`, `BIL-R19`).
- **BIL-R26** A member SHALL be able to link a transaction to an occurrence, or unlink a paid one, by
  hand. An unlink SHALL leave both the transaction and the occurrence unchanged in every other way,
  and SHALL be recorded in the audit trail (`IDN-R51`).
- **BIL-R27** A transaction that a member has explicitly unmatched SHALL NOT be matched to that bill
  again.
- **BIL-R28** Matching SHALL NEVER change a transaction's category, payee, note or amount, and SHALL
  NEVER delete a bill or an occurrence (`SPD-R18`).

### 3.5 The state of an occurrence and of a bill

- **BIL-R29** An occurrence's state SHALL be `UPCOMING`, `DUE_SOON`, `PAID`, `OVERDUE` or `SKIPPED`,
  and it SHALL be derived: `DUE_SOON` when it is within 7 days ahead, `OVERDUE` when it is past, its
  window has closed and it was not paid or skipped, and `PAID` when a transaction pays it.
- **BIL-R30** A member SHALL be able to mark an occurrence `SKIPPED`, and a skipped occurrence SHALL
  NOT count as committed by the forecast (`006`).
- **BIL-R31** Every state SHALL be shown as text and not by color alone, and the due-soon text SHALL
  name the days remaining (`SPD-R34`, `SPD-R24`).
- **BIL-R32** An occurrence whose bill is `PAUSED` SHALL be shown as paused and SHALL NOT be
  `OVERDUE`.
- **BIL-R33** The upcoming list SHALL cover the next 30 days ordered by date, and SHALL name, for each
  entry, the bill, its amount, its date, its state and its account (`SPD-R24`).

### 3.6 Price history and visibility

- **BIL-R34** A price change SHALL be recorded in a bill's price history only when an amount outside
  the bill's tolerance is tied to that bill: either a member links such a transaction to an
  occurrence by hand (`BIL-R26`), or a member accepts a suggested match that the tolerance refused.
  The entry SHALL hold the old amount, the new amount, the date and the transaction, and Spendle
  SHALL NOT change the expected amount on its own (`SPD-R18`).
- **BIL-R35** A member SHALL be able to accept an amount from the price history as the bill's new
  expected amount, which SHALL be recorded and SHALL change the expected amount of occurrences that
  are not yet paid.
- **BIL-R36** A bill whose account is `PRIVATE` SHALL be readable only by members who may read that
  account (`ACC-R09`, `ACC-R12`), and every bill list, count and total SHALL be scoped that way.
- **BIL-R37** A bill on a shared account SHALL be readable by every member, and a `VIEWER` SHALL read
  it and change nothing (`BIL-R15`).
- **BIL-R38** Every act on a bill — confirm, dismiss, restore, add, change, pause, resume, link,
  unlink, accept a price — SHALL be recorded in the audit trail with the acting member
  (`IDN-R51`).
- **BIL-R39** Unlinking a payment from a bill and dismissing a candidate SHALL each ask before they are
  sent: each SHALL name what would go, and the dismissal's confirmation SHALL say that the candidate can
  be restored by hand (`BIL-R12`). A cancelled confirmation SHALL send nothing. *(Added on 2026-12-12 by
  `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*


---

## 4. Acceptance Scenarios

### 4.1 Detecting a repeating payment

- **BIL-S01** *(R01, R02, R04)* GIVEN three "NETFLIX" transactions of -1599 on one account dated the
  5th of October, November and December, WHEN detection runs, THEN one monthly candidate exists for
  that merchant and account with 3 occurrences.
- **BIL-S02** *(R02, R03)* GIVEN four "GYM" transactions dated the 31st of January, the 28th of
  February, the 31st of March and the 30th of April, WHEN detection runs, THEN they are one monthly
  candidate whose day is the 31st.
- **BIL-S03** *(R04)* GIVEN two monthly "STREAMCO" transactions, WHEN detection runs, THEN no monthly
  candidate exists, and GIVEN a third appears, THEN one does.
- **BIL-S04** *(R05)* GIVEN three "ELECTRIC" payments of -12000, -12100 and -11950, WHEN detection
  runs, THEN they are one monthly candidate; GIVEN a fourth of -18000, THEN that jump is read as one
  price step and the candidate is unchanged in count.
- **BIL-S05** *(R06)* GIVEN four "CORNER SHOP" transactions of -900, -1500, -400 and -2300 in one
  month, WHEN detection runs, THEN no candidate exists.
- **BIL-S06** *(R07)* GIVEN three "NETFLIX" transactions, WHEN detection runs three times, THEN the
  same single candidate exists each time.
- **BIL-S07** *(R08)* GIVEN a monthly pair that is also a transfer pair and a monthly pair marked
  "leave out of reports", WHEN detection runs, THEN neither becomes a candidate.
- **BIL-S08** *(R01, R02)* GIVEN three "NETFLIX" transactions dated the same three months on each of
  two accounts, WHEN detection runs, THEN two candidates exist, one per account, each of three
  occurrences and naming its own account.
- **BIL-S09** *(R09)* GIVEN three "NETFLIX" transactions, WHEN detection runs, THEN one candidate
  exists and no bill, no due date and no transaction has changed.
- **BIL-S40** *(R08)* GIVEN three monthly fundings of −1599 "PAYPAL *INST XFER" in "Everyday Checking",
  each linked as paid through to a monthly purchase of −1599 "Streamly" in "PayPal", WHEN detection
  runs, THEN the purchases are a candidate and the fundings are not. *(Added on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*

### 4.2 Confirming, dismissing and adding

- **BIL-S10** *(R11, R14, R16)* GIVEN the monthly candidate of `BIL-S01`, WHEN a Member confirms it,
  THEN one bill exists with the merchant's description, -1599, the monthly cadence and the account,
  and its occurrences are computed 12 months ahead.
- **BIL-S11** *(R12)* GIVEN a dismissed candidate for "NETFLIX" on one account and cadence, WHEN
  detection runs again within 6 months, THEN it is not proposed, and WHEN a Member restores it by
  hand, THEN it is proposed again.
- **BIL-S12** *(R13)* GIVEN a Member, WHEN they add a one-off bill, THEN it exists with one due date
  and no cadence.
- **BIL-S13** *(R15)* GIVEN a `VIEWER`, WHEN they read the bill list, THEN it is returned; WHEN they
  confirm, dismiss, add or change a bill, THEN each attempt is refused by role.
- **BIL-S14** *(R10, R19)* GIVEN a confirmed bill, WHEN a Member changes its cadence from monthly to
  quarterly and its expected amount, THEN both change and its occurrences are recomputed.

### 4.3 Due dates

- **BIL-S15** *(R17)* GIVEN a monthly bill whose day is the 31st, WHEN its occurrences are read, THEN
  the occurrence in February is the 28th, in a leap year the 29th, and in April the 30th.
- **BIL-S16** *(R18)* GIVEN a monthly bill and a weekly bill, WHEN a transaction of each falls 6 days
  early, THEN the monthly one pays and the weekly one does not.
- **BIL-S17** *(R20)* GIVEN a bill with one paid occurrence and three open ones, WHEN its next due
  date is moved, THEN the paid occurrence is unchanged and the three open ones are recomputed.
- **BIL-S18** *(R21)* GIVEN a confirmed bill, WHEN it is paused, THEN its occurrences are still
  readable in its history and it is no longer counted as committed; WHEN it is resumed, THEN it is
  counted again.

### 4.4 Matching a payment to a due date

- **BIL-S19** *(R22, R23)* GIVEN a monthly bill of -1599 on one account due on the 5th, WHEN a
  matching transaction of -1600 arrives on the 6th, THEN the occurrence is paid; WHEN one of -1800
  arrives, THEN it is not, because it is outside the 10 per cent tolerance.
- **BIL-S20** *(R22)* GIVEN the bill of `BIL-S19`, WHEN a matching transaction arrives on another
  account, THEN no occurrence is paid; WHEN an exact-match bill receives -1600 for an expected -1599,
  THEN it is not paid.
- **BIL-S21** *(R24)* GIVEN a bill with two open occurrences and one matching transaction, WHEN the
  match runs, THEN the nearer occurrence is paid and the other stays open.
- **BIL-S22** *(R22)* GIVEN a bill whose transaction is marked "leave out of reports", WHEN matching
  runs, THEN no occurrence is paid.
- **BIL-S23** *(R25)* GIVEN a new transaction, an import and a sync, WHEN each stores a matching
  transaction, THEN matching runs for each and the occurrence becomes paid.
- **BIL-S24** *(R26)* GIVEN a paid occurrence, WHEN a Member unlinks its transaction by hand, THEN
  the occurrence is open again, the transaction is unchanged, and one audit record names the act.
- **BIL-S25** *(R27)* GIVEN a transaction a Member explicitly unmatched from a bill, WHEN matching
  runs again, THEN it is not matched to that bill.
- **BIL-S26** *(R28)* GIVEN a paid occurrence, WHEN the match runs, THEN the transaction's category,
  payee, note and amount are exactly as they were.

### 4.5 The state of an occurrence and of a bill

- **BIL-S27** *(R29)* GIVEN a bill due in 3 days and one due in 20, WHEN its occurrences are read,
  THEN the first is `DUE_SOON` and the second `UPCOMING`.
- **BIL-S28** *(R29)* GIVEN an occurrence whose window has closed with no matching transaction, WHEN
  it is read, THEN it is `OVERDUE`; WHEN a matching transaction arrives inside the window, THEN it is
  `PAID`.
- **BIL-S29** *(R30)* GIVEN an occurrence marked `SKIPPED`, WHEN its bill is read, THEN it is skipped
  and its amount is not counted as committed.
- **BIL-S30** *(R32)* GIVEN a `PAUSED` bill with a past occurrence, WHEN it is read, THEN the
  occurrence is shown as paused and not `OVERDUE`.
- **BIL-S31** *(R33)* GIVEN bills due within 30 days and one due in 45, WHEN the upcoming list is
  read, THEN it holds the bills due within 30 days in date order with the bill, amount, date, state
  and account, and the 45-day one is absent.
- **BIL-S32** *(R31)* GIVEN occurrences in each of the five states, WHEN the list is rendered, THEN
  each state is readable as text, the due-soon one names the days remaining, and the states differ
  without relying on color.

### 4.6 Price history and visibility

- **BIL-S33** *(R34, R22)* GIVEN a monthly bill of -1599 and a transaction of -1800 in its window,
  THEN the transaction does not pay the occurrence on its own; WHEN a Member links that transaction to
  the occurrence by hand, THEN one price-history entry holds -1599, -1800, the date and the
  transaction, the occurrence is paid, and the bill's expected amount is still -1599.
- **BIL-S34** *(R35)* GIVEN the price-history entry of `BIL-S33`, WHEN a Member accepts it, THEN the
  expected amount becomes -1800, the occurrence that was paid is unchanged, the bill's open
  occurrences follow the new amount, and the act is recorded.
- **BIL-S35** *(R36, R37)* GIVEN a bill on `sam`'s private account, WHEN another member reads the bill
  list and the upcoming list, THEN neither holds it; WHEN `sam` grants that member access, THEN both
  hold it.
- **BIL-S36** *(R37, R15)* GIVEN a bill on a shared account and a `VIEWER`, WHEN the Viewer reads it,
  THEN it is returned, and WHEN the Viewer changes it, THEN the attempt is refused.
- **BIL-S37** *(R38)* GIVEN a bill confirmed, changed, paused, resumed, linked, unlinked and priced by
  a Member, WHEN an Owner reads the audit trail, THEN it holds one record of each act with the Member
  named.

### 4.7 The acts that remove something ask first (`BIL-R39`, added 2026-12-12)

- **BIL-S38** *(R39)* GIVEN an occurrence paid by a transaction, WHEN *Unlink* is pressed, THEN the
  link still stands and a confirmation names the act; and WHEN the confirmation's own press is made,
  THEN the occurrence reads as unpaid and the transaction stays in its account. *(Added on 2026-12-12
  by `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*
- **BIL-S39** *(R39, R12)* GIVEN a candidate, WHEN *Dismiss* is pressed, THEN the candidate is still
  proposed and a confirmation names it and says it can be restored; and WHEN the confirmation's own
  press is made, THEN it leaves the list and is in Dismissed. *(Added on 2026-12-12 by the same
  amendment.)*
