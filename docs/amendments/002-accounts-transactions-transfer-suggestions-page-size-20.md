# An amendment to `002-accounts-transactions.md`: the transfer suggestions offer twenty a page

**Status: approved by the user on 2026-12-06, and applied to `specs/002-accounts-transactions.md` in the
same change that implements it.** The re-worded `ACC-R57` and the new `ACC-S58` are in the spec, the
default stays fifty exactly as drafted (the user chose the first option in section 5), and the behaviour is
recorded as **D38** in `PLAN.md`.

---

## 1. The report, and the one number it changes

The member, looking at *A transfer we found* on the Transactions screen on 2026-12-06: *"the Rows per page
dropdown should include 20, just like the Transactions table does."*

The suggestions offer four sizes today and twenty is not one of them. `ACC-R57` reads "a page size — 10,
50, 100 or 500, and 50 when none is named"; `PAGE_SIZES = (10, 50, 100, 500)` and `PER_PAGE = 50` stand in
`backend/src/spendle/accounts/domain/transfers.py`; `TRANSFER_SUGGESTION_SIZES = [10, 50, 100, 500]` stands
in `frontend/src/lib/api/accounts.ts`; and both mock pages draw those four
(`docs/mocks/phase-02-accounts/suggestions.html`, `suggestions-states.html`). One panel above, the same
screen's transaction list offers five — `ACC-R35`: "10, 20, 50, 100 or 500, and 20 when none is named". So
the two pickers on one screen disagree about what a member may choose.

This is a requirement change rather than a copy change, so it is settled in the spec before it is built:
which sizes a read accepts is `ACC-R57`'s own sentence, and a size the read does not offer is refused with
`UnknownPageSize`'s reason rather than quietly answered at another size. The change itself is one number in
one list.

## 2. The behaviour proposed

**The offered sizes gain twenty.** `ACC-R57` reads "a page size — 10, 20, 50, 100 or 500, and 50 when none
is named", and a read at 20 is answered twenty pairs at a time with `page.per_page` naming the size it
used, exactly as a read at 50 is answered today. A size outside those five is still refused with its
reason, and a read that names no size at all still gets fifty.

**The default stays fifty, and that is the one thing to confirm.** The ask was that the dropdown *include*
20, not that it open at 20. Fifty is the suggestions' default for a reason of their own — a suggested pair
is two rows to judge, so fifty pairs fill a screen where twenty transactions do — and moving the default
would silently change what every client that names no size receives. The other reading, "exactly like the
Transactions table", would take the default to twenty as well: it is one word in one constant (`PER_PAGE`),
it is reversible, and it is the alternative named in section 5.

**Nothing else moves.** The order stays the most recent pair first, ties broken by the two ids; the bulk
presses stay one act per pair with each refusal named; the read still writes nothing; and the page's own
shape and the total stay exactly as `ACC-S54` already proves them.

---

## 3. What is amended, and what deliberately is not

**Amended** — one sentence of `ACC-R57`, and nothing else in it:

```diff
  - **ACC-R57** The transfer suggestions SHALL be readable page by page with a stable order, so paging
-   never repeats or skips a pair (`ACC-R35`'s rule, said of them). The read SHALL take a page size — 10,
-   50, 100 or 500, and 50 when none is named — and the page to answer with, and SHALL answer with that
-   page's pairs, the shape of the page, and the total number of suggestions. The pairs SHALL be ordered
-   with the most recent pair first, ties broken by the two transaction ids. Every part of the answer SHALL
-   cover exactly the accounts the viewer may read (`ACC-R37`).
+   never repeats or skips a pair (`ACC-R35`'s rule, said of them). The read SHALL take a page size —
+   10, 20, 50, 100 or 500, and 50 when none is named — and the page to answer with, and SHALL answer
+   with that page's pairs, the shape of the page, and the total number of suggestions. The pairs SHALL
+   be ordered with the most recent pair first, ties broken by the two transaction ids. Every part of
+   the answer SHALL cover exactly the accounts the viewer may read (`ACC-R37`).
```

**Not amended**

- `ACC-R58` and the bulk acts. A press still answers exactly the pairs that were ticked, each pair by its
  own act, refused per pair with its own reason.
- `ACC-R57`'s order, its window and its scoping. Newest pair first, ties by ids, every part covering
  exactly the accounts the viewer may read: all untouched.
- `ACC-R30` and `ACC-R13`. Nothing about the pair rule, or about a `VIEWER` answering none, changes.
- `ACC-R35` and the transaction list's own numbers. The list keeps its five sizes *and its twenty* — that
  is the list's own decision, and `ACC-S32` is written at twenty (which is why **D37** left twenty as both
  a choice and the default). The suggestions take the same five numbers with a different default.
- `ACC-S54`, `ACC-S55` and `ACC-S56`. They stay as written: the new size does not touch the fifty-at-a-time
  reading, the plural acts or the dismissal.
- `docs/amendments/002-accounts-transactions-transfer-suggestions-at-scale.md`, the D36 amendment, whose
  decision 3 says "page sizes 10, 50, 100 and 500, fifty when none is named". It stays as the record of that
  change, and the supersession of its sizes half is recorded the way D37's was: in the new decision row in
  `PLAN.md`, not by editing the older document.

---

## 4. The scenario this adds

```diff
+ - **ACC-S58** *(R57)* GIVEN 40 suggested pairs over the accounts a member may read, WHEN the suggestions
+   are read with a page size of 20, THEN the first page holds 20 pairs, names 40 in total and names the
+   size it used as 20, and the second page holds the other 20 with none repeated and none missing; and
+   WHEN a size the suggestions do not offer is named, THEN the read is refused with the reason and
+   nothing is answered at another size.
```

**Why an added scenario rather than a clause inside `ACC-S54`.** `ACC-S54` is written at fifty and is a test
in `test_transfer_suggestions_paging.py` today; a new size, the shape of a page at it, and a refusal the
suggestions have never had proved are their own scenario — and this is exactly the shape `ACC-S57` gave the
list's own size one change ago. The guard therefore moves from 369 scenarios to **370**, and `ACC` from 57
to **58**.

---

## 5. The decisions to approve, all reversible

1. **Twenty joins the suggestions' sizes, and the default stays fifty.** *This is the one to confirm.* The
   five sizes are 10, 20, 50, 100 and 500, and a read that names none still gets fifty. The alternative —
   take the default to twenty as well, so the two pickers on the screen behave identically — is one word in
   one constant (`PER_PAGE`), and it costs two things: the first screen of suggestions halves, and every
   client that names no size starts receiving different pages than it does today.
2. **The two lists keep their own declarations of the numbers, even though they now name the same five.**
   `PAGE_SIZES` in `accounts/domain/transfers.py` and `PAGE_SIZES` in `accounts/domain/listing.py`;
   `TRANSFER_SUGGESTION_SIZES` and `TRANSACTION_PAGE_SIZES` in the frontend. `ACC-R35` and `ACC-R57` are two
   requirements with two defaults — twenty and fifty — so one shared tuple could not hold both — and a
   later change to one list's sizes must not silently move the other's. Where the sharing belongs is the
   *shape* of the refusal, and that is already shared (`spendle.shared.domain.pagination.parse_page_size`,
   with `UnknownPageSize` beside it), so neither list says it twice.
3. **The picker draws the read's numbers, and the read stays the authority.** The five numbers live in the
   domain tuple and the frontend constant draws them; nothing else reads them. There is no test that ties
   the frontend constant to the backend tuple today — for either list — and this change does not add one.
   What keeps them honest is the refusal: a size the read does not offer is refused with its reason, so a
   picker that drifted would show a member an error rather than quietly wrong pages, and the two are
   checked together every time a size changes, as here. If you would rather the read itself named the sizes
   it accepts, so the screen could not drift at all, that is a second amendment and a real change to the
   answer's shape.
4. **No maximum changes for a bulk press.** Raising the size to 500 still means at most 500 pairs ticked by
   *All on this page* (`ACC-R58`), and the new 20 changes only the small end.

---

## 6. What this means for the code, said now rather than discovered

- **Domain** (`backend/src/spendle/accounts/domain/transfers.py`). `PAGE_SIZES` becomes
  `(10, 20, 50, 100, 500)`; `PER_PAGE` stays `50`; the comment above the tuple and `parse_per_page`'s
  docstring ("which is one of four … Which four") come to say five. Nothing else in the domain changes:
  `parse_page_size` already takes the offered sizes and the default, so no second refusal is written.
- **Application and API: nothing at all.** The size already travels — `parse_per_page` in
  `accounts/api/transfers.py`, into `ReadTransferSuggestions`, whose answer already carries
  `page.per_page`.
- **Frontend** (`frontend/src/lib/api/accounts.ts`). `TRANSFER_SUGGESTION_SIZES` becomes
  `[10, 20, 50, 100, 500]` and its comment is re-worded; `TRANSFER_SUGGESTIONS_PER_PAGE` stays `50`.
  `TransferSuggestions.tsx` needs no change: it already draws `sizes={TRANSFER_SUGGESTION_SIZES}`.
- **Mocks** (`docs/mocks/phase-02-accounts/`). `suggestions.html` and `suggestions-states.html` gain
  `<option>20</option>` in their pickers; the README's decision 5 line reads "(10, 20, 50, 100 or 500)";
  the folder is re-rendered with `scripts/render-mocks.sh`.
- **Tests.** `backend/tests/integration/accounts/test_transfer_suggestions_paging.py` gains `ACC-S58`: 40
  pairs at a size of 20 give two pages of twenty with a total of 40 and `per_page` of 20, none repeated and
  none missed, and an unoffered size is refused with its code and changes nothing.
  `backend/tests/unit/accounts/test_transfers.py` gains the size-and-refusal test the suggestions have never
  had — `parse_per_page(None) == PER_PAGE == 50`, every offered size passing through, and an unoffered size
  raising `UnknownPageSize` naming the size — the shape `backend/tests/unit/accounts/test_listing.py`
  already holds for the list. `frontend/src/features/accounts/TransactionsScreen.test.tsx` gains the
  assertion that the suggestions' picker offers 20 and that choosing it asks for `per_page=20` at page one.
- **Not in this change, and named so it is not discovered later:** the *To review* categorisation queue's
  own scale (`004`'s `CAT-R24`). Still read whole, still a second amendment to `004`.

---

## 7. How it is verified: RED, then GREEN

1. **RED.** The two tests are written and run before any code changes, and their failing output is recorded
   in `PLAN.md`: the integration test fails because a read at 20 is refused as an unoffered size
   (`unknown_page_size` rather than a page of twenty), and the frontend test fails on a picker that offers
   no 20.
2. **GREEN — the code of section 6, then `scripts/check-slice.sh`** over the three test files, then
   `tsc --noEmit`.
3. **The mock is corrected and re-rendered in the same change**, because it draws the sizes.
4. **The phase gate.** `scripts/check.sh` must print `GATE PASSED` with zero failures, and the guard's own
   line must read **370 scenario tests, every spec covered**, before this is called done.

Once this is approved: `specs/002-accounts-transactions.md` takes the re-worded `ACC-R57` and `ACC-S58`; the
mock folder's two pickers and its README gain the size and the folder is re-rendered; `PLAN.md` gains the
**D38** row and the progress note; and the files of section 6 change.

