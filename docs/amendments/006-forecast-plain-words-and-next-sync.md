# 006 — the Forecast page in plain words, and when the next sync is

**Status: approved by the user on 2026-12-07 ("All approved"), and applied to `specs/006-forecast.md`
in the same change.** It amends `FCT-R28` and `FCT-R30`, adds `FCT-R39`, and adds the scenarios
`FCT-S35` to `FCT-S38`.

## 1. The report

The member's instruction of 2026-12-07, after the chart's own note was rewritten:

> "Review the wording for the various descriptions on the page and improve on them like it was for the
> 'Spending across the horizon' box … Also, right justify the Income and Spend titles in the last 5
> columns of the table. … Is the 'How fresh the input is, and what may be named as missing' box
> necessary? It would be better to replace the entire box with simply the last successful sync date and
> time and the amount of time left before next sync. When rewording the text, it needs to be easy to
> understand by a non-technical person. It needs to not sound like AI. It needs to not sound like it
> was written by an architect or engineer. Less is better."

Asked how the next sync should be found, the member chose to have the server name it (2026-12-07).

## 2. The new words

Each line replaces the one above it on the built page. The figures are the mock household's.

| Where | Proposed |
|---|---|
| Under the *Forecast* title | "Money coming in and going out, this month and the next three (November 2026 to February 2027)." |
| Under *The horizon at a glance* | "Months that haven't started show a dash, because nothing has been spent yet. For November, only the 16 days left are estimated." |
| Under *Every figure, by period* | "Select an amount to see what's in it. Paid, skipped and paused bills aren't included. **See what's left out**" |
| *The basis statement* | "4 bills are due this month (-$1,968.49). Other spending averages -$2,160.00 a month across 11 categories, over the last 3 months (August to October 2026). Income is estimated from the same months." |
| The five figures under it | Bills due · Bills total · Months used · Spending categories · Other spending a month |
| Under the statement | "These are the same numbers the chart and the table use." |
| *How fresh the input is, and what may be named as missing* | The box goes. One line takes its place: "Last synced 14 Nov 2026, 19:00 (20 hours ago). Next sync in 15 hours." |

The mock household reads its forecast at 15:00 on 15 November, with a sync hour of 06:00.

The statement's other cases are where "no bills plus … across no categories" came from. Each part gets
a short sentence of its own, and the statement never says a count of nothing:

| Case | The statement says |
|---|---|
| One bill | "1 bill is due this month (-$15.99)." |
| No bills | "No bills are due this month." |
| One month of history | "… over the last month (October 2026)." |
| History, but nothing else spent in it | "Nothing else was spent over the last 2 months (September and October 2026), so no other spending is estimated." |
| No history at all | "There isn't a full month of history yet, so other spending and income can't be estimated." |

The sync line's other cases:

| Case | The line says |
|---|---|
| Never synced, but a connection can sync | "Nothing has synced from your bank yet. Next sync in 15 hours." |
| No connection can sync (none set up, or each one waiting on its Owner, `SYN-R26`) | "Last synced 14 Nov 2026, 19:00 (20 hours ago). No sync is scheduled." |
| Neither | "Nothing has synced from your bank yet. No sync is scheduled." |
| Under an hour to go | "Next sync in less than an hour." |

## 3. What changes in the spec

- **FCT-R28** *(amended)* The example becomes the new sentence: "6 bills are due this month (-1,240.00).
  Other spending averages -2,140.00 a month across 11 categories, over the last 3 months …". One rule is
  added: **a part with nothing in it SHALL be said in a plain sentence of its own, and the statement
  SHALL NOT state a count of nothing ("no bills", "no categories").** What the statement names stays the
  same: the bills and their total, the months averaged, and the categories and their total.
- **FCT-R30** *(amended)* A forecast SHALL state how fresh its synced input is, by naming the last
  successful sync and its age, **and SHALL name when the daily sync is next scheduled and how long until
  then: the household's sync hour today if it has not passed, otherwise tomorrow (`SYN-R21`). When no
  connection can sync (`SYN-R26`), it SHALL say that no sync is scheduled.** The server works this out,
  not the screen (`SYN-R46`).
- **FCT-R39** *(new)* In the table of every figure by period, the headings of the five money columns
  SHALL be right-justified like their figures, so each heading sits over its numbers (`SPD-R08`, as
  `ACC-R62` does for the accounts tables).

The scenarios it adds:

- **FCT-S35** *(R30)* GIVEN a sync hour of 06:00 in `America/New_York` and an active connection, WHEN the
  forecast is read at 2026-11-15T00:00Z (19:00 on the 14th, local), THEN the next sync is 06:00 on
  15 November local (11:00Z), 11 hours away; and WHEN it is read at 2026-11-15T09:00Z (04:00 local),
  THEN the next sync is 06:00 that same day, 2 hours away.
- **FCT-S36** *(R30)* GIVEN the household's only connection waiting on its Owner (`PAYMENT_DUE`), and
  separately GIVEN no connection set up at all, WHEN the forecast is read, THEN no next sync is named
  and the answer says that none is scheduled.
- **FCT-S37** *(R28)* GIVEN no bill due in the month and no complete month of history, WHEN the basis
  statement is read, THEN it says "No bills are due this month." and that there is not a full month of
  history yet, and it says neither "no bills" as a count nor "no categories".
- **FCT-S38** *(R39)* GIVEN the Forecast page, WHEN the table of every figure by period is drawn, THEN
  the five Income and Spend headings are right-justified and the Period and Status headings are not.

`FCT-R25` stays as it is. The forecast still names only what a viewer could tell is missing: the
statement says when there is too little history, and the sync line says when nothing has synced. The
table that explained this rule goes, but the rule itself stays.

## 4. What the change touches

- **Backend.**
  - `spendle/shared/domain/timezone.py` gains the next instant of an hour of the household's day:
    today's if it has not passed, otherwise tomorrow's. It counts by the local date, so a clock change
    cannot skip or repeat a day.
  - `SyncedData` gains the daily sync hour, or nothing when no connection can sync. It is read by
    `ReadTheLastSuccessfulSync`.
  - The forecast's `Freshness` works out the next sync from that hour and the read's own instant, so the
    answer has only one "now".
  - `FreshnessFacts` gains `next_sync_at` and `seconds_until_next_sync`.
  - `BasisStatement.as_words` says the new sentences.
- **Frontend.** `ForecastScreen.tsx` gets the new words and the right-justified headings, and its
  freshness section shrinks to the one line. `wording.ts` says that line.
- **Tests.** Each new scenario gets a test named after it, written and seen failing first. Tests that
  check the old wording move to the approved words, and the handoff names each one:
  - `backend/tests/unit/forecast/test_basis.py`
  - `backend/tests/integration/forecast/test_basis.py` and `test_api.py`
  - `ForecastScreen.test.tsx` and its fixture

  What those tests prove stays the same: the figures in the sentence, and that the sentence is built
  from them.
- **Not touched.** The Dashboard's own sync line, the four screens that take a figure apart, and every
  figure and how it is worked out.

## 5. One limit, said now

The next sync it names is the **schedule**: the household's sync hour, today or tomorrow. Take a server
that was off at 06:00. Once 06:00 has passed, the line names tomorrow, but the sync still runs as soon
as the server is back. So the sync can come sooner than the line says, but never later than the
schedule. Once it has run, the line is right again.

## 6. The mocks

`docs/mocks/phase-06-forecast/forecast.html`, `periods.html` and `basis.html` carry the new words. In
`basis.html` the box is replaced by the one sync line. They are re-rendered, and once approved they are
the reference.
