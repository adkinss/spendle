# Child Specification 006: Forecast

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `FCT`
- **Status:** draft for the user's approval, 2026-11-28.
- **Amended:** 2026-12-04 by the user's approval of
  `docs/amendments/008-dashboard-pay-period-cash-flow.md`, which added section 3.7 and `FCT-S29` to
  `S34`. The dashboard's third panel needed a projection of the household's own pay periods rather
  than a calendar month's net, and the arithmetic belongs here rather than in `008`.
- **Amended:** 2026-12-07 by the user's approval of
  `docs/amendments/006-forecast-plain-words-and-next-sync.md`, which amended `FCT-R28` and `FCT-R30`,
  added `FCT-R39`, and added `FCT-S35` to `S38`. The member asked for the Forecast page to read
  plainly, for its money headings to sit over their figures, and for the page to say when the next sync
  is.
- **Owns:** how far ahead the forecast looks, what counts as actual, committed and projected, how the
  variable part is modelled, the household's pay periods and the running balance over the horizon, what
  the forecast says about its own basis, and the guarantees that make it reproducible.

---

## 1. Scope

This specification covers the projection of income and spending. It does not cover the transactions it
reads (002), the categories it groups by (004), the bills that supply the committed part (005), the
insights that read a forecast (007), or how the dashboard arranges the panels (008).

**Out of scope:** budgets and planned amounts of any kind, goals, savings targets, loan amortization,
investment projections, currency conversion, and any projection beyond 4 months.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Seven more are used here:

- **Horizon** — the current month and the next 3 months: 4 periods, of which the current one is
  partly done.
- **Actual** — spending or income that has already happened, from stored transactions.
- **Committed** — an amount expected because a confirmed bill falls due in the period (`005`).
- **Projected** — an amount modelled from the household's own history, neither real nor committed.
- **Pay schedule** — the anchor date and the cadence the household's income is read to arrive on, taken
  from its own `INCOME` transactions (`FCT-R32`). It is a property of how the household is paid, not a
  setting anyone edits.
- **Pay period** — the span from one income date of that schedule to the day before the next, so a
  period may cross a month boundary, and a household paid every second Friday has 26 of them a year.
- **Running balance** — one account's balance carried forward day by day over the horizon: from its
  current balance, less each committed bill on its due date, less each month's projected spending
  spread over that month's days, plus each projected income on its own date (`FCT-R34`). Its smallest
  value within a period is that period's **low point** (`FCT-R35`).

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
- **FCT-R07** An actual figure SHALL exclude transfers, the funding of a paid-through link (`ACC-R74`)
  and transactions marked "leave out of reports", because the category totals already do (`CAT-R30`).
  *(Amended on 2026-12-12 by `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*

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
  the months averaged, for example "6 bills are due this month (-1,240.00). Other spending averages
  -2,140.00 a month across 11 categories, over the last 3 months (August to October 2026)". A part with
  nothing in it SHALL be said in a plain sentence of its own, and the statement SHALL NOT state a count
  of nothing ("no bills", "no categories"). *(Amended 2026-12-07; the example read "6 bills (1240.00)
  plus your 3-month average of variable spending across 11 categories (2140.00)".)*
- **FCT-R29** The basis statement SHALL be generated from the figures it describes, so it can never
  disagree with them (`SPD-R36`).
- **FCT-R30** A forecast SHALL state how fresh its synced input is, by naming the last successful sync
  and its age (`SPD-R24`), and SHALL name when the daily sync is next scheduled and how long until then:
  the household's sync hour today if it has not passed, otherwise tomorrow (`SYN-R21`). When no
  connection can sync (`SYN-R26`) it SHALL say that no sync is scheduled. The server works this out,
  not the screen (`SYN-R46`). *(Amended 2026-12-07, which added the next sync.)*
- **FCT-R31** A forecast SHALL be returned to the dashboard, the Forecast page and any API caller from
  one computation, so the three can never show different figures (`SPD-R36`).
- **FCT-R39** In the table of every figure by period, the headings of the five money columns SHALL be
  right-justified like their figures, so each heading sits over its numbers (`SPD-R08`, as `ACC-R62`
  does for the accounts tables). *(Added 2026-12-07.)*

### 3.7 The pay periods and the running balance

*(Added on 2026-12-04 by the user's approval of
`docs/amendments/008-dashboard-pay-period-cash-flow.md`. The dashboard's third panel asked a calendar
month's net to answer "will the money run out before the income arrives?", and a household paid every
second Friday can be 1,600 overdrawn on the 20th in a month that closes 640 up; the worked example is
in the amendment.)*

- **FCT-R32** A forecast SHALL read the household's **pay schedule** from its own income history: an
  anchor date and a cadence, taken from the transactions in the `INCOME` categories (`FCT-R19`) on the
  principle `BIL-R01` uses for a repeating charge, and SHALL name the anchor and the cadence in its
  answer. The schedule SHALL be computed and never configured, so a household that changes how it is
  paid is followed without a setting being edited.
- **FCT-R33** A forecast SHALL return the **pay periods** its horizon covers: for each, its first day,
  its last day and the income date that opens it, and whether it is the one in progress. A period SHALL
  NOT be assumed to begin on the first of a month.
- **FCT-R34** A forecast SHALL return, for each account the viewer may read, a **running balance** over
  the horizon: one balance for every day, being the account's current balance at the reference date of
  `R03` (`ACC-R14`, `ACC-R15`), less each committed bill on its own due date (`FCT-R08`, `BIL-R18`),
  less each month's projected spending — for the month in progress the amount `R16` scales to the days
  that remain, spread over those days — with `R23`'s leftover rule applied a day at a time, plus each
  projected income on its own date, from the schedule of `R32`.
- **FCT-R35** A forecast SHALL return each period's **low point**: the smallest balance the running
  balance of `R34` reaches within that period, and the date it falls on. For the period in progress the
  low point SHALL be read over the days that remain, because the days already gone are history
  (`FCT-R05`). A low point below zero SHALL be reported as a **shortfall**.
- **FCT-R36** A bill with no account (`BIL-R01`'s account is optional) SHALL NOT be placed in any
  account's running balance, and the answer SHALL name how many bills were left out for that reason, so
  a line is never quietly short of money (`SPD-R25`).
- **FCT-R37** The schedule, the periods, the running balance and the low points SHALL cover exactly the
  accounts the viewer may read, and SHALL say nothing about an account they may not (`FCT-R14`,
  `SPD-R12`).
- **FCT-R38** The whole of `R32` to `R37` SHALL be deterministic (`FCT-R22`) and read-only
  (`FCT-R24`): the same stored data, the same settings and the same reference date SHALL give an
  identical day-by-day balance, and nothing stored SHALL be changed by reading it.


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
- **FCT-S39** *(R07)* GIVEN a purchase and its funding linked as paid through inside the current month,
  WHEN the forecast's actual figure is read, THEN it holds the purchase once and not the funding.
  *(Added on 2026-12-12 by `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*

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
- **FCT-S35** *(R30)* GIVEN a sync hour of 06:00 in `America/New_York` and an active connection, WHEN the
  forecast is read at 2026-11-15T00:00Z (19:00 on the 14th, local), THEN the next sync is 06:00 on
  15 November local (11:00Z), 11 hours away; and WHEN it is read at 2026-11-15T09:00Z (04:00 local),
  THEN the next sync is 06:00 that same day, 2 hours away. *(Added 2026-12-07.)*
- **FCT-S36** *(R30)* GIVEN the household's only connection waiting on its Owner (`PAYMENT_DUE`), and
  separately GIVEN no connection set up at all, WHEN the forecast is read, THEN no next sync is named
  and the answer says that none is scheduled. *(Added 2026-12-07.)*
- **FCT-S37** *(R28)* GIVEN no bill due in the month and no complete month of history, WHEN the basis
  statement is read, THEN it says "No bills are due this month." and that there is not a full month of
  history yet, and it says neither "no bills" as a count nor "no categories". *(Added 2026-12-07.)*
- **FCT-S38** *(R39)* GIVEN the Forecast page, WHEN the table of every figure by period is drawn, THEN
  the five Income and Spend headings are right-justified and the Period and Status headings are not.
  *(Added 2026-12-07.)*

### 4.7 The pay periods and the running balance

*(Added on 2026-12-04 with section 3.7. Three things were wrong in the amendment and are corrected
here: with an anchor of Friday 13 November 2026 and a clock of 15 November, the period in progress is
13 to 26 November rather than one opening on the 20th; a low point keeps falling after a bill lands,
because the month's spending goes on being spread, so it falls on the period's last day and not on the
bill's date; and the amount spread is the one `FCT-R16` scales to the days that remain, over those
days, so `FCT-S31`'s figures are 23.00 a day over 16 days rather than a monthly average over a month
already part spent.)*

- **FCT-S29** *(R32)* GIVEN salary rows every second Friday, the last on Friday 2026-11-13, WHEN the
  forecast is read, THEN the schedule names Friday 2026-11-13 and a fortnightly cadence, and the next
  income date is 2026-11-27.
- **FCT-S30** *(R33)* GIVEN the schedule of `FCT-S29` and the fixed clock of `FCT-S01`, WHEN the pay
  periods are read, THEN the period in progress runs from 2026-11-13 to 2026-11-26 and is marked as in
  progress, the next runs from 2026-11-27 to 2026-12-10, and no period begins on the first of a month.
- **FCT-S31** *(R34, R38)* GIVEN a manual checking account holding 2,000.00 at the fixed clock of
  `FCT-S01`, a confirmed bill of 1,650.00 due 2026-11-24, and November's variable spending projected at
  368.00 over the 16 days that remain, WHEN the running balance is read, THEN 15 November is 1,977.00,
  23 November is 1,793.00 and 24 November is 120.00, every figure is a whole number of minor units, the
  16 days sum to exactly 368.00, and reading it twice gives identical balances.
- **FCT-S32** *(R35)* GIVEN the account of `FCT-S31` with bills of 2,400.00 due 2026-11-24 rather than
  1,650.00, WHEN the low point is read, THEN it is −676.00 on 2026-11-26 — the last day of the period
  and the day before the next pay of 2026-11-27 — and it is reported as a shortfall naming that date.
- **FCT-S33** *(R36)* GIVEN three confirmed bills, one of which carries no account, WHEN the running
  balance is read, THEN two bills are in it and the answer names one bill left out for having no
  account.
- **FCT-S34** *(R37)* GIVEN `sam`'s private account carrying spending, WHEN another member reads the
  running balance, THEN no day of it includes that account and nothing in the answer hints that it
  exists; WHEN `sam` reads it, THEN the account's own days are there.
