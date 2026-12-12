# Phase 19 mocks — the bar that clears a category and carries tags

These are the drawings of the request of 2026-12-12 on the *To review* tab's multi-select bar. **The user
approved them on 2026-12-12** — *"Approve as drawn — build it, with the Leave N uncategorized press gone
(the Uncategorized entry does that act)"* — which was the gate before any UI test or UI code (`.clinerules`
section 7, `PLAN.md` section 5 step 2), and the change is built. The request, in the user's own words:

> * Add "Uncategorized" to the dropdown (directly above "Choose a category" and above all the other
>   categories. Selecting that option means that when the "Set" button is clicked, all selected rows will
>   lose any categories they are assigned to.
> * Add a tag dropdown and an "Add Tag" button next to it so that tags can be selected (allowing more than
>   one tag) for what gets applied when the "Set" button is clicked. Display the tag pills to the left of
>   the "Choose a category" dropdown, right justified moving in the left direction.
> * The row should look something like this:
>   `| X selected <tag1> <tag2> <tag3> [Choose a category...] [Choose a tag...] [Add tag] [Set for X rows] |`

**This change moves a requirement.** `CAT-R40` holds the two acts a press may make and says nothing about
a tag; the tags of a transaction are `013-tags.md`'s, and its own amendment of 2026-12-10 records the
user's words *"We will update the review page at another time"*. So the drawing lands with
`docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md`, **approved by the user on
2026-12-12 and applied to `specs/004` and `specs/013` in the change that satisfies it**: `CAT-R40` is
amended, `TAG-R23` is added, and `CAT-S40`, `TAG-S26`, `TAG-S27` and `TAG-S28` are the new scenarios.
**`CAT-S34` was not amended after all** — its four claims are still true of a press that carries tags —
and the amendment's section 4 says so.

## The points this review settles

1. **The picker's first entry is *Uncategorized*, above *Choose a category…* and above every category.**
   That is the request's own words, and the drawing follows them exactly. The closed control still shows
   *Choose a category…*, which is the entry its own value holds until a member chooses. **If the review
   wants the placeholder first and *Uncategorized* under it, that is one line** and the requirement's
   sentence about the entry's place moves with it.
2. **The bar's *Leave N uncategorized* press is gone.** The request's own row holds no such press, and the
   act it makes is the *Uncategorized* entry's: choose it, press *Set*. Two controls for one act is what
   the same day's earlier change removed from the rows themselves, and `CAT-R40` still requires the
   leaving to be reachable over several chosen rows — it is. **This is the one point where the drawing
   drops a control the user asked for on 2026-12-12**, so it is the point to send back if the press
   should stay; it then stands beside *Set for N rows* and both are live.
3. **The press is offered only while a category or *Uncategorized* is held.** A tag list rides with that
   choice rather than standing in for it, so the bar makes no tag-only press: the rows' own editor is
   where a tag is added without a category (`TAG-R10`). The press's own words do not change.
4. **The tag picker offers the tags in scope for the category beside it** — the global tags and the tags
   tied to that category, or the global tags alone while it holds *Uncategorized* (`TAG-R11`, `TAG-R13`).
   A tag the bar holds when the category changes is dropped, because it is no longer in scope; the
   transactions list's own tag filter reads the same way (`TAG-R22`).
5. **The pills are a pending choice.** Nothing is recorded while they stand in the bar: the press records
   them, as it records the category (`CAT-R25`). The (x) on a pill takes the tag off the *press* rather
   than off a transaction, which is why it asks for no confirmation — the act that takes a tag off a
   transaction is the editor's own, and it confirms (`TAG-R14`).
6. **A row whose tag add is refused is refused whole**, and its refusal stands in that row. A row that
   already carries 20 tags is the case drawn: the row keeps the category it had, the other rows are
   answered, and the press's answer names the refused row (`CAT-R40`, `TAG-R09`).
7. **The tag picker's own words.** The bar's picker reads *Choose a tag…*, which pairs with *Choose a
   category…* beside it. The editor's own picker reads *No tag selected*, so the application would hold
   two words for one control. The request wrote *Choose a tag...*, and this drawing follows it; **if the
   review wants one word for one meaning, the bar takes the editor's and both pickers read the same.**
8. **A row the press answers leaves the queue, so the queue never draws the tags it added.** The queue
   holds what no category answers (`CAT-R24`), and a row that gains one leaves it. A transaction's own
   tags stay where they are drawn today: in its editor and in the transactions list.

## The words in these mocks

**The text follows ASD-STE100, Simplified Technical English**, the rules
`docs/mocks/phase-16-tags/README.md` states: one idea to a sentence, 25 words to a description, the
active voice, no contraction, no `-ing` word used as a noun, and one word for one meaning.
`scripts/check-ste-text.sh /workspace/docs/mocks/phase-19-review-bar-tags-and-uncategorized` is the
hand-run reading of the folder. **Its verdict is `0 problems`, and it read 180 pieces of the two pages'
visible text** — 109 in `review-bar.html` and 71 in `review-bar-states.html`, the text of a page and the
words of a `title`, an `aria-label`, a `placeholder` and an `alt`, counted by
`tests.support.ste_text.pieces_of_page` so the number is the reading's own rather than mine.

Like `docs/mocks/phase-17-filters-and-tables/` and `phase-18`, **this folder is not one of the folders the
gate's check is pointed at**: that list is `docs/mocks/phase-16-tags/`, and `PLAN.md` names which folders
are checked. Pointing the gate at this one is a change of its own, and this sheet's words are written to
pass it if the review asks for that.

**Every page here is in `DRAWN_MOCKS`**, so `backend/tests/unit/test_plain_messages.py` reads its visible
text and no rule or scenario number may appear in any of it. The comments of a page are the engineering
record and are stripped before it is read, which is why the rule numbers live there.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-19-review-bar-tags-and-uncategorized
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does the
rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets (`../phase-00-foundation/tokens.css` and `sheet.css`), the
tags phase's header-only shell, plain table, review bar and pager (`../phase-16-tags/nav.css`) **and its
own `tags.css`, which is where the coloured pill and the *Add Tag* row are drawn** — the bar adds no
second drawing of a tag. The categories phase's sheet (`../phase-04-categories/categories.css`) is loaded
for the second-level sub-navigation, the ledger table, its tick column, the queue's acts and the pager.
`change.css` adds only what this change is: the bar's one line, where the pills stand to the left of the
category picker and the controls are right-justified so a pill added later moves the ones before it left.

**No token was added.**

## The pages

| Page | What it shows | Requirements and scenarios |
|---|---|---|
| `review-bar.html` | Transactions → **To review**: the queue's four figures, its five controls, and the bar in one line — *2 selected* at the left edge, then the pills of the tags the press adds, the category picker with *Uncategorized* above the placeholder and the categories, the tag picker, *Add Tag* and *Set for 2 rows*. The rows beneath hold **Edit** and **Make a rule** and no picker, and the pager closes the page. | `CAT-R25`, `CAT-R40`, `CAT-R41`, `CAT-R42`, `TAG-R11`, `TAG-R13`, `TAG-R23` |
| `review-bar-states.html` | The bar's three states, one under the other: **nothing ticked** (the press waits, *Add Tag* and *Set for 0 rows* are drawn quiet, the picker offers the global tags alone), ***Uncategorized* chosen** (the entry that does the leaving, with the picker still offering the global tags alone), and **a row the press refused** (the row names the tag limit and keeps the category it had, while the press answers the other row). | `CAT-R27`, `CAT-R40`, `TAG-R09`, `TAG-R23` |

**What is not drawn, and why.** The queue's other states are unchanged by this request: its read in
flight, an empty queue, a narrowing that matches nothing, a failed read and a second page are the pages of
`../phase-04-categories/review-states.html`. The press's own answer banner is not drawn either, because
`../phase-18-review-rows-and-list-columns/review.html` does not draw it and this request does not move its
words. A `VIEWER`'s queue is unchanged: a Viewer is offered no bar at all (`CAT-R28`).

## What the two halves of the change will draw and write

**The screen.** `frontend/src/features/categories/ReviewQueueScreen.tsx` is the one screen. Its bar gains
the pills, the *Uncategorized* entry, the tag picker, the *Add Tag* press and the tag ids its press sends;
its *Leave N uncategorized* press and the state behind it go. `frontend/src/lib/api/categories.ts` gains
the tag ids on `answerQueueRows`, and the tags area's own `inScope.ts` is what decides which tags the
picker offers, so the bar and the list's filter cannot drift apart.

**The press.** `POST /api/review-queue/bulk` gains the tags the press carries, and each chosen row's own
act adds them beside the category it sets. The add itself is the tags area's (`TAG-R10`), reached through
a port the categories area declares and the tags area implements — the seam `TAG-R18` to `TAG-R20` already
cross. The press still answers `200` with a report of what each row came to, and a row it refused is named
in that report.

