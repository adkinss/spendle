# Child Specification 006: Forecast

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `FCT`
- **Status:** draft for the user's approval, 2026-11-28.
- **Owns:** how far ahead the forecast looks, what counts as actual, committed and projected, how the
  variable part is modelled, what the forecast says about its own basis, and the guarantees that make
  it reproducible.

---

## 1. Scope

This specification covers the projection of income and spending. It does not cover the transactions it
reads (002), the categories it groups by (004), the bills that supply the committed part (005), the
insights that read a forecast (007), or how the dashboard arranges the panels (008).

**Out of scope:** budgets and planned amounts of any kind, goals, savings targets, loan amortization,
investment projections, currency conversion, and any projection beyond 4 months.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Four more are used here:

- **Horizon** — the current month and the next 3 months: 4 periods, of which the current one is
  partly done.
- **Actual** — spending or income that has already happened, from stored transactions.
- **Committed** — an amount expected because a confirmed bill falls due in the period (`005`).
- **Projected** — an amount modelled from the household's own history, neither real nor committed.

The three kinds are never added together silently: every figure the forecast returns is labelled with
its kind (`SPD-R22`).

---

## 3. Requirements

### 3.1 The horizon

- **FCT-R01** A forecast SHALL cover the horizon: the current month and the following 3 months.
- **FCT-R02** The current month SHALL be marked as in progress and SHALL carry its days elapsed and
  days remaining, computed in the household's time zone (`SPD-R06`).
- **FCT-R03** A forecast SHALL be computable for any reference date, and the current date SHALL come
  from a clock the application reads rather than a stored value, so a test can fix it.
- **FCT-R04** The whole horizon SHALL be recomputed rather than kept as stored rows, so no stored
  forecast point can go stale (`SPD-R21`).
- **FCT-R05** A past month SHALL NOT appear in a forecast: once a month is over it is history, and the
  chart's past months come from the categories endpoint (`008`).

### 3.2 Actual

- **FCT-R06** The current month's actual spending and income SHALL be the category totals of `CAT-R29`
  and `CAT-R31` for that month, and SHALL be the same figures the dashboard and the categories
  endpoint return (`SPD-R36`).
- **FCT-R07** An actual figure SHALL exclude transfers and transactions marked "leave out of reports",
  because the category totals already do (`CAT-R30`).

### 3.3 Committed

- **FCT-R08** The committed part of a period SHALL be the sum of the expected amounts of the unpaid,
  non-skipped occurrences falling in that period, of every bill whose state is `CONFIRMED`
  (`BIL-R10`, `BIL-R30`).
- **FCT-R09** A `PAUSED` bill SHALL contribute nothing and its occurrences SHALL NOT be counted
  (`BIL-R21`).
- **FCT-R10** An occurrence already paid SHALL NOT be counted again, and a skipped one SHALL NOT be
  counted (`BIL-R30`, `BIL-R31`).
- **FCT-R11** An occurrence whose date is past and that is still unpaid SHALL be counted in the
  current month, so an overdue bill does not vanish from the picture (`SPD-R25`).
- **FCT-R12** A bill SHALL contribute its current expected amount, and a price change a member has not
  accepted SHALL NOT change the figure (`BIL-R34`, `BIL-R35`).
- **FCT-R13** A committed amount SHALL be labelled committed, and the answer SHALL carry the bills and
  occurrences that produced it, so the figure can be explained (`SPD-R22`).
- **FCT-R14** Every figure SHALL cover exactly the accounts the viewer may read: shared accounts,
  their own private accounts, and any they have been granted (`ACC-R12`). Leaving out an account the
  viewer may not read SHALL NOT be reported as missing data, because that would reveal a private
  account exists (`SPD-R12`).

### 3.4 Projected

- **FCT-R15** The projected amount for a category SHALL be the average of that category's monthly
  spending over the last 3 complete months, less the average monthly committed amount of the same
  category over those months, so a bill already counted as committed is never counted twice.
- **FCT-R16** For the current month the projected amount SHALL be scaled by the share of the month's
  days that remain, and for a future month it SHALL be the whole amount.
- **FCT-R17** A projected amount SHALL never be negative: a category whose subtraction leaves nothing
  SHALL project zero (`SPD-R21`).
- **FCT-R18** When fewer than 3 complete months of history exist, the forecast SHALL use the months it
  has and SHALL say how many it used; with no history at all it SHALL project zero and SHALL say that
  it has no history to work from (`SPD-R25`).
- **FCT-R19** Projected income SHALL be computed the same way from the `INCOME` categories.
- **FCT-R20** The projected part SHALL be labelled projected, and the answer SHALL name the months it
  was averaged from (`SPD-R22`).
- **FCT-R21** A projected amount SHALL be a sum of per-category amounts, and the answer SHALL carry the
  per-category figures it was built from, so a total can be taken apart (`SPD-R36`).

### 3.5 The guarantees

- **FCT-R22** A forecast SHALL be deterministic: the same stored data, the same household settings and
  the same reference date SHALL give an identical answer in every part.
- **FCT-R23** Every amount SHALL be a whole number of minor units, and when an amount is spread across
  the days of a month the leftover minor units SHALL go to the last day, so the parts always sum
  exactly to the whole (`SPD-R01`, `SPD-R26`).
- **FCT-R24** A forecast SHALL read only stored data and SHALL NOT change a transaction, a bill, a
  category or a balance (`SPD-R21`).
- **FCT-R25** A forecast SHALL name what is missing only when the viewer could tell that something is
  genuinely absent: too little history (`FCT-R18`), a sync that has never succeeded or is stale
  (`FCT-R30`), or a connection that stopped reporting (`SYN-R45`). It SHALL NOT name an account the
  viewer may not read (`FCT-R14`).
- **FCT-R26** A forecast SHALL return the income, spending, actual, committed and projected figures
  for every period of the horizon, and the same figure SHALL be returned to the dashboard's panels
  (`SPD-R36`).
- **FCT-R27** A forecast SHALL be readable by every member, and a `VIEWER` SHALL read it and change
  nothing (`IDN-R12`).

### 3.6 What the forecast says about itself

- **FCT-R28** Every forecast SHALL carry a basis statement in plain words naming the bills counted and
  the months averaged, for example "6 bills (1240.00) plus your 3-month average of variable spending
  across 11 categories (2140.00)".
- **FCT-R29** The basis statement SHALL be generated from the figures it describes, so it can never
  disagree with them (`SPD-R36`).
- **FCT-R30** A forecast SHALL state how fresh its synced input is, by naming the last successful sync
  and its age (`SPD-R24`).
- **FCT-R31** A forecast SHALL be returned to the dashboard, the Forecast page and any API caller from
  one computation, so the three can never show different figures (`SPD-R36`).


---

## 4. Acceptance Scenarios

### 4.1 The horizon

- **FCT-S01** *(R01)* GIVEN a fixed clock at 2026-11-15, WHEN a forecast is read, THEN it covers
  November 2026, December 2026, January 2027 and February 2027, and no other month.
- **FCT-S02** *(R02)* GIVEN the fixed clock of `FCT-S01` and a household time zone of
  `America/New_York`, WHEN the current period is read, THEN it is marked in progress with 14 days
  elapsed and 16 remaining.
- **FCT-S03** *(R05)* GIVEN the fixed clock of `FCT-S01`, WHEN a forecast is read, THEN October 2026
  and every earlier month are absent.
- **FCT-S04** *(R03, R22)* GIVEN the same stored data read twice at the same fixed clock, WHEN each
  forecast is taken, THEN the two answers are identical in every amount, label and ordering.

### 4.2 Actual

- **FCT-S05** *(R06)* GIVEN November transactions of -8000 in "Groceries" and +50000 in "Salary" and
  the fixed clock of `FCT-S01`, WHEN the forecast and the categories endpoint are read, THEN both give
  November actual spending of -8000 and income of +50000.
- **FCT-S06** *(R07)* GIVEN a transfer pair and a transaction marked "leave out of reports" inside
  November, WHEN the current month's actual is read, THEN neither is in it.

### 4.3 Committed

- **FCT-S07** *(R08, R13)* GIVEN a confirmed monthly bill of -1599 due on the 20th and the fixed clock
  of 2026-11-15, WHEN the forecast is read, THEN November's committed spending is -1599, the amount is
  labelled committed, and the answer names the bill and the occurrence.
- **FCT-S08** *(R08)* GIVEN a confirmed bill whose occurrences fall on 5 December and 5 January, WHEN
  the forecast is read, THEN December and January carry -1599 each and November carries none.
- **FCT-S09** *(R09)* GIVEN the bill of `FCT-S07` set to `PAUSED`, WHEN the forecast is read, THEN no
  period carries a committed amount for it.
- **FCT-S10** *(R10)* GIVEN the bill of `FCT-S07` with its November occurrence paid, and a second bill
  whose November occurrence is marked `SKIPPED`, WHEN the forecast is read, THEN neither occurrence is
  counted again.
- **FCT-S11** *(R11)* GIVEN a confirmed bill whose occurrence fell due on 5 November and was not paid,
  WHEN the forecast is read at the fixed clock of `FCT-S01`, THEN its amount is counted in November.
- **FCT-S12** *(R12)* GIVEN the bill of `FCT-S07` with an unaccepted price change from -1599 to -1800,
  WHEN the forecast is read, THEN November's committed amount is still -1599, and WHEN the member
  accepts it, THEN it is -1800.
- **FCT-S13** *(R14)* GIVEN `sam`'s private account feeding a confirmed bill, WHEN another member
  reads the forecast, THEN the bill and its amount are absent and nothing in the answer hints that a
  hidden account exists; WHEN `sam` reads it, THEN the bill is counted.
- **FCT-S14** *(R08, R10)* GIVEN three confirmed bills and one paid occurrence among them, WHEN the
  current month's committed amount is read, THEN it equals the sum of the three bills' unpaid
  occurrences, in minor units.


### 4.4 Projected

- **FCT-S15** *(R15)* GIVEN "Groceries" spending of -30000, -36000 and -33000 in the last 3 complete
  months and no committed amount in that category, WHEN December's projection is read, THEN
  "Groceries" projects -33000.
- **FCT-S16** *(R15)* GIVEN the months of `FCT-S15` and a confirmed "Subscriptions" bill of -1599 a
  month in that category, WHEN December's projection is read, THEN "Subscriptions" projects the
  average of its variable spending only, and the bill's amount appears once, as committed.
- **FCT-S17** *(R16, R23)* GIVEN the fixed clock of `FCT-S01`, WHEN November's and December's
  projections are read for a category averaging -31000, THEN November's is scaled to the 16 days
  remaining and December's is the whole -31000, and both are whole minor units.
- **FCT-S18** *(R17)* GIVEN a category whose 3-month average is -1599 and a committed bill of -1599 in
  it, WHEN the projection is read, THEN it projects zero and never a negative figure.
- **FCT-S19** *(R18)* GIVEN only 2 complete months of history, WHEN the forecast is read, THEN it uses
  those 2 months and says so; GIVEN no history at all, THEN every projection is zero and the answer
  says it has no history to work from.
- **FCT-S20** *(R19, R20, R21)* GIVEN income of +50000 in each of the last 3 complete months, WHEN the
  forecast is read, THEN projected income for December is +50000, it is labelled projected, and the
  answer carries the per-category figures and names the months used.

### 4.5 The guarantees

- **FCT-S21** *(R24)* GIVEN a household with transactions, bills and categories, WHEN a forecast is
  read, THEN every one of those rows is unchanged afterwards.
- **FCT-S22** *(R25)* GIVEN only 2 complete months of history and a sync that has never succeeded,
  WHEN the forecast is read, THEN the answer names both of those, and it names no account.
- **FCT-S23** *(R26, R31)* GIVEN a month of data, WHEN the forecast is read through the API, through
  the dashboard's panel and on the Forecast page, THEN all three return the identical figures for
  every period.
- **FCT-S24** *(R27)* GIVEN a `VIEWER`, WHEN they read the forecast, THEN it is returned, and WHEN they
  attempt a change, THEN it is refused by role.
- **FCT-S25** *(R04, R24)* GIVEN a forecast computed once and, later, one computed again from scratch
  with no forecast stored, WHEN the two are compared, THEN they are identical.

### 4.6 What the forecast says about itself

- **FCT-S26** *(R28)* GIVEN 6 confirmed bills and 3 complete months across 11 categories, WHEN the
  basis statement is read, THEN it names 6 bills, their total, the 3-month average and the 11
  categories.
- **FCT-S27** *(R29)* GIVEN a forecast, WHEN its basis statement and its figures are compared, THEN
  every amount in the statement equals the figure it describes.
- **FCT-S28** *(R30)* GIVEN a last successful sync 20 hours before the fixed clock, WHEN the forecast
  is read, THEN it names that sync and its age.
