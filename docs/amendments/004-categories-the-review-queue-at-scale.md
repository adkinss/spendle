# An amendment to `004-categories.md`: the *To review* queue, read and answered at scale

**Status: approved by the user on 2026-12-06, and applied to `specs/004-categories.md` in the same change
that implements it.** The re-worded `CAT-R25` and the new `CAT-R38`, `CAT-R39`, `CAT-R40`, `CAT-S32`,
`CAT-S33` and `CAT-S34` are in the spec. Two numbers were settled by the member in the same breath: *Leave
uncategorized* is the row picker's **second** entry while *Choose a category…* stays first, and recorded by
the row's Save (section 5's first decision, sent back once and settled that way) — and **every table that
pages opens at twenty**, which makes this read's default 20 and moves the transfer suggestions' default from
fifty to 20 as well. The second half of that is `002`'s, and is carried by
`docs/amendments/002-accounts-transactions-transfer-suggestions-default-page-size-20.md`. The behaviour is
recorded as **D39** and **D40** in `PLAN.md`.

---

## 1. The report, and where the specification is silent

The member, on 2026-12-06: *"Ready to start 004 'To review' queue. This table needs to be paginated in the
same way the other tables were and be consistent in style. The 'Choose a category' dropdown should say
'Uncategorized' by default (be the first option in the dropdown) and can be selected if the user wants to
remove a category from an item. The 'Leave uncategorized' button can be removed. The 'Save' button should be
visibily disabled until the category has been changed. The table should also implement checkboxes in the
same way that 'A transfer we found' table implements them, along with the ability to select all. There
should be the ability to set a category that can be applied to all the checked rows, and a save button
(disabled until something can be saved) to save the category for multiple rows. The 'To review' page also
needs filtering in a similar way that 'Transactions' is, allowing me to filter all rows that says
'Madrones', selecting all, changing category to 'Dining' and clicking Save."*

Three facts of the code stand behind it, and none of them is a defect on its own:

- **The queue is read whole.** `ReadReviewQueue` hands over *every* waiting row
  (`backend/src/spendle/categories/application/queue.py`), the accounts area's adapter selects them all
  (`backend/src/spendle/accounts/adapters/waiting.py`), and `GET /api/review-queue` answers all of them.
  Every other long list in the product is read a page at a time — the transaction list is `ACC-R35`, the
  suggestions are `ACC-R57` — but no requirement says it of the queue. `CAT-R24` fixes the queue's *order*
  and its *scope* and says nothing about a window.
- **Answering is one row per act.** `CAT-R25` is phrased in the singular ("One action in the queue SHALL
  set a transaction's category"), and the two routes a row's controls reach are one transaction each:
  `PATCH /api/transactions/{id}` (`ACC-R22`, the row's Save) and
  `POST /api/review-queue/{id}/leave-uncategorized` (`CAT-R27`, the row's other button). A member with
  forty rows in the queue has forty presses to make.
- **There is no narrowing at all.** The Transactions screen has a filter bar (`ACC-R36`) and the queue has
  nothing: a member who wants the twelve rows that say "Madrones" scrolls the whole queue.

So this is a specification gap rather than a coding defect: a read with no window, an act with no plural,
and a read with no narrowing. It is answered here, in `004`'s own area, because the queue is `CAT-R24`'s —
which is exactly why D36 of `002` left it alone ("a member who wants that queue paged wants a second
amendment to `004`").

The member's follow-up the same day settled the one sentence of that ask that could be read two ways:
*"Instead of changing 'Choose a category' to 'Uncategorized', leave 'Choose a category' as it is now, which is
what it shows by default. As the second row in the dropdown, add 'Leave uncategorized', which still allows the
associated button to be removed. It also adds extra protection because the 'Save' button still has to be
clicked to record the result. Currently, the 'Leave uncategorized' button is instant and can be accidentally
clicked, with no easy undo, and this change addresses that."*

**So the one number in that ask that was not a gap is settled, and it settles the draft's first decision.**
A waiting row carries no category, so a picker whose first entry read *Uncategorized* would have nothing for a
member to change to — the reading the first draft took, and the reason section 6 does not build it. The picker
keeps its placeholder first, *Leave uncategorized* becomes its second entry, and the row's Save is what
records either choice. Section 5's first decision states it, and what it protects against.

---

## 2. The behaviour proposed

**The read gets a window.** The queue is read a page at a time with a stable order, in the same shape as the
transaction list and the suggestions: a page size of **10, 20, 50, 100 or 500** (20 when none is named — the
member's decision that every table which pages opens at twenty), the
page to answer with, and an answer carrying that page's rows together with the shape of the page, the total
number of rows the narrowing holds, and `CAT-R26`'s count over the whole scope. The order is unchanged —
newest posted first, ties by `created_at` then id (the adapter's own `order_by`) — because a paged list needs
one order every read agrees on, and nothing about the queue's order is in question.

**The queue gets a narrowing.** The read takes what the transaction list's read takes where it means
something for a row that carries no category: **a text** found in the description, the payee or the note
(`ACC-R36`'s own words, and the member's "filter all rows that says 'Madrones'"), **an account**, **a
source** (`MANUAL` | `IMPORT` | `SYNC`), **a date range**, and **an amount range**. A month is not offered,
because the list's month exists for `ACC-R38`'s month total and the queue has no such figure; and a category
is not offered, because every row of the queue is a row that carries none. Two texts of one request are
refused where they contradict each other, as the list refuses them (`ACC-R36`), and a text of nothing but
whitespace is no filter at all.

**The count stays the whole scope's.** `CAT-R26` says the count reaches zero only when every transaction in
the viewer's scope carries a category, and that is a fact about the scope rather than about what a member is
looking at. So the answer carries both figures, and a narrowed queue whose narrowing holds nothing is **a
list of no rows, not an empty queue**: the screen says no row matches what was asked for, keeps the count
whole, and never draws "Nothing to review" over a queue that still holds work (`SPD-R25`'s honesty, said of
a count).

**Answering gets a plural, and the picker carries its own act.** A member can answer several chosen rows in
one press: *set this category for these*, or *leave these uncategorized on purpose* (`CAT-R27`). Each chosen
row's act is that row's own act, applied and recorded as its own — a set is `ACC-R22`'s edit (the category a
member set, `CAT-R36`'s `MEMBER`) and a leaving is `CAT-R27`'s (`REVIEWED`) — so the bulk press invents no
new meaning for either. A row that is refused (it carries a category after all, it is not in the member's
scope, it is not a queue row) **does not stop the others**, and the answer names every refused row with its
refusal, because a member who pressed once must be told exactly what did and did not happen. Only the rows
that were chosen are answered, and a `VIEWER` still answers nothing (`CAT-R28`).

**The row's own controls change this far and no further.** The picker keeps *Choose a category…* as its first
option and as what a waiting row shows, and its **second entry is *Leave uncategorized*** — `CAT-R27`'s act,
in the row where the member asked for it. The row's **Save is disabled while the picker holds the first**: a
selection records nothing by itself, and either choice is recorded by the press. That is the protection the
member named — the button this replaces acted instantly, one stray click took a row out of the queue, and the
only way back is categorizing the row later — so nothing a row offers happens until it is recorded.
*Leave uncategorized* is therefore no longer a button of its own, and *Make a rule* stays where it is, because
`CAT-R25`'s second choice is not a plural and is not what a member presses twenty times.

**Why the bulk presses are independent rather than all-or-nothing.** For the same reason D36 gave for the
suggestions: each row's act is its own, the commonest refusal is a fact about *that* row (somebody
categorized it on another screen a moment ago), and making 49 good answers depend on the 50th would make a
member's work vanish for a reason they cannot see. A file of rows must land together or not at all
(`ACC-R45`); a page of rows to answer is the opposite kind of set.

---

## 3. What is amended, and what deliberately is not

**Amended**

```diff
- - **CAT-R25** One action in the queue SHALL set a transaction's category, and SHALL offer, as a second
-   choice, to create a rule from that transaction (`CAT-R18`).
+ - **CAT-R25** One action in the queue SHALL set a transaction's category, or leave it uncategorized on
+   purpose (`CAT-R27`), and SHALL offer, as a second choice, to create a rule from that transaction
+   (`CAT-R18`). Neither choice SHALL take effect until the member takes the action — choosing a category, or
+   choosing to leave one, is a selection that records nothing on its own (`CAT-R27`). The action SHALL be
+   available over several chosen rows at once (`CAT-R40`).
```

**Added**

```diff
+ - **CAT-R38** The queue SHALL be readable page by page with a stable order, so paging never repeats or
+   skips a row (`CAT-R24`'s order and scope, said of a page). The read SHALL take a page size — 10, 20, 50,
+   100 or 500, and 20 when none is named — and the page to answer with, and SHALL answer with that page's
+   rows, the shape of the page, and the total number of rows the read holds. `CAT-R26`'s count SHALL be
+   reported beside them and SHALL be the count over the whole scope, unchanged by which page is read and by
+   what the read was narrowed to.
```

```diff
+ - **CAT-R39** The queue SHALL be narrowable by a text found in a waiting transaction's description, payee
+   or note (`ACC-R36`'s text, said of the queue), by an account, by a source, by a range of posted dates and
+   by a range of amounts. A narrowing SHALL change which rows are answered and SHALL NOT change `CAT-R26`'s
+   count; a narrowing that holds no row SHALL be answered as a list of no rows rather than as an empty
+   queue (`SPD-R25`).
```

```diff
+ - **CAT-R40** A member SHALL be able to answer several chosen rows at once — to set one category for a
+   chosen set of them (`ACC-R22`, `CAT-R36`'s `MEMBER`) or to leave a chosen set uncategorized on purpose
+   (`CAT-R27`) — and each row's act SHALL be applied and recorded as that row's own act. A row that is
+   refused SHALL NOT stop the others, and the answer SHALL name each refused row with its refusal, so a
+   member is never told an act they did not get took place. Only the rows a member chose SHALL be answered,
+   and a `VIEWER` SHALL answer none (`CAT-R28`).
```

**Not amended**

- `CAT-R24`. The order (newest first), the scope (what the viewer may read) and what "waiting" means are
  exactly as they are; `CAT-R38` rides on them, and the adapter's `order_by` does not move.
- `CAT-R26`. The count is still the scope's, and it is still the rows themselves rather than a number of
  its own: what `CAT-R38` adds is that the figure is reported beside a page, not that it changes.
- `CAT-R27` and `CAT-R36`. Leaving a row uncategorized on purpose is still one act with one value
  (`REVIEWED`); the bulk press is several of exactly that act, and the row's picker sets `MEMBER` through
  the transaction edit and nothing else.
- `CAT-R28` and `ACC-R13`. A Viewer reads the queue and answers nothing; `CAT-R40` restates it for the
  plural and adds nothing to it.
- `ACC-R22`. The row's own Save is still the transaction's edit, and the bulk press's set is still that
  edit's meaning — one category, one member, `MEMBER`. The queue does not gain a second way to say what a
  category is.
- `CAT-R18`'s rule from a row. Still one row, still in the row.

---

## 4. The scenarios this adds

```diff
+ - **CAT-S32** *(R38, R24, R26)* GIVEN 120 transactions waiting for a category over the accounts a member
+   may read, WHEN the queue is read with a page size of 50, THEN the answer names 120 rows in total, the
+   count is 120, and the first page holds the 50 newest; and WHEN the next page is read, THEN it holds the
+   next 50 with none of the first page repeated and none of the 120 missed; and GIVEN one waiting row lies
+   in an account the member may not read, THEN it is in no page and in no total.
```

```diff
+ - **CAT-S33** *(R39, R26)* GIVEN a queue of 12 waiting rows of which 4 say "Madrones" and 8 do not, WHEN it
+   is narrowed by the text "Madrones", THEN only the 4 are answered, the count is still 12, and the page's
+   shape is the 4's; and WHEN it is narrowed by a text nothing holds, THEN the answer is no rows, the count
+   is still 12, and the queue is not reported as empty (`SPD-R25`).
```

```diff
+ - **CAT-S34** *(R40, R25, R27, R28)* GIVEN 4 waiting rows a member has narrowed to and chosen, WHEN they
+   are given "Dining" in one press, THEN all 4 carry "Dining" as a member's own setting and leave the
+   queue, and no other transaction changes; and WHEN a chosen row is refused — it carries a category by the
+   time the press lands — THEN the other 3 are answered, the refused row is named with its refusal, and
+   nothing about it changed; and WHEN the same four rows are left uncategorized on purpose in one press,
+   THEN each records `REVIEWED` as its own act and each leaves the queue; and WHEN a `VIEWER` presses
+   either, THEN it is refused and nothing is stored (`ACC-S11`).
```

---

## 5. The decisions to approve, all reversible

1. **The removed *Leave uncategorized* button's act lives in the row's picker, and the member's own follow-up
   settled it that way.** The picker's top is unchanged — *Choose a category…* is the first option and is what
   a waiting row shows — and **its second entry is *Leave uncategorized***, which is `CAT-R27`'s act. The
   row's Save is disabled while the picker still holds the first, so every act the row offers — a category, or
   a deliberate leaving — is recorded by a press rather than by a click. That is the protection the member
   named: the button this replaces acted instantly, one stray click took a row out of the queue, and
   `CAT-R27`'s act has no undo of its own — a member reverses it by categorizing the row later, if they
   remember which row it was. The two entries sit in the one control, in the order the member asked for
   (second; the delete target of `CAT-R08` lists its own such entry last, and this one is where the member
   put it). The plural keeps both of `CAT-R40`'s actions: a member who wants to leave several rows alone
   ticks them and presses *Leave uncategorized* in the bulk bar, which is the same act over the chosen set.
2. **Page sizes 10, 20, 50, 100 and 500, and twenty when none is named.** The five are the three tables'
   own (`ACC-R35`, `ACC-R57`), so all three agree on what a member may choose. Twenty is the default because
   the member settled that **every table which pages opens at twenty** — the transaction list already does
   (`ACC-R35`, D37), the queue does, and the suggestions' default moves from fifty to twenty in `002`'s own
   amendment (`docs/amendments/002-accounts-transactions-transfer-suggestions-default-page-size-20.md`,
   D40). The alternative — the queue at fifty, where its sibling the suggestions table was — was drafted
   first and sent back for this one; fifty stays a size a member may choose, and stops being the one nobody
   asks for.
3. **Select all ticks the page shown, and says so.** The control reads *All 20 on this page* and the line
   above the table says the same, exactly as D36 decided for the suggestions and for the same reason: the
   read is paged, a tick set that spans pages has nothing to show it by, and a bulk press over rows nobody
   looked at is how a wrong category gets set. A member who wants more at once raises the page size to 500.
4. **The filter bar offers the five narrowings of `CAT-R39` and no month, and no category.** Month is the
   list's, for `ACC-R38`'s total; a category filter over a queue of rows that carry none is a control that
   cannot narrow anything. The bar is drawn as the Transactions screen draws its own, so the two screens'
   controls are the same controls.
5. **The count is the scope's, always.** `CAT-R26`'s figure does not move when a member narrows the queue,
   and the answer reports the narrowing's own total beside it. A narrowing that holds nothing says so and
   does not say "Nothing to review", because the queue is not empty.
6. **One press is one request, and it is one act per row.** The bulk route takes the action and the chosen
   rows and answers row by row; the rows' own acts are unchanged, and each refusal is that row's. The
   alternative — the screen posting one request per row — makes a member's single press a thing the screen
   has to narrate, and a partial failure a thing it has to invent.
7. **What a press leaves behind.** A row that was answered is gone from the next read, so its tick goes with
   it; a refused row keeps its tick, because its answer is still the member's to make (the suggestions'
   table behaves exactly this way, `TransferSuggestions.tsx`). The page, the size and the narrowings live in
   the address, so a narrowed queue can be linked to and a reload lands where the member was; the tick set
   lives in the screen and is forgotten when any of the three changes, because a tick on a row nobody can
   see is a tick nobody can unmake.

---

## 6. What this means for the code, said now rather than discovered

- **Domain** (`backend/src/spendle/categories/domain/queue.py`). `ReviewQueue` becomes the page: its rows,
  the page's shape, the narrowing's total and `CAT-R26`'s count over the scope. The parsing of a request's
  words — page, size, text, account, source, the two ranges, each with the refusal it earns — is a
  `parse_queue_filters` beside `spendle.accounts.domain.listing.parse_filters`, which it mirrors; the size
  comes from the shared `spendle.shared.domain.pagination.parse_page_size` the other two reads already use,
  with the queue's own five and its own default. Which rows are *waiting* stays the accounts area's adapter's
  decision (`spendle.accounts.adapters.waiting`) and does not move into this module.
- **Port** (`backend/src/spendle/categories/application/ports.py`). `WaitingTransactions` gains what the
  transaction list's port already has (the count, and one page of the matches): a **count in the scope**, and
  **one page of the rows a narrowing holds together with the total it holds**. Both are SQL over the accounts
  area's own tables, because that is where a page of a long list belongs in this codebase
  (`spendle.accounts.adapters.transactions` does the list's), and because a queue read whole and paged in
  Python would be the same mistake at a second address.
- **Application** (`backend/src/spendle/categories/application/queue.py`). `ReadReviewQueue` gains the
  filters and answers the page. The plural is a new use case — `AnswerReviewQueue` — and each chosen row is
  handled by the *existing* per-row rules rather than a second implementation of them: a row is read through
  `RuleTransactions.read_one` in the member's own scope (`ACC-R12`, so one that is not there is refused with
  the answer absence gets), a row that carries a category is refused (`RowCarriesACategory`, which
  `leaving_it_uncategorized` already raises), a row that carries a part is refused (it is not a queue row —
  its value is in its parts, `ACC-R31`), and the write is `RuleTransactions.set_category` with the source the
  act gives: `MEMBER` for a set (`CAT-R36`, the value `ACC-R22`'s edit writes) and `REVIEWED` for a leaving
  (`CAT-R27`). The named category is resolved to one of the household's own before anything is written,
  refused otherwise, exactly as `CAT-R20`'s application resolves its own. Each row's refusal is caught,
  named, and does not stop the rest.
- **API** (`backend/src/spendle/categories/api/queue.py`). `GET /api/review-queue` takes the page, the size
  and the five narrowings and answers the page beside the shape, the narrowing's total and the count — the
  same `PageFacts` the transaction list and the suggestions already return
  (`spendle.accounts.api.facts`), so the frontend's pager stays one control rather than three. **One route**
  is added for the plural, `POST /api/review-queue/bulk`: it takes the action (`SET_CATEGORY` with a category
  id, or `LEAVE_UNCATEGORIZED`) and the chosen rows, and answers what was answered and what was refused, row
  by row. The row's own two routes stay exactly as they are: a row's Save is still `PATCH
  /api/transactions/{id}` (`ACC-R22`) and a single leaving is still
  `POST /api/review-queue/{id}/leave-uncategorized` (`CAT-R27`), which is the act the bulk press runs in
  plural. The queue's read still asks for no writer, and every route that writes still asks for the right to
  write first.
- **Frontend** (`frontend/src/features/categories/ReviewQueueScreen.tsx`). The five-cell grid of rows becomes
  a table with a tick column, the bulk bar above it (the tick count, the one category picker, the press to
  set it, the press to leave), the filter bar above that, and the shared `Pager` below with its size selector
  and First / Previous / Next / Last — every part of it the suggestions' table's own shape
  (`TransferSuggestions.tsx`, `ACC-R57`, `ACC-R58`) so the two tables read as one product. The row's picker
  keeps *Choose a category…* first and gains *Leave uncategorized* second, its Save is disabled while the
  picker holds the first, and the row's instant button goes — the picker's own Save is now the only way to
  record either choice. The nav item's count keeps coming from the same read's `count` (`MoneyLayout.tsx`,
  `CAT-R26`), which `CAT-R38` leaves over the whole scope.
- **Mocks** (`docs/mocks/phase-04-categories/`). `review.html` is redrawn: the filter bar, the table with its
  tick column, the bulk bar, the row's picker and its disabled Save, and the pager. A second page,
  `review-states.html`, is added for the states this change makes worth seeing: loading, an empty queue, a
  narrowing that matches nothing (count whole, no rows), an unreadable read, a bulk press where some rows
  were refused, and what a Viewer sees. The folder's README gains the decisions above and **corrects its own
  two notes that this change outgrows**: the check that "every `queue__row` must hold exactly five cells" (a
  grid of `div`s becomes a table, so the structural check is re-said for the table), and decision 12's "the
  queue's five columns become two lines on a phone".
- **Not in this change, and named so it is not discovered later:** the categories set every picker draws
  (`CAT-R11`) is not paged and nothing here narrows it. A household holds at most 100 categories
  (`CAT-R04`), so the set a picker draws is bounded by a rule already in the spec; the queue's rows are not.

---

## 7. How it is verified: RED, then GREEN

1. **RED.** The tests are written and run before any code changes, and their failing output is recorded in
   `PLAN.md`:
   - `backend/tests/integration/categories/test_review_queue_paging.py` (new) — `CAT-S32`: 120 waiting rows
     at a size of 50 give a total of 120, a count of 120, a first page of the 50 newest and a second page
     holding the next 50 with none repeated and none missed; and a row of an account the viewer may not read
     is in no page and in no total. `CAT-S33`: 12 rows of which 4 say "Madrones" narrow to the 4 with the
     count still 12, and a text nothing holds answers no rows and does not report the queue empty.
   - `backend/tests/integration/categories/test_review_queue.py` (extended) — `CAT-S34`: four chosen rows
     given a category in one press each carry it as `MEMBER` and leave the queue; one refused row does not
     stop the other three and is named; the same four left uncategorized in one press each record `REVIEWED`
     and leave; and a `VIEWER`'s press is refused with nothing stored.
   - `backend/tests/unit/categories/test_queue.py` (extended) — the page's arithmetic over a count, a size
     the queue does not offer refused with its reason, and the crowd of narrowings the list's own tests hold
     said of the queue (`CAT-R39`: a range the wrong way round, a text of whitespace, an unknown source).
   - `backend/tests/unit/test_scripts.py` — the scenario guard moves to **373 scenarios, `CAT` 34**, with
     the three new numbers named in its comment.
2. **GREEN — the backend half.** The code of section 6, then the slice gate over exactly those test files
   (`scripts/check-slice.sh`).
3. **The mock is drawn and approved next, and only then the frontend.** `review.html` and
   `review-states.html` under `docs/mocks/phase-04-categories/`, rendered by `scripts/render-mocks.sh` and
   put to the member (`PLAN.md` section 5, `.clinerules` section 7). The frontend `RED` is
   `frontend/src/features/categories/ReviewQueueScreen.test.tsx` (extended) — the picker's *Choose a
   category…* default, its *Leave uncategorized* second entry, and its Save disabled until one of them is
   chosen (a selection alone records nothing, and choosing *Leave uncategorized* and pressing Save makes
   `CAT-R27`'s act through the route that act already has) — the tick a row, select-all ticking the page
   shown, the bulk bar's two presses, a refused row drawn in its own row, the filter bar narrowing the read,
   and first / previous / next / last with the size selector — failing against today's grid of rows, and then
   the screen is written to pass it.
4. **The phase gate.** `scripts/check.sh` runs the whole battery and must print `GATE PASSED` with zero
   failures before this is called done.

Once this is approved: `specs/004-categories.md` takes the re-worded `CAT-R25` and the new `CAT-R38`,
`CAT-R39`, `CAT-R40`, `CAT-S32`, `CAT-S33` and `CAT-S34`; the mock folder gains its second page and corrects
its own notes; and `PLAN.md` gains one decision row and the progress note that carries the slices above —
the amendment's decisions and the runs, in that file's own manner.
