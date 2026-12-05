# Pay-period cash flow: what the dashboard's third panel should show

**Status: approved on 2026-12-04 by the user, who answered "yes to recommendations" to all seven
questions below, and landed the same day.** `specs/006-forecast.md` gained section 3.7 (`FCT-R32` to
`R38`) and section 4.7 (`FCT-S29` to `S34`); `specs/008-dashboard.md` withdrew `DSH-R15` and `R23`,
added `DSH-R24` to `R28`, rewrote `DSH-S16` and added `DSH-S25` to `S28`; `PLAN.md` rewrote **D11**,
made **D17** seven routes and added **D18** and **D19**; and the mock folder's third panel and its
running-balance panel were redrawn and re-rendered (`p8-mocks7`, `exit=0`). Three figures in this
proposal did not survive the landing — the dates of the period in progress, where a low point falls, and
the spread the daily arithmetic uses — and `PLAN.md` section 7's note of 2026-12-04 says so. Unlike the
other amendments in this folder, this one **was a change of intent**: it is the user's own answer to
question 1 of `docs/mocks/phase-08-dashboard/README.md`, in their words:

> The shortfall should probably align to pay periods and not full months. Bi-weekly paychecks will
> result in potential shortfalls or savings depending on the specific bills or typical spending during
> that time period. Ultimately, I want to use the app to understand when the spending will take too
> much out of the bank before the income adds to it.

---

## 1. What that asks for, and why the present model cannot answer it

The dashboard's third panel is **Potential Savings**: forecasted income less forecasted spend for the
selected *month*, from `FCT-R26` and `DSH-R15`. The question the user wants answered is different in
kind, not in size: **will the money run out before the income arrives?** A calendar month cannot answer
it, because both the money and the income move within the month.

Worked example, a household paid **every second Friday** with a single checking account:

| Date | What happens | Balance |
|---|---|---|
| Fri 6 Nov | salary +2,625.00 | 2,625.00 |
| Mon 9 Nov | rent −1,650.00 | 975.00 |
| 10–19 Nov | groceries, fuel, the usual | 300.00 |
| Fri 20 Nov | broadband, insurance and a card payment fall due, −1,900.00 | **−1,600.00** |
| Fri 20 Nov | salary +2,625.00 | 1,025.00 |
| 30 Nov | month closes | 640.00 |

November **nets positive (+640.00)**, so today's third panel would show a saving. The account was
nevertheless **1,600.00 overdrawn for part of the 20th** — the rent and the bills landed before the
pay. `DSH-R15` cannot see this, and neither can anything else in the app:

- `DSH-R13` and `R15` measure a **calendar month**, whose boundaries have nothing to do with when money
  arrives (`DSH-R01`, `DSH-R02`).
- `FCT-R16` scales the month's income and spending by **days remaining in the month**. For a household
  paid twice a month that scaling is arithmetically tidy and financially meaningless: it moves the
  figure without moving any date.
- **No forecast reads an account balance at all.** `006`'s figures are category totals and bill
  amounts; `ACC-R14` and `R15` hold the balances, and nothing crosses them into a projection. "Too much
  out of the bank" is therefore not computable from anything the app returns today.

So the amendment is not a rewording of `DSH-R15`: it adds a projection the app does not have, carried
**per account**, **day by day**, over the **household's own pay periods**.

---

## 2. The three ideas proposed

**Pay period** — the span from one income date to the next, taken from the household's own income
history rather than from the calendar. Bi-weekly, semi-monthly and monthly are the same idea three
ways: an anchor date and a cadence, exactly as `BIL-R01` reads a repeating charge. A pay period may
cross a month boundary, and usually will.

**Running balance** — one account's balance carried forward, one day at a time, over the horizon:

- the account's **current balance** on the first day (`ACC-R14` for a linked account, `ACC-R15` for a
  manual one, each with the time it was taken, `ACC-R16`);
- each **committed bill** subtracted on its own due date, because `005` knows that date (`BIL-R18`);
- each month's **projected spending** spread across that month's days, with the leftover minor units on
  the last day, so the parts sum exactly to the whole (`FCT-R23`'s rule, applied daily);
- each **projected income** added on its own date, from the derived pay schedule.

**Low point** — the smallest balance in the period and the date it falls on. That is the figure the
panel shows, because it is the honest answer to "when does the spending take too much out of the bank
before the income adds to it". A low point below zero is the **shortfall**, and it is named with its
date rather than carried by a colour (`SPD-R34`, `DSH-R10`).

---

## 3. Requirements proposed

### 3.1 `006-forecast.md` — the projection itself

- **FCT-R32** A forecast SHALL derive the household's **pay schedule** from its own income history: an
  anchor date and a cadence, read from the transactions in the `INCOME` categories (`FCT-R19`), on the
  same principle as `BIL-R01`'s repeating charge. The schedule SHALL be named in the answer as the
  anchor and the cadence, and SHALL be computed rather than configured, so a household that changes how
  it is paid is followed without a setting being edited.
- **FCT-R33** A forecast SHALL return the **pay periods** its horizon covers, each with its start date,
  its end date and the income date that opens it, and each SHALL be marked as in progress or not. A
  period SHALL NOT be assumed to begin on the first of a month.
- **FCT-R34** A forecast SHALL return, for each account the viewer may read and each period, a
  **running balance**: one entry per day, being the opening balance (`ACC-R14`, `ACC-R15`) less
  committed bills on their due dates (`FCT-R08`) less that month's projected spending spread over its
  days (`FCT-R15`, `FCT-R23`), plus projected income on its dates.
- **FCT-R35** A forecast SHALL return each period's **low point**: the smallest balance of the period,
  the date it falls on, and whether it is below zero. A low point below zero SHALL be reported as a
  shortfall and SHALL name the date it occurs, never by colour alone (`SPD-R34`).
- **FCT-R36** A bill with no account (`BIL-R01`'s account is optional) SHALL NOT be placed in any
  account's running balance, and the answer SHALL name how many bills were left out for that reason, so
  the line is never quietly short of money (`SPD-R25`).
- **FCT-R37** Every figure of `R32` to `R36` SHALL cover exactly the accounts the viewer may read, and
  SHALL say nothing about an account they may not (`FCT-R14`, `SPD-R12`).
- **FCT-R38** The whole projection SHALL remain deterministic (`FCT-R22`) and read-only (`FCT-R24`): the
  same stored data, the same settings and the same reference date SHALL give the identical day-by-day
  balance, and no balance, bill or transaction SHALL be changed by reading it.


### 3.2 `008-dashboard.md` — the panel that shows it

- **DSH-R24** The dashboard's third panel SHALL show the **current pay period's low point**, its date
  and the balance the period starts from, labelled a projection (`SPD-R22`, `SPD-R23`). When the low
  point is below zero it SHALL be shown as a **shortfall** with the word and the sign (`DSH-R15`).
- **DSH-R25** The panel SHALL name the pay period it covers — its dates and the next pay day — and SHALL
  name the account or accounts its running balance covers (`ACC-R17`'s rule for net worth, applied
  here).
- **DSH-R26** The **Potential Savings** panel as `DSH-R13` to `R15` and `R23` describe it SHALL be
  replaced by this one: one panel, one meaning of "surplus", so the screen never shows two figures that
  disagree about whether the household is short (`SPD-R36`).
- **DSH-R27** The dashboard SHALL draw the running balance over the horizon as a line beside the
  spending chart, in its own panel with its own axis and its own legend entry, because a balance is not
  a magnitude of spending and the two SHALL NOT share one axis (`SPD-R22`).
- **DSH-R28** When no pay schedule can be derived — a household with no regular income in its history —
  the panel SHALL say so rather than inventing a period or falling back silently, and SHALL still show
  what it does know: the account's balance and its committed bills (`SPD-R25`).

### 3.3 Scenarios proposed

- **FCT-S29** *(R32)* GIVEN salary rows every second Friday, the last on 2026-11-20, WHEN the forecast
  is read, THEN the schedule names that anchor and the fortnightly cadence, and the next income date is
  2026-12-04.
- **FCT-S30** *(R33)* GIVEN the schedule of `FCT-S29` and the fixed clock of `FCT-S01`, WHEN the pay
  periods are read, THEN the period in progress runs from 2026-11-20 to 2026-12-03, and no period
  begins on the first of a month.
- **FCT-S31** *(R34, R38)* GIVEN a checking account with a balance of 2,000.00, a committed bill of
  1,650.00 due on 2026-11-24 and projected variable spending of 400.00 over the period, WHEN the
  running balance is read, THEN the 24th is 350.00, every day is a whole number of minor units, the
  days sum to the projected figure exactly, and reading it twice gives identical balances.
- **FCT-S32** *(R35)* GIVEN the account of `FCT-S31` with 1,900.00 of bills due on 2026-11-24 and
  income on 2026-11-27, WHEN the low point is read, THEN it is −1,550.00 on 2026-11-24 and is reported
  as a shortfall naming that date.
- **FCT-S33** *(R36)* GIVEN three bills, one of which has no account, WHEN the running balance is read,
  THEN two bills are in it and the answer names one bill left out for having no account.
- **FCT-S34** *(R37)* GIVEN `sam`'s private account carrying spending, WHEN another member reads the
  running balance, THEN no day of it includes that account and nothing hints that it exists.
- **DSH-S25** *(R24, R25)* GIVEN the household of `FCT-S29` and the fixed clock of `DSH-S01`, WHEN the
  dashboard is read, THEN the third panel shows the current period's low point, its date, the period's
  dates and the next pay day, and the account its balance covers, all labelled a projection.
- **DSH-S26** *(R26)* GIVEN the dashboard, WHEN its panels are read, THEN no panel shows a second,
  monthly surplus beside the pay-period one.
- **DSH-S27** *(R27)* GIVEN the dashboard, WHEN the running-balance panel is read, THEN it draws one
  line over the horizon with its own axis and its own legend entry, and every figure in it is the
  forecast's own (`FCT-R34`).
- **DSH-S28** *(R28)* GIVEN a household with no regular income, WHEN the dashboard is read, THEN the
  third panel says no pay schedule could be found and still shows the account's balance and its
  committed bills.


---

## 4. What this changes, and what it costs

- **`PLAN.md` decision D11** — "*Potential Savings* shows projected surplus, income less spend, labelled
  as a projection" — would become the pay-period low point, and `DSH-R23`'s "not money saved" wording
  moves with it. D11 is a decision fixed for this plan, so it needs the user's word either way, and
  section 1's table is where it would be recorded.
- **The Phase 8 mocks are partly sent back.** The third tile, the chart's legend, the shortfall page's
  first table row and the past-month page's third tile all change. Everything else in
  `docs/mocks/phase-08-dashboard/` is approved as drawn (questions 2 to 7 were answered on 2026-12-04).
- **Two new crossings between areas.** `006` would read account balances (`ACC-R14`, `ACC-R15`) and
  bill due dates (`BIL-R18`) across new ports, the way `FCT-R30` already reads the sync area, and
  `SPD-R12`'s rule travels with every one of them.
- **New arithmetic that has to be exact.** Spreading a month's projected amount over its days repeats
  `FCT-R23`'s leftover rule at day granularity, and `FCT-R22`'s determinism has to hold across a
  four-month horizon of days. That is one reason it belongs in `006`, whose guarantees already say so.
- **A detection rule, not a new dependency.** The pay schedule is a cadence over rows the app already
  stores, in the manner of `BIL-R01`; no library and no service is added.
- **One thing it does not do.** It does not promise the money will be there: every figure is a
  projection from stored data, labelled as one (`SPD-R21`, `SPD-R23`).

## 5. Questions this amendment puts to the user

1. **How should the pay schedule be known?** *(a)* derived from income history and simply shown —
   **recommended**, and what `R32` proposes, since it follows a household that changes how it is paid
   and needs no new screen; *(b)* configured by a member, which is a settings screen and so phase 9's
   work; *(c)* derived, shown and correctable, the correction being phase 9's.
2. **Which accounts should the running balance cover?** *(a)* each account separately, with the panel
   naming the one it shows — **recommended** for the tile, since "too much out of the bank" is about
   one account; *(b)* the household's spending accounts summed, which is a figure no single account
   has; *(c)* both, a line per account and a total.
3. **What counts as "too much out of the bank"?** *(a)* the line crossing zero, with the low point
   named — **recommended**, and the only version that needs no budget; *(b)* a member-set floor, which
   is a spending target by another name and contradicts `000` section 5 and **D9**.
4. **Does the third panel replace Potential Savings, or sit beside it?** *(a)* replace —
   **recommended**: two figures about one household's surplus would eventually disagree; *(b)* keep
   both, one under the other, each labelled.
5. **Does the chart gain a running-balance line?** *(a)* no — the line gets its own panel with its own
   axis — **recommended**, and what `R27` proposes; *(b)* yes, one chart with two axes, which
   `SPD-R22` makes awkward.
6. **Which phase builds it?** *(a)* phase 8, with this amendment, before 8.1 — **recommended**, because
   the panel is `008`'s and the arithmetic is `006`'s, both of which phase 8 already touches;
   *(b)* a new phase 11, which would leave the dashboard's third panel unbuilt until then.
7. **What should a household with no regular income see?** *(a)* the panel says no schedule was found
   and still shows the balance and the committed bills — **recommended**, and what `R28` proposes;
   *(b)* the panel falls back to the calendar month as it is drawn today.

## 6. What happens when this is decided

If the user approves the model, the order is: amend `006` and `008` with the wording above (and D11 with
it), redraw the three affected mock pages, and only then start slice 8.1 with its tests. If the user
prefers the calendar month after all, nothing changes and the folder's third tile stands as drawn. The
one thing that must not happen is the panel being built both ways at once.

