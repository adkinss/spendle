# An amendment to `002-accounts-transactions.md`: an account can be renamed, and a linked account's page says what the bank calls it

**Status: draft for the user's approval, 2026-12-09.** It answers the member's question of 2026-12-09 —
*"Is it possible to rename accounts? For example, 'Personal Expense with Signature - 3365 (3365)' would
become 'Personal Loan'"* — and the three decisions they made the same day:

- **A.** The act goes to the **owning member or an `OWNER` of the household**, which is the shape
  `ACC-R10` already gives a grant, not the owner-only shape of `ACC-R04`'s visibility change.
- **B.** An **archived account is not renamed**: `ACC-R06` keeps an archived account as it was.
- **C.** A **linked account's page also says what the bank calls it**, so a member keeps a friendly name
  and can still match the account to a statement.

It is applied to `specs/002-accounts-transactions.md` in the same change that implements it, as `PLAN.md`
section 5 says: a requirement and the test that proves it land together, and `scripts/check-scenarios.sh`
reads `specs/`. The mock that goes with it is `docs/mocks/phase-13-accounts-destination/account.html`,
which already draws a **Rename** button (line 66 of that file) that no requirement and no screen ever
backed — this is the act the drawing was waiting for. The mock gains the rename form, its refusals and
its read-only states, and is re-rendered before the screen is written (`.clinerules` section 7).

---

## 1. The report

> *"Is it possible to rename accounts? For example, 'Personal Expense with Signature - 3365 (3365)'
> would become 'Personal Loan'."*

The name is the one fact of an account a member cannot change without ending the account. It is
decided once — for a manual account at creation, for a linked one when the Owner **maps** the bank's
reported account (`SYN-R15`) — and nothing moves it afterwards. The name the bank reported is kept
beside it, in `connection_accounts.name` (`SYN-R14`), which is why "Personal Expense with Signature -
3365 (3365)" is most likely the suggestion the mapping form was filled in with and accepted. Two other
names in the product are already changeable — a category (`CAT-R02`) and a connection (`SYN-R07`) — and
this makes the third, using their shape.

---

## 2. The behaviour proposed

**An account is renamed by its owning member or by an Owner of the household, and by nobody else.** This
is `ACC-R10`'s rule for a grant (*"only the owning member or an `OWNER` of the household"*), and it is
the one the member chose over `ACC-R04`'s owner-only visibility change, because for a linked account it
is an Owner who did the mapping. A plain Member who owns the account may rename it; a plain Member who
does not own a shared account may not; a Viewer may not (`ACC-R13`).

**The new name obeys `ACC-R03`.** One to 64 characters, unique among the household's *active* accounts
without regard to case, the account's own current name excepted — so a member can fix a name's
capitalisation ("personal loan" → "Personal Loan") without the rule standing in its own way. A name
another active account holds is refused in the same words a create is (`DuplicateAccountName`), and an
archived account's name does not block a new one (`ACC-R06`).

**An archived account keeps its name.** `ACC-R06` says an archived account is kept as it was; renaming
one would edit history that is meant to be frozen, so the act is refused and the account is unchanged.

**A rename changes one column and calls no bank.** For a linked account the rename touches `accounts.name`
alone: the source's own name stays exactly as reported (`SYN-R14`), and the next sync — which upserts the
reported row and never the Spendle account — cannot overwrite the member's name. No request reaches
SimpleFIN, for the reason `SYN-R07` gives of a connection's rename: the name is ours, not the bank's.

**A rename is recorded.** Like every other act on money data (`IDN-R51`, `SPD-R28`), the trail keeps one
record naming the account, the acting member, the name before and the name after.

**A linked account's page says what the bank calls it.** `ACC-R64` adds the reported name to the account
the page is about, shown as a fact beside the member's own name — *"Your bank calls it: Personal Expense
with Signature - 3365"* — and nothing to act on, because what the source calls the account is the
source's to say. A manual account has no such name and the page shows none.

---

## 3. What is amended

**Amended — two requirements added to section 3.1, and nothing taken out.**

```diff
+ - **ACC-R63** An account SHALL be renameable by its owning member or by an `OWNER` of the household,
+   and by nobody else (`ACC-R04`, `ACC-R10`). The new name SHALL satisfy `ACC-R03` — 1 to 64 characters,
+   unique among the household's active accounts without regard to case — the account's own current name
+   excepted, so fixing a name's capitalisation is an act a member can make. An account whose status is
+   `ARCHIVED` SHALL NOT be renamed (`ACC-R06`). A `VIEWER` SHALL be refused by role (`ACC-R13`), and an
+   account the viewer may not see SHALL be refused as if it did not exist (`ACC-R11`, `ACC-R12`). A
+   rename SHALL change the name and nothing else about the account, and for a linked account SHALL make
+   no call to the source and SHALL NOT change what the source reported (`SYN-R14`), so a later sync
+   cannot overwrite it. The act SHALL be recorded in the audit trail with the name before and the name
+   after (`IDN-R51`, `SPD-R28`).
```

```diff
+ - **ACC-R64** An account's own page SHALL show, for a linked account, the name the connection last
+   reported for it (`SYN-R14`, `003`), when the source has reported one, and SHALL NOT show one for a
+   manual account. It SHALL be drawn as a fact about the account beside the name the member gave it, and
+   not as a second name to act on: no field and no press, because what the source calls the account is
+   the source's to say (`ACC-R63`).
```

**Amended — one sentence of `ACC-R04`'s neighbourhood, and no more.** `ACC-R09` says a `PRIVATE` account
is readable only by its owner and the members they granted. `ACC-R63` adds no exception: an Owner of the
household may rename an account they may read, and a private account `ACC-R11` keeps from them is refused
as absent — the same rule every other read and act obeys. (A grant of `ACC-R10` is the one act that looks
past visibility, and it is not this one.)

**Not amended**

- `ACC-R03`, `ACC-R04`, `ACC-R11`, `ACC-R12`, `ACC-R13`, `ACC-R59`. The name's own shape, who sets the
  visibility, what a member may discover, and what a Viewer may not write are all untouched; `ACC-R63`
  points at them rather than restating them.
- `ACC-R06`, `ACC-R07`, `ACC-R08`. Archiving still keeps the whole history; the delete and its trail are
  unchanged; a transfer link still blocks both. `ACC-R63` adds a refusal to `ACC-R06`'s rule, not a new
  ending.
- `003-simplefin.md`. `SYN-R14`'s stored name, `SYN-R15`'s mapping and the sync's upsert are exactly as
  they are. `ACC-R64` reads the name `SYN-R14` already stores and adds no route to `003`.

---

## 4. The scenarios this adds

Four, and each is a fact about a member, a rule and an answer rather than about a pixel. `ACC-S63` and
`S65` are `pytest` facts about the act and the trail; `ACC-S64` proves a rename survives the sync that
would otherwise be the one thing able to undo it; `ACC-S66` is the page's own fact and lands as a
`vitest` test in `AccountScreen.test.tsx`.

```diff
+ - **ACC-S63** *(R63)* GIVEN a shared account `sam` owns and a shared account `alex` owns, WHEN `sam`
+   renames the account they own, THEN it reads back under the new name and the old name is free; WHEN a
+   `MEMBER` who owns neither renames `sam`'s account, THEN it is refused and the name is unchanged; WHEN
+   an `OWNER` of the household renames it, THEN it changes and the trail holds one record naming the name
+   before and the name after; WHEN the new name is one another active account already holds, without
+   regard to case, THEN it is refused; WHEN the name is the account's own, differently capitalised, THEN
+   it is accepted; and WHEN a `VIEWER` asks, THEN the request is refused by role without storing
+   anything.
```

```diff
+ - **ACC-S64** *(R63, SYN-R14)* GIVEN a linked account renamed to "Personal Loan", WHEN the connection's
+   next sync runs and reports the account again, THEN the Spendle account still reads "Personal Loan" and
+   the name the source reported for it is exactly what it was.
```

```diff
+ - **ACC-S65** *(R63, R06)* GIVEN an archived account, WHEN a rename is attempted, THEN it is refused and
+   the account's name is exactly as it was.
```

```diff
+ - **ACC-S66** *(R64)* GIVEN a manual account and a linked account whose connection has reported a name
+   for it, WHEN each account's page is read, THEN the linked account's page shows the reported name
+   beside the member's own, and the manual account's page shows no reported name.
```

**Why four and not one.** `ACC-S63` is the act's rule; `ACC-S64` is the one interaction that could
otherwise break it (`003`'s upsert); `ACC-S65` is `ACC-R06`'s own refusal; and `ACC-S66` is the page of
`ACC-R64`, which no API test can see. The guard (`scripts/check-scenarios.sh`) requires a scenario per
behaviour, so the four are separate rather than clauses inside one. It counted **429** scenario tests as
this amendment was drafted; this makes it **433**, a figure the run confirms rather than the draft.

---

## 5. The decisions to approve, all reversible

1. **The act goes to the owning member or an Owner of the household — not the owner alone, and not every
   member who can see the account.** This is the member's choice (A). It is `ACC-R10`'s rule for a grant,
   chosen over `ACC-R04`'s owner-only shape. The alternative, "any member who may write and may see the
   account", would let a Member rename a shared account somebody else owns; the alternative "owner only"
   would leave an Owner who mapped a linked account unable to fix its name. My recommendation is what is
   written.

2. **A private account an Owner cannot see is refused as absent — no exception.** `ACC-R11` gives an
   Owner no exception to a member's own account, and `ACC-R10`'s grant is the single act that looks past
   visibility. A rename is not that act, so an Owner who wants to rename another member's private account
   cannot — the same answer `ACC-R11` gives every other read and act. If you would rather an Owner could
   rename any account in the household (as they may grant access to any account), that is one clause and
   one scenario, and it would be the only act besides a grant to reach past visibility.

3. **An archived account is not renamed** (the member's choice, B). `ACC-R06` freezes an archived
   account's history; the name is part of what is frozen. The alternative — allow it — is a smaller rule
   but edits a row the spec calls kept.

4. **The bank's name is shown to anyone who may read the account, not only to an Owner.** `ACC-R64` puts
   the reported name in the account's own answer, so a Member who can read a shared linked account sees
   it too. It is not a new disclosure — the member already reads the account, its balance and its
   transactions — and gating it to an Owner would put a gate on a screen the account already opens. The
   route that reads *all* reported accounts (`SYN-R48`) stays Owner-only and is not what this uses.

5. **`ACC-R64` is a display rule in `002`, reading a fact `003` stores.** The name is `SYN-R14`'s; the
   page is `002`'s (`account.html`, `AccountScreen.tsx`). Putting the rule in `002` keeps the pages
   together; `003` is untouched and loses no responsibility. The alternative — a rule in `003` — would
   put a sentence about a `002` screen in the connection's specification.

---

## 6. What this means for the code, said now rather than discovered

- **Backend, the domain** (`backend/src/spendle/accounts/domain/acts.py`). `renamed(account, *, name,
  active_names)` mirrors `spendle.categories.domain.acts.renamed`: it leaves the account's own current
  name out of the comparison and calls `check_account_name` (`accounts/domain/accounts.py`), so the
  1-to-64 shape and the case-insensitive uniqueness of `ACC-R03` are stated once. `require_renameable
  (account)` refuses an `ARCHIVED` one (`ACC-R06`), and `require_may_rename(actor, account)` is the
  role-or-ownership rule of `ACC-R63`. All three are pure, so `ACC-S63` and `S65` are unit-testable
  without a database.

- **Backend, the refusals** (`backend/src/spendle/accounts/domain/errors.py`). Two new ones beside the
  existing pair: `CannotRenameThisAccount` (a `Conflict`, code `cannot_rename_this_account`) for the
  role-or-ownership refusal, and `ArchivedAccountCannotBeRenamed` (a `Conflict`, code
  `archived_account_cannot_be_renamed`) for `ACC-R06`'s. `InvalidAccountName` and `DuplicateAccountName`
  are reused exactly as a create raises them, so a taken name reads the same whether it was a create or a
  rename.

- **Backend, the application** (`backend/src/spendle/accounts/application/accounts.py`). A `RenameAccount`
  use case and `ACCOUNT_RENAMED_KIND = "account_renamed"`, in the order the acts already keep: the role
  first (`require_a_writer`, so a Viewer is refused before anything is read), then `readable_account`
  (`ACC-R11`, `ACC-R12`), then `require_may_rename` and `require_renameable`, then `renamed`, then one
  write and one record — `save_name` and `audit.record(details={"account_id", "from", "to"})` — in one
  transaction (`SPD-R26`), exactly as `DeleteAccount` writes its row and its record together.

- **Backend, the port and the adapter** (`application/ports.py`, `adapters/accounts.py`). `Accounts`
  gains `save_name(account_id, name)` — one column, like `save_visibility` — and `SqlAccounts` satisfies
  it through its existing `_update`. No migration: `accounts.name` and the partial unique index over the
  generated `name_key` already exist (`0004_accounts_and_transactions.py`), and the index is what makes
  the uniqueness hold at the write as well as in the domain.

- **Backend, the route** (`backend/src/spendle/accounts/api/accounts.py`). A seventh write,
  `POST /api/accounts/{account_id}/rename`, taking a `RenameSubmission(BaseModel)` of one `name` field
  (`extra="forbid"`), resolving the viewer with `writes=True` (`IDN-R41`), and answering with
  `MadeAccountFacts` — the same shape the visibility and archive routes answer with, so a screen reads one
  kind of body for every act on an account. This is the shape `POST /api/categories/{id}/rename` already
  has (`CAT-R02`).

- **Backend, the reported name for `ACC-R64`.** The accounts area cannot read `connection_accounts`
  (that is `003`'s table, and no area reads another's metadata — `tests/unit/test_layering.py`). So
  `application/ports.py` declares a small port of its own — the arrangement `RuleCategories` and
  `BillMatching` already use — and `spendle.sync.adapters.reported` satisfies it with one read over the
  pairs, handed in by the composition root over the accounts area's own transaction. What crosses it is
  plain values: the account's `(connection_id, source_account_id)` in, the reported name or nothing out.
  `app/entrypoints/api.py` wires it beside `rules=SqlRuleCategories` and `matching=SqlBillMatching`.
  `AccountWithBalance` gains `reported_name: str | None = None`, and `AccountFacts` (`api/facts.py`) gains
  `reported_name: str | None`, filled from it — so the list and the one account agree, and a manual
  account carries `None`.

- **Frontend** (`frontend/src/lib/api/accounts.ts`, `frontend/src/features/accounts/AccountScreen.tsx`).
  `AccountFacts` gains `reported_name: string | null`, and the module gains
  `renameAccount(accountId, name)` calling the new route (a `POST`, like `changeVisibility`). The account
  screen draws a **Rename** control for an `ACTIVE` account when the viewer may write and is the owner or
  an Owner (`ACC-R63`), with its refusals drawn where the act is (`DuplicateAccountName` under the field,
  the rest as a banner), and shows `reported_name` beside the title for a linked account (`ACC-R64`). The
  stray **Rename** button the phase-13 mock already draws becomes this control, drawn with its refused and
  read-only states.

- **Mocks** (`docs/mocks/phase-13-accounts-destination/`). `account.html` gains the rename form, its
  refusals and its read-only (non-owner, Viewer) states, and the reported name beside the title; the
  folder's `README.md` gains the decision rows. Everything is re-rendered with `scripts/render-mocks.sh`
  and approved before the screen is written (`.clinerules` section 7).

- **Tests, and where each scenario lands.** `ACC-R63`'s rule is a unit test in
  `backend/tests/unit/accounts/test_acts.py`; `ACC-S63`, `S64` and `S65` are integration tests in
  `backend/tests/integration/accounts/test_account_acts.py`, driven through the route over the real
  database, with a new `rename_account` helper in `backend/tests/support/accounts.py` beside
  `archive_account`; `ACC-S66` is a `vitest` test in `frontend/src/features/accounts/AccountScreen.test.tsx`.
  A frontend test also holds that a Viewer and a non-owner are drawn no rename control, which is the
  screen side of `ACC-S63`.

---

## 7. How it is verified: RED, then GREEN

1. **RED.** The four tests are written and run before any implementation, and each failure is recorded in
   `PLAN.md`: `ACC-S63`/`S65` fail because the route does not exist (a `404`), `ACC-S64` fails because the
   name cannot be changed at all, and `ACC-S66` fails because `AccountFacts` carries no `reported_name`.
   Each must fail for the right reason — a missing route or a missing field, never a typo in the test.

2. **GREEN — the code of section 6, one layer at a time**, then `scripts/check-slice.sh` over exactly the
   changed test files and the frontend type check, per `.clinerules` section 4.

3. **The mocks are corrected and re-rendered in the same change**, because `account.html` already draws
   the button, and the amendment and the mock are what the member approves before the screen is written.

4. **The phase gate.** `scripts/check.sh` must print `GATE PASSED` with zero failures before this is
   called done, and `scripts/check-scenarios.sh` must count the four new scenarios once `ACC-R63`/`R64`
   are in the run.

Once this is approved: `specs/002-accounts-transactions.md` takes `ACC-R63` and `ACC-R64` in section 3.1
and `ACC-S63` to `S66` in section 4; the mock of section 6 is corrected and re-rendered; `PLAN.md` gains
the progress note and the decision row; and the files of section 6 change. **No schema, no migration and
no change to `003`** — every column and every route this needs already exists but for the one new write
route and the one new field in the account's answer.
