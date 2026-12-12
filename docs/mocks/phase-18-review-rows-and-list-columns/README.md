# Phase 18 mocks — the queue's rows and the list's Description column

These are the drawings of the second request of 2026-12-12, and **they wait on the user's approval**,
which is the gate before any UI test or UI code (`.clinerules` section 7, `PLAN.md` section 5 step 2).
The request has two parts:

1. **On the Transactions page and its *Transactions* tab, the *Description* column grows** so the last
   column, *Actions*, is right-justified to the table with no gap between its last button and the
   table's edge. The user's own words:
   > "Expand the Description column so that the last column (Actions) is right justified to the table
   > (no extra gap between the last button and edge of table)."
2. **On the *To review* tab, the *Choose a category* dropdown leaves every row**, and the row's edit
   button is what handles category and tag selection. The user's own words:
   > "Remove the 'Choose a category' dropdown from each transaction row, leaving the edit button to
   > handle category and tag selection."

Part 1 is a drawing change: no specification word moves, and this sheet is its record — exactly as
parts 3, 4 and 5 of `docs/mocks/phase-17-filters-and-tables/` were.

**Part 2 changes a requirement.** `CAT-R25` says one action in the queue sets a transaction's category
or leaves it uncategorized, `CAT-R41` says the queue's last column holds "a row's picker and its three
presses", and `CAT-R42` places the row's Edit after its Save. A row without a picker has no Save and no
picker to hold, so part 2 needs an amendment to `specs/004-categories.md` §3.3:
`docs/amendments/004-categories-the-row-edits-and-the-bar-answers.md`, **drafted with this folder and
not yet approved.** The tests that pin the row's picker and its Save move with that amendment and with
nothing else.

## The five points this review has to settle

Four of them are the drawing's reading of the request, and the fifth is a fault the first drawing met.
Each is stated here rather than left to be discovered in the code.

1. **A row keeps two acts: *Edit* and *Make a rule*.** The request removes the picker and keeps the
   edit button; it says nothing about *Make a rule*, which is a rule made from this row (`CAT-R18`)
   rather than a category chosen for it. So it stays.
2. **The bar above the table stays as it is.** *Set for N rows* with its own picker and *Leave N
   uncategorized* are over the rows a member has ticked rather than in a row, and the request names
   the rows. They are also what keeps `CAT-R27`'s explicit leaving reachable without opening a
   transaction — tick one row and leave it. **If the review wants the bar's picker gone too, this is
   the point to say so.** *(The bar was drawn again the same day, in
   `../phase-19-review-bar-tags-and-uncategorized/`: the request of 2026-12-12 there puts *Uncategorized*
   in the picker, adds the tag picker, *Add Tag* and the pills, and drops the *Leave N uncategorized*
   press. **The bar of `review.html` and `review-one-row.html` is superseded by that folder**; the rows,
   the columns and the singular count this folder drew stand.)*
3. **The last column narrows.** With the picker gone the column holds two icon presses and the
   refusal sentence a refused row carries, so it is drawn 12rem wide rather than 16rem, and the
   *What it is* column — the one that takes the spare width — is wider than it was (`CAT-R41`).
4. **The *Recently deleted* panel on the *Transactions* tab is drawn the same way as the list.** It is
   the second table on that tab and it has the same fault: a *Description* column that does not grow
   and an *Actions* column with slack before its one press. The request does not name it, so the
   review can say otherwise and the change is one line either way.
5. **Every column but the one that grows holds its words on one line.** A column that asks for all the
   spare width takes it from its neighbours rather than from the table, and a neighbour left below its
   own words stacks them: the first drawing of this sheet read `29 / Nov / 2026` down three lines. So
   the words of every column but *Description* are held on one line, and *Description* is the column
   that wraps instead. **This is part of the change and not only of the drawing** — without it the
   application stacks a row's date the same way — so the list's table gains `whitespace-nowrap` and
   its *Description* cell gains `whitespace-normal`.

## The words in these mocks

**The text follows ASD-STE100, Simplified Technical English**, the rules
`docs/mocks/phase-16-tags/README.md` states: one idea to a sentence, 25 words to a description, the
active voice, no contraction, no `-ing` word used as a noun, and one word for one meaning.
`scripts/check-ste-text.sh /workspace/docs/mocks/phase-18-review-rows-and-list-columns` is the
hand-run reading of the folder, and it reports **one problem, and it is not this sheet's own words**:

```
transactions-deleted.html:142: -ing word 'undoing': the row leaves the list and the balance, and
undoing it brings every value back as it was.
```

That sentence is the application's own copy of the *Recently deleted* panel
(`TransactionsScreen.tsx`), carried into the drawing word for word because a mock shows the real
thing. This request does not touch it, and rewriting it would change what the screen says rather than
what this sheet draws — so it is reported here rather than quietly changed. **If the review wants the
folder to read clean, the sentence moves in the change and the sheet with it.** Like
`docs/mocks/phase-17-filters-and-tables/`, this folder is **not one of the folders the check is
pointed at in the gate**: that list is `docs/mocks/phase-16-tags/`, and `PLAN.md` names which folders
are checked.

**Every page here is in `DRAWN_MOCKS`**, so `backend/tests/unit/test_plain_messages.py` reads its
visible text — a text node, a `title`, an `aria-label`, a `placeholder` or an `alt` — and no rule or
scenario number may appear in any of them. The comments of a page are the engineering record and are
stripped before it is read, which is why the rule numbers live there.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-18-review-rows-and-list-columns
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets (`../phase-00-foundation/tokens.css` and `sheet.css`) and
the tags phase's header-only shell, plain table, review bar and pager (`../phase-16-tags/nav.css`),
and the queue's page also loads the categories phase's sheet
(`../phase-04-categories/categories.css`) for the second-level sub-navigation, the ledger table, its
tick column and the queue's acts. `change.css` adds only what this change is: the one column that
takes the table's spare width, the one line its neighbours' words are held on, and the queue's row
acts held on one line.

**No token was added.**

## The pages

| Page | What it shows | Requirements and scenarios |
|---|---|---|
| `transactions.html` | Transactions → **Transactions**: the month's figures and the list with *Description* taking the spare width, so *Actions* is exactly as wide as its presses and sits at the table's right edge with no space after the last one. Five rows, one per shape of row — hand-entered, split, left out of reports, linked as a transfer, and synced — every act an icon carrying its words, and the pager under it. The filter bar is left out: this request does not touch it, it is drawn in `../phase-17-filters-and-tables/transactions-filters.html`, and leaving it out is what brings the pager into the capture. | `ACC-R20`, `ACC-R21`, `ACC-R22`, `ACC-R23`, `ACC-R35`, `ACC-R62`, `SPD-R37` |
| `transactions-deleted.html` | The foot of the same tab: the list's pager, then the *Recently deleted* panel drawn the same way — the description taking the spare width, each row's own facts under it, the *Amount* heading over its figures, and *Undo the delete* flush at the table's right edge. It is a page of its own because one 1440x900 capture cannot hold both tables of the tab. | `ACC-R20`, `ACC-R56`, `ACC-R62` |
| `review.html` | Transactions → **To review**: the queue's four figures, its five controls, the bar that answers ticked rows, and the rows — each holding **Edit** and **Make a rule** and no picker. One row is refused and names its refusal, which is the longest thing the last column holds. | `CAT-R24`, `CAT-R26`, `CAT-R38`, `CAT-R39`, `CAT-R40`, `CAT-R41`, `CAT-R42` |
| `review-one-row.html` | The same queue with **one** row ticked, so the bar's two presses read the singular: *1 selected*, *Set for 1 row*, *Leave 1 uncategorized*. The plural is `review.html`'s; no sheet had drawn the singular, and the screen drew *Set for 1 rows*. | `CAT-R25`, `CAT-R40` |

**What is not drawn, and why.** The queue's other states are unchanged by this request: its read in
flight, an empty queue, a narrowing that matches nothing, a failed read and a second page are the
pages of `../phase-04-categories/review-states.html`. And **a `VIEWER`'s queue is unchanged too**: a
Viewer was offered no picker and no Save, so the column this request empties was already absent for
them (`CAT-R28`, `CAT-R25`'s last sentence).

## The three follow-ups of 2026-12-12

Three things the first build of this change left, and the user's word of the same day to proceed on all
three. One is a test's and no page draws it; the other two are in this folder.

**A count of one reads the singular, and `review-one-row.html` draws it.** The bar's press read *Set for
1 rows* with one row ticked. Its words are `CAT-R40`'s (the press over the chosen rows) with `CAT-R25`,
and no sheet had ever drawn the singular: every drawing of this bar shows a count of two or more, in
`../phase-04-categories/review.html`, `../phase-16-tags/transactions-review.html` and this folder's
`review.html`. The singular of a press over one chosen row is not new to the drawings —
`../phase-13-accounts-destination/accounts-review-states.html` draws *1 selected* with *Link 1* and
*Dismiss 1* — so the queue's own bar follows it.

**`transactions-deleted.html` draws a row's own facts, and the application now draws them too.** The
panel's sub-line read `entered twice by mistake`, which names no field of the row; it now reads `note:
entered twice by mistake`, which is what the list's own *Description* cell draws for a note. The panel is
drawn as the list is (`ACC-R20`), and one component now draws that cell in both tables — the description,
then the row's payee, its note and its "left out of reports" flag (`ACC-R23`).

**Its *Amount* heading sits over its figures, which the application did not do.** `ACC-R62` holds that a
column that holds money is right-justified in its heading row as its figures are in its rows. This page
drew that from the start and the screen kept the heading at the column's left edge while the figures
stood at the right — the fault `ACC-S62` fixed for the list's own table and left in the panel's.

**Which tables that rule reaches is settled: every column that holds money.** The requirement's first
clause is about any such column, and the tables its colon then names are the three the member's report
of 2026-12-07 named. The project has applied it that way since the day it was added — the *To review*
queue's *Amount* heading and the transfer suggestions' two are right-justified with no requirement
naming either table, and `FCT-R39` of `specs/006-forecast.md` says its five money headings are
right-justified "as `ACC-R62` does for the accounts tables". The panel is a transaction table on the
transactions list page, so the screen obeys a rule the spec already states and no amendment is needed.
The reading is pinned by `ReviewQueueScreen.test.tsx`'s `ACC-R62` case, on a table the requirement does
not name.

**One table does not follow it, and it is a finding of its own.** `PLAN.md`'s note for this change names
it, and it needs its own sheet and the review's word before it is built.

## What the two screens will draw

`frontend/src/features/accounts/TransactionsScreen.tsx` and
`frontend/src/features/categories/ReviewQueueScreen.tsx` are the two screens. Neither gains or loses a
read, an act or a query.

**The list's two tables** gain: `w-full` on the *Description* heading; `whitespace-nowrap` on each
table and `whitespace-normal` on each *Description* cell, which is point 5; `whitespace-nowrap p-2 pr-0`
on each last heading and last cell, which is the table's right edge being the last button's right edge;
and `flex-nowrap` in place of `flex-wrap` on each row's acts, without which the growing column would
leave the acts only their longest button and they would stack.

**The queue's row** loses a `<select>`, the `<button>` that saved its choice, and the state that held
that choice, and its last heading narrows from `w-80` to `w-48`.

`ReviewQueueScreen.test.tsx` has five cases that drive the row's picker or its Save; each is named in
the amendment and moves with it. `TransactionsScreen.test.tsx` gains one case for the list's columns.

**One thing this change does not fix, stated here rather than discovered later.** The list's table
still lays its columns out from each page's own content, so a page of long descriptions draws slightly
different column widths from a page of short ones — the fault `CAT-R41` was written to end for the
queue, where `table-layout: fixed` reads the widths from the heading row instead. This request asks for
the gap at the table's right edge and not for that, and the growing *Description* column absorbs most
of the difference. **If the review wants the list's columns pinned the way the queue's are, that is a
second change and it is one attribute and a width a column.**

