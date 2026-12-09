# Phase 6 mocks — the forecast

These are the screens of `specs/006-forecast.md` (code `FCT`), drawn before any of them is built.
Phase 6 implements all 28 of the spec's scenarios, and **approval of this folder is the gate before
any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Approved on 2026-12-03.** Nothing in `frontend/` was written from these pages before that approval,
and no UI test names a screen until it came; the nine pages, the twenty-seven images and the thirteen
decisions below are the reference the build follows.

**Amended on 2026-12-07, and approved by the user the same day.** `forecast.html` lost the caption
above its chart, and its note under the legend became one plain line: *"Each bar is one month's
spending, and the number above it is the total of all three parts. Income is in the table below, and
past months are on the Dashboard."* The caption had sat where a tall bar's total is drawn, and the
built page drew that total over it. The legend names the three kinds, so the note no longer repeats
them. Decisions 2 to 4 below still hold; only their wording on the page changed.

**Amended again on 2026-12-07, and approved by the user the same day** (D45,
`docs/amendments/006-forecast-plain-words-and-next-sync.md`). The page's words were rewritten
plainly: the line under the title, the notes under the periods, the table and the statement, the
statement itself and its five labels. In `basis.html`, the "How fresh the input is, and what may be
named as missing" panel became one line: *"Last synced 14 Nov 2026, 19:00 (20 hours ago). Next sync
in 15 hours."* Decision 12's table is no longer drawn, but its rule (`FCT-R14`, `FCT-R25`) still
holds. The phone capture of `periods.html` still squeezes the strip into two columns, as it did
before this change. The built page draws the strip as one column below 640px.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-06-forecast
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

**The capture is the first 1440x900 of a page, and that shaped this folder.** Each screen is a page
of its own and each is drawn to be read whole in one capture, because a panel below the fold is not
in the PNG at all — which is how phase 4's review found the fault it did, and how this folder's own
first render found the same fault twice (see "What the first render changed"). The phone captures
scroll in the way a reader would.

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the panels, the banners, the pills, the tiles, the skeletons and
the money table are the ones already approved, and the logo is the same
`../phase-00-foundation/logo.svg`. `forecast.css` holds only what these screens add: the Spends &
Forecast chart and its legend, the strip of the four periods, the kind-of-figure marks and the panel
a basis statement is read in. The sub-navigation, the scrolling table, the state pills and the
two-members panel are repeated from `../phase-05-bills/bills.css` rather than imported, because a mock
folder is read and rendered on its own; in the application they are components declared once under
`frontend/src/components/ui/`.

**Every figure in this folder is internally consistent**, and the basis statement on `basis.html` is
generated from the same numbers the chart, the period table and the committed/projected pages show
(`FCT-R29`). The household is a fixed one: a clock of 15 November 2026 and zone `America/New_York`;
four periods, November 2026 to February 2027; three complete months behind them, August to October
2026; 6 confirmed bills and one paused; and 11 categories with variable spending.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `forecast.html` | The Forecast page: the Spends & Forecast chart, one bar per period, each split into actual, committed and projected amounts, with the period in progress outlined and saying "16 days left", and the legend that names the three kinds | `FCT-R01`, `R05`, `R22`, `R23`, `R26`; `FCT-S01`, `S03`, `S04` |
| `periods.html` | The four periods: a strip carrying each period's actual, committed and projected spending, and the table of every figure — income and spending, each split by kind — with the running month marked and carrying 14 days elapsed and 16 remaining | `FCT-R01`, `R02`, `R05`, `R06`, `R16`, `R26`, `R31`; `FCT-S01`, `S02`, `S03`, `S05`, `S06`, `S23` |
| `committed.html` | November's committed figure taken apart: every occurrence it sums, with its state, the reason it counts, and the total as a row of the same table | `FCT-R08`, `R11`, `R12`, `R13`; `FCT-S07`, `S08`, `S11`, `S14` |
| `excluded.html` | The four ways an occurrence is not counted: paid, skipped, on a paused bill, or on an account the member may not read — and the overdue rule, which counts rather than excludes | `FCT-R09`, `R10`, `R11`, `R12`, `R14`; `FCT-S09`, `S10`, `S13` |
| `projected.html` | December's projected spending, category by category: each category's three-month average, less its committed part, and the eleven figures that sum to the total | `FCT-R15`, `R16`, `R17`, `R18`, `R21`; `FCT-S15`, `S16`, `S17`, `S18`, `S19` |
| `income.html` | Projected income, computed the same way from the `INCOME` categories, with its own months and its own total | `FCT-R19`, `R20`, `R21`; `FCT-S20` |
| `basis.html` | What the forecast says about itself: the basis statement in plain words with each of its parts beneath it, the age of the last successful sync, and the line between an absence it may name and an account it never names | `FCT-R25`, `R28`, `R29`, `R30`; `FCT-S22`, `S26`, `S27`, `S28` |
| `states.html` | The three states a reading can be in: loading, no history to project from (every projection zero, and said so), and a sync that is three days stale | `FCT-R04`, `R18`, `R24`, `R30`; `FCT-S19`, `S22`, `S25` |
| `viewer.html` | Who reads what: two members' forecasts side by side, the fifth bill that is in one and silent in the other, and the guarantees — deterministic, read-only, whole minor units, never stored, one computation | `FCT-R14`, `R22`, `R23`, `R24`, `R27`, `R31`; `FCT-S13`, `S21`, `S24`, `S25` |

**The rest of the spec is tested, not drawn**, and that is deliberate: `FCT-S12`'s unaccepted price
change moving a committed amount only when a member accepts it, `S24`'s change refused by role, and
`S27`'s comparison of the basis statement against its own figures are facts about an answer or a
database, and no pixel shows them. Each is named by a test, and the coverage check requires it.

## Decisions to approve, all reversible

1. **The Forecast destination is one page with three sections, and no sub-navigation.** Bills carries
   four panels and so carries a sub-navigation; the forecast is one answer, drawn as a chart, a table
   and a statement, so a second level of navigation would have nothing to say.
2. **The chart draws spending only, as magnitude.** The supplied mock's panel is a spend chart
   ("Spends & Forecast"), and income is a figure of the period table and a page of its own
   (`income.html`). Drawing income as well would double the chart without adding a fact.
3. **The three kinds are told apart by shape as well as colour**, and named in the legend: actual is
   solid cyan, committed is solid violet, projected is hatched. The three are never added together
   silently, which is what `FCT` section 2 requires (`SPD-R22`).
4. **The figure above a bar is the three parts summed, and says so.** The spec returns the three
   kinds (`FCT-R26`) and the chart stacks them, so the total is labelled as a total rather than left
   for a reader to infer.
5. **The period in progress is outlined, pill-marked "In progress", and carries its days elapsed and
   days remaining** — 14 and 16 at this clock — because a partly-done month is a weaker claim than a
   whole one (`FCT-R02`).
6. **The period table has no "total" column.** The spec returns income, spending, actual, committed
   and projected per period; the chart's bar is where a sum is drawn, and a second total in the table
   would be a figure with no requirement behind it.
7. **A period that has not started shows an em dash, not `$0.00`.** Nothing has happened there yet,
   and `SPD-R25` prefers an absence to be stated rather than implied by a nought.
8. **A committed figure is drawn as the occurrences it sums, with the total as a row of the same
   table.** `FCT-R13` requires the answer to carry the bills and occurrences that produced it, and a
   total with its bills out of sight is exactly the figure that requirement exists to prevent.
9. **An occurrence past and unpaid is counted, and is drawn as the exception it is** (`FCT-R11`): the
   RENT row is overdue and counts, and `excluded.html` says so, because "overdue" and "not counted"
   read alike and are opposites.
10. **A category whose whole average is a committed bill is left out of the eleven rather than drawn
    as a row of noughts** (`FCT-R17`): Housing projects zero here, and the note names it.
11. **The basis statement is drawn as a quotation of the forecast's own answer, with each of its
    parts beneath it**, because `FCT-R29` generates it from the figures and a sentence and a total
    built separately are a sentence and a total that can drift apart.
12. **The four ways of not counting are rows of their own, and "an account you may not read" is drawn
    as a silence rather than an absence** (`FCT-R14`, `SPD-R12`). The difference between the two is
    the whole of the rule and is easy to lose in a sentence.
13. **A past month is not drawn anywhere.** `FCT-R05` excludes it from a forecast, and the mock's own
    twelve-month history belongs to the dashboard's chart (`008`, phase 8); the Forecast page's chart
    covers the horizon and says so.

## What the first render changed

Two faults, both caught by looking at the PNG rather than by reading the source — which is the reason
this folder is rendered before it is approved:

- **`committed.html` and `projected.html` each had a second panel below the fold.** The
  bill-by-bill table and the category table are each tall enough to fill the capture on their own, so
  the "four ways an occurrence is not counted" and the "income, projected the same way" panels were
  invisible. Each moved to a page of its own — `excluded.html` and `income.html` — and both pages now
  read whole in one capture.
- **`states.html` and `viewer.html` overflowed by roughly a line.** The loading skeleton was cut on
  the first and the guarantees table's last row on the second, so the skeleton is shorter and two
  captions and a note were tightened. Nothing was dropped.

## What is deliberately not here

- **No budgets, no progress ring, no "over budget" and no monthly-progress tile.** Version 1 has no
  budgets (`000` section 5, `D9`); the mock's own *Progress to Plan* and *Monthly Progress* are not
  built, and a forecast is measured against the household's history instead.
- **No savings target or "potential savings" tile.** That is the dashboard's (`DSH-R24` since the
  amendment of 2026-12-04, `DSH-R15` before it — the dashboard's third panel is now a pay period's
  *Cash Flow* low point, not a calendar month's surplus).
- **No past months on the chart.** `FCT-R05`; the dashboard owns history, and drawing it here would
  put a month in a forecast that the spec excludes.
- **No insight, dashboard or narration panel.** Phases 7 to 10 own those.
- **No stored forecast and no editing of anything.** Reading a forecast changes nothing (`FCT-R24`),
  and every page here has no control at all, for any role.
- **No second currency, no goal, no loan amortization and no horizon longer than four months.** Out
  of scope by `006` section 1.

## Open questions this folder puts to you

1. **Should the Forecast page show the past as well as the horizon?** The supplied mock's chart draws
   twelve months of actual spend with the forecast laid over it. `FCT-R05` says a past month is not
   in a forecast and that the chart's past months come from the categories endpoint; this folder
   follows the spec and draws the horizon only. If you want history on this page it needs a
   requirement, and it would duplicate the dashboard's chart.
2. **Is the running month's projected income meant to be scaled?** `FCT-R16` says the current month's
   projection is scaled by the days that remain, and `FCT-R19` applies the same arithmetic to income.
   The effect, drawn on `periods.html` and `income.html`, is that a month can show a whole month's
   actual income beside a part-month projection. That is the model the spec states, but it is the one
   place where the three kinds read oddly side by side, and it is worth confirming.
3. **Should the basis statement appear on every screen, or only on its own?** It is drawn once, with
   its parts, and summarised in a line under the chart. If it should sit on the Forecast page in full
   the layout changes.
4. **The four questions still open from phase 5** (`docs/mocks/phase-05-bills/README.md`): the missing
   un-skip act (`BIL-R30`), whether `BIL-R34`'s "accept a suggested match" is the hand link or an act
   of its own, whether a closed-and-unpaid date keeps the bill's own next due date behind it, and the
   two amendment proposals from slices 5.2 and 5.4.
5. **Raised by slice 6.4's build: what does `FCT-R15` mean by "the average monthly committed amount of
   the same category over those months" — what a bill *cost* in them, or what is still *owed* for
   them?** The slice built the first: the bill's expectations for those months, paid or not, because
   that is the money already inside the category's average, and it is the only reading under which the
   rule's own reason ("so a bill already counted as committed is never counted twice") holds. The
   second is `FCT-R08`'s reading, under which a paid date is committed nowhere (`FCT-R10`), and it
   would make the subtraction a nought for every subscription the household is already paying — while
   the figures on `projected.html` above assume the first (a -95.99 average less a -15.99 commitment
   projecting -80.00). If you read it the second way, the change is one predicate, one call site and
   one test.




## What the plain-words pass changed

**Every sentence on these pages was reworded** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, section 4, parts 1 to 3). The committed month
is drawn as **What a month owes**, projected spending and income in the same voice as each other, and
`excluded.html` is **What's left out**: each reason a payment is left out is one word, and the column
the spec called a state is a **Status**. The figures, the counts and the rows a member reads are
unchanged, so the numbers on these pages still match the dashboard's own.

**Finished on 2026-12-09, in slice 15.2.** The rows the first redraw of this pass left behind are
corrected and the folder is rendered again. `committed.html` draws its panel title as the count and the
total — *4 bills, −$1,968.49* — with the two lines of an overdue date's reason, and *Total (4 bills)* as
its last row. `projected.html` and `income.html` carry the four sentences the sheet's 4.2 names,
*Averaged over Aug–Oct 2026. Only the 16 days left in November are estimated. …* `excluded.html` lost
its stale paragraph, and the section the sheet's 4.3 draws — **Overdue, still counted**, with *counted
in November* — is on the page, which the first redraw had left off. Nothing here is re-argued: every
word is the sheet's own, and the built screens in `frontend/src/features/forecast/` are drawn from
these pages.

