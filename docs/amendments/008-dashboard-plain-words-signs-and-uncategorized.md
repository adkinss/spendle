# 008 — the Dashboard in plain words, spending without its minus, and money with no category

**Status: approved by the user on 2026-12-07, and applied to `specs/000-vision.md`,
`specs/004-categories.md` and `specs/008-dashboard.md`.** It amends `SPD-R08` (`000`), `CAT-R33`
(`004`), and `DSH-R09`, `DSH-R13` and `DSH-R20` (`008`). It adds no requirement, and adds the scenarios
`CAT-S36` and `DSH-S29` to `DSH-S31`. (The proposal's first line also named a `DSH-R29` that section 4
never defined; that was a slip in the header and is corrected here.)

## 1. The report

The member's instruction of 2026-12-07:

> "Perform the same analysis and modifications to the text on the Dashboard page, making the text easily
> understandable by a non-tech person, not sound like it was written by an architect, engineer, or AI,
> and be succinct (less is better). … The orange text doesn't look right in the 'Categorized Spending'
> box. … In 'Forecasted Spend', what does a negative amount mean? Does -$493.01 mean $493.01 spent? If
> so, should the minus be removed?"

Asked how far dropping the minus should go, the member chose: drop it wherever the heading already says
the money is going out (the spending tile, the category rows, the bill amounts), and keep it where
direction matters (income, net, the comparison, cash flow, the running balance).

## 2. What was wrong, besides the words

- **The orange line under a category.** It read *"over its usual ($0.00 a month, 100% above)"*. That is
  three faults in one line:
  - It wraps onto two lines in the narrow column.
  - "$0.00 a month" is wrong twice. The usual is what the last 3 months had spent *by this day of the
    month*, not a month's worth (`INS-R17`), and here it was nothing at all.
  - "100% above" nothing is a number with no meaning: the rule answers 100 whenever the usual is nothing.
- **"+$4,888.91" beside Uncategorized.** The row added up every transaction with no category, money in
  and money out together. Deposits with no category outweighed the spending, so a spending panel showed
  a positive number. That breaks `CAT-R31` ("income and spending SHALL never be netted against each
  other") and `CAT-R33`, which asks for *uncategorized spending*. And that deposit money is counted in no
  income figure either, so the Monthly Income tile is short by it without saying so (`SPD-R25`).
- **Raw dates.** The bill rows and the Cash Flow line print dates as `2026-11-19`.
- **A usual of nothing.** A household that started this month has nothing in the 3 months behind it, so
  every category over $50.00 is marked "over its usual". That is the Utilities and Dining marks in the
  member's screenshot. There is no usual yet to be over.

## 3. The new words

The figures are the mock household's. A line not listed here is unchanged.

| Where | Proposed |
|---|---|
| Under the title | "November 2026 at a glance. Last synced 14 Nov 2026, 19:00 (20 hours ago)." |
| Tile tags | actual · estimate · estimate |
| Monthly Income | "-$4,200.00 (-100.0%) from October 2026" |
| Monthly Income, with deposits that have no category | "+$4,888.91 more came in without a category. **Review**" |
| Forecasted Spend | "$3,932.96", then "$812.47 spent · $1,968.49 in bills · $1,152.00 estimated" |
| Cash Flow | "Lowest on 24 Nov 2026, before your pay on 25 Nov 2026. Everyday Checking, $402.30 today." |
| Chart head | "Last 6 months, then 4 ahead" |
| Chart legend | Spent · Bills due · Estimated |
| Running Balance legend | "Estimated balance" · "Zero: below it you're short" · "US dollars, -$64.20 to $2,735.80 · 15 Nov 2026 to 27 Nov 2026" |
| Running Balance, past month | "The estimate starts today, so there's nothing to show for a past month." |
| A bill's line | "Due soon · 19 Nov 2026 · Everyday Checking" (not `2026-11-19`) |
| Beside the bills count | "5 due in the next 30 days · See all" (the link was "All bills") |
| A category over its usual | "▲ $100.00 more than usual" on one line, in grey with an orange arrow |
| Categories with nothing spent | not listed |
| The categories head and its foot | "December 2026 · 63 transactions" in the head; the foot "63 rows counted this month · uncategorized spending keeps a row of its own." goes |
| A panel that failed | "Couldn't load this" · "The rest of the page is fine." · **Try again** |
| A panel that timed out | "No answer after 10 seconds" · **Try again** |
| Out of date | "Out of date: last synced 12 Nov 2026, 15:00. Anything since then is missing." |
| Waiting on the Owner | "Your bank connection needs attention, so this hasn't updated since 12 Nov 2026, 15:00." |
| Too little history | "Based on less than 3 months of history." |
| An account that stopped | "Everyday Checking hasn't updated since 20 Oct 2026, so some money may be missing." |
| Empty household | one short line per panel, e.g. "Connect a bank or import a file to see this month's spending." |
| No pay found | "No regular pay found yet. Connect a bank or import a file, and this will show how low your balance gets before payday." |
| Nothing due | "Nothing is due in the next 30 days." |
| AI summary, head | "asked for, not automatic" is removed |
| AI summary, before asking | "Get a short written summary of the numbers on this page." |
| AI summary, under it | "Written by example-small, 15 Nov 2026, 15:00." |
| AI summary, no answer | "The AI service didn't answer. Try again later." |
| AI summary, discarded | "It mentioned an amount that isn't on this page, so it wasn't shown." |

## 4. What changes in the specs

- **SPD-R08** *(amended, `000`)* Money SHALL be rendered with a currency symbol, thousands separators, two
  decimals, and an explicit sign for negative values and deltas, in tabular figures so columns align.
  **Where a heading already says the amounts under it are money going out (a spending total, a
  category's spending, a bill), money out SHALL be drawn without its minus and money in SHALL keep its
  plus.** The stored value keeps its sign everywhere (`SPD-R03`). Income, a net, a change and a balance
  always show their sign.
- **CAT-R33** *(amended, `004`)* Uncategorized spending SHALL be reported separately from the categories,
  **and money coming in with no category SHALL be reported separately from that spending, so the two are
  never netted against each other (`CAT-R31`)**, and an incomplete categorization is visible rather than
  hidden (`SPD-R25`).
- **DSH-R09** *(amended)* follows `SPD-R08` as amended.
- **DSH-R13** *(amended)* adds: **when money came in with no category in the selected month, the panel
  SHALL say how much, with a way to review it, because that money is in no income figure (`CAT-R33`,
  `SPD-R25`).**
- **DSH-R20** *(amended)* adds: **a category with nothing spent in the month SHALL NOT be listed. A
  category past the household's usual (`INS-R17`) SHALL say, on one line and without a percentage, how
  much more it has spent than usual so far. It SHALL carry no such mark when its usual is nothing,
  because there is no usual to be over.**

The scenarios it adds:

- **CAT-S36** *(R33)* GIVEN November rows of -4000 and +50000 with no category, WHEN the month's totals
  are read, THEN uncategorized spending is -4000, uncategorized money in is +50000, neither is in the
  other, and the count of uncategorized rows is 2.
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

## 5. What the change touches

- **Backend.**
  - `categories/domain/totals.py`: `UncategorizedTotal` keeps the spending in `amount` and gains
    `income`. `monthly_totals` puts each row with no category on the side its sign says.
  - The categories route answers `uncategorized.income_minor`. `MonthTotals` carries the uncategorized
    money in, and the dashboard's income panel answers it as `uncategorized_income_minor`.
  - The dashboard drops an over-usual mark whose usual is nothing.
- **Frontend.**
  - The Dashboard's tiles, panels and wording get the new words and signs. Dates read "19 Nov 2026", the
    category list leaves out categories with nothing spent, and the over-usual mark is one short line.
  - The AI summary card gets its new words.
  - The Categories page shows uncategorized money in under *Income this month*.
- **Tests.**
  - Each new scenario gets a test named after it, written and seen failing first.
  - Tests that pin the old words move to the approved ones, and the handoff names each one. What they
    check stays the same.
- **Not touched.** Every figure and how it is worked out, the Insights page and its rule (`INS-R17` still
  raises its finding there), the Forecast page, the Bills page, and the stored signs.

## 6. Three limits, stated now

- **On the Dashboard, a usual of nothing is not marked, but `INS-R17` is unchanged**, so the Insights page
  still lists those categories as above their usual. Changing the rule itself would be a `007` amendment,
  and it is not part of this one.
- **The minus goes only where the heading says the money is going out.** Every other screen keeps it.
- **"63 transactions" counts every row the month's figures were made of, income included.** That
  is the count `CAT-R32` already returns.

## 7. The mocks

These pages carry the new words and signs, and are re-rendered. Once approved, they are the reference:
- `docs/mocks/phase-08-dashboard/`: `dashboard.html`, `shortfall.html`, `empty.html`, `stale.html`,
  `states.html` and `past-month.html`.
- `docs/mocks/phase-10-narration/`: `summary.html`.
