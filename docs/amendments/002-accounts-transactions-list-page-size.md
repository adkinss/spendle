# An amendment to `002-accounts-transactions.md`: the transaction list's page size, at the member's choice

**Status: approved by the user on 2026-12-06 and applied to `specs/002-accounts-transactions.md` in the
same change that implements it.** `ACC-R35` is re-worded and `ACC-S57` added, and the behaviour is
recorded as **D37** in `PLAN.md`. The proposal went in as written: **10, 20, 50, 100 or 500, with twenty
when none is named** — the five-size reading, so nothing a client does today changes and `ACC-S32` stays
true as it stands. The alternative in section 2 (the suggestions' four sizes with fifty as the default)
was not taken and stands here only as the record of what was weighed.

---

## 1. The report, and what the specification says today

The report, alongside the copy changes of the same review: *at the foot of the transaction list, put the
same "Rows per page" choice the transfer suggestions have.*

Three facts stand behind it, and none of them is a defect on its own:

- **The list's size is fixed at twenty.** `PER_PAGE = 20` in `spendle.accounts.domain.listing`, and the
  list's page is built from it — `offset_for` and `pages_for` take no size at all.
- **The API cannot be asked for another size.** `GET /api/transactions` takes a page and ten filters and no
  `per_page`. The suggestions' read takes both, because `ACC-R57` gave it both.
- **The specification says so on purpose.** `ACC-S32` reads "paged 20 at a time", and the decision slice
  2.7 recorded is that "the size is not a request's … there is no `per_page` parameter: a client cannot ask
  for a page the size of the list" (`PLAN.md`).

So this is a gap the member has now named: the control exists one table away, on the same screen, and the
list they use most does not have it.

---

## 2. The behaviour proposed

**The list's read takes a page size.** `GET /api/transactions` gains `per_page`, one of **10, 20, 50, 100
or 500**, and answers the page at that size. Twenty stays the default *and* stays one of the choices, so a
request that names no size is answered exactly as it is today, and `ACC-S32`'s arithmetic ("50 transactions
… paged 20 at a time … 20, 20 and 10") remains true as written. A size the list does not offer is refused
with its reason — the same refusal the suggestions already raise (`unknown_page_size`) — because a size
quietly answered at another size is how a member comes to read the wrong page.

**Nothing else about the list moves.** `page` still selects the page, `page.per_page` still reports the
size the answer used, `ACC-R36`'s count is still over every match rather than the rows in hand, and the
order is still `ACC-R35`'s (posted date descending, then creation time descending), so a bigger page is a
bigger window on the same list and paging still never repeats or skips a row.

**The export is untouched.** A file holds every match and takes no size (`ACC-R54`), so the export link
drops the size word exactly as it already drops the page.

**The alternative, if the member would rather the two lists spoke with one voice.** The four sizes of
`ACC-R57` — 10, 50, 100 and 500 — with **50** when none is named, which is what the suggestions do. It is
tidier to explain and it is what "the same dropdown" most literally means; the cost is that it changes what
a read that names no size answers, and that `ACC-S32` is re-worded to a size the list offers (its
arithmetic re-cut to ten-row pages). **This is the one to confirm.**

---

## 3. What is amended

```diff
- - **ACC-R35** The list SHALL be ordered by posted date descending, then by creation time descending,
-   and SHALL be readable page by page with a stable order, so paging never repeats or skips a row.
+ - **ACC-R35** The list SHALL be ordered by posted date descending, then by creation time descending,
+   and SHALL be readable page by page with a stable order, so paging never repeats or skips a row. The
+   read SHALL take a page size — 10, 20, 50, 100 or 500, and 20 when none is named — and SHALL answer
+   with `page.per_page` naming the size it used, so a screen can offer the choice without the size
+   becoming a filter.
```

`ACC-S32` is **not** amended under the proposal — "paged 20 at a time" stays a size the list offers. Under
the alternative it is re-worded, and that re-wording is named in the approval.

```diff
+ - **ACC-S57** *(R35, R36)* GIVEN 120 transactions, WHEN the list is read with a page size of 100, THEN
+   the first page holds 100 rows and names 120 in total, the second page holds the remaining 20, no row
+   appears twice and none is missing; and WHEN a size the list does not offer is named, THEN the read is
+   refused with the reason and nothing is answered at another size; and WHEN the same selection is
+   exported, THEN the file still holds every match rather than the 100 rows in hand.
```

---

## 4. The decisions to approve, all reversible

1. **Five sizes, with twenty kept as both the default and a choice.** Nothing a client does today changes,
   and the scenario the list already has stays true. The alternative — the suggestions' four sizes with
   fifty as the default — is in section 2 and is the one worth a confirming word.
2. **The picker sits at the pager's left and reads *Rows per page*.** That is where `ACC-R57`'s picker sits
   and what the member asked the label to say; the shared `Pager` already draws it, so the list asks for the
   same control rather than a second one.
3. **The size lives in the address** (`per_page`, beside `page`), so a list at 100 a page can be linked to
   and a reload lands where the member was.
4. **Changing the size returns to the first page.** A size is not a filter, and page 47 of ten-row pages is
   not page 47 of five-hundred-row pages; the suggestions already behave this way, so the two agree.
5. **The export keeps holding everything** and never names a size (`ACC-R54`).

---

## 5. What this means for the code, said now rather than discovered

- **Shared** (`backend/src/spendle/shared/domain/pagination.py`). The size rule moves here as one function
  over an *offered* set — `parse_page_size(asked, offered=...)` with its refusal — because two lists now
  offer two different sets and the refusal's shape should not be said twice. `UnknownPageSize` goes with
  it, and `accounts/domain/transfers.py` imports it for the suggestions' four. (The alternative, a second
  parser in `listing.py`, repeats a rule the shared module exists to keep in one place.)
- **Domain** (`backend/src/spendle/accounts/domain/listing.py`). `PER_PAGE` stays as the default, and the
  list's own five sizes are named beside it. `offset_for` and `pages_for` take the size the read is using,
  as the suggestions' `a_page_of` already does.
- **Application and API.** `ReadTransactions` gains the size, and `GET /api/transactions` reads `per_page`
  off the request through the domain's parser — so a size the list does not offer is refused with the
  reason rather than answered at another size.
- **Frontend.** The list's query sends `per_page`; the address gains the word; `Pager` already takes
  `perPage`, `sizes` and `onSize` (D36 built them), so the list asks for the picker and nothing new is
  drawn. `exportCsvHref` drops `per_page` beside `page`, because a file has no size.
- **Not in this change, and named so it is not discovered later:** the import preview's twenty
  (`ACC-R41` — a file's preview, not a window on a list) and the account's own transaction list
  (`GET /api/accounts/{id}/transactions`, which is not paged at all). Neither is a pager; neither is
  touched.

---

## 6. How it is verified: RED, then GREEN

1. **RED.** `backend/tests/integration/accounts/test_transaction_list.py` (extended) for `ACC-S57`: 120 rows
   at a size of 100 give 100 then 20 with none repeated and none missing, a read that names no size is
   still answered twenty at a time, a size the list does not offer is refused with its code, and the
   export of the same selection still holds 120 rows. `frontend/src/features/accounts/
   TransactionsScreen.test.tsx` (extended) for the picker: the list asks for the size the member chose,
   goes back to the first page when it changes, and the export link carries no size.
2. **GREEN.** The code of section 5, then `scripts/check-slice.sh` over exactly those two files.
3. **The mock, corrected and re-rendered.** `docs/mocks/phase-02-accounts/transactions.html`'s own pager
   gains the picker at its left (the suggestions' already has one), and the three captures are re-rendered.
4. **The phase gate.** `scripts/check.sh` must print `GATE PASSED` with zero failures before this is done.

Once this is approved: `specs/002-accounts-transactions.md` takes the re-worded `ACC-R35` and `ACC-S57`,
`PLAN.md` gains one decision row and the checklist entries above, and slice 2.7's decision 3 — "the size is
not a request's" — is recorded as superseded rather than left standing.
