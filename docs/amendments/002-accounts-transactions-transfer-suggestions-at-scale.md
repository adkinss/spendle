# An amendment to `002-accounts-transactions.md`: the transfer suggestions, read and answered at scale

**Status: approved by the user on 2026-12-06, and applied to `specs/002-accounts-transactions.md` in the
same change that implements it.** The new requirements `ACC-R57` and `ACC-R58`, the scenarios `ACC-S54`,
`ACC-S55` and `ACC-S56`, and the re-worded `ACC-R30` are in the spec, and the behaviour is recorded as
**D36** in `PLAN.md`.

---

## 1. The report, and where the specification is silent

The report: *a member with thousands of transactions to review wants the transfer suggestions as a table,
one suggested pair to a row, and wants to answer many of them in one press — link them or dismiss them —
with a box to tick each row, a way to tick the lot, a choice of 10, 50, 100 or 500 rows to a page, and
first / previous / next / last under the table.*

Three facts of the code stand behind it, and none of them is a defect on its own:

- **The suggestions are read whole.** `ReadTransferSuggestions` hands over *every* pair
  (`backend/src/spendle/accounts/application/transfers.py`), and `GET /api/transfers/suggestions` answers
  all of them. Every other long list in the product is read a page at a time — the transaction list is
  `ACC-R35`, "readable page by page with a stable order" — but no requirement says it of the suggestions.
- **Answering is one pair per act.** `ACC-R30` is phrased in the singular: "a suggestion SHALL be accepted
  or dismissed by a member". There is a route per pair and no route that takes more than one.
- **The order is oldest pair first.** `suggestions()` sorts by the pair's earlier day ascending, and the
  screen draws the result top to bottom, so the newest thing a member wants to judge sits at the bottom of
  a list that can be thousands long.

`002` is also silent on the screen: `docs/mocks/phase-02-accounts/transactions.html` draws one panel, *A
transfer we found*, with a Link and a Dismiss for a single pair (that folder's decision 5). So this is a
specification gap rather than a coding defect: two gaps — a read with no window, and an act with no plural
— and one screen decision (the panel) that does not survive the member's own data volume. It is answered
here.

---

## 2. The behaviour proposed

**The read gets a window.** The transfer suggestions are read a page at a time with a stable order, in the
same shape as the transaction list: a page size of **10, 50, 100 or 500** (50 when none is named), the page
to answer with, and an answer carrying that page's pairs together with the shape of the page and the total
number of suggestions. Ordering becomes **newest pair first** — the pair's later day first, ties broken by
the two ids — so the list reads like every other list in the product (`ACC-R24`, `ACC-R35`) and paging over
it never repeats or skips a pair.

**Answering gets a plural.** A member can answer several chosen pairs in one press: *link these as
transfers*, or *dismiss these*. Each chosen pair's act is `ACC-R27`'s or `ACC-R30`'s own act, applied and
recorded as that pair's own act — so the bulk press invents no new meaning for "link" or "dismiss". A pair
that is refused (a row that is already an end of a link, `ACC-S26`) **does not stop the others**, and the
answer names every refused pair with its refusal, because a member who pressed once must be told exactly
what did and did not happen. Only the pairs that were chosen are answered: `ACC-R30`'s "never linked on its
own" is untouched, and a `VIEWER` still answers nothing (`ACC-R13`).

**Why independent rather than all-or-nothing.** The import's all-or-nothing rule (`ACC-R45`) is about a
file of rows that must land together or not at all, and it is right there. A page of suggestions is the
opposite kind of set: each pair is its own act between its own two rows, and the commonest refusal — a
suggestion gone stale because a member linked one of its rows on another screen — is a fact about *that
pair*. Making 499 good answers depend on the 500th would be wrong, and rolling the whole press back would
make a member's work vanish for a reason they cannot see.

**Why the table.** A pair has two sides, so a row keeps both halves together — the account, date and
description of each, and the two amounts — and puts the tick, the two presses and nothing else beside them.
That is the phase 2 folder's own layout rule: a table wide enough for both halves takes the whole content
width on its own row.

---

## 3. What is amended, and what deliberately is not

**Added**

```diff
+ - **ACC-R57** The transfer suggestions SHALL be readable page by page with a stable order, so paging never
+   repeats or skips a pair (`ACC-R35`'s rule, said of them). The read SHALL take a page size — 10, 50, 100
+   or 500, and 50 when none is named — and the page to answer with, and SHALL answer with that page's
+   pairs, the shape of the page, and the total number of suggestions. The pairs SHALL be ordered with the
+   most recent pair first, ties broken by the two transaction ids. Every part of the answer SHALL cover
+   exactly the accounts the viewer may read (`ACC-R37`).
```

```diff
+ - **ACC-R58** A member SHALL be able to answer several suggestions at once — to link a chosen set of the
+   pairs as transfers (`ACC-R27`) or to dismiss a chosen set (`ACC-R30`) — and each pair's act SHALL be
+   applied and recorded as that pair's own act. A pair that is refused SHALL NOT stop the others, and the
+   answer SHALL name each refused pair with its refusal, so a member is never told an act they did not get
+   took place. Only the pairs a member chose SHALL be answered, and a `VIEWER` SHALL answer none
+   (`ACC-R13`).
```

**Amended**

```diff
- - **ACC-R30** The system SHALL suggest a transfer link when one transaction's amount is the exact
-   opposite of another's, the two are in different accounts, and their dates are within 3 days. A
-   suggestion SHALL be accepted or dismissed by a member, and SHALL never be linked on its own.
+ - **ACC-R30** The system SHALL suggest a transfer link when one transaction's amount is the exact
+   opposite of another's, the two are in different accounts, and their dates are within 3 days. A
+   suggestion SHALL be accepted or dismissed by a member — one pair at a time, or several chosen at once
+   (`ACC-R58`) — and SHALL never be linked on its own.
```

**Not amended**

- `ACC-R27`. A link is still one-to-one between two rows of two accounts, and the bulk act makes no second
  kind of link: it makes several ordinary ones.
- `ACC-R28`, `ACC-R29`, and `ACC-R31` to `ACC-R34`. Linking and unlinking still move rows in and out of
  income and spending totals exactly as they do today.
- `ACC-R35` and the transaction list's own pager. The suggestions take the *shape* of `ACC-R35`'s rule; the
  list's page of twenty (`PER_PAGE`, `spendle.accounts.domain.listing`) is the list's own decision and is
  untouched, because `ACC-R35` is about the list.
- `ACC-R13`. A `VIEWER` reads and changes nothing; `ACC-R58` restates it for the plural act and adds nothing
  to it.
- The dismissal's existing meaning (`ACC-R30`, and the slice decision that removing a link dismisses the
  pair). A bulk dismissal is several of exactly that act.

---

## 4. The scenarios this adds

```diff
+ - **ACC-S54** *(R57)* GIVEN 120 suggested pairs over the accounts a member may read, WHEN the suggestions
+   are read with a page size of 50, THEN the answer names 120 suggestions in total and the first 50 begin
+   with the most recent pair, and WHEN the next page is read, THEN it holds the next 50 with none of the
+   first page repeated and none of the 120 missed. And GIVEN one of the pairs lies in an account the member
+   may not read, THEN it is in none of the pages and in no total.
```

```diff
+ - **ACC-S55** *(R58, R27)* GIVEN three suggested pairs, one of which has a row a member has just linked
+   elsewhere, WHEN the three are linked at once, THEN the two still-linkable pairs become transfers, the
+   refused pair is named with its refusal, every link is one-to-one, and no other transaction changes.
```

```diff
+ - **ACC-S56** *(R58, R30, R13)* GIVEN four suggested pairs, WHEN a member dismisses three of them at
+   once, THEN those three are answered and are not offered again on the next read while the fourth still
+   is, each dismissal is recorded as its own act (`SPD-R28`), and WHEN a `VIEWER` answers any pair, THEN it
+   is refused and nothing is stored (`ACC-S11`).
```

---

## 5. The decisions to approve, all reversible

1. **Where the table lives.** The panel *A transfer we found* on the Transactions screen becomes the
   table, beneath the transaction list and across the whole content width. It stays on that screen: no new
   rail destination and no new sub-navigation item, which would change the shell phase 0 approved and the
   money area phase 2 approved. The phase 2 folder's own layout rule asks for exactly this — a table wide
   enough for both halves of a pair takes the whole width on its own row.
2. **One row per pair, both halves on the row.** The tick, the outgoing row (account · date · description,
   and its amount), the incoming row (the same, and its amount) and the two presses. A pair is one thing to
   judge, so it is one row; the alternative — a row per transaction, two rows per suggestion — would make a
   member work out which rows are the pair.
3. **Page sizes 10, 50, 100 and 500, fifty when none is named.** The four sizes are the member's ask, and
   fifty is the default because it fills a screen without a scroll and keeps the read small.
4. **"Select all" ticks the page shown, and says so.** The control reads *All 50 on this page* and the
   line under the table says the same. It does not reach pairs on pages a member has not seen: the read is
   paged, a tick set that spans pages has nothing to show it by, and a bulk press over rows nobody looked at
   is how a wrong link gets made. A member who wants to answer more at once raises the page size to 500.
   **This is the one I would most like confirmed**, because "select all" is where the ask and the honesty of
   the screen pull against each other.
5. **The bulk presses are independent per pair, and report.** *Link 12 as transfers* and *Dismiss 12* act
   on the pairs ticked, each pair by its own act; the answer names what was done and what was refused and
   why ("Linked 11 · 1 refused: already in a transfer"). Section 2 says why this is not all-or-nothing.
6. **The order becomes newest pair first**, where today it is oldest first. A paged list needs one order
   that every read agrees on, and newest first is the order the queue and the list already use.
7. **The pager is the app's own, with the page size at the left and four buttons at the right.** The
   shared `Pager` (`frontend/src/components/ui/primitives.tsx`) has Previous and Next today; it gains First
   and Last, which the transaction list then shows as well. That is a change to a screen already approved
   in phase 2, it is the ask, and it is worth one confirming word.
8. **The counts stay honest in the trail.** A bulk dismissal is the existing act several times, so it
   writes one dismissal row and one trail record per pair (`SPD-R28`); a bulk link writes the link rows and
   no trail record, which is the existing rule for a single link. Nothing new is recorded, and nothing is
   recorded in a lump that would hide which pair was answered.

---

## 6. What this means for the code, said now rather than discovered

- **Domain** (`backend/src/spendle/accounts/domain/transfers.py`). `suggestions()` keeps its rule and its
  pairs exactly as they are and changes one thing: the order becomes newest pair first — the pair's *later*
  day, then the two ids — so the list is the same list on every read and paging can be trusted. The
  paging itself is not written here: it is `spendle.shared.domain.pagination`, the `Page` and `paginate`
  the insights and identity reads already use.
- **Application** (`backend/src/spendle/accounts/application/transfers.py`). `ReadTransferSuggestions`
  gains the page size and the page number and answers a page of pairs with the total, still writing nothing
  (`ACC-R30`'s "never linked on its own"). The plural acts are two new use cases, and each is a loop over
  the *existing* single-pair act, not a second implementation of it: `LinkTransfer` and
  `DismissTransferSuggestion` already run the role check (`ACC-R13`), the read of each row scoped to the
  household and to what the viewer may see (`ACC-R11`, `ACC-R12`) and the pair's own rules
  (`require_two_accounts`, `require_no_existing_link`), so the bulk case runs those once per chosen pair and
  catches each pair's refusal instead of letting it stop the rest. No rule is written twice, and a pair's
  act is byte for byte the act a member would have made by pressing its own row.
- **API** (`backend/src/spendle/accounts/api/transfers.py`). `GET /api/transfers/suggestions` takes the
  page size and the page number and answers the pairs beside the page's shape and the total — the same
  `PageFacts` the transaction list already returns (`backend/src/spendle/accounts/api/facts.py`), so the
  frontend's pager is one control, not two. **One route** is added for the plural acts,
  `POST /api/transfers/bulk`: it takes the action (`LINK` or `DISMISS`) and the pairs a member chose, and
  answers what was answered and what was refused, pair by pair, each refusal with its own code and its own
  sentence. One press is one request, whatever the number of pairs it carries — and a row's own press is
  the same request over a set of one, so a screen has one way of answering a suggestion rather than two.
  The suggestion read still asks for no writer, and every route that writes still asks for the right to
  write first. (This paragraph said "two routes … each takes the chosen pairs" when the amendment was
  first written, which cannot both be true; the one-route reading was settled by the user on 2026-12-06 and
  the wording corrected to it, the code having been built and tested that way.)
- **Frontend.** The suggestions panel in `frontend/src/features/accounts/TransactionsScreen.tsx` becomes
  the table; `Pager` in `frontend/src/components/ui/primitives.tsx` gains First and Last; a page-size
  selector sits at the pager's left; the tick set is the screen's own state and is cleared when the page or
  the page size changes, because a tick on a row nobody can see is a tick nobody can unmake.
- **Not in this change, and named so it is not discovered later:** the *To review* categorization queue's
  own scale. It is read whole today and it is `004`'s (`CAT-R24`), not `002`'s; this amendment does not
  touch it, and a member who wants that queue paged wants a second amendment to `004`.

---

## 7. How it is verified: RED, then GREEN

1. **RED.** The tests are written and run before any code changes, and their failing output is recorded in
   `PLAN.md`:
   - `backend/tests/integration/accounts/test_transfer_suggestions_paging.py` (new) — `ACC-S54`: 120
     suggestible pairs at a page size of 50 give a total of 120, a first page of 50 that begins with the
     most recent pair, and a second page holding the next 50 with none repeated and none of the 120 missed;
     and a pair with a leg in an account the viewer may not read is in no page and in no total.
   - `backend/tests/integration/accounts/test_transfer_links.py` (extended) — `ACC-S55`: three pairs, one of
     them stale, linked at once, so two links exist, the refusal is named, one-to-one still holds and no
     other row changed. `ACC-S56`: four pairs, three dismissed at once, so those three leave the next read,
     the fourth is still offered, three trail records exist, and a `VIEWER` is refused with nothing stored.
   - `backend/tests/unit/accounts/test_transfers.py` (extended) — the order is newest pair first, and two
     reads of the same rows are the same list.
2. **GREEN — the backend half.** The code of section 6, then the slice gate over exactly those three
   backend test files (`scripts/check-slice.sh`), so no test that has nothing to do with this change is
   run while it is being written.
3. **The mock is drawn and approved next, and only then the frontend.** A page under
   `docs/mocks/phase-02-accounts/` shows the table with its tick column, the two bulk presses above it,
   the page-size selector and the four pager buttons below it, and the states that matter: loading, no
   suggestions at all, an unreadable read, a bulk press where some pairs were refused, and the narrow
   width. The page is approved **before** the screen or its `vitest` case is written (`.clinerules`
   section 7), because a mock and a spec that differ are settled in the spec's favour and the mock
   corrected. The frontend `RED` is `frontend/src/features/accounts/TransactionsScreen.test.tsx`
   (extended) — the table with a tick on every row, select-all ticking the page shown, a bulk press
   sending one request carrying the pairs that were ticked, a refusal drawn beside the table, the
   page-size selector, and
   first / previous / next / last — failing against the old panel, and then the screen is written to pass
   it.
4. **The phase gate.** `scripts/check.sh` runs the whole battery and must print `GATE PASSED` with zero
   failures before this is called done.

Once this is approved: `specs/002-accounts-transactions.md` takes `ACC-R57`, `ACC-R58`, `ACC-S54`,
`ACC-S55`, `ACC-S56` and the re-worded `ACC-R30`; the mock folder gains the page and updates its README;
and `PLAN.md` gains one decision row and the checklist entries that carry the slices above.
