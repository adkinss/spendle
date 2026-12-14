# 015 — Venmo: the statement file, and the wallet it feeds

**Status: approved by the user on 2026-12-13, with its ten choices as drafted; not yet applied.** The
mocks of `docs/mocks/phase-24-venmo/` are reviewed on their own, and 24.1 applies this text. This is the
amendment of
`specs/000-vision.md` and `specs/003-simplefin.md` for phase 24 of `PLAN.md`, and it adds
`specs/015-venmo.md` (code `VNM`, 14 requirements, 16 scenarios, the fourteenth and its scenario added by
the review of 2026-12-13 — section 4.4). It restates `SYN-R06` and `SYN-R53` to `SYN-R56`, changes no
`OPS`, `ACC` or `GST` requirement, and moves the scenario pins by `VNM`'s sixteen.
Nothing is applied, and no test or code is written, until the user approves this draft and the mocks of
`docs/mocks/phase-24-venmo/`.

## 1. The request, and the answers behind it

The user's request of 2026-12-12 asked for the connections page to hold one tile per service and one row
per connection, with each connection's third act its own; their answer the same day was **Venmo is read
from its statement file** (recorded in `docs/amendments/003-simplefin-connections-table-and-services.md`).
Phase 21 drew that row — the tile *Venmo statement*, *Imports the statement file that you download from
Venmo*, and a row whose third act is **Import statement** — and marked it *not built in phase 21*. Phase
23 built the way by file, the file page and the import's preview, report and run for PayPal. **Phase 24
makes Venmo real**: the service, its one account, its statement reader, and the pages phase 21 drew.

**The user also supplied a real statement on 2026-12-13**, and that file is what the reader is built from
rather than a provider's reference: Venmo documents the statement's format and never one column name
(`docs/research/venmo.md` section 5). Six of the facts the reader needed were settled by it; seven more
wait for a month carrying a received payment, a transfer, a refund and a purchase.

## 2. What the change is

**Venmo is a third service with exactly one way in.** `developer.venmo.com` answers `404`, and PayPal's
only Venmo offering is a merchant checkout button that takes a payment rather than reporting one, so there
is nothing for Spendle to call and no credential to store. A Venmo connection is made **by file**, which
`SYN-R58` already allows, and the vision's egress rule already covers it: *a connection read by file SHALL
make no outbound request* (`SPD-R29`). It is therefore never scheduled, and a sync asked of it is refused
with the words `SYN-R54` gives a connection by file.

**One file is one calendar month.** Venmo's app and website both choose a *year and a month* and write one
CSV, so a connection's history is built one import a month. There is no window and no piece to cut, which
is PayPal's `PPL-R08` and not this service's: `SYN-R23`'s window belongs to a connection that syncs.

**The reader's facts are the household's own file's.** Venmo documents the statement's format — a CSV, a
month, a download button — and not one column name, so `docs/research/venmo.md` section 3 records what a
real statement is: two records naming the account and the section, a header row whose first field is
empty, a record carrying the month's opening balance, the activity, and a record carrying its closing
balance beside the period's and the year's Venmo fees. A row's id is `ID`, its date is `Datetime` (ISO
8601, no zone), its money is `Amount (total)` written `- $48.00`, its status word is `Complete`, its type
word is `Payment`, and a fee is a column rather than a row of its own.

**The balance is a wallet.** The one account a Venmo connection reports is the money the holder keeps at
Venmo, which Venmo's own help centre calls the **Venmo balance**. It is typed `WALLET` (`ACC-R02`), so a
transfer between the balance and a bank is related to the bank's own row by the rules phase 22 already
wrote (`ACC-R72` to `ACC-R77`) and this change writes no link rule of its own.

**The import is the file path phase 23 already built.** Preview, report, run, the all-or-nothing rule and
one row for one source id are `PPL-R20` to `R23` and `ACC-R41` to `ACC-R48`; this service supplies the
reader and the words, and the ending balance becomes the import's snapshot (`SYN-R24`).

**Nothing new is faked and nothing new is scheduled.** There is no outbound request to stand in for, so
`015` adds no fake, no setting and no dependency. The tests hand the reader fixture files written to the

---

## 3. The vision, `specs/000-vision.md`

- **Section 6, the child specifications**, gains one row: `015-venmo.md` | `VNM` | the Venmo service: the
  account statement a member downloads, how it is read, how a Venmo row and its fee are stored, and the
  wallet account the connection feeds.
- **Nothing else in the parent moves.** `SPD-R29` already says a connection read by file makes no outbound
  request, which is exactly what a Venmo connection does; the *Connection* vocabulary already allows a
  connection read by sync **or by file**; and section 5's out-of-scope line about file formats names *the
  CSV and OFX/QFX forms the child spec names*, which a statement is.

---

## 4. The new child specification, `specs/015-venmo.md` (code `VNM`)

Fourteen requirements in four groups, each with at least one of the sixteen scenarios:

### 4.1 Making a Venmo connection

- **`VNM-R01`** an Owner, by file and nothing else, from a name alone, as `VENMO`, against its number of
  5; no credential, no request, and no credential field on Edit.
- **`VNM-R02`** one reported account: the Venmo balance in the household's currency, mapped or ignored as
  any reported account, and typed `WALLET`.
- **`VNM-R03`** read only by importing a statement, never scheduled, and refused a sync with the words a
  connection by file is refused with.

### 4.2 The statement file

- **`VNM-R04`** one calendar month to a file, and the header **found** rather than assumed, because the
  file opens with records naming the account and the section.
- **`VNM-R05`** the columns read by the header's names, never by position; `ID`, `Datetime`, `Type`,
  `Status` and `Amount (total)` required, and a file missing one refused whole with each missing name
  given.
- **`VNM-R06`** a row stored only when its `Status` is `Complete`; any other status skipped, not counted
  as rejected, and counted as **not complete**.
- **`VNM-R07`** the source id, the date, the amount and the two names: `ID`; `Datetime` reduced to a
  calendar date in the household's zone; `Amount (total)` to minor units, a leading `-` meaning money out
  and no sign meaning money in; the payee the party the sign does not put the holder on, and the
  description that party's name or the note's first line when there is one.
- **`VNM-R08`** a non-zero `Amount (fee)` stored as the row's own fee row, `ID:fee`, the same date, the
  description *Venmo fee*.
- **`VNM-R09`** a statement read as US dollars, and a household in another currency refused the import
  with its own currency named.
- **`VNM-R10`** the two balance records not stored as transactions, and the ending balance stored as the
  import's snapshot; a file whose ending balance cannot be read still imports its rows, with the report
  saying no snapshot was written.
- **`VNM-R11`** one row for one source id, whether an earlier statement or a PayPal file stored it.

### 4.3 Importing a statement

- **`VNM-R12`** the **Import statement** act, the mapped account's rows, the refusal that names Edit when
  no account is mapped, the preview, the report, the limits and the all-or-nothing rule.
- **`VNM-R13`** the import recorded as a run of its connection and as its last successful sync, with the
  rows carrying origin `IMPORT` and the file's name.

### 4.4 The state, and the words it is shown with

- **`VNM-R14`** *(added by the review of 2026-12-13)* a Venmo connection's state sentence, in its service's
  words (`SYN-R30`, `PPL-R19`): `ACTIVE` *This connection has no problems. Import a statement from Venmo
  each month.*, and, with no account chosen yet, *Select the account of this connection on Edit. Then
  import a statement from Venmo.* A connection by file is never told that Spendle checks it (`VNM-R03`),
  because nothing is scheduled and nothing is called.

---

## 5. The connections, `specs/003-simplefin.md`

- **`SYN-R06` restated**: the number for `VENMO` SHALL be 5, counted over its connections (it has one
  way, so there is no second kind to count).
- **`SYN-R53` restated**: the fixed list SHALL be `SIMPLEFIN`, `PAYPAL` and `VENMO`.
- **`SYN-R54` restated**: a connection by file's third act is the word its own service's file has —
  **Import file** for PayPal and **Import statement** for Venmo, the word phase 21's approved drawing
  gives it.
- **`SYN-R55` restated**: the box's tiles gain **Venmo statement**, and the Venmo page holds a name and
  **Add**, landing on the new connection's Edit page where its account is chosen.
- **`SYN-R56` restated**: View offers **Import statement** for a Venmo connection, as it offers *Import
  file* for a PayPal one.
- **`SYN-R57` unchanged**: a connection by file already offers no credential panel, and a Venmo
  connection has no other way.
- **`SYN-R30` does not move**: it already asks for a state's meaning *in the words of the connection's
  service*, and `PPL-R19` is that rule's PayPal instance. `VNM-R14` is its Venmo instance, so the sentence
  is written in `015` and the parent rule is untouched. **One thing this leaves open, said plainly:**
  `PPL-R19` keeps `SYN-R30`'s `ACTIVE` words with *PayPal* where they say *the bank*, so a PayPal
  connection **by file** is still told that *Spendle checks PayPal once a day*, and phase 23's drawing
  shows it. Fixing that is a change to `014` and to `docs/mocks/phase-23-paypal/`, and it is not this
  phase's to make.

---

## 6. The guide and the operations, `specs/012-getting-started.md` and `specs/009-operations.md`

**Nothing in either spec moves.** The guide's step 3 already counts a connection by file's import
(`GST-R01`, `GST-S15`), and a Venmo connection is one; `OPS-R20` already names every connection's
credential, and a Venmo connection has none. The runbook gains **section 13, the manual check against a
real statement**, whose facts are section 5 of `docs/research/venmo.md`; no `OPS` requirement names the
runbook's checks, so the section is prose with its own tests, exactly as the PayPal check was in 23.9.

---

## 7. `PLAN.md`

The phase 24 block (its research, this amendment, the mocks, and the slices 24.0 to 24.6), and D70 in the
decision table. The pins `backend/tests/unit/test_scripts.py` holds move by `VNM`'s fifteen scenarios in
24.1, which is the slice that applies this amendment.

shape a real statement has.


---

## 8. The choices this draft makes, each one the review may move

1. **The act's word is the service's own word for its file**: **Import file** for PayPal, whose file is an
   activity file, and **Import statement** for Venmo, which is the word phase 21's approved drawing gives
   it and the word the tile carries. The other drawing is one word for both.
2. **The description is the note's first line when there is one**, and the other party's name otherwise —
   because a member's own note ("Piano lessons, 4 weeks") says more than a person's name does, and the
   second line of a note is usually the detail. The other drawing is the other party's name always, with
   the note left to the row's own field.
3. **The account is typed `WALLET`**, so phase 22's existing link rules pair a transfer with the bank's
   row and no new rule is written. The other drawing is a new account type for a money-transfer service.
4. **One month a file, and no window**: the reader takes one statement at a time and the connection's
   history is however many months the household imports. The other drawing is a file the member builds by
   joining months together, which Venmo does not write and Spendle would have to accept loosely.
5. **The reader finds the header row** rather than assuming the file's first record, because the real file
   opens with two records before it. The other drawing is a file that must begin with its header.
6. **A fee is stored as a row of its own** (`ID:fee`), the shape `PPL-R14` already stores a PayPal fee in,
   rather than as a field on the row — so one fee reads the same way whichever service wrote it.
7. **The seven facts left open are left to the manual check** rather than guessed at in code: the reader
   reads what a row says and refuses what it cannot read, and a correction is an amendment. The other
   drawing is to guess a credit's form and a transfer's word now and correct them in code later.
8. **A Venmo connection reports the balance and stores a snapshot from the statement's ending balance**,
   so its account shows a balance history like any other. The other drawing is to report the account with
   no snapshot at all, since the file's balance rows are not activity.
9. **The tile's mark is the drawing's own import glyph**, which phase 21 approved, and not Venmo's logo —
   the same choice phase 23 made for PayPal.
10. **No `VNM` rule for transfers**: a transfer between the balance and a bank is stored as a row like any
    other, and phase 22's rules (`ACC-R72` to `ACC-R77`) are what relate it to the bank's row. The other
    drawing is a `VNM` rule that sets a transfer's own flag.

---

## 9. What the change touches, and the tests that move with it

- **Specs**: `specs/000-vision.md` (one row), `specs/003-simplefin.md` (`SYN-R06`, `SYN-R53` to
  `SYN-R56`), and the new `specs/015-venmo.md`.
- **Backend**: the service list and its words (`sync/domain/services.py`), the migration that widens the
  service check constraint, the statement reader beside `sync/adapters/activity_file.py`, the domain rules
  that turn a statement row into a transaction, and the import the file page already runs.
- **Frontend**: the tile, the Venmo page, the third act's word, and the pages phase 21's drawing already
  shows.
- **Tests**: `VNM`'s sixteen scenarios, named by tests; `backend/tests/unit/test_scripts.py`'s pins
  (529 → 545 scenarios, and the per-code map gains `VNM` 16); and the mock guards for the new folder.
- **Docs**: `docs/research/venmo.md` (already written), this amendment, `docs/operations.md` section 13,
  and `PLAN.md`.

---

## 10. The slices this lands in, once approved

1. **24.1** this amendment applied to `000`, `003` and `015`, with the pins moved.
2. **24.2** the `VENMO` service: the migration, the tile's word, the limit, the way by file only, and the
   one reported account typed `WALLET`.
3. **24.3** the statement reader: the header found, the 21 columns, the two balance records, and the rules
   a row is read and stored by.
4. **24.4** Import statement: the preview, the report, the run, the snapshot and the duplicates, through
   the file path already built.
5. **24.5** the pages: the tile, the Venmo page, and View and Edit for a connection by file.
6. **24.6** the runbook's section 13 and the whole gate.
