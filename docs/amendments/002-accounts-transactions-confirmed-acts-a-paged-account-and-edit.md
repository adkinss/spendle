# An amendment to `002-accounts-transactions.md`: the two ending acts are confirmed, an account's rows are paged and narrowed, and the row's action is Edit

**Status: approved by the user on 2026-12-07 — "everything else is approved" — with one correction to the
sibling vision amendment (every act in a transaction row becomes an icon). It is applied to
`specs/002-accounts-transactions.md` in the same change that implements it, as `PLAN.md` section 5 says:
not here, because `ACC-S59` to `S61` would then be defined scenarios with no test named after them and
`scripts/check-scenarios.sh` reads `specs/`, so the requirements and the tests that prove them land
together.** The mocks that go with it are `docs/mocks/phase-02-accounts/account.html`,
`transactions.html`, `suggestions.html`, and the two new pages `account-confirm-end.html` and
`transactions-confirm-delete.html`; the queue's two buttons are drawn as icons under `SPD-R37`, the rule
drafted in `docs/amendments/000-vision-an-icon-carries-its-words.md`.

---

## 1. The report

The member, reading one account and the transactions list on 2026-12-07:

> *"When looking at an account … there is an option to archive this account or delete this account. I
> noticed that 'Delete this account' does not prompt for confirmation before deleting. … Ensure that when
> either button is pressed, a confirmation box is presented. As part of the confirmation, ask then to
> type 'Archive this account' or 'Delete this account' into a text box before pressing OK to proceed with
> the action."*
>
> *"The 'Who may see it box' shows the 'Save the visibility' button anchored to the bottom of the row. It
> needs to be in alignment with the dropdown box for Visibility."*
>
> *"The 'Recent transactions' box needs the same table pagination as done on other tables under
> Transactions. This table is read-only, so there is no need for buttons or checkboxes or selecting
> everything. There should also be filtering capabilities added to this page, like the one added to the
> 'To review' page, which will make it easier to find specific transactions."*
>
> *"On the Transactions tab, the 'Categorize' button leads to an Edit transaction page. The button should
> be 'Edit' and not 'Categorize'. The 'Delete' button also does not confirm deletion. … A summary of the
> transaction should be listed in the popup. A simple 'Cancel' or 'Delete' is all that is needed."*

Four of those are behaviour and are settled here before they are built: which acts are confirmed, what
one account's panel reads, and what the row's action is called. The fifth — the button's alignment under
the Visibility select — is layout rather than requirement and is fixed in the mock and the screen with no
requirement invented for it.

## 2. The behaviour proposed

**Both ending acts are confirmed, by typing the act's own words.** Pressing *Archive this account* or
*Delete this account* sends nothing. It opens a confirmation that names the account and says what the act
does to it, and the act's own button stays unavailable until the member has typed the act's own label —
`Archive this account`, or `Delete this account` — into the box the confirmation draws. A box left empty,
or holding anything else, leaves the act unavailable; closing the confirmation, or pressing *Cancel*,
leaves the account exactly as it is. This is a step on the screen and not a token the API checks: the two
routes stay exactly the routes they are, one request each, and a client that never draws the screen — the
tests, `curl`, a future importer — is as free of it as `ACC-R59` below says. The shape is the one
`CAT-R20` already established for a second confirmation in this codebase.

**One account's rows open at the list's own page size and take the list's own narrowings.** The panel
reads a page of twenty rows at a time with the page and the size a member chooses, and it narrows by text
over the description, payee and note, by category, by source, by an explicit date range and by an amount
range — `ACC-R36`'s own words, without a month (the panel is *one account*, and a month of one account is
a narrowing a member adds if they want it, exactly as `CAT-R39` reasoned for the queue). The table is
read-only: no tick column, no act on a row, no bulk press and no select-all. The acts on a row live in the
list, where a row is read whole.

**A delete on a row is confirmed with the row's own summary.** Pressing *Delete* on a row opens a
confirmation naming that row — its date, its description, its account and its amount — with *Cancel*
beside *Delete* and no box to type into. *Delete* then sends the act the row's own *Delete* sends today;
*Cancel* sends nothing. The undo stays what it is (`ACC-R20`): the deleted row appears in the panel beside
the list and *Undo the delete* brings it back.

**The row's action is named Edit, for every origin.** It is the same screen `ACC-R21` and `ACC-R22`
already describe: three values shown and not offered for a row that came from a file or a bank, and the
category, the payee, the note, the splits and the report flag editable for any row. "Categorize" named
only the first of those and hid the rest; *Edit* names what the screen does.

**The Save the visibility button sits on the select's own line.** The field, the control and the button
are one row whose items are aligned to the top of the control, so the button is beside the select rather
than at the foot of the field, and the hint that belongs to the field reads below both.

---

## 3. What is amended, and what deliberately is not

**Amended — three requirements added to section 3.1 and 3.4, and nothing taken out.**

```diff
+ - **ACC-R59** The two acts that end an account SHALL each be confirmed before either is sent: the
+   screen SHALL name the account and say what the act does to it, SHALL NOT make the act's own control
+   available until the member has typed the act's own label — `Archive this account`, or `Delete this
+   account` — into the box the confirmation draws, and SHALL send nothing while that box holds anything
+   else, or when the confirmation is cancelled. A confirmation not completed SHALL leave the account
+   exactly as it was. The two routes SHALL NOT require the typed words of a client: the confirmation is
+   a step on the screen, and the act remains one request (`ACC-R06`, `ACC-R07`).
```

```diff
+ - **ACC-R60** One account's transactions SHALL be readable at the list's own page size and by the
+   list's own narrowings (`ACC-R35`, `ACC-R36`) — by text over the description, payee and note, by
+   category, by source, by an explicit date range and by an amount range — scoped to that one account
+   (`ACC-R12`), and SHALL open at twenty rows a page when no size is named. The account's own panel of
+   them SHALL be read-only: it SHALL offer no tick, no act on a row, no bulk press and no select-all,
+   because the acts on a row belong to the list (`ACC-R20`, `ACC-R28`).
```

```diff
+ - **ACC-R61** A transaction's delete SHALL be confirmed before it is sent: the confirmation SHALL
+   name the row it would remove — its posted date, its description, its account and its amount — and
+   SHALL offer the delete beside a way to cancel it and nothing else to type. The act's own control
+   SHALL NOT send the delete in a single press, and a cancelled confirmation SHALL send nothing. The
+   delete remains reversible exactly as `ACC-R20` says.
```

**Amended — one sentence of `ACC-R35`'s neighbourhood, and no more.** `ACC-R35` says the list's read
"SHALL take a page size — 10, 20, 50, 100 or 500, and 20 when none is named". `ACC-R60` above says the
account panel opens at twenty for the reason `ACC-R35` gives; the sizes themselves are not re-stated in
`002`'s accounts section, because the panel *is* the list's read scoped to one account (decision 2).

**Not amended**

- `ACC-R06`, `ACC-R07` and `ACC-R08`. Archiving still keeps the whole history and hides the account from
  new entries and from the default list; a manual account with no transactions is still the one that can
  be deleted; a transfer link still blocks both, and the refusal is still the API's own sentence naming
  the count of links. `ACC-R59` adds a step before the act, not a new reason for one.
- `ACC-R12`, `ACC-R13` and `ACC-R20` to `ACC-R22`. What a member may see, what a Viewer may not write,
  and which values a synced or imported row does not offer are all untouched. The row's action is
  renamed; what it opens is the screen `ACC-R21` already draws.
- `ACC-R35` to `ACC-R38`. The list keeps its five sizes, its twenty, its order and its month's figures.
  `ACC-R60` points at them rather than restating them.
- The two routes. `POST /api/accounts/{id}/archive`, `DELETE /api/accounts/{id}` and
  `DELETE /api/transactions/{id}` are unchanged in what they accept and answer: no token, no typed
  phrase, no second call. `ACC-S05` to `S08` and `ACC-S19` stay exactly as written.
- `GET /api/accounts/{id}/transactions`. It stays the whole-account read `ACC-S12` and `ACC-S13` prove,
  and the panel stops using it (decision 2): a read that answers every row of an account is not the read
  a paged table makes.

---

## 4. The scenarios this adds

```diff
+ - **ACC-S59** *(R59)* GIVEN an active account that may be archived and a manual account with no
+   transactions that may be deleted, WHEN either act's control is pressed, THEN nothing is sent and a
+   confirmation names the account, and the act's own button is unavailable until the act's own label has
+   been typed into the box; and WHEN it is typed and the button pressed, THEN the act goes through and
+   the screen leaves for the account list; and WHEN the box holds anything else, or the confirmation is
+   cancelled, THEN nothing is sent and the account is exactly as it was, still active and still listed.
```

```diff
+ - **ACC-S60** *(R60)* GIVEN 53 transactions in one account, WHEN the account's panel of them is read
+   with no size named, THEN it holds the first twenty in `ACC-R35`'s own order and names 53 in total,
+   and the second page holds the next twenty with none repeated and none missed; and WHEN a text
+   narrowing is applied, THEN only the rows that match it are answered and the total is the narrowing's
+   own; and WHEN a Viewer reads the same panel, THEN it draws no tick column, no act on a row and no
+   bulk press.
```

```diff
+ - **ACC-S61** *(R61)* GIVEN a transaction described "Northfield Coffee Roasters" of −41.20 in
+   "Rewards Card" on 20 Nov 2026, WHEN its Delete is pressed, THEN nothing is deleted and the
+   confirmation names that date, that description, that account and that amount; and WHEN Delete is
+   pressed in the confirmation, THEN the row leaves the list and the account's balance; and WHEN Cancel
+   is pressed instead, THEN the row is still listed and still counted in the balance.
```

**Why three new scenarios rather than clauses inside existing ones.** `ACC-S05` to `S08` prove the acts
themselves, at the API, and must keep passing untouched — that is the point of `ACC-R59` sending nothing
to the API. `ACC-S19` proves the delete and its undo, also at the API. What these three add is what a
*member* does on a screen before those acts are sent, and the guard requires a scenario per behaviour
(`scripts/check-scenarios.sh`). The guard therefore moves from 373 scenarios to **376** — the real figure
the run reported, which is three more than the draft's own estimate — and `ACC` from
58 to **61**.


---

## 5. The decisions to approve, all reversible

1. **The typed confirmation is the screen's, and the API keeps its two routes.** This is the decision
   that most changes how the change reads, so it is first. The alternative — a token or a `?confirm=`
   word on the two routes, so no client could skip the step — would change `ACC-S05` to `S08` and
   `ACC-S19`, need a new refusal for a missing or wrong token, and put a phrase a member types into the
   URL of an act whose whole point is that it is hard to do by accident. It is a real option if you want
   the API itself to be that hostile; my recommendation is the screen, which is what `CAT-R20`'s second
   confirmation already is.
2. **The account panel reads the list's own read, scoped by `account_id` — not a second paging read.**
   `GET /api/transactions?account_id=…&page=…&per_page=…&text=…`, which is `ACC-R35` and `ACC-R36`
   already proved, gives the panel its page, its size, its seven narrowings and its total, with **no
   backend change at all**. The account route (`GET /api/accounts/{id}/transactions`) stays exactly what
   `ACC-S12`/`ACC-S13` prove and stops being what the panel calls. The alternative is to give *that*
   route a page, a size and the seven narrowings, which is more backend code (`ACC-R35`'s parsing again,
   `ACC-R36`'s filters again) and makes two reads that must keep agreeing about order, scope and count.
   One read with one order is the smaller and the safer of the two. **The account route keeps its own
   test either way**, so nothing it promises is lost.
3. **The panel is read-only, and its narrowings are the list's five without a month.** No tick column, no
   row acts, no bulk press — exactly the ask. The month is left out for `CAT-R39`'s reason: the month is
   the *list's* own figure and its own default (`ACC-R38`, `ACC-S35`), and a month on a panel inside one
   account would be a second reading of "this month" on one screen. If you would rather the panel carry a
   month too, it is one `<option>` and one filter word.
4. **A completed confirmation navigates where today's act navigates.** Both ending acts still land on the
   account list when they succeed, and a refusal is still the API's own sentence drawn on the account
   screen — now over the confirmation rather than under the buttons, so a member who typed the words is
   told which rule stopped it without losing what they typed.
5. **The row's action reads *Edit* for every origin, and the screen keeps saying what a locked row does
   not offer.** `ACC-R21` is unchanged: the edit screen still shows the date, the amount and the
   description of a synced or imported row and does not offer them, and *Edit* does not pretend
   otherwise. The mock's own caption says so beside the row.
6. **A confirmation is dismissed by cancelling and by nothing else.** There is no Escape key handler, no
   click-outside handler and no focus trap in this change: the app has three dialogs and none of them has
   those either (`TimeZoneChangeDialog`, `PayloadPreviewDialog`, and this). If you want Escape and
   click-outside for the three of them, that is a small change to the three, and it belongs in its own
   note rather than smuggled into this one.
7. **The typed phrase is compared after trimming, and is otherwise exact.** ` Archive this account ` (with
   spaces around it) counts; `archive this account` in lower case does not. The reason is that the phrase
   is the button's own label rather than a secret, and a member who pastes it with a stray space should
   not be told they got it wrong; a member who is not reading the confirmation still cannot get through.

---

## 6. What this means for the code, said now rather than discovered

- **Backend: nothing.** No route, no domain rule, no adapter and no migration changes. If decision 2 is
  taken as recommended, that is by construction: the panel calls the list's read, which exists.
- **Frontend, the account screen** (`frontend/src/features/accounts/AccountScreen.tsx`). A confirmation
  drawn as the app's dialogs are (`TimeZoneChangeDialog`'s overlay, `role="dialog"`,
  `aria-labelledby`), holding the account's name, what the act does, the box, and the act's own button
  disabled until the phrase matches; the visibility row becomes one row whose items align with the
  select's own line (the hint moves out of the field, so the field and the button end on the same line);
  and the *Recent transactions* panel reads `readTransactions({ account_id, page, per_page, … })`, draws
  the same `Pager` and the same filter `Field`s the list draws, and renders no actions column at all. A
  new component file holds the confirmation, because two screens need one and a third may later.
- **Frontend, the list** (`frontend/src/features/accounts/TransactionsScreen.tsx`). The row's *Delete*
  opens the confirmation instead of calling `drop.mutate`; the row's link reads *Edit* for every origin;
  and the actions cell draws the icon buttons of `SPD-R37` (`app/icons.tsx` gains the glyphs: pencil,
  split, trash, link, broken link, cross) with an accessible name and a title.
- **Frontend, the queue** (`frontend/src/features/categories/ReviewQueueScreen.tsx`) and the suggestions
  (`frontend/src/features/accounts/TransferSuggestions.tsx`). *Save*, *Make a rule*, *Link as a transfer*
  and *Dismiss* become icon buttons with their words as the accessible name and the tooltip. No act
  changes and no call changes.
- **Mocks** (`docs/mocks/phase-02-accounts/`, `docs/mocks/phase-04-categories/`). `account.html` gains the
  aligned Save, the paged and narrowed panel, and the read-only note; `account-confirm-end.html` is new
  and draws both confirmations as overlays over the real page; `transactions.html` gains the icon actions,
  the *Edit* rename and the caption that says what a locked row does not offer;
  `transactions-confirm-delete.html` is new and draws the delete's summary confirmation over the real
  list; `suggestions.html` draws the two icon presses; `review.html` draws the queue's two icon presses
  and the tooltip; `accounts.css` and `categories.css` gain the icon button, the drawn tooltip and the
  dialog with its overlay and type box; both READMEs gain the new pages and the decisions. Every changed
  folder is re-rendered with `scripts/render-mocks.sh`.
- **Tests, and where each scenario lands.** `ACC-S59` and `ACC-S60` are `vitest` tests in
  `AccountScreen.test.tsx`; `ACC-S61` is a `vitest` test in `TransactionsScreen.test.tsx`. They are facts
  about a screen: nothing is sent until the words are typed, the confirmation names the account or the
  row, the panel asks for `account_id` with a page and a size and opens at twenty, and no act is drawn on
  its rows. No backend test is added, because no backend behaviour changes: `ACC-S05` to `S08`, `S12`,
  `S13` and `S19` keep proving the routes, and `scripts/check.sh` must stay green on them. The wording
  change is covered by `wording.test.ts`'s own kind of assertion, and the icon rule by a frontend test
  that every icon-only control carries its words (`SPD-R37`).
- **The one thing that could break a test and must not be "fixed" by deleting one.** Three existing
  `vitest` tests press row controls that now open a confirmation first
  (`TransactionsScreen.test.tsx`'s delete, `AccountScreen.test.tsx`'s archive and delete). They are
  updated to complete the confirmation — that is the behaviour change they were written before — and
  never weakened, skipped or renumbered (`.clinerules` section 4). Each edit is named in the handoff.

---

## 7. How it is verified: RED, then GREEN

1. **RED.** The three new tests are written and run before any screen changes, and their failing output is
   recorded in `PLAN.md`: each fails because the confirmation does not exist — pressing *Delete this
   account* archives or deletes instead of opening a dialog, the panel asks for the account route rather
   than the list's read, and a row's *Delete* sends the delete on the first press.
2. **GREEN — the code of section 6, then `scripts/check-slice.sh`** over the changed test files, then the
   frontend type check.
3. **The mocks are corrected and re-rendered in the same change**, because they draw every one of these
   screens, and the amendment and the mocks are the two things the member approves before the screen is
   written.
4. **The phase gate.** `scripts/check.sh` must print `GATE PASSED` with zero failures, and the guard's own
   line must read **376 scenario tests, every spec covered**, before this is called done.

Once this is approved: `specs/002-accounts-transactions.md` takes `ACC-R59`, `ACC-R60`, `ACC-R61` and
`ACC-S59` to `S61`; `specs/000-vision.md` takes `SPD-R37`; the mock folders of section 6 are corrected and
re-rendered; `PLAN.md` gains the progress note and the decision rows; and the files of section 6 change.


