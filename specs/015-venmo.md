# Child Specification 015: Venmo — the account statement and the wallet it feeds

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `VNM`
- **Status:** draft for the user's approval, 2026-12-13, applied from
  `docs/amendments/015-venmo-the-statement-file-and-the-wallet.md`.
- **Owns:** the Venmo service: the account statement a member downloads, how it is read, how a Venmo row
  and its fee are stored, and the wallet account the connection feeds.

---

## 1. Scope

Venmo is a third service beside SimpleFIN (`SYN-R53`) and PayPal (`PPL-R01`), and it has **one way in**:
the account statement Venmo writes as a CSV, one calendar month to a file. There is no second way to
write down, because Venmo publishes no API for a consumer account (`docs/research/venmo.md` section 1) —
`developer.venmo.com` answers `404`, and PayPal's only Venmo offering is a merchant checkout button that
takes a payment rather than reporting one. So a Venmo connection is made **by file** and by nothing else.

This specification covers the Venmo service alone: how its connection is made and read, the statement
file, how a row and its fee are stored, and the wallet account the balance feeds. Everything a connection
shares with SimpleFIN and PayPal — the Owner-only acts, the mapping of reported accounts, the states, the
record of each run, the connections table and its pages — stays in `003`, and this file names the `SYN`
rule it relies on.

**Out of scope:** a Venmo connection that syncs (there is nothing to call), a Venmo credential of any
kind, a statement in another format than CSV, a month written across two files, crypto and Venmo Debit
Card or Credit Card activity, a business profile's or a Teen Account's statement, and a transfer's own
pairing, which phase 22's rules already own (`ACC-R72` to `ACC-R77`).

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Account statement** — the CSV file Venmo's *Statements* page writes for one calendar month of one
  account (`docs/research/venmo.md` section 2).
- **Statement row** — one record of that file's activity; the two records that carry the month's opening
  and closing balance are not statement rows.
- **Venmo balance** — the money the holder keeps at Venmo, which is the one account a Venmo connection
  reports.

---

## 3. Requirements

### 3.1 Making a Venmo connection

- **VNM-R01** A Venmo connection SHALL be made by an `ACTIVE` Owner (`SYN-R01`) **by file and by nothing
  else** (`SYN-R58`), from a name alone, as the service `VENMO` (`SYN-R53`), and SHALL count against its
  number of 5 (`SYN-R06`). It SHALL hold no credential, SHALL make no outbound request now or later
  (`SPD-R29`), and its Edit page SHALL offer no credential field (`SYN-R57`).
- **VNM-R02** A Venmo connection SHALL report one account at once: the **Venmo balance** in the
  household's currency, which the Owner maps or ignores as any reported account (`SYN-R15`). The account
  Spendle creates for it SHALL be typed `WALLET` (`ACC-R02`), so a transfer between the balance and a
  bank is related to the bank's own row by the rules phase 22 already wrote (`ACC-R72` to `ACC-R77`).
- **VNM-R03** A Venmo connection SHALL be read only by importing a statement (`VNM-R12`), SHALL NOT be
  scheduled, and SHALL never be the subject of a sync run: a sync asked of it SHALL be refused with the
  words `SYN-R54` gives a connection by file.

### 3.2 The statement file

- **VNM-R04** A statement SHALL be read as **one calendar month** of one account's activity, as Venmo
  writes it, and the reader SHALL **find the header row rather than assume the file's first record**:
  the file opens with records naming the account and the section before its header
  (`docs/research/venmo.md` section 3).
- **VNM-R05** The columns SHALL be read by the header's own names, never by their position. `ID`,
  `Datetime`, `Type`, `Status` and `Amount (total)` SHALL be required, and a file missing any of them
  SHALL be refused whole, naming each one that is missing. `Note`, `From`, `To`, `Amount (fee)`,
  `Funding Source`, `Beginning Balance` and `Ending Balance` SHALL be read when the header carries them,
  and a record that carries no `ID` and no `Datetime` SHALL NOT be a statement row (`VNM-R10`).
- **VNM-R06** A statement row SHALL be stored only when its `Status` is `Complete`. A row of any other
  status SHALL NOT be stored, SHALL NOT count as rejected, and SHALL be counted in the import's report
  as **not complete** (`SYN-R25`, `ACC-R47`).
- **VNM-R07** A row's **source id** SHALL be its `ID`. Its **date** SHALL be its `Datetime`, an ISO 8601
  local value with no zone, reduced to a calendar date in the household's time zone (`SPD-R04`,
  `SYN-R35`). Its **amount** SHALL be `Amount (total)` parsed to minor units exactly once (`SPD-R02`,
  `SYN-R36`), where a value written with a leading `-` is money out and a value written with no sign is
  money in (`SPD-R03`). Its **payee** SHALL be the party the sign does not put the account holder on —
  the `To` name for money out and the `From` name for money in — and its **description** SHALL be the
  first line of `Note` when that is not blank, and that same party's name otherwise.
- **VNM-R08** A row whose `Amount (fee)` is not zero SHALL also store a **fee row** in the same account:
  source id the `ID` with `:fee` added, the same date, the fee's own amount, and the description
  *Venmo fee* (`PPL-R14`). The row and its fee row together SHALL equal the net money Venmo moved.
- **VNM-R09** A statement SHALL be read as **US dollars**, which is the only currency Venmo's statement
  carries and the only one its user agreement allows. A household whose currency is not USD SHALL be
  refused the import with a sentence naming its own currency (`SPD-R07`).
- **VNM-R10** The record that carries the month's `Beginning Balance` and the record that carries its
  `Ending Balance` SHALL NOT be stored as transactions. The **ending balance** SHALL be stored as the
  import's balance snapshot for the mapped account (`SYN-R24`), and a file whose ending balance cannot be
  read SHALL still import its rows and store no snapshot, with the report saying so.
- **VNM-R11** A row whose source id the account already holds SHALL NOT be stored a second time, whether
  an earlier statement or a PayPal file stored it, and the import SHALL count it as a duplicate
  (`SYN-R38`, `PPL-R17`).

### 3.3 Importing a statement

- **VNM-R12** An Owner SHALL be able to import a statement through the connection's **Import statement**
  act (`SYN-R54`). The rows SHALL go to the account the connection's household-currency account is mapped
  to, and a connection with no mapped account SHALL refuse the file and say that its account is chosen on
  Edit first (`PPL-R20`). An import SHALL be previewable and SHALL end with a report, as `ACC-R41` and
  `ACC-R47` say, and SHALL follow the limits and the all-or-nothing rule of `ACC-R44` and `ACC-R45`.
- **VNM-R13** The import SHALL be recorded as a run of its connection (`SYN-R47`), and a successful one
  SHALL be that connection's last successful sync, which is what its row's *Last synced* cell shows. Its
  rows SHALL carry origin `IMPORT` with the file's name and the importing member (`ACC-R48`).

### 3.4 The state, and the words it is shown with

- **VNM-R14** *(added 2026-12-13)* The sentence of a Venmo connection's state SHALL be the words of its
  service (`SYN-R30`, `PPL-R19`), and **no sentence of a connection by file SHALL say that Spendle checks
  anything**, because nothing is scheduled and nothing is called (`VNM-R03`): `ACTIVE` with its account
  chosen *This connection has no problems. Import a statement from Venmo each month.*; `ACTIVE` with no
  account yet *Select the account of this connection on Edit. Then import a statement from Venmo.*; and
  `DISCONNECTED` the words `SYN-R30` gives it.

---

## 4. Testing this specification

**There is no fake for this service, and there is nothing to fake.** A Venmo connection makes no
outbound request (`VNM-R01`), so no server stands in for anything: the input is a file a member already
holds, and the tests hand the reader fixture files written to the shape a real statement has
(`docs/research/venmo.md` section 3) with the household's own values left out. The tests hold the reader
to the file's layout — the two records before the header, the unnamed first field, the balance records
around the activity — and to every rule above, through the same preview, report and run a member sees
(`ACC-R41`, `ACC-R47`, `SYN-R47`).

**The one thing a fixture cannot prove is a real statement's remaining facts**, and they are section 5 of
`docs/research/venmo.md`: the credit's amount form, the time zone `Datetime` is written in, the other
status and type words, whether transfers appear as rows, whether `Amount (total)` includes the tip, tax
and fee, and whether a business or Teen statement carries the same columns. A check against a real
statement is a manual step of the phase, written down in the runbook's own section, and a correction that
changes what this specification asks for is an amendment rather than a quiet change to the code.

---

## 5. Acceptance Scenarios

### 5.1 Making a connection

- **VNM-S01** *(R01)* GIVEN an Owner, WHEN a Venmo connection named *Alex's Venmo* is made, THEN it is a
  `VENMO` connection by file, its Edit page offers no credential field, and no request is made anywhere.
- **VNM-S02** *(R01, SYN-R06)* GIVEN 5 live Venmo connections, WHEN a sixth is made, THEN it is refused,
  nothing is stored, and the refusal names Venmo and 5; and GIVEN 5 live SimpleFIN connections, WHEN a
  sixth SimpleFIN one is made, THEN it is refused by SimpleFIN's own number.
- **VNM-S03** *(R02)* GIVEN a Venmo connection whose one reported account is mapped, THEN the account is
  in the household's currency and typed `WALLET`; and GIVEN a purchase in it and the card's own row that
  funded it, THEN phase 22's rules offer the pair (`ACC-R72` to `ACC-R77`).
- **VNM-S17** *(R02)* GIVEN a Venmo connection whose one reported account is mapped naming the type
  `CHECKING`, WHEN the mapping is asked for, THEN it is refused naming `VNM-R02`, no account is created and
  the reported account is still unmapped; and GIVEN the same mapping naming `WALLET`, THEN the account is a
  wallet and the pair of `VNM-S03` is offered. *(Added on 2026-12-14 by
  `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md`.)*
- **VNM-S04** *(R03, SYN-R54)* GIVEN a Venmo connection, WHEN a sync is asked of it, THEN it is refused
  with the words a connection by file is refused with, and no run is recorded.

### 5.2 The statement file

- **VNM-S05** *(R04, R05)* GIVEN a file shaped as Venmo writes one — two records naming the account and
  the section, then a header whose first field is empty — WHEN it is imported, THEN the header is found
  and its columns are read by name, whatever the records before it hold.
- **VNM-S06** *(R05)* GIVEN a file whose header lacks `Status` and `Amount (total)`, WHEN it is imported,
  THEN it is refused whole and both missing names are given.
- **VNM-S07** *(R06)* GIVEN a file with `Complete` rows and rows of another status, WHEN it is imported,
  THEN only the `Complete` rows are stored, the others are neither stored nor rejected, and the report
  counts them as not complete.
- **VNM-S08** *(R07)* GIVEN a row dated `2025-09-12T23:10:08` and a household in New York, WHEN it is
  imported, THEN its date is 12 September, its amount is in minor units, its payee is the `To` name, and
  its source id is its `ID`.
- **VNM-S09** *(R07)* GIVEN a row whose `Note` holds two lines and a row whose `Note` is empty, WHEN they
  are imported, THEN the first row's description is the note's first line and the second's is the other
  party's name.
- **VNM-S10** *(R08)* GIVEN a row whose `Amount (fee)` is not zero, WHEN it is imported, THEN two rows are
  stored — the row and its fee, with source ids `ID` and `ID:fee` — and together they equal the net money
  Venmo moved.
- **VNM-S11** *(R09)* GIVEN a household whose currency is USD, WHEN a statement is imported, THEN its rows
  are stored; and GIVEN a household whose currency is not USD, THEN the file is refused with a sentence
  naming that currency.
- **VNM-S12** *(R10)* GIVEN a file carrying a beginning and an ending balance, WHEN it is imported, THEN
  neither is stored as a transaction and the ending balance is the mapped account's snapshot; and GIVEN a
  file whose ending balance cannot be read, THEN its rows are stored, no snapshot is written, and the
  report says so.
- **VNM-S13** *(R11)* GIVEN a statement imported once, WHEN the same file is imported again, THEN no row
  is added and every row is counted as a duplicate.

### 5.3 Importing a statement

- **VNM-S14** *(R12)* GIVEN a Venmo connection whose account is mapped, WHEN *Import statement* takes a
  file, THEN the preview shows the first rows and the counts before anything is stored and the import ends
  with a report; and GIVEN no mapped account, THEN the file is refused and the refusal says to choose the
  account on Edit first.
- **VNM-S15** *(R13)* GIVEN a successful import, WHEN the connection's page and its run history are read,
  THEN the run names the file, its rows carry origin `IMPORT` with the importing member's name, and the
  row's *Last synced* cell shows the import's own time.

### 5.4 The state, and the words it is shown with

- **VNM-S16** *(R14)* GIVEN a Venmo connection whose account is chosen, WHEN its View page is read, THEN
  its `ACTIVE` state is shown with the sentence *This connection has no problems. Import a statement from
  Venmo each month.* and nothing on the page says Spendle checks it; and GIVEN a Venmo connection with no
  account yet, THEN its sentence says to select the account on Edit; and GIVEN a disconnected Venmo
  connection, THEN its sentence is the one `SYN-R30` gives `DISCONNECTED`.
