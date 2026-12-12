# An amendment to `004-categories.md` and `013-tags.md`: the bar clears a category and carries tags

**Status: approved by the user on 2026-12-12** — *"Approve as drawn — build it, with the Leave N
uncategorized press gone (the Uncategorized entry does that act)"*, which answered the question the mock
folder's review asked. **Applied to `specs/004` and `specs/013` in the change that satisfies it.** The
drawing that goes with it is `docs/mocks/phase-19-review-bar-tags-and-uncategorized/`, and this file is
the amendment itself.

## The request, in the user's own words

> On the Transaction page -> To review tab, I want to improve the multi-select row.
>
> * Add "Uncategorized" to the dropdown (directly above "Choose a category" and above all the other
>   categories. Selecting that option means that when the "Set" button is clicked, all selected rows will
>   lose any categories they are assigned to.
> * Add a tag dropdown and an "Add Tag" button next to it so that tags can be selected (allowing more than
>   one tag) for what gets applied when the "Set" button is clicked. Display the tag pills to the left of
>   the "Choose a category" dropdown, right justified moving in the left direction.
> * The row should look something like this:
>   `| X selected <tag1> <tag2> <tag3> [Choose a category...] [Choose a tag...] [Add tag] [Set for X rows] |`

The request is the third part of the same day's work on this bar: the rows lost their own picker
(`docs/amendments/004-categories-the-row-edits-and-the-bar-answers.md`), and the bar over the chosen rows
is now what answers them. Tags are not new to a transaction (`013-tags.md`), and they are not new to a
bulk act either: `docs/amendments/013-tags-a-transaction-may-carry-tags.md` records the user's words of
2026-12-10 — *"For now, this is where tags can be added. We will update the review page at another time
and I don't want any further changes made to this page."* This is that other time.

## 1. What this lands

| File | What it will say |
|---|---|
| `specs/004-categories.md` | `CAT-R40` amended: the press may carry tags, and the picker holds *Uncategorized* first |
| `specs/004-categories.md` | `CAT-S40` added; `CAT-S34` stands unchanged (section 4) |
| `specs/013-tags.md` | New `TAG-R23`, and `TAG-S26`, `TAG-S27` and `TAG-S28` |
| `docs/mocks/phase-19-review-bar-tags-and-uncategorized/` | The bar drawn with its pills, its two pickers, *Add Tag* and *Set for N rows* |
| `PLAN.md` | Decision **D64**, and Phase 19's note in section 7 |
| `frontend/src/features/categories/ReviewQueueScreen.tsx` | The bar: the *Uncategorized* entry, the tag picker, *Add Tag*, the pills, and the press's tag list |
| `frontend/src/lib/api/categories.ts` | `answerQueueRows` carries the tag ids the press adds |
| `backend/src/spendle/categories/` | The press's tag list, and the port the tags area implements |
| `backend/src/spendle/tags/` | The adapter behind that port, which is the tag add `TAG-R10` already makes |
| `ReviewQueueScreen.test.tsx` | The cases the bar's own words move with, named in section 6 |

No other specification word moves. `CAT-R25`'s "a choice in the bar over the chosen rows records nothing
until that bar's press" is what makes the pills a pending choice rather than a recorded one, and it needs
no amendment: the press is still the one act that records anything.

## 2. `CAT-R40`, as amended

> **CAT-R40** A member SHALL be able to answer several chosen rows at once — to set one category for a
> chosen set of them (`ACC-R22`, `CAT-R36`'s `MEMBER`), to leave a chosen set uncategorized on purpose
> (`CAT-R27`), and to add one or more tags to a chosen set (`TAG-R23`) — and each row's act SHALL be
> applied and recorded as that row's own act. The bar's own picker SHALL hold *Uncategorized* as its first
> entry, above *Choose a category…* and above every category, so a member chooses the leaving there and
> the bar's press records it, and the press SHALL be offered only while the picker holds a category or
> *Uncategorized*: a tag list rides with that choice rather than standing in for it. A row that is refused
> SHALL NOT stop the others, and the answer SHALL name each refused row with its refusal, so a member is
> never told an act they did not get took place; a row whose tag add is refused SHALL be refused whole, so
> the answer never reports a row it answered by half. Only the rows a member chose SHALL be answered, and
> a `VIEWER` SHALL answer none (`CAT-R28`). *(Amended on 2026-12-12 by this amendment: the press may carry
> tags, and the leaving is chosen in the picker rather than by a press of its own.)*

Three readings are taken here rather than left to the code, and each is in the words above:

- **The picker's first entry is *Uncategorized*.** The user asked for that place exactly: *"directly above
  'Choose a category' and above all the other categories"*. It is written into the requirement because a
  later reader would otherwise take it for a mistake and move it — the entry below the placeholder reads
  as a fault and is the thing the user asked for.
- **The press is offered only while a category or *Uncategorized* is held.** The press's words are *Set
  for N rows* and its act is `CAT-R40`'s: it answers the chosen rows. A tag list alone would make the
  press a tag add over several rows, which is a fourth act rather than this one, and the queue is where a
  row waits to be categorised. A member who wants to tag rows without categorising them does that from
  the rows' own editor, which is `TAG-R10`'s act.
- **A row whose tag add is refused is refused whole.** One press makes each chosen row's own act, and an
  act that set a category and then failed to add a tag would be half an answer. `CAT-R40` says a member is
  never told an act they did not get took place; the same promise holds the other way round.

## 3. New `TAG-R23`

> **TAG-R23** The queue's press over chosen rows SHALL add the tags it carries to each chosen row, in the
> act that answers the row, and each add SHALL be that row's own act (`TAG-R10`, `TAG-R12`). The bar's tag
> picker SHALL offer the tags in scope for the category its own picker holds (`TAG-R11`, `TAG-R13`): the
> global tags and the tags tied to that category, or the global tags alone while it holds *Uncategorized*.
> A tag the press adds SHALL be recorded with the acting member (`IDN-R51`); a row that may not take a tag
> SHALL be refused with its refusal (`TAG-R09`); and the press SHALL NOT remove a tag from any row
> (`TAG-R14`). *(Added on 2026-12-12 by this amendment, on the user's request of that day.)*

Four things are decided here:

- **The offering follows the bar's own category picker.** A tag is addable only while it is in scope
  (`TAG-R11`), and the press leaves every chosen row with the category the picker holds — so the tags in
  scope after the press are the global tags and the tags tied to that category, and those are what the
  picker offers. Offering more would let a member choose a tag the press must then take off in the same
  act (`TAG-R15`), which is a removal to confirm rather than an add to make. The transactions list's own
  filter reads the same way (`TAG-R22`, `frontend/src/features/tags/inScope.ts`), and a tag the bar holds
  when the category changes is dropped the same way, because it is no longer in scope.
- **The offering is of the category, not of each row.** The chosen rows of this queue carry no category —
  a row with one has left the queue (`CAT-R24`, `CAT-R27`) — so the scope a tag is offered under is the
  category the press is about to set, and it is one scope for the whole press.
- **An add, never a removal.** `TAG-R12`'s rule that adding a tag a row already carries leaves it once is
  the whole of what the press does with a tag it already finds; taking a tag off a transaction stays
  `TAG-R14`'s confirmed act, which this press does not make.
- **The pills are a pending choice.** Nothing is recorded while the pills stand in the bar: the press
  records them, exactly as it records the category (`CAT-R25`). That is also what makes the (x) on a pill
  a removal of a choice rather than `TAG-R14`'s removal of a tag, and why it asks for no confirmation.

## 4. The scenarios

**`CAT-S34` stands unchanged.** Its four claims — the set, the leaving, a refused row and a `VIEWER`'s
refusal — are all still true of a press that carries tags, and the tags are the scenarios below rather
than a clause of this one. This is narrower than this file's first draft said, and the narrowing is
recorded rather than left to be noticed: the draft amended `CAT-S34`, and reading its own words against
`TAG-S26` and `TAG-S28` showed the amendment was not needed.

The four new scenarios:

> **CAT-S40** *(R40, R27)* GIVEN 3 waiting rows a member has chosen, WHEN the bar's picker holds
> *Uncategorized* and the press is made, THEN all 3 carry no category, each recorded as left uncategorized
> on purpose (`CAT-R27`), and all 3 leave the queue; and GIVEN the picker holds neither a category nor
> *Uncategorized*, THEN the press is not offered. *(Added on 2026-12-12 by this amendment.)*

> **TAG-S26** *(R23, R09)* GIVEN 3 waiting rows chosen in the queue and the global tag "Horse", WHEN the
> bar holds the category "Groceries" and the tag "Horse" and the press is made, THEN each of the 3 carries
> "Groceries" and "Horse", each add is recorded as that row's own act with the acting member, and the
> queue's count falls by 3. *(Added on 2026-12-12 by this amendment.)*

> **TAG-S27** *(R23, R11, R13)* GIVEN the global tag "Horse" and the "Dining" tag "Takeout", WHEN the
> bar's picker holds "Dining", THEN its tag picker offers "Horse" and "Takeout" and no tag of another
> category, and WHEN the picker is changed to "Groceries", THEN a held "Takeout" is dropped from the bar
> and the picker offers the global tags alone. *(Added on 2026-12-12 by this amendment.)*

> **TAG-S28** *(R23, R09)* GIVEN 2 chosen rows, one of which already carries 20 tags, WHEN the bar holds
> the category "Groceries" and the tag "Horse" and the press is made, THEN the row carrying 20 tags is
> refused with the limit named and carries no category, the other row carries "Groceries" and "Horse", and
> the answer names the refused row with its refusal. *(Added on 2026-12-12 by this amendment.)*

## 5. What the screen draws, and where the tag add comes from

`frontend/src/features/categories/ReviewQueueScreen.tsx` is the one screen. Its bar gains the pills to the
left of the category picker, the *Uncategorized* entry above *Choose a category…*, a tag picker, an *Add
Tag* press and the tag ids the press sends. The tag picker, the *Add Tag* press and the pill are the ones
`docs/mocks/phase-16-tags/transaction-edit.html` and `frontend/src/features/tags/` already draw, so the bar
adds no second drawing of a tag.

The tag add itself is the tags area's own (`TAG-R10`), and this is the seam it crosses: the categories
area declares the port it needs and the tags area implements it over the same transaction, which is how
`TAG-R18` to `TAG-R20` already cross (`spendle.categories.application.ports.TiedTags`,
`spendle.tags.adapters.on_categories.SqlTiedTags`, wired in `categories/adapters/database.py`). The
categories area therefore gains a port rather than a second implementation of "add a tag to a
transaction", and the limit, the scope rule and the recording stay in the tags area's own rules.

**What the press reads and writes is unchanged otherwise**: one request, the rows the member chose, each
row's act its own, and the answer naming what each row came to.

## 6. What moves in the tests, and nothing else does

`frontend/src/features/categories/ReviewQueueScreen.test.tsx` has cases that pin the bar's own words and
controls. Each of these moves with this amendment and with nothing else, and each is named by the title
it carries today:

- **`CAT-R40 one press sets a category for the rows a member ticked`** — it reads *Set for 0 rows* and
  *Leave 0 uncategorized* as the bar's two presses with nothing ticked. The press it names is still there
  and still reads *Set for 0 rows*; the *Leave 0 uncategorized* press is gone, and the case reads
  *Uncategorized* as the picker's first entry instead.
- **`CAT-R40 names a refused row and leaves the answered ones standing`** — it makes the leaving by
  pressing *Leave 2 uncategorized*. The leaving is now chosen in the picker and recorded by *Set for 2
  rows*.
- **`CAT-R25 CAT-S23 records the row's own choice, and only when the press is made`** — it reads
  *Choose a category…* as the picker's entry and *Set for 1 row* as the press. The press's words do not
  change; the picker now holds *Uncategorized* above the placeholder.
- **`CAT-R25 CAT-R27 CAT-S24 leaves a row uncategorized from the bar's own press`** — it presses *Leave 1
  uncategorized*, which is the case this amendment's section 7 is about. It moves to the picker's
  *Uncategorized* entry and *Set for 1 row*.

The backend's cases are new rather than moved: `tests/integration/categories/test_review_queue.py` proves
the press's own behaviour today, and the tags a press carries are new cases in it — `TAG-S26` and
`TAG-S28` — while `TAG-S27`, the offering the bar reads, is a case of the screen's own test.

## 7. The bar's *Leave N uncategorized* press

**The request's own row holds no such press**, and the act it makes is the *Uncategorized* entry's: the
user's words are *"Selecting that option means that when the 'Set' button is clicked, all selected rows
will lose any categories they are assigned to."* Two controls for one act is what the third part of this
day's work removed from the rows themselves, so this amendment drops the press and keeps the act —
`CAT-R40` still requires the leaving to be reachable over several chosen rows, and it is: choose
*Uncategorized*, press *Set*. `CAT-R27`'s explicit leaving is untouched, and a `VIEWER` still answers
none.

**This is the point the review settles.** The press is drawn in
`docs/mocks/phase-18-review-rows-and-list-columns/review.html` and `review-one-row.html`, and the singular
*Leave 1 uncategorized* was added to it on 2026-12-12 at the user's own request. If the review wants it
kept, it stands beside *Set for N rows* and this section is withdrawn: the act then has two controls, the
*Uncategorized* entry and the press, and both are live. The drawing is one button either way.

## 8. What is not in this change

- **No tag is removed from the bar.** A removal is `TAG-R14`'s confirmed act on one transaction, and the
  bar makes no confirmation.
- **The queue's rows still show no tags.** A row the press answers leaves the queue (`CAT-R24`,
  `CAT-R27`), so the queue never draws the tags it added; a transaction's own tags stay in its editor and
  in the transactions list.
- **No third picker.** The bar holds the category picker and the tag picker, and nothing else.
