# An amendment to `002-accounts-transactions.md`: a deleted row and the duplicate check

**Status: approved by the user on 2026-12-06, and applied to `specs/002-accounts-transactions.md` in the
same change that implements it.** The new requirement `ACC-R56` and scenario `ACC-S53` are in the spec,
and `ACC-R41`, `ACC-R46` and `ACC-R47` are re-worded as section 3 below writes them. The behaviour
answers a bug report that a member who deleted a transaction could neither reimport it nor undo the
delete, and it is recorded as **D35** in `PLAN.md`.

---

## 1. What happened, and where the specification is silent

The report: *a member deleted two transactions from an account, then reimported the file that made them,
and the import counted them as duplicates and wrote nothing; and there is no way to bring them back.*

Three facts of the code make that the outcome, and none of them is a defect on its own:

- **A delete is a mark, not a removal** (`ACC-R20`): `deleted()` sets `deleted_at` and the row stays,
  with its `fingerprint` and its `source_id` intact — which is what makes the undo possible at all.
- **The duplicate check reads every row of the account, deleted ones among them** (`store`, and the
  import's two identity reads, `spendle.accounts.adapters.transactions`). A deleted row's identity is
  still *there*, so `ACC-R46` — "a row whose account and fingerprint … already exist SHALL be counted as
  a duplicate" — is satisfied literally, and the reimport writes nothing.
- **The undo is reachable only from the screen that did the delete**: `TransactionsScreen`'s "Recently
  deleted" panel holds its rows in page state, and `002` asks for no route that lists deleted rows, so a
  page opened afresh cannot find them.

`002` is silent on the case where the first two collide. It says what a *live* row's identity means, and
it never says whether a row whose delete is in force still holds its identity against a later import. So
this is a specification gap rather than a coding defect, and it is answered here.

---

## 2. The behaviour proposed, and why it is a restoration rather than a second row

An import that meets a row of its account whose delete is in force **brings that row back** — it clears
the deleted marker and keeps every other value exactly as it was — rather than counting the row a
duplicate or writing a second row.

**It is a restoration, not an overwrite.** The row was only marked deleted, so everything the member had
set on it (the category, payee, note and flag of `ACC-R22`) is still on it, and clearing the mark is the
precise inverse of the mark — the same change `ACC-R20`'s undo makes. Nothing the file carries is written
onto the row, which is `ACC-R22`'s and `SYN-R37`'s rule kept.

**Why not "store a second row".** The reading "a deleted row is not there, so store a fresh one" cannot
hold here. The two identity indexes of the schema — `uq_transactions_a_source_id_in_its_account` and
`uq_transactions_a_fingerprint_in_its_account` — are unique over the *whole* table, deleted rows
included, so a second row of one identity cannot be written while the first exists. Making them partial
on live rows would let a second row exist, but then `ACC-R20`'s undo would break: restoring the first row
would put two live rows of one fingerprint in the account, which the index would refuse. One row per
identity, forever, is the invariant; the fix keeps it, and the second row is never written.

**Why the sync is deliberately left out.** A sync is unattended and automatic; an import is a member's
own act with a file in hand. Letting a reimport bring rows back is answering the member who has just said
"these belong in this account". Letting the next nightly sync do the same would quietly undo a member's
earlier delete with nobody having asked for it, which no requirement wants. So `ACC-R56` names the import
and says a sync does not do it, and `SYN-R38` is untouched.

---

## 3. What is amended, and what deliberately is not

**Added**

```diff
+ - **ACC-R56** An import that meets a row of its account whose delete is in force (`ACC-R20`) SHALL
+   bring that row back — clearing the deleted marker and keeping every other value exactly as it was —
+   rather than counting the row a duplicate or writing a second row, and the restoration SHALL be
+   recorded (`SPD-R28`). A sync SHALL NOT do this: a deleted synced row stays deleted (`SYN-R38`).
```

**Amended**

```diff
- - **ACC-R46** A row whose account and fingerprint, or whose account and source id, already exist SHALL
-   be counted as a duplicate and SHALL NOT create a second row, and running the same file twice SHALL
-   leave the data identical (`SPD-R17`, `SPD-R19`).
+ - **ACC-R46** A row whose account and fingerprint, or whose account and source id, is already held by a
+   *live* row SHALL be counted as a duplicate and SHALL NOT create a second row. A row whose identity is
+   held only by a row whose delete is in force SHALL be restored (`ACC-R56`), not counted a duplicate and
+   not written a second time. Running the same file twice SHALL leave the data identical (`SPD-R17`,
+   `SPD-R19`).
```

```diff
- - **ACC-R47** An import SHALL end with a report naming the rows imported, the rows skipped as
-   duplicates, and each rejected row with its line number and its reason.
+ - **ACC-R47** An import SHALL end with a report naming the rows imported, the rows restored (`ACC-R56`),
+   the rows skipped as duplicates, and each rejected row with its line number and its reason.
```

```diff
- - **ACC-R41** An import SHALL be previewable: the first 20 mapped rows SHALL be shown with the parsed
-   date, the parsed amount in minor units, and the description, before anything is stored.
+ - **ACC-R41** An import SHALL be previewable: the first 20 mapped rows SHALL be shown with the parsed
+   date, the parsed amount in minor units, and the description, before anything is stored, and the
+   preview SHALL count what the import would store, the rows it would restore (`ACC-R56`), the rows it
+   would skip as duplicates and the rows it would reject.
```

**Not amended**

- `ACC-R20` as written. A delete is a mark and its undo clears it; `ACC-R56` is the *import* reaching for
  that same inverse, and it adds no second meaning to "deleted".
- `ACC-R25`. A transaction is still identified by its connection and source id, else by its account and
  fingerprint. What this amendment decides is which *state* of the row — live or deleted — the identity
  counts against, and that sentence is `ACC-R46`'s, not `ACC-R25`'s.
- `ACC-R45`. The all-or-nothing rule is untouched: a reimport that restores rows brings them back in the
  same one transaction as the rows it stores, or changes nothing.
- `SYN-R38` and the sync's own duplicate check. A sync still treats a deleted row's identity as held, so a
  deleted synced row is skipped rather than revived (section 2).
- The two partial `postgresql_where` clauses of the identity indexes. They stay unique over the whole
  table, which is what makes "one row per identity" true and `ACC-R20`'s undo safe.

---

## 4. The scenario this adds, and the two it extends

**Added**

```diff
+ - **ACC-S53** *(R56, R46)* GIVEN a transaction imported from a file and then deleted, WHEN the same file
+   is imported again, THEN that transaction is restored — it is in the account again under the same id,
+   with every value it had, a category a member had set among them, unchanged — the report names it
+   restored and not a duplicate, and the account still holds one row of that identity, not two.
```

**Extended** (their existing readings kept)

- `ACC-S44` *(R46)* — the ten-duplicates reading for a file imported twice stands; it gains the half this
  amendment is about: WHEN one of the ten is deleted and the file is imported a third time, THEN the
  report names one restored and nine duplicates, and the account holds ten transactions again.
- `ACC-S48` *(R50)* — the two-duplicates reading stands, and it gains the same third-import half for a
  `FITID`.

---

## 5. What this means for the code, said now rather than discovered

- The **application** decides it, in `spendle.accounts.application.importing`. The adapter needs no
  change: the two identity reads already answer with the row whatever its delete (they ask for the
  identity, not for the delete), and `Transaction.is_deleted` already says which state the row handed
  back is in — which is why the indexes stay exactly as they are.
- Each accepted row's identity is looked up once, in the one batched read the preview already makes; the
  row that comes back is a **live** row (a duplicate to skip), a **deleted** row (to restore), or nothing
  (to store). A restore is `spendle.accounts.domain.transactions.restored` — the undo's own function —
  written with `save`, inside the import's single transaction (`ACC-R45`). `store` is still what writes
  the new rows, so the within-file duplicate and the racing writer stay answered the way they are today.
- A restored row is handed to the bill matcher beside the stored ones (`BIL-R25`), because it is live
  again and a bill's dates are computed over live rows (`BIL-R22`); nothing about the row itself changes
  (`BIL-R28`).
- The preview and the report each gain a **restored** count and the rows it names: `PreviewedFile` and
  `ImportedFile` in the importing use cases, their facts in `accounts/api/facts.py`, and
  `ImportReportScreen` and `ImportScreen` in the frontend. The exact words the counts wear — and whether
  the import button's number is the rows newly written or that plus the rows restored — are the mock's to
  settle, and a `docs/mocks/` page is drawn for the outcome before its test is written.
- The one audit record an import writes (`SPD-R28`) gains `restored`, so the trail says how many rows a
  file brought back.
- **Not in this change, and named so it is not discovered later:** the *second* half of the report — that
  a page cannot list the rows it deleted in an earlier session — is a separate amendment (a route and a
  screen for deleted rows). This amendment makes it unnecessary for the case that was reported, because a
  reimport now brings the rows back, but it does not give the undo a home of its own.

---

## 6. How it is verified: RED, then GREEN

1. **RED.** Write the tests and run them before any application change; record the failing output in
   `PLAN.md`:
   - `backend/tests/integration/accounts/test_csv_import.py` — import a small CSV, delete one stored row
     through `DELETE /api/transactions/{id}`, reimport the same file: the report names **one restored and
     zero duplicates**, and the account holds the row again under its **original id** with a category a
     member had set still on it.
   - `backend/tests/integration/accounts/test_ofx_import.py` — the same, for a `FITID`.
   - `backend/tests/integration/accounts/test_transaction_storage.py` — `store` a row, delete it, `store`
     the same identity again: still exactly **one** row in the account and `store` answers `False`. This
     test passes before the change and after it, and it is the guard that no second row is ever written.
2. **GREEN.** The application change of section 5, then the slice gate over those three test files:
   `scripts/check-slice.sh backend/tests/integration/accounts/test_csv_import.py
   backend/tests/integration/accounts/test_ofx_import.py
   backend/tests/integration/accounts/test_transaction_storage.py`.
3. The frontend and the mock, then the phase gate `scripts/check.sh` with zero failures.
