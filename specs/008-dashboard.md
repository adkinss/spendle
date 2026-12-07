# Child Specification 008: Dashboard

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `DSH`
- **Status:** draft for the user's approval, 2026-11-28.
- **Amended:** 2026-12-04 by the user's approval of
  `docs/amendments/008-dashboard-pay-period-cash-flow.md`, which withdrew `DSH-R15` and `R23`, added
  `DSH-R24` to `R28`, rewrote `DSH-S16` and added `DSH-S25` to `S28`, and turned the third panel from
  a calendar month's *Potential Savings* into the current pay period's *Cash Flow*.
- **Amended:** 2026-12-07 by the user's approval of
  `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md`, which amended `DSH-R09`,
  `DSH-R13` and `DSH-R20` and added `DSH-S29` to `S31`. The member asked for the screen to read
  plainly, for spending to be drawn without its minus, and for money with no category to stop being
  netted on the spending panel.
- **Owns:** the dashboard's panels, the figures each one shows and where each figure comes from, the
  month control, the freshness display, and the states every panel must have.

> **The mock is the design reference.** `docs/mocks/mock.jpg` shows this screen. Two of its panels are
> deliberately not built (section 1), and the figures it shows are the target, not the requirements.

---

## 1. Scope

This specification covers the one screen that summarises a month. It does not cover the screens behind
it (accounts, transactions, bills, forecast, insights) and defines no figure of its own: every number
comes from another specification, and the dashboard's job is to show it in the arrangement of
`docs/mocks/mock.jpg`.

**In scope:** the month control, the seven panels of section 3.2, the freshness display, the comparison
with the previous month, and the loading, empty, error and partial states.

**Excluded from version 1, and named here so no one builds them by accident:**
- **Monthly Progress** — the mock's slider from 50% to "High". It measures progress against a budget,
  and version 1 has no budgets (see section 5 of `specs/000-vision.md`).
- **Progress to Plan** — the mock's 70% ring and its `-$34.50 Over Budget` alert, for the same reason.
  The subscription alert it carried is covered by `005` and `007`.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Panel** — one bordered area of the dashboard holding one figure or one list, as the mock draws it.
- **Selected month** — the month the dashboard is showing. It starts at the current month and is
  changed by the month control.
- **Partial** — a state in which a panel has fewer sources than it should, because an account is
  private to another member, a source has stopped reporting, or a sync has never run. A partial panel
  says so and never looks complete (`SPD-R25`).

---

## 3. Requirements

### 3.1 The screen

- **DSH-R01** The dashboard SHALL show the selected month and SHALL default to the current month in
  the household's time zone (`SPD-R06`).
- **DSH-R02** The month control SHALL offer the current month and up to the 12 months before it, and
  SHALL NOT offer a future month; future months belong to the chart and to the Forecast page
  (`FCT-R01`). When the selected month is in the past, the first three panels SHALL show that month's
  actual figures and SHALL say they are actuals: **Monthly Income** as income, **Forecasted Spend**
  as actual spending under the heading **Spend**, and **Cash Flow** as actual income less
  actual spending under the heading **Net**. The chart SHALL still show the forecast months, and no
  panel SHALL present a past month as a forecast (`SPD-R22`).
- **DSH-R03** The screen SHALL show when the data was last synced, in words and with its age, and SHALL
  say when no sync has ever succeeded (`SPD-R24`).
- **DSH-R04** Every figure on the screen SHALL come from the endpoint that owns it, and SHALL equal
  what that endpoint returns for the same month and the same viewer (`SPD-R36`).
- **DSH-R05** Every panel SHALL load and fail independently: one panel's failure SHALL show an error in
  that panel and SHALL NOT blank the screen (`SPD-R27`).
- **DSH-R06** Every panel SHALL have a loading state that holds its final size, so the screen does not
  jump when the data arrives, and the loading state SHALL be shown for at most 10 seconds before the
  panel times out into its error state.
- **DSH-R07** The screen SHALL render in under 2 seconds with 12 months of history and 20,000
  transactions (`SPD-R33`).
- **DSH-R08** The screen SHALL be usable at 1280 pixels wide and at a narrow phone width, with the
  panels stacking rather than shrinking to unreadable widths (`SPD-R34`).
- **DSH-R09** Money SHALL be rendered with the currency symbol, thousands separators, two decimals and
  an explicit sign, in tabular figures (`SPD-R08`). As `SPD-R08` allows, the Forecasted Spend tile
  and its parts, the Categorized Spending rows and the Upcoming Bills amounts SHALL draw money out
  without its minus, and a refund among them SHALL keep its plus; Monthly Income, Net, the comparison,
  Cash Flow and the running balance keep their signs. *(Amended on 2026-12-07.)*
- **DSH-R10** No panel SHALL encode a state in color alone: every positive, negative, due-soon or
  over-usual state SHALL carry text as well (`SPD-R34`).
- **DSH-R11** Every member SHALL see every panel of the seven, each showing only the accounts that member
  may read (`ACC-R12`), and a `VIEWER` SHALL see the same screen with no control that changes
  anything (`IDN-R12`).
- **DSH-R12** A panel SHALL say on the panel itself, and not only in a tooltip, when what it shows is
  genuinely incomplete for the viewer: a sync that has never succeeded or is stale (`DSH-R22`), a
  connection that stopped reporting (`SYN-R45`), or too little history (`FCT-R18`). It SHALL NOT say
  anything about an account the viewer may not read (`DSH-R11`, `SPD-R12`).

### 3.2 The panels

- **DSH-R13** The **Monthly Income** panel SHALL show the selected month's income from `CAT-R31`, and
  SHALL show its change from the previous complete month as a signed amount and a percentage, labelled
  as a comparison (`SPD-R21`). With no previous month it SHALL show no comparison rather than zero.
  When money came in with no category in the selected month, the panel SHALL say how much, with a way
  to review it, because that money is in no income figure (`CAT-R33`, `SPD-R25`). *(Amended on
  2026-12-07, which added the money with no category.)*
- **DSH-R14** The **Forecasted Spend** panel SHALL show the selected month's total spending as actual
  plus committed plus projected (`FCT-R06`, `FCT-R08`, `FCT-R15`), and SHALL show the forecast's basis
  statement (`FCT-R28`).
- ~~**DSH-R15** The **Potential Savings** panel SHALL show the selected month's projected surplus:
  forecasted income less forecasted spend, each from `FCT-R26`, labelled as a projection and with an
  explicit sign. A negative result SHALL be shown as a shortfall, with a minus sign and the word
  "shortfall", not by color alone (`SPD-R22`, `DSH-R10`).~~
  **Withdrawn on 2026-12-04**, with the panel it described, by the user's approval of
  `docs/amendments/008-dashboard-pay-period-cash-flow.md`; the third panel is now `DSH-R24` to `R28` and
  the projection behind it is `FCT-R32` to `R38`. It asked a calendar month's net to answer *will the
  money run out before the income arrives?*, and a household paid every second Friday can be 1,600
  overdrawn on the 20th in a month that closes 640 up.
- **DSH-R16** The **Spends & Forecast** panel SHALL draw 6 months before the selected month as actual
  spending, and the selected month plus the rest of the horizon as forecast, with actual, committed
  and projected amounts drawn distinctly and named in a legend (`SPD-R22`).
- **DSH-R17** The chart SHALL state its unit and its range, and SHALL NOT draw a projection with the
  same treatment as an actual amount (`SPD-R22`).
- **DSH-R18** The chart SHALL be readable without color: each series SHALL be named in the legend and
  available as text, and a projection SHALL be a different shape or pattern, not only a different
  color (`SPD-R34`).
- **DSH-R19** The **Upcoming Bills** panel SHALL show the next 30 days from `BIL-R33` and `BIL-R34`,
  each with its bill, amount, date, state text and account, and SHALL show a count and a link to the
  Bills screen. With nothing due it SHALL say so rather than show an empty box.
- **DSH-R20** The **Categorized Spending** panel SHALL show the selected month's spending per category
  from `CAT-R29`, ordered largest first, each with its color, its name and its amount, and SHALL show
  uncategorized spending as its own row rather than folding it into a category (`CAT-R33`). A
  category with nothing spent in the month SHALL NOT be listed. A category past the household's usual
  (`INS-R17`) SHALL say, on one line and without a percentage, how much more it has spent than usual
  so far, and SHALL carry no such mark when its usual is nothing, because there is no usual to be
  over. *(Amended on 2026-12-07, which added the last three sentences.)*
- **DSH-R21** A panel that is empty because the household has no data SHALL say what to do next — add
  an account, connect a bank, or import a file — rather than show a zero (`SPD-R25`).
- **DSH-R22** A panel whose synced input is older than 48 hours SHALL say that its figures are stale
  and name the last sync (`SPD-R24`).
- ~~**DSH-R23** The **Potential Savings** panel SHALL state that its figure is a projection of income
  less spend, and SHALL NOT describe it as money saved (`SPD-R23`).~~
  **Withdrawn on 2026-12-04** with `DSH-R15`. The half of it worth keeping is kept, in `DSH-R24`: the
  figure is a projection from stored data, and it is still never described as money saved.

- **DSH-R24** The dashboard's third panel, **Cash Flow**, SHALL show the **pay period in progress**: its
  low point, the date it falls on and the balance the period started from, read from `FCT-R33` and
  `FCT-R35`, labelled as a projection and with an explicit sign. A low point below zero SHALL be shown as
  a **shortfall**, with a minus sign and the word "shortfall", and not by color alone (`SPD-R22`,
  `DSH-R10`). The figure SHALL be a projection from stored data and SHALL NOT be described as money
  saved (`SPD-R23`).
- **DSH-R25** The panel SHALL name the pay period it covers — its first day, its last day and the next
  pay day — and SHALL name the account whose running balance it draws, so a figure is never shown
  without saying what it is over (`ACC-R17`, `SPD-R24`).
- **DSH-R26** The **Potential Savings** panel as `DSH-R15` and `R23` read before this amendment SHALL be
  replaced by this panel: one panel, one surplus or shortfall, so the screen never shows two figures that
  disagree about whether the household is short (`SPD-R36`).
- **DSH-R27** The dashboard SHALL draw the **running balance** over the horizon as a line in a panel of
  its own, with its own axis and its own legend entry, because a balance is not a magnitude of spending
  and the two SHALL NOT share one axis (`SPD-R22`, `FCT-R34`). When the selected month is in the past
  the panel SHALL say that a projection begins today and draw no line, rather than drawing history as a
  forecast (`FCT-R05`, `DSH-R02`).
- **DSH-R28** When no pay schedule can be read from the household's history (`FCT-R32`), the panel SHALL
  say so rather than invent a period or fall back on the calendar month, and SHALL still show what it
  does know: the account's balance and its committed bills (`SPD-R25`).


---

## 4. Acceptance Scenarios

### 4.1 The screen

- **DSH-S01** *(R01)* GIVEN a household whose time zone is `America/New_York` and a fixed clock at
  2026-11-15, WHEN the dashboard is opened, THEN the selected month is November 2026.
- **DSH-S02** *(R02)* GIVEN the selected month is November 2026, WHEN the month control is read, THEN
  it offers November 2026 and the 12 months before it and no later month, and WHEN November 2025 is
  selected, THEN it is the oldest month offered.
- **DSH-S03** *(R02)* GIVEN a past month is selected, WHEN the screen is read, THEN the first three
  panels show that month's actuals under the headings Income, **Spend** and **Net**, each labelled as
  an actual figure, and the chart still shows the forecast months.
- **DSH-S04** *(R03)* GIVEN a last successful sync 3 hours before the fixed clock, WHEN the screen is
  read, THEN it names that sync and its age; GIVEN no sync has ever succeeded, THEN it says so.
- **DSH-S05** *(R04)* GIVEN a month of data, WHEN every panel's figure is compared with the endpoint
  that owns it, THEN each figure equals the endpoint's answer for that month and that viewer.
- **DSH-S06** *(R05)* GIVEN one panel whose endpoint fails, WHEN the screen loads, THEN that panel
  shows its error and the other five show their figures.
- **DSH-S07** *(R06)* GIVEN a panel whose endpoint answers after 11 seconds, WHEN the screen loads,
  THEN the panel shows its loading state in its final size and then its error state.
- **DSH-S08** *(R07)* GIVEN 12 months of history and 20,000 transactions, WHEN the dashboard is
  requested, THEN its figures are returned in under 2 seconds.
- **DSH-S09** *(R08)* GIVEN a viewport 1280 pixels wide and one 390 pixels wide, WHEN the dashboard is
  rendered at each, THEN every panel is readable and at the narrow width the panels stack rather than
  shrink below a readable width.
- **DSH-S10** *(R09)* GIVEN a figure of -3450 minor units, WHEN it is rendered, THEN it reads
  "-$34.50" with two decimals and a tabular figure, and a positive delta carries a plus sign.
- **DSH-S11** *(R10)* GIVEN a panel in a shortfall, a due-soon entry and a category above its usual,
  WHEN the screen is rendered, THEN each state carries text as well as color.
- **DSH-S12** *(R11)* GIVEN a `VIEWER` and a Member who may see different accounts, WHEN each opens the
  dashboard, THEN both see the seven panels, each showing only the accounts they may read, and the
  Viewer sees no control that changes anything.
- **DSH-S13** *(R12)* GIVEN `sam`'s private account carrying spending and another member who may not
  read it, WHEN that member reads the dashboard, THEN no panel shows that spending or claims anything
  is missing, and nothing in the figures or labels reveals that the account exists.

### 4.2 The panels

- **DSH-S14** *(R13)* GIVEN November income of +50000 and October income of +40000, WHEN the Monthly
  Income panel is read, THEN it shows +50000 with a change of +10000 and +25 per cent, labelled a
  comparison; GIVEN no October data, THEN it shows +50000 and no comparison.
- **DSH-S15** *(R14)* GIVEN actual -8000, committed -1599 and projected -2140 in November, WHEN the
  Forecasted Spend panel is read, THEN it shows -11739 and the forecast's basis statement.
- **DSH-S16** *(R24)* GIVEN the household of `FCT-S29` read at the fixed clock of `DSH-S01`, its pay
  period in progress opening at 310.40, bills of 64.50 due 2026-11-19 and 18.00 due 2026-11-22, and
  November's remaining variable spending of 384.00 over the 16 days that remain, WHEN the Cash Flow
  panel is read, THEN it shows the low point of −60.10 on 2026-11-26, with a minus sign and the word
  "shortfall", labelled a projection of a running balance and not as money saved. *(Rewritten on
  2026-12-04 by the same amendment that withdrew `DSH-R15`; it read: "GIVEN November forecasted income
  of +50000 and forecasted spend of -40000, WHEN the Potential Savings panel is read, THEN it shows
  +10000, labelled as a projection of income less spend and not as money saved; GIVEN spend greater than
  income, THEN it shows a shortfall with a minus sign and the word 'shortfall'." No test has been written
  from either wording — phase 8 had not started — so nothing is being changed to make a test pass.)*
- **DSH-S17** *(R16)* GIVEN the fixed clock of `DSH-S01`, WHEN the chart is read, THEN it holds 6
  actual months from May to October 2026 and 4 forecast months from November 2026 to February 2027.
- **DSH-S18** *(R17, R18)* GIVEN the chart, WHEN it is rendered, THEN its axis unit and range are
  stated, each series is named in the legend, the projected part is drawn with a different pattern as
  well as a different color, and the series are available as text.
- **DSH-S19** *(R19)* GIVEN bills due in 3 days and in 45 days, WHEN the Upcoming Bills panel is read,
  THEN it holds the one due in 3 days with its amount, date, state text and account, and a count of 1.
- **DSH-S20** *(R19)* GIVEN no bill due in the next 30 days, WHEN the panel is read, THEN it says
  nothing is due rather than showing an empty box.
- **DSH-S21** *(R20)* GIVEN November spending of -30000 "Groceries", -12000 "Dining" and -4000
  uncategorized, WHEN the Categorized Spending panel is read, THEN the rows are ordered "Groceries",
  "Dining", then uncategorized, each with its name, color and amount.
- **DSH-S22** *(R21)* GIVEN a household with no account and no transaction, WHEN the dashboard is
  opened, THEN each panel says what to do next, such as adding an account, connecting a bank or
  importing a file, rather than showing a zero.
- **DSH-S23** *(R22)* GIVEN a last successful sync 72 hours before the fixed clock, WHEN a panel
  showing synced data is read, THEN it says its figures are stale and names that sync.
- **DSH-S24** *(R05, R12)* GIVEN a connection in state `PAYMENT_DUE` so a panel's synced data cannot
  refresh, WHEN the dashboard is read, THEN that panel says its figures are stale and names the last
  sync, the other panels are unaffected, and nothing about any account the viewer may not read
  appears anywhere.

### 4.3 The pay-period cash flow

*(Added on 2026-12-04 by the amendment that withdrew `DSH-R15`.)*

- **DSH-S25** *(R24, R25)* GIVEN the household of `FCT-S29` read at the fixed clock of `DSH-S01`, WHEN
  the Cash Flow panel is read, THEN it names the period from 2026-11-13 to 2026-11-26, the next pay day
  of 2026-11-27, and the account whose running balance it draws, and its figure is labelled a
  projection.
- **DSH-S26** *(R26)* GIVEN the dashboard, WHEN its panels are read, THEN the third panel is the only
  place a surplus or a shortfall appears, and no panel shows a calendar month's net beside it.
- **DSH-S27** *(R27)* GIVEN the dashboard, WHEN the running-balance panel is read, THEN it draws one
  line over the horizon with its own axis and its own legend entry, and every point of that line is the
  day the forecast returned (`FCT-R34`); GIVEN a month in the past is selected, THEN the panel says a
  projection begins today and draws no line.
- **DSH-S28** *(R28)* GIVEN a household whose history holds no regular income, WHEN the dashboard is
  read, THEN the third panel says no pay schedule could be found, and it still shows the account's
  balance and the bills committed before the next thirty days are out.

### 4.4 Plain words, signs and money with no category

*(Added on 2026-12-07 by `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md`.)*

- **DSH-S29** *(R09)* GIVEN a spending tile of -117.39 made of three parts, a category row of +20.00 (a
  refund), and a bill of -64.50, WHEN the dashboard is drawn, THEN the tile reads "$117.39", none of its
  three parts carries a minus, the bill reads "$64.50", the refund reads "+$20.00", and Monthly Income,
  Net, Cash Flow and the running balance keep their signs.
- **DSH-S30** *(R20)* GIVEN Shopping 100.00 past a usual of -300.00, Dining past a usual of nothing, and
  Housing with nothing spent, WHEN Categorized Spending is read, THEN Shopping says "$100.00 more than
  usual", Dining carries no mark, and Housing is not listed.
- **DSH-S31** *(R13)* GIVEN +50000 that came in with no category in November, WHEN Monthly Income is
  read, THEN it says "+$500.00 more came in without a category" with a link to review it, and the income
  figure itself is unchanged.
