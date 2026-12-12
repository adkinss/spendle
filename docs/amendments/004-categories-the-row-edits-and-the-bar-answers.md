# 004 — the queue's row edits, and the bar answers

**Status: approved by the user on 2026-12-12 and applied to `specs/004-categories.md` the same day.** It
is the amendment of that spec's §3.3 and §4.3, and it changes three requirements (`CAT-R25`, `CAT-R41`,
`CAT-R42`) and one scenario (`CAT-S35`). It adds no requirement and no scenario, and it moves five tests,
each named in §5.

## 1. The report

The member's instruction of 2026-12-12, against the rows of the *To review* page:

> "Remove the 'Choose a category' dropdown from each transaction row, leaving the edit button to handle
> category and tag selection."

Two facts stand behind it. The queue's row carries a picker and a Save beside its Edit and its *Make a
rule*, so a row offers four controls where the editor offers the same choice better: the editor sets
the category **and** the tags, and it says what a category change does to a split and to the tags
(`ACC-R69`, `TAG-R16`). And a picker whose Save stays disabled until a choice is made puts two steps on
every row of a queue a member is working through quickly.

## 2. What the change is

**A row of the queue holds two actions: Edit and *Make a rule*.** The picker goes, and the Save that
recorded its choice goes with it, because a Save exists only to record what a picker chose. Edit is
`CAT-R42`'s control, which opens the transaction's own editor; that editor is where the category and
the tags are set, and it is unchanged.

***Make a rule* stays.** The report names the picker and keeps the edit button; a rule made from a
waiting row is `CAT-R18`'s own act and not a category chosen for it, and the report says nothing about
it.

**The bar above the table stays.** *Set for N rows*, with its own picker, and *Leave N uncategorized*
answer the rows a member has ticked, and the report names *each transaction row* rather than the bar.
This matters beyond tidiness: `CAT-R27`'s explicit leaving is reachable per row from that bar — tick
one row and press *Leave 1 uncategorized* — so no requirement loses its home.

**What is left of `CAT-R25`.** The requirement says one action in the queue sets a category or leaves a
transaction uncategorized, and that it is available over several chosen rows at once. Both still hold:
the action is the bar's press, and a row's own path to a category is its editor. What changes is only
*which* control a row offers for it.

**The last column narrows.** With no picker it holds two icon presses and the refusal sentence a
refused row carries (`CAT-R40`), so `CAT-R41`'s "no wider than they need" now means 12rem rather than
16rem, and the *What it is* column — the one that takes the spare width — is wider than it was.

## 3. The requirements this changes

Each is written as it will read in `specs/004-categories.md`. The words this amendment replaces are
quoted beneath it.

- **CAT-R25** One action in the queue SHALL set a transaction's category, or leave it uncategorized on
  purpose (`CAT-R27`), and a row of the queue SHALL offer two actions: an Edit control that opens that
  transaction's own editor (`CAT-R42`), which is where its category and its tags are set, and, as a
  second choice, to create a rule from that transaction (`CAT-R18`). A category SHALL be recorded only
  when the member takes an action: a choice in the bar over the chosen rows records nothing until that
  bar's press (`CAT-R40`), and a choice in the transaction's editor records nothing until the editor's
  own Save (`ACC-R22`). The action SHALL be available over several chosen rows at once (`CAT-R40`).

  > Was: *"One action in the queue SHALL set a transaction's category, or leave it uncategorized on
  > purpose (`CAT-R27`), and SHALL offer, as a second choice, to create a rule from that transaction
  > (`CAT-R18`). Neither choice SHALL take effect until the member takes the action — choosing a
  > category, or choosing to leave one, is a selection that records nothing on its own (`CAT-R27`). The
  > action SHALL be available over several chosen rows at once (`CAT-R40`)."*

- **CAT-R41** *(added 2026-12-07; amended 2026-12-10 and again by this amendment)* The queue's table
  SHALL draw the same columns on every page, whatever words a page's rows carry: its column widths
  SHALL be taken from the table's heading row (`table-layout: fixed`) rather than from the rows beneath
  it, and the description's column SHALL be the one that takes the width the fixed columns leave. The
  last column, which holds **a row's two actions**, SHALL be no wider than they need, and its controls
  SHALL be right-justified so the column's right edge sits over the pager's buttons below it.

  > Was: *"…The last column, which holds a row's picker and its three presses, SHALL be no wider than
  > they need…"*

- **CAT-R42** *(added 2026-12-10; amended by this amendment)* A row of the queue SHALL offer an Edit
  control that opens that transaction's own editor, drawn as the icon the transactions list uses for
  its own edit (`SPD-R37`), placed **before the row's *Make a rule***; a `VIEWER` SHALL NOT be offered
  it (`CAT-R28`).

  > Was: *"…placed after the row's Save and before its *Make a rule*; a `VIEWER` SHALL NOT be offered
  > it (`CAT-R28`)."*

## 4. The scenario this changes, and the one it leaves as it is

- **CAT-S35** *(R41)* GIVEN two pages of the queue whose rows carry descriptions of different lengths,
  WHEN each page is drawn, THEN every column of the first page has the width of the same column of the
  second — the description column taking what the fixed columns leave — and the last column is only as
  wide as its **presses** need, with those presses right-justified.

  > Was: *"…the last column is only as wide as its picker and presses need, with those presses
  > right-justified."*

- **CAT-S23** *(`CAT-R25`)* **is not re-worded.** "GIVEN a transaction in the queue, WHEN a Member sets
  its category from the queue, THEN it leaves the queue and the count falls by one" is satisfied by the
  bar's press over that one row, and the words name no control. Its **test** moves, because the row's
  picker was the control it drove — see §5.

## 5. The tests that move, each named

`frontend/src/features/categories/ReviewQueueScreen.test.tsx` carries five cases that drive the row's
picker or its Save. Each moves with this amendment and with nothing else; none is weakened, skipped or
deleted, and each keeps the claim it made. **Two of them are renamed**, because the name of a case that
named the row's picker would otherwise name a control that no longer exists: `…records the row's own
choice, and only when the press is made` and `…leaves a row uncategorized from the bar's own press`. The
press each of them makes is the bar's own, so it is one `POST /review-queue/bulk` (`CAT-R40`) rather
than the row's `PATCH` or its own leaving route — the routes are the bar's, and the rows named in the
request are the same.

| Case | What it says now | What it says after |
|---|---|---|
| `CAT-S35 draws every column at the same width on two pages of different descriptions` | the widths are `w-10, w-28, "", w-60, w-28, w-80`, and the row's Save is the child of the right-justified span | the widths are `w-10, w-28, "", w-60, w-28, w-48`, and the row's acts are read from the span that holds its Edit and its *Make a rule* |
| `CAT-R25 CAT-S23 records the row's own choice, and only when the press is made` | the row's picker is read, its entries asserted, its Save disabled until the choice is made, then pressed | the row is ticked, the bar's picker is read and its *Set for 1 rows* is pressed; one `POST /review-queue/bulk` naming `t-1` with the chosen category, and the same row leaving and the same count |
| `CAT-R25 CAT-R27 CAT-S24 leaves a row uncategorized from the bar's own press` | the picker is set to its second entry and the row's Save is pressed | the row is ticked and the bar's *Leave 1 uncategorized* is pressed; one `POST /review-queue/bulk` naming `t-1` with the leaving action, and the same row leaving |
| `SPD-R37 names the row's two icon presses in their words, for a reader and on hover` | the picker is changed, then *Save* and *Make a rule* are asserted | the picker step goes; *Edit* and *Make a rule* are asserted, which are the row's two presses |
| `CAT-S39 CAT-R42 offers each row an Edit control that opens its own editor` | the row's controls are asserted in the order `Category for …, Save, Edit, Make a rule` | the order is `Edit, Make a rule`, and the comment that placed the Edit after the Save is re-worded to place it first |

**Two cases stay as they are, and that is deliberate.**
`CAT-R28 a Viewer reads the page and is offered no tick and no press` asserts that a Viewer is offered
neither the row's picker nor its Save. Both are still absent for a Viewer, so the test passes
unchanged — and its assertions are worth keeping, because they now hold for the stronger reason that
no member is offered them. `CAT-S39 offers a Viewer no Edit control` is untouched.

**Part 1 needs no amendment and moves no test's expectation.** The list's *Description* column taking
the spare width is a drawing change, as parts 3, 4 and 5 of `docs/mocks/phase-17-filters-and-tables/`
were: no specification word moves and this sheet is its record. Its test is named for `ACC-R35`, the
requirement the list already answers to, as D62.3's three drawing tests were named for the
requirements their tables already answered to. **The one thing it adds to a test is a new case**, in
`frontend/src/features/accounts/TransactionsScreen.test.tsx`, for the list's columns.

## 6. What this leaves alone

- **The bar above the table**, its picker, *Set for N rows* and *Leave N uncategorized*: unchanged, and
  `CAT-R40` with them.
- **The row's *Make a rule* and the panel it opens**: unchanged, and `CAT-R18` with it.
- **`CAT-R42`'s Edit control, its address and the editor behind it**: unchanged. The editor is where a
  category and the tags are set, and this amendment is what makes it the row's own path to both.
- **Every read, every route and every stored column**: unchanged. No file under `backend/` moves.
- **`CAT-S34` and `CAT-S24`**: unchanged, and they are what hold `CAT-R27` and `CAT-R40` now that the
  row's picker is gone.

## 7. Status of the mock

`docs/mocks/phase-18-review-rows-and-list-columns/` draws both parts of the request, and **its
approval is the gate before the code** (`.clinerules` section 7). It states five points the review has
to settle: that a row keeps *Edit* and *Make a rule*; that the bar stays; that the last column narrows
to 12rem; that the *Recently deleted* panel is drawn the same way as the list although the request does
not name it; and that every column but the one that grows holds its words on one line.
