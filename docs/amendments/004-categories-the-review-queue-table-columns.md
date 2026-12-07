# 004 — the review queue's table columns, fixed across pages

**Status: approved by the user on 2026-12-07, and applied to `specs/004-categories.md` in the same
change.** This is the amendment of `specs/004`'s §3.3. It changes no requirement the queue already
holds; it adds `CAT-R41` (`CAT-S35`) about how the queue's table is drawn.

## 1. The report

The member's instruction of 2026-12-07, against the *To review* page's *Waiting* table:

> "the column width in the 'Waiting' table annoys me. When going from page to page, the widths change.
> There is a noticeable gap in the last column between the last button and the edge of the table. This
> is more pronounced when looking at the navigation buttons at the bottom, which are right-justified.
> The first and last pages look drastically different, partly because the transaction names are
> shorter, shifting the columns. I would like to see columns be the same across all pages and for the
> last column be sized to only what is needed to fit the dropdown and buttons, with that column looking
> right-justified so it fits better over the navigation buttons."

Two facts stand behind it. The table is drawn with the browser's automatic layout (`width: 100%`), so
each page's column widths are computed from that page's own text: a page of short descriptions moves
every column, and the extra width is spread across all of them, the last included. And the last
column's controls sit at the start of their cell rather than its end, so any slack in that column reads
as a gap between the last button and the table's edge — over the pager, whose buttons are at its right.

## 2. What the change is

The queue's table is drawn with a **fixed layout**: its column widths come from the heading row and not
from the rows beneath it, so every page draws the same columns. The one column without a stated width
is *What it is* — the description — which takes whatever the fixed columns leave, so it is the column
that grows on a wide screen and the one that absorbs a shorter or longer name without moving its
neighbours. The last column, *What you can do*, is only as wide as its picker and two presses need and
its controls are right-justified, so its right edge sits over the pager's own buttons.

The right-justified half is already what the approved mock states: `docs/mocks/phase-04-categories/categories.css`
gives `table.ledger td:last-child` a right alignment and `.queue__acts` a `justify-content: flex-end`.
The screen had drifted from it. The part the mock does not state — equal columns across pages — is what
this amendment adds, and it is a fact of the layout rather than of one page's content.

## 3. The requirement this adds

- **CAT-R41** The queue's table SHALL be drawn so a page's columns are the same columns as every other
  page's, whatever words a page's rows carry: the column widths SHALL be taken from the table's heading
  row (`table-layout: fixed`) rather than from the rows, and the description column SHALL be the one
  that takes the width the others leave. The last column, which holds a row's picker and its two
  presses, SHALL be no wider than they need, and its controls SHALL be right-justified, so the column's
  right edge sits over the pager's buttons below it.

- **CAT-S35** *(R41)* GIVEN two pages of the queue whose rows carry descriptions of different lengths,
  WHEN each page is drawn, THEN every column of the first page has the width of the same column of the
  second — the description column taking what the fixed columns leave — and the last column is only as
  wide as its picker and presses need, with those presses right-justified.

## 4. What the change touches, and what it leaves alone

Only the drawing of the queue's table in `frontend/src/features/categories/ReviewQueueScreen.tsx`:
`table-fixed` on the table, a width on each heading column but the description, and `justify-end` on the
row's control cell (whose heading is now right-aligned too). No backend file, no read, no act and no
test changes: the queue's behaviour — the paging, the narrowing, the bulk presses and the row's own
Save — is exactly as `CAT-R38` to `CAT-R40` have it, and the screen's own test still passes unchanged.

## 5. Status of the mock

The mock already right-justified the last column (§2); the fixed-column widths are added to
`docs/mocks/phase-04-categories/review.html` and its `review-states.html` in the same change (a
`<colgroup>` and `table-layout: fixed` on each queue table), and the folder's PNGs are re-rendered with
them. A fixed-column change is a fact about two pages side by side, which one rendered page cannot show
on its own; the rendered pages confirm the last column and its right-justified controls.