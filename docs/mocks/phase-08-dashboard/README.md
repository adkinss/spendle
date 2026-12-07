# Phase 8 mocks — the dashboard

These are the screens of `specs/008-dashboard.md` (code `DSH`), drawn before any of them is built.
Phase 8 implements all 28 of the spec's scenarios and the seven of `006` section 3.7, and **approval
of this folder is the gate before any UI test or UI code is written** (`.clinerules` section 7,
`PLAN.md` section 5 step 2).

**Drawn on 2026-12-04 (seven pages, twenty-one images, thirteen decisions, seven questions), reviewed
the same day and approved except for its third panel, then amended and redrawn the same day.** The
folder is now the reference for the UI, with nothing held back.

| The folder's question | The user's answer, 2026-12-04 | What was done |
|---|---|---|
| 1. The third tile reads as a shortfall on the 15th; is that the reading you want? | **Sent back.** The shortfall should align to **pay periods** rather than full months, because a bi-weekly household can be short before a pay lands inside a month that nets positive. | Proposed as `docs/amendments/008-dashboard-pay-period-cash-flow.md`, approved the same day with all seven of its recommendations, and **redrawn**: the third panel is now *Cash Flow*, the current pay period's low point, and the running balance has a panel of its own. |
| 2. What does the chart show when a past month is selected? | **Confirmed** — six history months before the month shown, that month, then the forecast months: eleven bars for October 2026. | Unchanged. |
| 3. Is Upcoming Bills always about now? | **Confirmed** — the next thirty days from the clock, whatever month is shown. | Unchanged. |
| 4. Should Categorized Spending mark a category above its own usual? | **Approved.** | Unchanged. |
| 5. Six panel routes, or the owner endpoints read directly? | **Approved** — decision **D17**. | D17 is now **seven** routes, because the running balance gained a panel of its own (`DSH-R27`). |
| 6. Is a screenshot-free check of the pixel work enough? | **Confirmed** — these captures plus `DSH-S09`'s test. | Unchanged. |
| 7. The open questions from phases 5, 6 and 7 | **Approved** — unchanged by this folder. | Unchanged. |

## What the amendment changed, and where

Everything below is the redrawn state. The three things that moved, all on 2026-12-04:

- **The third tile is Cash Flow, not Potential Savings.** It shows the current **pay period's low
  point** — the smallest projected running balance before the next pay lands — with its date, the
  period it is measured over, the next pay day and the account it draws (`DSH-R24`, `DSH-R25`). On this
  screen that is **−$64.20 on 24 November 2026**, read on the 15th, over the period **25 October to
  24 November** — the household is paid on the 25th, so its periods cross month boundaries by
  construction. `DSH-R15` and `R23` were withdrawn and `DSH-R24` to `R28` added; `DSH-S16` was
  rewritten and `DSH-S25` to `S28` added; `FCT-R32` to `R38` carry the projection itself.
- **A seventh panel: the running balance**, drawn under the chart with its own axis and its own legend
  entry (`DSH-R27`), because a balance is not a magnitude of spending. It runs one point a day over the
  horizon, marks the pay days it read from the household's own income history (`FCT-R32`, `FCT-R34`),
  and draws nought as a dashed line — the point of the panel being what falls under it.
- **Five pages carried the old panel, not the three we predicted**: `dashboard.html`, `shortfall.html`,
  `empty.html`, `viewer.html` and `past-month.html` (whose third panel is the month's actual *Net*
  under `DSH-R02`, and which keeps that heading). All five were brought to the new panel, and
  `stale.html`'s list of what a stale sync touches now names the balance line.

## The second amendment: plain words, signs and money with no category (2026-12-07)

`docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md` (**D46**), **approved on
2026-12-07 and applied to `specs/000`, `004` and `008`**. All seven pages were redrawn with it:

- **The words.** Every sentence on the screen is short and plain: "November 2026 at a glance. Last
  synced 14 Nov 2026, 19:00 (20 hours ago).", tile tags *actual* and *estimate*, "−$4,200.00
  (−100.0%) from October 2026", "Lowest on 24 Nov 2026, before your pay on 25 Nov 2026.", a chart
  legend of *Spent · Bills due · Estimated*, "Couldn't load this. The rest of the page is fine.", and
  "Out of date: last synced 12 Nov 2026, 15:00. Anything since then is missing." (`DSH-R03`,
  `DSH-R05`, `DSH-R12`, `DSH-R22`). Dates read "19 Nov 2026", never `2026-11-19`.
- **The signs** (`SPD-R08`, `DSH-R09`, `DSH-S29`). The Forecasted Spend tile and its three parts, the
  Categorized Spending rows and the Upcoming Bills amounts draw money going out without a minus,
  because their headings already say so; a refund keeps its `+`. Income, Net, the comparison, Cash
  Flow and the running balance keep their signs.
- **The over-usual mark** (`DSH-R20`, `DSH-S30`). One line, "▲ $50.00 more than usual", muted text with
  an orange arrow. No mark where the usual is nothing, and a category with nothing spent is not
  listed. The panel's head carries the month and its count ("November 2026 · 31 transactions").
- **Money with no category** (`CAT-R33`, `DSH-R13`, `DSH-S31`). Monthly Income says "+$310.00 more
  came in without a category. Review"; Uncategorized is spending only.


## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-08-dashboard
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`). Every render
goes through the watcher (`scripts/watched-run.sh`), and the verdict of the one the folder now reflects
is `finished name=p8-mocks6 exit=0`, with twenty-one `Screenshot saved to:` lines in `/tmp/p8-mocks6.log`.

**The capture is the first 1440x900 of a page, and that shaped this folder more than any other.** Seven
panels, a chart and a four-month daily line do not fit a 900-pixel screen at the shell's usual spacing,
so this screen is drawn denser than any before it (decision 2): the panels' padding is 10px by 16px
rather than 24, the gap between blocks is 12px, each bill and each category is a single line, each tile
carries one line of comparison, and the freshness line sits inside the page head's own paragraph rather
than on a line of its own. Everything the seven panels show is in one capture, and the phone captures
scroll the way a reader would.

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` — so
the tokens, the font, the shell, the panels, the banners, the pills, the skeletons and the money table
are the ones already approved, and the logo is the same `../phase-00-foundation/logo.svg`.
`dashboard.css` holds only what these screens add: the month control and the chips it offers, the three
tiles' own figures and state words, the Spends &amp; Forecast chart with its six history months and its
legend, the running balance and its pay-day marks, the list of upcoming bills, the two-column category
list, and the blocks a panel says stale or partial in. What phase 6 drew for the same chart is repeated
rather than imported, because a mock folder is read and rendered on its own; in the application it is
one component under `frontend/src/components/ui/`.

## The household, and the clock

**The household is the one phases 5, 6 and 7 drew**, read at a clock of **Sunday 15 November 2026,
15:00** in the zone `America/New_York` — the clock `DSH-S01` names. The last successful sync is
**Saturday 14 November 2026, 19:00**, twenty hours before the read. The members are **Sam Rivera
(Owner)** and **Robin Ellis (Viewer)**.

**Its pay schedule is read from its own income history rather than configured** (decision **D18**,
`FCT-R32`): a salary landing monthly on the 25th. So the period in progress when this screen is read
runs **25 October to 24 November** and the next pay day is **25 November** — which is the whole point of
the panel, because a pay period that crosses a month boundary is invisible to a calendar month
(`FCT-R33`).

Every figure traces back to a page already approved, and the November ones are phase 6's forecast read
at the same clock:

| Panel | November 2026 | Where it comes from |
|---|---|---|
| Monthly Income | +$0.00, against October's +$4,200.00 — a change of −$4,200.00 (−100.0%) | `CAT-R31`'s income. Nothing is posted yet: the salary falls on the 25th |
| Forecasted Spend | −$3,932.96 — −$812.47 spent, −$1,968.49 committed, −$1,152.00 projected | `FCT-R06`, `FCT-R08`, `FCT-R15` |
| Cash Flow | **−$64.20 shortfall on 24 November 2026** — the low point of the running balance over the pay period 25 October to 24 November, read on the 15th, before the 25 November pay of +$2,800.00. It starts at $402.30, and the two bills due before the pay (−$64.50 on the 19th, −$18.00 on the 22nd) with ten days of projected spending (−$384.00, at $38.40 a day out of November's remaining $614.40) take it under | `FCT-R32`&ndash;`R35`, `DSH-R24`, `DSH-R25` |
| The running balance | One point a day on Everyday Checking, 15 November 2026 to 25 February 2027, sent further under nought before every pay: −$64.20 by 24 Nov, then about $1,290.00 lower each period — −$1,354.20 by 24 Dec, −$2,644.20 by 24 Jan, −$3,934.20 by 24 Feb — with the pay days of 25 Nov, 25 Dec, 25 Jan and 25 Feb marked, each lifting the line less far back than the one before | `FCT-R32`, `FCT-R34`, `FCT-R35`, `DSH-R27` |
| The chart | May–October 2026 actual: −$2,840.00, −$2,615.00, −$2,980.00, −$3,240.00, −$2,760.00, −$3,180.00. November 2026 to February 2027 forecast: −$3,932.96, −$4,090.49, −$4,224.49, −$4,150.49 | `CAT-R34` for history, `FCT-R26` for the horizon |
| Upcoming Bills | 5 due: Broadband −$64.50 (19 Nov), Netflix −$18.00 (22 Nov), Car insurance −$142.00 (28 Nov), Rent −$1,650.00 (1 Dec), Gym −$45.00 (5 Dec) | `BIL-R33`, `BIL-R34` |
| Categorized Spending | Groceries −$286.14, Dining −$148.90, Shopping −$112.43, Transport −$96.00, Utilities −$74.00, Fees &amp; charges −$15.00, Uncategorized −$80.00 | `CAT-R29`, `CAT-R33` |

October 2026 on the past-month page: income **+$4,200.00** (against September's +$4,150.00 — +$50.00,
+1.2%), spending **−$3,180.00**, net **+$1,020.00**. The same October figures appear in the Dashboard
page's comparison line and as the chart's seventh history bar, so the folder cannot disagree with
itself.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `dashboard.html` | The whole screen: the month control and the freshness line; the three tiles with their state words and the comparison, the third of them **Cash Flow** with its low point, period and account; the Spends &amp; Forecast chart with six history months beside four forecast ones; the **Running Balance** panel with a point a day, the pay days marked and nought dashed; Upcoming Bills with its count, its link and each date's state text; and Categorized Spending largest first with uncategorized as its own row | `DSH-R01`, `R03`, `R04`, `R09`&ndash;`R11`, `R13`&ndash;`R20`, `R24`&ndash;`R27`; `DSH-S01`, `S04`, `S10`, `S14`, `S15`, `S16`, `S17`, `S18`, `S19`, `S21`, `S25`, `S26`, `S27` |
| `past-month.html` | October 2026 selected, with the thirteen months the control offers drawn as chips — the current month, the month shown and the oldest offered each named. The first three panels become **Income**, **Spend** and **Net**, each an actual, and the chart still draws the forecast months | `DSH-R01`, `R02`, `R03`, `R13`, `R24`, `R27`; `DSH-S02`, `S03` |
| `shortfall.html` | The four states `DSH-R10` names, each with the words that carry it: a change for the better, a cash-flow shortfall with the day it happens on, a bill due soon, and a category over its usual | `DSH-R10`, `R24`; `DSH-S11`, `S16` |
| `states.html` | The four states a read can be in: loading in the size the figures will take, one panel failed, one panel that gave up after ten seconds, and one panel that is simply fine | `DSH-R05`, `R06`; `DSH-S06`, `S07` |
| `empty.html` | A household with no account and no transaction: every panel says what to do next rather than showing a nought, the cash-flow panel says no pay schedule could be read from nothing, no sync has ever succeeded, and nothing is due in the next thirty days | `DSH-R03`, `R19`, `R21`, `R28`; `DSH-S04`, `S20`, `S22`, `S28` |
| `stale.html` | Three days since the last successful sync: the panels that rest on synced data — the balance line among them — say they are stale and name the sync, the four reasons a panel can be incomplete, and the panels that are unaffected left alone | `DSH-R12`, `R22`; `DSH-S23`, `S24` |
| `viewer.html` | Two members, one dashboard: Sam reads four accounts and Robin three, so the figures differ — his cash flow is a −$64.20 shortfall and Robin's a +$212.60 surplus — and no panel, count or label says a fourth account exists; and the guarantees that hold for every member, including that a Viewer changes nothing | `DSH-R11`, `R12`, `R27`; `DSH-S12`, `S13` |

**The rest of the spec is tested, not drawn**, and that is deliberate: `DSH-S05`'s equality between a
panel's figure and the endpoint that owns it, `S06`'s failure and `S07`'s timeout as the routes behave,
`S08`'s twenty thousand transactions inside two seconds, `S09`'s measurement at 1280 and at 390, and
the refusals a Viewer meets (`IDN-R12`) are facts about an answer, a timing or a refusal, and no pixel
shows them. Each is named by a test, and the coverage check requires it.


## Decisions to approve, all reversible

1. **The seven panels are seven routes** — `/api/dashboard/panels/{income, spend, cashflow, balance,
   chart, bills, categories}` — each returning the same wrapper: its figures, the endpoint they came
   from, the freshness of the synced input, whether it is stale, and why it is partial (decision
   **D17**, the user's choice of 2026-12-04, seven since the amendment of the same day). One route per
   panel rather than one combined answer, because `DSH-S06` and `S07` speak of *a panel whose endpoint*
   fails or answers late, and this is the only shape in which a panel really loads, fails and times out
   on its own.
2. **This screen is drawn denser than the shell's default**, so the seven panels read in one capture:
   panels at 10px by 16px, blocks 12px apart, one line per bill and per category, one line of comparison
   per tile, and the freshness inside the page head's paragraph. Nothing was dropped for the density —
   the room comes from the space between the panels rather than from the figures.
3. **The chart draws six months of history beside the forecast's four** (`DSH-R16`), with the month
   shown outlined and named under its bar, the projected part hatched as well as violet (`DSH-R17`,
   `R18`), and its unit and range stated in the panel head and again in the legend.
4. **Each tile carries the kind of figure it is** — *actual*, *actual + committed + projected* or
   *projection* — and the comparison is written out with its sign and its percentage rather than left
   to a colour (`DSH-R09`, `R10`, `R13`).
5. **The month control is a button, and the thirteen months it offers are drawn as one row of chips**
   (`DSH-R02`): the current month, the month shown and the oldest offered each carry their word, and
   nothing later than this month is offered at all.
6. **A past month renames two panels.** With October 2026 selected the second tile is headed **Spend**
   and the third **Net**, every figure is labelled an actual, and no figure is called a forecast or a
   saving (`DSH-R02`); the running-balance panel draws no line for a past month, because a projection
   begins today and drawing history as one would be the reverse of `FCT-R05` (`DSH-R27`).
7. **Categorized Spending draws its rows in two columns**, largest first, so the whole month reads
   without the panel growing taller than the chart beside it. Uncategorized keeps a row of its own
   (`CAT-R33`, `DSH-R20`).
8. **Nothing on the screen names an account except Upcoming Bills**, where the account is one of the
   five facts `BIL-R33` requires of an entry. The sums never list an account, and no panel counts the
   ones it left out.
9. **Stale and partial are said on the panel itself**, with the sync named and its age, and never
   about an account the viewer may not read (`DSH-R12`, `R22`, `SPD-R12`).
10. **The four states a read can be in are drawn with their own words** — loading, failed, given up
    after ten seconds, and fine — and a loading panel holds the size of the figures it is waiting for,
    so the screen cannot jump (`DSH-R05`, `R06`).
11. **A panel with nothing to show says what to do next** — add an account, connect a bank, import a
    file — rather than showing a nought, and a household that has never synced says so rather than
    naming an age it does not have (`DSH-R03`, `R21`, `SPD-R25`).
12. **The three tiles are tiles and the other four panels are bordered areas**, as the supplied
    `docs/mocks/mock.jpg` draws them; the mock's own fourth tile is not built (decision 13).
13. **Nothing here is a budget.** There is no progress ring, no slider from 50 per cent to "High", no
    monthly-progress tile and no "over budget" state: version 1 has no budgets (`000` section 5,
    decision **D9**).
14. **The third tile is a pay period's low point, and the running balance has a panel of its own**
    (`DSH-R24` to `R28`, `FCT-R32` to `R38`, decisions **D11** and **D18**). It replaced *Potential
    Savings*, which asked a calendar month to answer "will the money run out before the income
    arrives?" and could not: this household closes November up and still goes under on the 24th. The
    line is drawn against nought rather than against a floor, because a floor is a spending target and
    version 1 has none (decision **D19**, `000` section 5).


## What the renders changed

Nine faults in all, each caught by looking at a PNG rather than by reading the source — which is why
this folder is rendered before it is approved, and why it took six renders rather than one.

**The first round, five faults:**

- **The chart was below the fold on the first capture.** The page drew the tiles, the freshness line
  and the top of the chart, and the sixth panel was nowhere in the PNG. The tiles' three and four lines
  of route notes became one line each, the route names moved into the panels' headings and one sources
  line, the chart's viewBox was shortened, and the panels were tightened. All six panels now read in
  one capture.
- **Every bill's amount was drawn on the left and its name on the right.** The panel's grid put the
  amount in the first column because it was told to span two rows; a row now reads name, date and
  state, then its amount on the right.
- **The past-month page's month control pushed the screen off the page.** The thirteen months were laid
  out in the flow under the control, which moved the tiles and the chart past the fold. They are now
  one row of chips inside the page head, each marked by its word and its border.
- **Three pages overflowed by a panel or a line** — `states.html`, `empty.html` and `stale.html` — and
  two literal `**Spend**` and `**Net**` marker pairs had found their way into rendered prose. The pages
  were tightened and the markers became real emphasis.
- **The chart's legend wrapped onto a second line, and two panel headings wrapped too**, because the
  labels beside the swatches and the counts beside the headings were long. The legend now reads
  "Committed — a bill falls due" and each panel's count was shortened, so a legend line and a heading
  are each one line.

**The redraw, four more, over five renders (`p8-mocks2` to `p8-mocks6`):**

- **The new panel's legend was below the fold in three renders running.** The running balance made the
  page 105 pixels too tall, and each fix bought only part of it: the panel's chart came down from 147
  pixels to 74, the blocks' gap went from 16 to 12, and the freshness line moved into the page head's
  paragraph. It now fits with the legend's last entry visible.
- **The balance chart's axis labels were clipped to "200" and "500".** They were drawn at x=34 with
  `text-anchor: end`, so "$3," fell outside the viewBox. The plot now starts at x=110 and the labels
  sit at x=100, inside the frame.
- **They were also too small to read** — a 12-unit label in a 1400-unit viewBox scaled to an 860-pixel
  panel lands at seven pixels. The balance panel's text is set at 20 units, which renders at the 12
  pixels the rest of the screen uses (`DSH-R09`).
- **Five pages carried the old panel, not the three this README predicted**: adding to `dashboard.html`,
  `shortfall.html` and `past-month.html`, the label was also on `empty.html` and `viewer.html` (twice),
  and `viewer.html`'s guarantee table still read "the six panels" while `stale.html` still said
  "Savings". All are corrected, and the list is here because the prediction was wrong.

**One more, on 2026-12-05, and it was not a render fault but arithmetic the drawing disagreed with
(slice 8.5):**

- **The running balance fell by about 167.00 a month, which no household spending 4,090.00 against
  2,800.00 of income does.** Slice 8.1 found it and recorded it here rather than fixing it, because the
  panel's *shape* is `DSH-R27`'s work and the figures drawn were the folder's own illustration. It is
  corrected now: the line falls about 1,290.00 a period — −1,354.20 by 24 December, −2,644.20 by 24
  January and −3,934.20 by 24 February — which needs a deeper axis (−$4,000 rather than −$1,600) and
  pay-day marks that march down the plot rather than sitting level with one another, because each pay
  lifts the line less far back than the one before. Nothing else in the folder changed, and the render
  that reflects it is `p8-8.5-mocks`.

**Two more, on 2026-12-05, and neither was a render fault (slice 8.6, the UI built from this folder):**

- **The running balance's pay-day marks are gone, and so is the legend entry that explained them.**
  The built panel draws the line and nothing on it, because that is all the answer carries: the
  balance panel's figures are the days (`FCT-R34`) and a flag saying whether a pay schedule was read
  at all, and the schedule itself is the forecast area's own reading (`FCT-R32`) which no panel hands
  over. A screen that put a mark on the days it guessed from the line's own rises would be computing a
  pay schedule of its own — the one thing decision **D18** says this phase reads rather than configures.
  The plot's two ends are named instead, which is what `DSH-R25` asks a panel to say, and the drawing
  now matches the build. Nothing else about the panel changed: the line, its own axis, the dashed
  nought and the legend's remaining entries are as approved.
- **Three panel heads no longer print the address they read.** The balance line's head, the bills
  panel's and the categories panel's each ended with the route behind them (`· /panels/balance`,
  `· /panels/bills`, `· /panels/categories`); the built screen names none, because a panel's head says
  what the panel is and what it covers rather than the address a client asked — and the source of a
  figure is the answer's own `sources` field, which no reader is shown. The addresses stay in the
  chart's note below, where this folder puts the workings as notes rather than as heads.

## What is deliberately not here

- **No budgets, no targets and no "over budget".** Version 1 has no budgets (`000` section 5, `D9`);
  the mock's *Monthly Progress* and *Progress to Plan* are not built, and `DSH` excludes them by name.
- **No second currency, no net-worth line and no account list.** The dashboard sums; the accounts and
  transactions screens are phase 2's.
- **No insights card, no forecast page and no narration.** Phases 6, 7 and 10 own those, and `008`
  gives the dashboard seven panels and nothing else.
- **No control that writes.** The screen carries no "add a transaction", no "confirm this match" and no
  dismissing of anything, for any role (`DSH-R11`, `IDN-R12`).
- **No notification, badge or count in the navigation.** Neither the spec nor phases 5 to 7 name one.
- **No light-theme capture.** The phase 0 sheets carry both themes and this folder is drawn in the
  dark one, which is the theme Spendle ships first (`SPD-R35`).

## Open questions this folder puts to you

*(All seven were answered on 2026-12-04 — the answers are in the table at the top of this file. The
questions are left in place so the reasoning behind each answer stays readable, and question 1 is the
one that is still open in a different form: the amendment it produced puts seven questions of its own.)*

1. **The third tile reads as a shortfall on the 15th of the month, and that is the spec's own
   arithmetic rather than a fault.** The household's salary falls on the 25th, so `CAT-R31`'s income
   for November is +$0.00 while `FCT-R26` projects +$2,800.00 for the days that remain and the month's
   spending is −$3,932.96: +$2,800.00 less −$3,932.96 is a **−$1,132.96 shortfall**. `DSH-R13` says
   the panel shows the month's income and `R15` says it shows forecasted income less forecasted spend,
   so the drawing follows both readings. Is this what a household paid late in the month should see,
   or should the panel compare the whole month's income with the whole month's spending?
2. **What does the chart show when a past month is selected?** `DSH-R16` says the six months before
   the selected month are drawn as actual spending, and `DSH-R02` says the chart still shows the
   forecast months and never presents a past month as a forecast. For October 2026 this folder draws
   eleven bars: April to October 2026 actual, then November 2026 to February 2027 forecast. Confirm
   it, or say the history window stays anchored to the current month.
3. **Is Upcoming Bills always about now?** The panel is drawn as the next thirty days from the clock
   whatever month is selected, because `BIL-R33` names no month and an upcoming date is about now.
   Confirm, or say the panel should follow the month control.
4. **Should Categorized Spending mark a category above its own usual?** `DSH-R10` lists an over-usual
   state among the four, and no other panel of `008` could carry it; the mark would come from the fact
   `INS-R17` already computes. `shortfall.html` draws it as a pill against the Shopping row. Approve
   it, or delete the state and leave the sentence to the Insights screen.
5. **Seven panel routes, or the screen reading each owner endpoint directly?** The folder assumes
   decision **D17**, seven since the running balance gained a panel. Either answer changes slice 8.2 and
   nothing else in the folder moves with it.
6. **Is a screenshot-free check of the pixel work enough?** `DSH-S09` asks that the screen be usable at
   1280 pixels and at a phone width, and `PLAN.md` section 4 says pixel work is checked by these
   captures plus that scenario's test rather than by a screenshot test. The captures are at 1440 and
   390, and the layout's own breakpoint is 48rem, so a 1280 viewport keeps the wide arrangement.
   Confirm that this is the evidence you want, or ask for a 1280 capture as well.
7. **The open questions from phases 5, 6 and 7** (`docs/mocks/phase-05-bills/README.md`,
   `docs/mocks/phase-06-forecast/README.md`, `docs/mocks/phase-07-insights/README.md`) are unchanged
   by this folder, with one exception worth naming: phase 6's first question asked whether the
   dashboard should carry the past months the forecast excludes, and this folder answers it — the
   Dashboard page's chart is where they live (`FCT-R05`).

