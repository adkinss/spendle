# An amendment to `002-accounts-transactions.md`: every paged table opens at twenty

**Status: approved by the user on 2026-12-06, and applied to `specs/002-accounts-transactions.md` in the same
change that implements it.** `ACC-R57`'s default becomes 20, the two constants that hold it move, the folder
`docs/mocks/phase-02-accounts/` is re-rendered, and the behaviour is recorded as **D40** in `PLAN.md`.

---

## 1. The instruction, and the one number it moves

The member, on 2026-12-06, while approving `004`'s queue-at-scale amendment:

*"I want the default pagination to be 20 for all the tables that implement pagination. The 'A transfer we
found' table will need to have its default changed to align with the desired 20. Everything else approved."*

Three reads page today, and two of them already agree with that: the transaction list opens at twenty
(`ACC-R35`, D37: "10, 20, 50, 100 or 500, and 20 when none is named"), and the *To review* queue does as of
today's `004` amendment (`CAT-R38`, D39). The transfer suggestions do not. `ACC-R57` reads "10, 20, 50, 100 or
500, and 50 when none is named"; `PER_PAGE = 50` stands in `backend/src/spendle/accounts/domain/transfers.py`;
`TRANSFER_SUGGESTIONS_PER_PAGE = 50` stands in `frontend/src/lib/api/accounts.ts`; and both mock pages draw
the picker with fifty selected and a pager reading "Page 1 of 47 · 50 rows of 2,340".

D38 left the suggestions at fifty because that day's ask was only that the picker *offer* twenty. This
instruction is about the default everywhere, so **D40 supersedes the default half of D38**: D38's four sizes
become five stay exactly as they are, and the size a read that names none receives stops being fifty.

## 2. The behaviour proposed

`ACC-R57` reads "a page size — 10, 20, 50, 100 or 500, and 20 when none is named — and the page to answer
with". A read that names no size is answered twenty pairs at a time; 50, 100 and 500 stay a member's choice,
because they are what a member who wants to judge a lot at once picks, and no size stops being offered.

Nothing else about the read changes. The order (most recent pair first, ties by the two ids), the page's
shape and the total stay as `ACC-R57` has them, and `ACC-S54` names its own size (50) explicitly — so it stays
true as written, exactly as `ACC-S32`'s twenty stayed true for the list when D37 made its size a request's.

## 3. What is amended, and what deliberately is not

```diff
- - **ACC-R57** The transfer suggestions SHALL be readable page by page with a stable order, so paging
-   never repeats or skips a pair (`ACC-R35`'s rule, said of them). The read SHALL take a page size —
-   10, 20, 50, 100 or 500, and 50 when none is named — and the page to answer with, and SHALL answer
+ - **ACC-R57** The transfer suggestions SHALL be readable page by page with a stable order, so paging
+   never repeats or skips a pair (`ACC-R35`'s rule, said of them). The read SHALL take a page size —
+   10, 20, 50, 100 or 500, and 20 when none is named — and the page to answer with, and SHALL answer
    with that page's pairs, the shape of the page, and the total number of suggestions. The pairs SHALL
    be ordered with the most recent pair first, ties broken by the two transaction ids. Every part of
    the answer SHALL cover exactly the accounts the viewer may read (`ACC-R37`).
```

**Not amended**

- `ACC-R35`. The list already opens at twenty; this is the other two reads joining it.
- `ACC-S54`, `ACC-S57`, `ACC-S58`. `S54`'s "page size of 50" is a *request's* size and stays true; `S57` is the
  list's own twenty; `S58`'s twenty is a request's too.
- `ACC-R58`, `ACC-R30`, `ACC-R27`. Linking, dismissing and the trail are untouched.
- The five sizes and the pager's controls. `ACC-R57`'s list is the same list; one number in it moves.

## 4. The scenarios this adds

**None, and that is deliberate.** The default is one number in one constant, and `ACC-S57` already proves the
shape of the rule for the read that has it (a size the read does not offer is refused; a size the read does
offer is answered at that size; a read that names none is answered at the default). A scenario saying "twenty
when none is named" for the suggestions would be the same arithmetic a second time, and the guard's count for
`002` therefore stays at 58.

What *is* corrected is a test of a different kind, and it is named here so it is not mistaken for a test
weakened to pass: `backend/tests/unit/accounts/test_transfers.py` asserts `parse_per_page(None) == PER_PAGE ==
50` today, and `frontend/src/features/accounts/TransactionsScreen.test.tsx` asserts that a read naming no size
asks for `per_page=50` (twice, with the fake's own default beside them). Those four assertions state the
requirement that has changed, so they move to twenty with it — the spec's number, not the test's.

---

## 5. What this means for the code, said now rather than discovered

- **`backend/src/spendle/accounts/domain/transfers.py`**: `PER_PAGE = 50` becomes `20`, and the two places
  that *say* fifty in prose — the comment above `PAGE_SIZES` (which D38 re-wrote to "the size it is answered
  at when it asks for none, which is still fifty") and `parse_per_page`'s docstring (which D38 re-wrote to
  "the default is still fifty") — come to say twenty, naming this amendment and D40 as D38's own words named
  D38. The sizes and the refusal are untouched.
- **`frontend/src/lib/api/accounts.ts`**: `TRANSFER_SUGGESTIONS_PER_PAGE = 50` becomes `20`, with the comment
  above it re-worded the same way. Nothing else in that module moves.
- **The two tests that state the number** (section 4's last paragraph):
  `backend/tests/unit/accounts/test_transfers.py`'s `parse_per_page(None) == PER_PAGE == 50` and
  `frontend/src/features/accounts/TransactionsScreen.test.tsx`'s `per_page` assertions and the fake's own
  `?? 50` default become twenty.
- **`backend/tests/integration/accounts/test_transfer_suggestions_paging.py`**: the module docstring's "…and
  50 when none is named" becomes twenty. That file's scenarios name their own sizes and do not move.
- **The mock folder** `docs/mocks/phase-02-accounts/`: the picker on `suggestions.html` and
  `suggestions-states.html` has twenty selected rather than fifty, their pagers read "20 rows of 2,340" with
  the page count that follows from it, and the README's decision 3 — which says fifty is the default because
  it fills a screen — is corrected to twenty, with the two lines that quote "2 of 50 on this page ticked"
  following. **The pages are re-rendered and put to the member before the frontend constant moves**
  (`.clinerules` section 7); a mock that says fifty while the screen says twenty is a mock that is wrong.
- **Not in this change**: no route, no field, no refusal, and no change to what any size other than the
  default does. There is no migration, because nothing stores a page size: a page is a request's word.

---

## 6. How it is verified: RED, then GREEN

1. **RED.** The four assertions of section 4's last paragraph and the paging module's docstring are corrected
   to the spec's number *first*, and they fail against `PER_PAGE = 50` and `TRANSFER_SUGGESTIONS_PER_PAGE =
   50`: `assert parse_per_page(None) == 20` fails on fifty, and the screen's
   `expect(...query.get("per_page")).toBe("20")` fails on `"50"`. The failing output is recorded in
   `PLAN.md`.
2. **GREEN.** The two constants move; the slice gate runs over exactly those files
   (`scripts/check-slice.sh`) with `ruff`, `ruff format --check`, `mypy --strict` and the named tests.
3. **The mock is re-rendered and approved** (`scripts/render-mocks.sh docs/mocks/phase-02-accounts`), and the
   frontend constant moves only with it.
4. **The phase gate.** `scripts/check.sh` must print `GATE PASSED` with zero failures.

Approved and applied in the same change: `specs/002-accounts-transactions.md` reads twenty, both constants
move, the two tests and the paging module's docstring state it, the folder `docs/mocks/phase-02-accounts/` is
re-rendered, and `PLAN.md` records **D40** and the runs.
