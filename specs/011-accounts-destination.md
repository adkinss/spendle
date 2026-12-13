# Child Specification 011: the Accounts destination

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `NAV`
- **Status:** approved by the user on 2026-12-08, with the mocks in
  `docs/mocks/phase-13-accounts-destination/`. **Built on 2026-12-08**, in two slices from a failing run
  each; `PLAN.md`'s **D50** and its section 7 note carry the record, including the strings of the mock's
  wording pass that this build did not carry.
- **Owns:** *where* the accounts screens and the transfer review live: the six header destinations and
  their order, the Accounts area and its two items, the two queue titles, the count the transfer item
  carries, and the addresses the screens behind the shell are reached by. It owns no money rule and no
  figure of its own.
- **Amends:** `docs/mocks/phase-02-accounts/` (the money area's sub-navigation and the transfer
  suggestions' home) and `docs/mocks/phase-04-categories/` (the queue's title). Both stay on file as
  the reference for everything this specification does not move.

---

## 1. Scope

Accounts is a place a member goes to often, and it is not a kind of transaction. Today it is an item
under `Transactions`, which makes the one destination on the header (`002`'s own area,
`ACC-R01`–`R17`) the second thing a member must remember to reach it: *Transactions* is the list, and
*Accounts* is one click further on, beside a queue that is also about transactions. Two of the three
items under that destination are not the list at all.

This specification lifts Accounts to a destination of its own, moves the review of suggested transfers
under it, and names both queues in full so a member always knows which is which.

**In scope:** the header's destinations and their order, the two areas' sub-navigation items, each of
the four page titles, the count the transfer item carries, who may answer a suggestion, the addresses
that move and the ones that retire, and what a screen must do after a suggestion is answered.

**Out of scope, and unchanged by this specification:** every rule of `002-accounts-transactions.md`
(the accounts, their balances, the transaction list, manual entry, splits, import and export), every
rule of `003-simplefin.md` (the connection, claiming, scheduled sync, mapping, reporting and the
states), every rule of `004-categories.md` (the categories, the rules and the queue's own read, order,
narrowing and plural answer), and every rule of `000-vision.md` section 3. The two lists are drawn on
different pages after this change and are answered by exactly the same requests as before it.

**No grower of the API.** This specification adds no route, changes no route, and alters no answer.
Every number it draws is one an existing route already carries.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Four more are used here:

- **Destination** — one of the six entries of the header's navigation. Five of them are money screens;
  Settings is the sixth and is not drawn there (`docs/amendments/000-vision-shell-header-and-user-menu.md`).
- **Area** — a destination with more than one screen, which carries a sub-navigation of its own.
  Settings is one (`IDN-R34`), the money area is one (`ACC-R01`), and this specification makes Accounts
  one.
- **Item** — one entry of an area's sub-navigation. An item may carry a count, which is a figure.
- **Suggestion** — a pair of transactions `ACC-R30` proposes as a transfer. A suggestion is answered by
  linking the pair or dismissing it, one pair at a time or several chosen at once (`ACC-R58`).

---

## 3. Requirements

### 3.1 The header

- **NAV-R01** The header SHALL draw the destinations **Dashboard, Accounts, Transactions, Bills,
  Forecast, Insights** in that order, and Settings SHALL NOT be among them (`IDN-R34`'s amendment).
- **NAV-R02** The destination the member is on SHALL be marked by a shape as well as a colour
  (`SPD-R34`), and every destination SHALL carry its name in words (`SPD-R37`).
- **NAV-R03** At a phone width the header SHALL wrap rather than clip or hide a destination, and every
  one of the six SHALL stay reachable without a second navigation (`SPD-R34`).

### 3.2 The Accounts area

- **NAV-R04** The Accounts destination SHALL carry a sub-navigation of exactly two items: **Accounts**
  and **To review**, in that order. The first SHALL be the accounts list of `ACC-R01`–`R17` at its own
  address; the second SHALL be the review of the suggested transfers.
- **NAV-R05** The item the member is on SHALL be marked by a shape as well as a colour, and an item
  SHALL be marked by the address rather than by a choice kept in the browser, so a member who reloads is
  where they were.
- **NAV-R06** The **To review** item of the Accounts area SHALL carry the number of suggested pairs the
  viewer may be offered, transfers (`ACC-R30`) and paid-through pairs (`ACC-R76`) counted together,
  drawn as a figure in text and not as a colour or a dot (`SPD-R34`, `SPD-R37`). The count SHALL be the
  whole scope's — every pair a read would offer, not the pairs on one page (`ACC-R57`) — and SHALL reach
  zero when no pair is left to answer. *(Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **NAV-R07** The page title of a screen in either area SHALL be the name of the screen and SHALL NOT be
  the name of the area alone:
  - `/accounts` SHALL be titled **Accounts**;
  - `/accounts/review` SHALL be titled **Transfers to review**;
  - `/transactions` SHALL be titled **Transactions**;
  - `/transactions/review` SHALL be titled **Transactions to review**.

### 3.3 The review of suggested transfers

- **NAV-R08** The review of the pairs `ACC-R30` and `ACC-R76` propose SHALL be the second item of the
  Accounts area and SHALL NOT be drawn on the Transactions screen. It SHALL hold two tables, the
  transfers first and the paid-through pairs under them, each titled with its own count, and each paged
  and answered on its own (`ACC-R57`, `ACC-R77`). Everything the transfers' table does SHALL stay as
  `ACC-R57` and `ACC-R58` already say: the order, the pages and their sizes, the count over the whole
  scope, the tick to a row, the heading's select-all over the page shown, the two presses over the
  ticked pairs, and the answer naming what was answered and what was refused. *(Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **NAV-R09** A `VIEWER` SHALL read the pairs and the count (`ACC-R13`) and SHALL answer none: no tick
  column and no presses, with the refusal the API's if a request is made anyway (`ACC-R58`).
- **NAV-R10** Answering a pair SHALL leave the count the Accounts item carries correct without a reload,
  and the transaction list SHALL NOT draw a pair as unlinked once it has been linked: the read that
  answers with the list (`ACC-R35`) SHALL be asked again when a member returns to it.
- **NAV-R11** A read that fails SHALL be contained: the count is a figure only when a read has answered
  with one (`SPD-R25`), so an item whose count has not been read SHALL be drawn without it rather than
  with a nought. While the read is in flight the item SHALL say the count is on its way, and a read that
  fails SHALL be named where the count would be read.

### 3.4 The two queues, and which is which

- **NAV-R12** The Accounts area's second item SHALL read **To review** and its page SHALL be titled
  **Transfers to review**; the money area's third item SHALL read **To review** and its page SHALL be
  titled **Transactions to review**. The two items keep the words `ACC-R30` and `CAT-R24` give their
  queues, and the two titles say which queue a member is reading.
- **NAV-R13** A page or a message outside the money area that names the queue `CAT-R24` owns SHALL name
  it **Transactions to review**, because "To review" alone does not say which queue it means (`SPD-R37`).

### 3.5 The addresses

- **NAV-R14** The accounts list SHALL be at `/accounts` and one account SHALL be at `/accounts/{id}`.
- **NAV-R15** The review of the suggested transfers SHALL be at `/accounts/review`.
- **NAV-R16** `/transactions/accounts` and `/transactions/accounts/{id}` SHALL answer with the
  application's not-found state and SHALL NOT redirect: a retired address that silently answers another
  page teaches a member a link that is wrong, and every link inside the application is corrected by this
  specification instead.
- **NAV-R17** Every link inside the application that pointed at a retired address SHALL point at its new
  one, and every act that ended on the accounts list SHALL end there still:
  - the connection screen's link that reads the accounts SHALL go to `/accounts`;
  - archiving an account and deleting one SHALL land on `/accounts`;
  - the links on the account list, on the dashboard and on the import report that open one account SHALL
    use `/accounts/{id}`.
- **NAV-R18** The transaction list SHALL be at `/transactions` and the queue `CAT-R24` owns SHALL stay
  at `/transactions/review`, unchanged.

---

## 4. Scenarios

- **NAV-S01** *(R01, R02)* GIVEN a signed-in member, WHEN the shell is drawn, THEN the header's
  destinations read Dashboard, Accounts, Transactions, Bills, Forecast, Insights in that order, and the
  one the member is on is marked by a shape as well as a colour.
- **NAV-S02** *(R03)* GIVEN a phone width, WHEN the shell is drawn, THEN all six destinations are
  reachable, none is clipped, and none is hidden behind a second navigation.
- **NAV-S03** *(R04, R05, R14)* GIVEN a member at `/accounts`, WHEN the area is drawn, THEN its
  sub-navigation holds Accounts and To review in that order, Accounts is the item marked as the page
  being read, and a reload returns the member to the same page.
- **NAV-S04** *(R06, R15)* GIVEN 214 suggested pairs the viewer may be offered, WHEN the Accounts area is
  drawn, THEN the To review item carries the figure 214 in text, and WHEN the pairs are answered until
  none is left, THEN the item carries zero.
- **NAV-S05** *(R07, R12)* GIVEN a member reading either queue, WHEN the page is drawn, THEN
  `/accounts/review` is titled Transfers to review and `/transactions/review` is titled Transactions to
  review, and each area's item reads To review.
- **NAV-S06** *(R08)* GIVEN a member at `/transactions`, WHEN the page is drawn, THEN no table of
  suggested pairs is drawn there, and WHEN the member opens `/accounts/review`, THEN one page of pairs is
  drawn with its sizes, its ticks and its two presses, exactly as `ACC-S54` to `S56` prove them.
- **NAV-S07** *(R09)* GIVEN a Viewer, WHEN the review of suggested transfers is read, THEN the pairs and
  the count are shown, and there is no tick column and no press.
- **NAV-S08** *(R10)* GIVEN a pair linked from the review of suggested transfers, WHEN the Accounts area
  and the transaction list are read next, THEN the item's count is one smaller without a reload and the
  list no longer draws either row as unlinked.
- **NAV-S09** *(R11)* GIVEN a read of the pairs that has not answered, WHEN the Accounts area is drawn,
  THEN the To review item reads **Loading…** in place of a figure rather than drawing a nought; and WHEN
  the read fails, THEN the item reads **Unavailable** and the failure is named beside it while the
  accounts list is unaffected.
- **NAV-S10** *(R13)* GIVEN the Uncategorized row of Settings → Categories and the message an empty rules
  list draws, WHEN either is read, THEN each names the queue **Transactions to review**.
- **NAV-S11** *(R16)* GIVEN a member who opens `/transactions/accounts` or
  `/transactions/accounts/{id}`, THEN the not-found state is drawn and no account page is answered.
- **NAV-S12** *(R17)* GIVEN the connections screen, an account being archived, an account being deleted,
  the account list's own link to one account, and the dashboard's link to one, WHEN each is followed,
  THEN it reaches `/accounts` or `/accounts/{id}` and no retired address.
- **NAV-S13** *(R18)* GIVEN a member at `/transactions` and `/transactions/review`, THEN the list and the
  queue are answered by `ACC-R35` and `CAT-R38` as before, with no address and no answer changed.
- **NAV-S14** *(R06, R08)* GIVEN 214 suggested transfers and 3 suggested paid-through pairs the viewer
  may be offered, WHEN the Accounts area is drawn, THEN the **To review** item reads 217, and the review
  page holds the transfers' table titled with 214 and the paid-through table titled with 3. *(Added on
  2026-12-12 by `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*

---

## 5. What this means for the code, said now rather than discovered

- **Frontend, the header** (`frontend/src/app/routes.tsx`). `NAV` gains an Accounts entry between
  Dashboard and Transactions, and `DESTINATIONS.accounts` joins it. `AppShell.tsx` is unchanged: the
  header draws `NAV` and nothing else (`docs/mocks/phase-11-shell-header/`), so one array is the whole of
  the header's change.
- **Frontend, the two areas** (`frontend/src/features/accounts/`). The money area's route table splits:
  one area holds `/accounts` and its two items, and the second keeps `/transactions` and its own items.
  `MoneyLayout`'s third item, the queue of `CAT-R24`, stays where it is; the Accounts area gains a layout
  of its own with two items, the second carrying the count `ACC-R57` answers with, or the words that say
  it is on its way (`NAV-R11`).
- **Frontend, the transfer table** (`TransferSuggestions.tsx`). The component moves from the Transactions
  screen to the review page. What it draws, what it asks for and what it does on an answer are unchanged;
  the page it is mounted on changes, and with it the reads an answer asks to be made again.
- **Frontend, the queue's title** (`ReviewQueueScreen.tsx`). One heading, in two places — the page and its
  refusal state — and one link and one message that name the queue outside the money area
  (`CategoriesScreen.tsx`, `RulesScreen.tsx`).
- **Frontend, the words on the moved screens.** The same slice carries the wording pass the user approved
  on 2026-12-08 with `docs/mocks/phase-13-accounts-destination/` (that folder's README lists each
  before-and-after). Every one of these strings is the application's own today, which is why the change
  belongs to this slice rather than to a copy pass of its own:
  - `TransferSuggestions.tsx`: the heading reads **214 possible transfers**; the line above the table
    reads **2 selected**; the press reads **Link 2**; what a press came to reads **Linked 11. 1 could
    not be linked.**; a refused pair reads **Already linked to another transaction**; and an empty queue
    reads **No transfers to review** with one short sentence under it.
  - `ReviewQueueScreen.tsx`: the two figures are **Need a category** and **Match your filters**; the
    line above the table reads **2 selected**; and the **Waiting — N** heading is gone, because the
    figure is already above it.
  - `AccountsScreen.tsx` and `TransactionsScreen.tsx`: **Your accounts and their balances.**,
    **Net worth · 4 accounts**, **Never synced**, and **All your transactions, newest first.**
- **Tests that assert those words**, edited in the same slice: `TransactionsScreen.test.tsx`,
  `ReviewQueueScreen.test.tsx` and the suggestions' own tests. Each edit is reported when it is made,
  and none of them changes what a test proves about behaviour.
- **Tests that move, named now because each is an existing test being edited:** `AccountScreen.test.tsx`
  mounts the account page at `/transactions/accounts/{id}` and mounts it at the new address;
  `TransactionsScreen.test.tsx` asserts the suggestions are drawn on the list and asserts them on the
  review page instead; `navigation.test.tsx` finds the Accounts item under Transactions and finds it
  under the header instead. `TransferSuggestions`' own assertions — the pages, the sizes, the ticks, the
  two presses, the refusal and the Viewer's view — are unchanged, because the behaviour is.
- **Backend: nothing at all.** The count is `ACC-R57`'s, the queue is `CAT-R38`'s read, and no route, no
  answer and no rule is touched.
- **Not in this change, and named so it is not discovered later:** the bank-account mapping screen stays
  under Settings at `/settings/connections/{connectionId}/map-accounts` (`SYN-R15`, `SYN-R48` — only an
  Owner reaches it), the import screens stay at `/transactions/import` (`ACC-R39`), and the categories
  area keeps its four Settings screens (`CAT-R11`).

---

## 6. How it is verified: RED, then GREEN

1. **RED.** A new `frontend/src/features/accounts/AccountsArea.test.tsx` for `NAV-S03` to `S09` and
   `S13`; `TransactionsScreen.test.tsx` extended for `NAV-S06`; the corrected `AccountScreen.test.tsx`
   for `NAV-S11` and `S12`; and `frontend/src/app/AppShell.test.tsx` extended for `NAV-S01` and `S02`.
   Each is run first and its failure recorded in `PLAN.md`, for the right reason: the address does not
   exist yet, or the assertion that names the new one fails.
2. **GREEN.** The code of section 5, then `scripts/check-slice.sh` over exactly those files.
3. **The mocks, approved before any of it.** `docs/mocks/phase-13-accounts-destination/` is drawn,
   rendered and approved first (`.clinerules` section 7), and this specification is its record.
4. **The phase gate.** `scripts/check.sh` must print `GATE PASSED` with zero failures before the change
   is done, and the scenario-coverage check counts this file's thirteen scenarios once `NAV` is in the
   run.

