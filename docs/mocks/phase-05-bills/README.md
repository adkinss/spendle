# Phase 5 mocks — bills and subscriptions

These are the screens of `specs/005-bills.md` (code `BIL`), drawn before any of them is built.
Phase 5 implements all 37 of the spec's scenarios, and **approval of this folder is the gate before
any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Approved on 2026-12-02.** Nothing in `frontend/` was written from these pages before that approval,
and no UI test named a screen until it came; the eleven pages, the thirty-three images and the fifteen
decisions below are the reference the build follows.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-05-bills
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

**The capture is the first 1440x900 of a page, and that shaped this folder.** Each screen is a page
of its own and each is drawn to be read whole in one capture, because a panel below the fold is not
in the PNG at all — which is how phase 4's own review found the fault it did. The bills list is ten
rows and the viewport holds nine of them; every other page is drawn to fit, and the phone captures
scroll in the way a reader would.

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the panels, the banners, the pills, the tiles and the money table
are the ones already approved, and the logo is the same `../phase-00-foundation/logo.svg`. `bills.css`
holds only what these screens add: the Bills destination's own sub-navigation, the state a date is
shown as, the table of a bill's dates, the findings a detection run left, the price history, the
panel a payment is linked in and the panel two members' scopes are compared in. The sub-navigation,
the form fields, the scrolling table and the pills are repeated from `identity.css`, `accounts.css`
and `categories.css` rather than imported, because a mock folder is read and rendered on its own; in
the application they are components declared once under `frontend/src/components/ui/`.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `bills.html` | Bills: the household's ten bills in the order their next date falls due, each with its cadence, its expected amount, its next date, its state and the account and category behind it — including an overdue one that says so in words, a paused one, one on a private account and one with no account at all | `BIL-R10`, `R13`, `R15`, `R21`, `R31`, `R36`, `R37`; `BIL-S13`, `S31`, `S35`, `S36` |
| `upcoming.html` | Next 30 days: the twelve dates the bills fall due on between 30 November and 30 December 2026, in date order, each naming its bill, amount, date, state and account; and the two ways a date can be behind — due soon with its window still open, and overdue once it has closed | `BIL-R18`, `R29`, `R31`, `R32`, `R33`; `BIL-S27`, `S28`, `S30`, `S31` |
| `candidates.html` | To confirm: the four groups detection found, each drawn as its evidence — the merchant, the account, the cadence and the day it keeps, how many rows the run saw, the amount of the most recent one and when it was last seen — with Confirm and Dismiss, and what a run does and does not write | `BIL-R01`–`R09`, `R11`, `R14`; `BIL-S01`, `S02`, `S04`, `S06`, `S09` |
| `confirm.html` | One finding: the sheet a member confirms it in, with the four facts `BIL-R14` prefills marked as prefills and editable, the twelve dates it will work out, the finding's last row behind the first of those dates, and the refusal when another member has answered it already | `BIL-R11`, `R14`, `R16`, `R17`, `R23`; `BIL-S10`, `S15` |
| `dismissed.html` | Dismissed: the three groups a member has answered with "no", each against its merchant, account and cadence, with who dismissed it, when, the date it may be proposed again, and the restore that ends it; and the empty state | `BIL-R11`, `R12`; `BIL-S11` |
| `bill.html` | One bill: NETFLIX's whole record — every fact `BIL-R10` names, the match text and the tolerance among them — and its twelve dates with the state of each, the payment behind the settled one, and the Skip and Unlink acts | `BIL-R10`, `R16`, `R19`, `R26`, `R27`, `R29`, `R31`; `BIL-S15`, `S21`, `S24`, `S25` |
| `prices.html` | A bill's price history: the one entry it holds — recorded, not applied — with the bill's expected amount still the old one beside it; and the same entry after accepting, with what moves and what does not | `BIL-R20`, `R34`, `R35`, `R38`; `BIL-S33`, `S34`, `S37` |
| `link.html` | Linking a payment by hand: the four transactions near the bill's dates that did not pay one, each with the condition of `BIL-R22` it failed, and the unlink and the pair it is remembered as | `BIL-R22`, `R26`, `R27`, `R34`; `BIL-S19`, `S22`, `S25` |
| `bill-form.html` | Adding a bill by hand and changing one: the same fields twice, once empty and once with NETFLIX's values, including the one-off with its single date, the tolerance, and what a pause does and does not do | `BIL-R13`, `R19`, `R20`, `R21`, `R23`; `BIL-S12`, `S14`, `S17`, `S18` |
| `states.html` | All six states side by side with what each is read from, and a paused bill kept whole — its dates, its history and its paid rows | `BIL-R21`, `R29`, `R31`, `R32`; `BIL-S27`, `S28`, `S29`, `S30`, `S32` |
| `viewer.html` | Who reads what: a Viewer's own view of the list with every control absent rather than disabled, the refusals by role named, two members' scopes side by side with the private-account bill in one and not the other, and the three states a read can be in | `BIL-R15`, `R36`, `R37`; `BIL-S13`, `S35`, `S36` |

**The rest of the spec is tested, not drawn**, and that is deliberate: `BIL-S03`'s third row that
brings a candidate into being, `S05`'s four wild amounts that make none, `S07`'s transfer pair and
"leave out of reports" pair, `S08`'s two accounts, `S16`'s six-day-early payment that pays a monthly
bill and does not pay a weekly one, `S20`'s exact-match refusal and its other-account case, `S23`'s
three ways a transaction arrives, `S26`'s untouched category, payee, note and amount, and `S29`'s
skipped amount leaving the committed total. Each is a fact about a row, an answer or a database, and
no pixel shows it. Each is named by a test, and the coverage check requires it.

## Decisions to approve, all reversible

1. **The Bills destination carries its own sub-navigation: Bills, To confirm, Dismissed, Next 30
   days.** The rail's five destinations and the header are unchanged, and this is the arrangement
   phase 3 used for a connection's two screens and phase 4 for a category's rules. "Next 30 days" is
   its own item because `BIL-R33`'s list has no other home: the dashboard draws a panel of it in
   phase 8, and this is where the list itself lives.
2. **No count of findings is drawn on anything.** Phase 4's count had `CAT-R26` behind it; `005`
   names no such count, and phase 4's review removed exactly this kind of figure — one with no
   requirement behind it.
3. **The list is ordered by the next date each bill falls due, soonest first.** The read answers
   oldest first, and the order a member reads is the soonest first; the order is a screen's decision
   and not a stored fact.
4. **The next-date cell carries the state of that date in words (`BIL-R31`)**, which is how an
   overdue bill is visible in the list at all. **This is the first thing these pages ask the build
   for:** the list answers bills, and the state of a bill's next date is the states read's answer,
   one per bill. Slice 5.7 either asks it per bill or the list's own read grows the fact.
5. **A bill's account and category sit under its name** rather than in columns of their own, which is
   also where `BIL-R36`'s scope is read at a glance.
6. **A paused bill stays in the list with its own state**, and a bill's `DISMISSED` state is not
   drawn anywhere: nothing in `005` moves a confirmed bill to it — `R11` and `R12` dismiss a
   *candidate* — which slice 5.2 recorded in `BillState`'s own docstring.
7. **The six states differ by word and by shape, not by colour.** A paid date is a solid outline, a
   due-soon one a dashed alert, an overdue one filled, a skipped or paused one dashed in grey. Two
   pairs share a colour and are still told apart, and every row is readable with colour thrown away
   (`SPD-R34`, `BIL-R31`).
8. **A price is drawn as recorded rather than applied**: the history shows the entry with the bill's
   own expected amount still the old one beside it, and accepting is drawn as a second state of the
   same entry that says what moves — the open dates — and what does not — the date already paid
   (`BIL-R34`, `BIL-R35`, `SPD-R18`).
9. **A finding is drawn as its evidence**, with the four facts `BIL-R14` prefills marked as prefills
   and every one of them editable, and the run's own two instants behind it.
10. **Linking is drawn as suggestions with reasons, not as a search.** Each transaction near a date
    that did not pay it carries the condition of `BIL-R22` it failed, and `BIL-R34`'s "suggested match
    the tolerance refused" is the first of them. **This is the second thing these pages ask the build
    for:** a read of the transactions near a date that did not pay it, with the condition each failed.
11. **The tolerance is drawn as the two amounts it means** — `$14.39 to $17.59` beside the ten per
    cent — because the amount is what a member weighs, and `BIL-R23`'s exact match is the same field's
    other value rather than a separate checkbox.
12. **The empty state's two ways in are the two the spec gives**: confirm one of the findings
    detection made, or add a bill by hand (`BIL-R11`, `BIL-R13`).
13. **A Viewer sees no controls at all**, and every act refused by role is named once on the sheet.
    A screen full of disabled buttons explains nothing — phase 1's decision 4 and phase 4's decision
    5, kept.
14. **Scope is drawn as two members' lists side by side**, and the line that marks the missing bill
    belongs to the sheet and not to a screen: an absence that explains itself tells a member what
    they may not see (`SPD-R12`).
15. **On a phone the tables scroll inside their panels and the sub-navigation wraps**, so no column of
    a record is dropped and every row action stays reachable — phases 1 and 2's decisions, kept.

## What the first render changed

One fault, caught by looking at the PNG rather than by reading the source — the reason this folder is
rendered before it is approved:

- **The dates table's two buttons wrapped onto two lines**, which doubled the height of every one of
  the twelve rows of `bill.html` and pushed half the schedule below the capture. The table had been
  drawn in the two-thirds column of a split layout, and `Link a payment` and `Skip` together were
  wider than its action cell. The table is now the full width of the page with the bill's own facts
  below it, and all twelve rows read in one capture, one line each.

## What these pages asked the build for, and what it answered

Three reads the pages imply, which the API did not answer when this folder was drawn. They were
written in slice 5.7's first half (`PLAN.md`), so the screens over them read an API that already
knew the answer:

1. **The state of a bill's next date, for the list** (decision 4). `ReadBillsWithNextDates` answers
   each bill with the date it falls due on next and that date's state, soonest due first — nothing for
   a bill whose every date has been answered.
2. **The payments near a date that did not pay it, with the condition each failed** (decision 10).
   `ReadLinkCandidates` answers the rows inside the date's window with the conditions each failed; the
   four reasons these pages draw are the four that read can give, because the window is where it looks
   rather than something it reports.
3. **The findings nobody has answered.** `ReadCandidates` answers the proposals no bill has come from
   yet, in the member's own scope, and `ReadDismissals` answers the groups answered "no" with the
   window each holds.

## What is deliberately not here

- **No count or money total of committed bills.** Committed money is the forecast's page
  (`FCT-R08`, phase 6); a total drawn here would be a figure with no requirement behind it.
- **No un-skip control.** `BIL-R30` gives a member the skip and names no way back, so no screen
  invents one. It is one of the questions below.
- **No notification, reminder, email or push.** Out of scope by `005` section 1.
- **No contact with a provider, no cancellation, no negotiation.** Also out of scope, and it is the
  business model of a tool `docs/research/discovery.md` describes rather than ours.
- **No audit-trail screen.** `BIL-R38` writes every act into the trail phase 1 drew, and that screen
  already lists acts with their member.
- **No transaction editor.** The transaction behind a payment is read here and edited in the
  transactions area (phase 2), which also owns its category and its split.
- **No forecast, dashboard, insight or narration panel.** Phases 6 to 10 own those, and the forecast
  is the only place committed money is summed.
- **No `DISMISSED` bill state**, for the reason decision 6 gives.

## Open questions this folder puts to you

1. **Nothing takes a skip back.** `BIL-R30` names the skip and no un-skip, and slice 5.5 refused the
   mirrored act for the same reason it refuses this one: a link to a date a member has skipped is
   refused rather than clearing their skip. So a member who skipped a date they later paid has no way
   back but a spec amendment. A "restore this date" act needs a requirement of its own.
2. **`BIL-R34`'s "accept a suggested match"** is drawn as the hand link (`BIL-R26`), which is the only
   act `005` states for tying an amount to a date. If you want a distinct "accept the suggestion" act,
   it needs a requirement; if you do not, the sheet's wording stands as it is.
3. **Nothing rolls a bill's next due date forward.** The list shows PHONE's next date as 22 November
   2026 with its window closed, while the same bill's schedule already holds 22 December. That is
   slice 5.3's open question, and it is visible here for the first time: is a closed-and-unpaid date
   the "next" date until a member acts, or should a past date move the bill's own next due date on?
4. **The two amendment proposals still open from slices 5.2 and 5.4**, written in `PLAN.md`'s notes
   for those slices and not yet answered.

## What the plain-words pass changed

**Every sentence on these pages was reworded, and every act is the act it was** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, sections 1 to 3). A bill's *cadence* is **How
often**, an *expected amount* is **Amount**, *One-off* is **Once**, *Annual* is **Yearly**, a proposal
is a **suggestion** rather than a *finding*, and the next-thirty-days list is **Bills due in the next 30
days** with a **Status** column. *Due in 3 days* and *Due today* keep their words and *3 days past*
became *3 days late*, so the days a bill names are still named. The screens are drawn by these pages;
the words they repeat live in `wording.ts` when they are built.

**Slice 15.1 finished the rows the first redraw left** (2026-12-09, the same day). The list's six
columns became the five of section 3.1 with no *Actions* column, because a bill's own name is the link
— *Cadence · Expected · Next date · State* are **How often · Amount · Next due · Status** here and on
`viewer.html`, `states.html` and the bill's own dates table, whose *Expected · State · What paid it*
are **Amount · Status · Paid by** and whose unanswered cell is a dash rather than "nothing yet". A
failed read is one short banner — **Couldn't load your bills.** and **Try again**, with the server's
own sentence gone — on `viewer.html`. `candidates.html` names its first column **Suggestion**, puts the
amount before the word (*latest −$13.99*), and drops the panel about what a run does, which section 3.2
replaces with one sentence. `confirm.html` drops every prefill hint but *these come from the
suggestion*, keeps **Optional** on the category, and replaces its two panels with *Twelve due dates,
counting on from the first...* and *Confirming saves the bill, its twelve due dates and one line in the
Activity log.* `bill.html`'s subtitle is the three facts and no sentence, its *Allowed difference* is
**10% — −$14.39 to −$17.59**, and its last row is *Added by*. `prices.html`'s subtitle is *Price
changes Spendle has noticed. Nothing changes until you accept one.* and its accepted pill is **Amount
now**, the same words the header's own figure carries.

