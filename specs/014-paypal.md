# Child Specification 014: PayPal — the API, the activity file and the one address

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `PPL`
- **Status:** draft for the user's approval, 2026-12-13, applied from
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`.
- **Owns:** the PayPal service: its two ways of reading, its credential and its one address, how a sync
  reads PayPal and what it stores, and the PayPal activity file.

---

## 1. Scope

PayPal is a second service beside SimpleFIN (`SYN-R53`). This specification covers the PayPal service
alone: how its connection is made and read, its credential, the one address Spendle calls, how a sync
reads PayPal, how a PayPal row and its fee are stored, and the PayPal activity file. Everything a
connection shares with SimpleFIN — the Owner-only acts, the mapping of reported accounts, the schedule,
the states, the record of each run, the connections table and its pages — stays in `003`, and this file
names the `SYN` rule it relies on.

**Out of scope:** a PayPal Personal account through the API (PayPal does not offer one), payments or any
write to PayPal, webhooks, pending rows, currencies other than the household's, and reading a file in
another format than CSV.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Four more are used here:

- **Client ID** and **secret** — the two values of the holder's own PayPal REST app, together the
  **credential** of a PayPal connection that syncs.
- **Access token** — the short-lived bearer token PayPal returns for the credential.
- **T-code** — PayPal's five-character transaction event code, `T` and a two-digit group and a two-digit
  type.
- **Activity file** — the CSV file PayPal's *Activity download* writes.

---

## 3. Requirements

### 3.1 Making a PayPal connection

- **PPL-R01** A PayPal connection SHALL be made by an `ACTIVE` Owner (`SYN-R01`) in one of two ways,
  chosen when it is made and never changed afterwards: **by sync**, through PayPal's API with a
  credential, or **by file**, with no credential. Both ways SHALL be the service `PAYPAL` (`SYN-R53`) and
  SHALL count against its number of 5 (`SYN-R06`).
- **PPL-R02** A connection by sync SHALL be made from a pasted client ID and secret and an optional name.
  Spendle SHALL check the two with exactly one token request, and SHALL store nothing when PayPal refuses
  them. A refusal SHALL say in words that PayPal did not accept the client ID and secret, and SHALL be
  shown under the fields. A connection made SHALL stay unchecked until its first read succeeds
  (`SYN-R08`).
- **PPL-R03** Spendle SHALL call PayPal at exactly one base address, named by the setting
  `PAYPAL_API_BASE`, whose allowed values SHALL be `https://api-m.paypal.com` (the default) and
  `https://api-m.sandbox.paypal.com`. Spendle SHALL refuse to start with any other value, naming the
  setting. Nothing a member enters SHALL change the address called. The one exception SHALL be a setting
  that is off by default and that the tests use with the local fake server (section 4).
- **PPL-R04** A connection by file SHALL be made from a name alone. It SHALL make no outbound request, now
  or later, and SHALL report one account at once: the PayPal balance in the household's currency, which
  the Owner maps or ignores as any reported account (`SYN-R15`). The account Spendle creates for it SHALL be
  typed `WALLET` (`ACC-R02`), so a purchase in the balance and the row that funded it are offered the pair
  of phase 22 (`ACC-R72` to `ACC-R77`). *(Restated on 2026-12-14 by
  `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md`.)*

### 3.2 The stored credential

- **PPL-R05** The credential SHALL be stored encrypted by the rule and the key of `SYN-R09` and `SYN-R10`.
  No API response, log line, error message, exception trace, audit record or run record SHALL contain the
  secret, the access token or the `Authorization` header (`SYN-R11`, `SPD-R30`). The client ID SHALL be
  treated as a secret too.
- **PPL-R06** The access token SHALL be held in memory only, for at most the life PayPal gives it, and
  SHALL NOT be stored. A run SHALL ask for a token when it holds none that is still good.
- **PPL-R07** A connection by sync SHALL take a new client ID and secret on Edit, checked as `PPL-R02`
  checks them, and the accounts and their history SHALL stay (`SYN-R33`). Disconnecting SHALL delete the
  credential (`SYN-R12`). A connection by file holds no credential, and its Edit page SHALL offer neither.

### 3.3 What a sync asks PayPal for

- **PPL-R08** A sync of a PayPal connection SHALL ask for the window of `SYN-R23` and SHALL cut it into
  consecutive pieces of at most 31 days, which together cover the window exactly, with no gap and no
  overlap. Each piece SHALL be read with `GET /v1/reporting/transactions`,
  `fields=transaction_info,payer_info`, `balance_affecting_records_only=Y` and `page_size=500`, and SHALL
  be read **page by page until the last page** the answer names.
- **PPL-R09** A sync SHALL read the balances with `GET /v1/reporting/balances` once per run, and SHALL
  record one balance snapshot per mapped account from it (`SYN-R24`, `SYN-R39`). A reported account SHALL
  be one balance currency of the answer, keyed by its currency code.
- **PPL-R10** A sync SHALL store nothing until every page of every piece and the balances have been read.
  A failure in any one of them SHALL leave every stored row as it was (`SPD-R26`, `SYN-R44`).
- **PPL-R11** A piece that PayPal refuses as `RESULTSET_TOO_LARGE` SHALL be cut in half and each half read
  the same way, down to a piece of one day. A piece of one day that is still refused SHALL fail the run
  with a sentence that names the day (`SYN-R51`).

### 3.4 What a sync stores

- **PPL-R12** A row SHALL be stored only when its status is `S`, completed. A row whose status is `P`,
  pending, or `D`, denied, SHALL NOT be stored and SHALL NOT be counted as rejected (`SYN-R25`). A row
  whose status is `V`, reversed, SHALL be stored as completed, because PayPal sends the reversal as a row
  of its own.
- **PPL-R13** A row's source id SHALL be its `transaction_id`. Its date SHALL be its
  `transaction_initiation_date` in the household's time zone, reduced to a calendar date (`SYN-R35`). Its
  amount SHALL be `transaction_amount` parsed to minor units (`SYN-R36`). Its description SHALL be the
  other party's name, the subject or the T-code's words, the first that is not blank, and its payee SHALL
  be the other party's name when there is one (`SYN-R37`).
- **PPL-R14** A row whose `fee_amount` is not zero SHALL also store a **fee row** in the same account:
  source id the `transaction_id` with `:fee` added, the same date, the fee's own amount, and the
  description *PayPal fee*. The row and its fee row together SHALL equal the net amount PayPal moved.
- **PPL-R15** A row whose T-code group is `T03` (bank funding) or `T07` (card funding) and whose amount is
  a credit SHALL be stored with its "leave out of reports" flag set (`ACC-R23`), so the funding of a
  purchase is not counted as income. A member MAY clear the flag. A sync SHALL NOT set it again on a row
  it has already stored (`SPD-R18`).
- **PPL-R16** A row whose currency is not the household's SHALL NOT be stored and SHALL be counted as
  rejected in the run's record, with its currency named (`SPD-R07`, `SYN-R47`). A balance in another
  currency SHALL be reported as an account that cannot be mapped (`SYN-R17`).
- **PPL-R17** A row whose source id the account already holds SHALL NOT be stored a second time, whether a
  sync or a file stored it first, and the run SHALL count it as a duplicate (`SYN-R38`, `ACC-R46`).

### 3.5 Failures

- **PPL-R18** PayPal's answers SHALL move a connection's state by the rules of `003`: a `401` on the token
  request or on a read SHALL set `NEEDS_REATTACH` and SHALL NOT be retried, and only a new client ID and
  secret, checked, SHALL return it to `ACTIVE` (`SYN-R33`); a `403` `NOT_AUTHORIZED` SHALL set
  `NEEDS_ATTENTION` and SHALL NOT be retried in the run; a `429`, a `5xx` or a transport failure SHALL be
  retried as `SYN-R42` retries one; and an answer that cannot be read SHALL change nothing (`SYN-R43`). No
  PayPal answer SHALL set `PAYMENT_DUE`, which is SimpleFIN's alone.
- **PPL-R19** The sentence of a PayPal connection's state SHALL name PayPal and what the Owner can do:
  `NEEDS_REATTACH` *PayPal refuses the client ID and secret that Spendle holds. Paste a new client ID and
  secret on Edit.*; and a `403` *PayPal refuses Transaction search for this app. Turn on Transaction
  search for the app in the PayPal developer dashboard.* The other states keep the words of `SYN-R30`,
  with *PayPal* where they say *the bank*.

### 3.6 The activity file

- **PPL-R20** An Owner SHALL be able to import an activity file through any PayPal connection, by file or
  by sync, with **Import file**. The rows SHALL go to the account the connection's household-currency
  account is mapped to, and a connection with no mapped account SHALL refuse the file and say that its
  account is chosen on Edit first. An import SHALL be previewable and SHALL end with a report, as `ACC-R41`
  and `ACC-R47` say, and SHALL follow the limits and the all-or-nothing rule of `ACC-R44` and `ACC-R45`.
- **PPL-R21** The file SHALL be read by its header row, not by the position of a column, and no column
  mapping SHALL be asked for. The columns `Date`, `Name`, `Type`, `Status`, `Currency`, `Gross`, `Fee` and
  `Transaction ID` SHALL be required, and a file without one of them SHALL be refused whole, naming each
  one that is missing. `Subject` and `Transaction Event Code` SHALL be read when they are there.
- **PPL-R22** A row's date SHALL be its `Date` as written, read as `MM/DD/YYYY`, and a date that does not
  match SHALL reject its row with a reason (`ACC-R40`). `Gross` and `Fee` SHALL be read with a comma as
  the thousands separator and a point as the decimal mark (`ACC-R42`). A row SHALL be stored only when its
  `Status` is `Completed` or `Reversed`, and any other status SHALL be skipped and counted in the report
  as not completed.
- **PPL-R23** A file's rows SHALL be stored by the rules a sync stores PayPal's rows by: the source id
  from `Transaction ID` (`PPL-R13`), the payee and description from `Name`, `Subject` and `Type`, the fee
  row (`PPL-R14`), the funding flag when the file carries `Transaction Event Code` (`PPL-R15`), the
  currency (`PPL-R16`) and one row for one source id (`PPL-R17`). The rows SHALL carry origin `IMPORT`
  with the file's name and the importing member (`ACC-R48`). The import SHALL be recorded as a run of its
  connection (`SYN-R47`), and a successful one SHALL be the connection's last successful sync for a
  connection by file.

---

## 4. Testing this specification

PayPal is an outside system and cannot be reached in a test. The Plan names **one more fake**:
`backend/tests/support/paypal_fake/`, a local HTTPS server on the standard library, built as the
SimpleFIN fake is. It answers the token request, the transactions search with pages and pieces, and the
balances read, from fixture data, with a knob for each failure this specification names (`401`, `403`
`NOT_AUTHORIZED`, `429`, `5xx`, `RESULTSET_TOO_LARGE` for a range wider than a given number of days, a
malformed body, a delay and a dropped connection). It records every request it is sent, so a test proves
the pieces, the pages and the parameters from what the fake saw. Its address is a loopback one, so it is
reachable only while the test-only setting `PAYPAL_ALLOW_LOCAL_ADDRESSES` is on; with it off, `PPL-R03`'s
two addresses are the only ones allowed. The activity file is read from fixture files written for the
tests from the documented columns. A check against a real PayPal Business account and a real activity
file is a manual step at the end of the phase, not a test, and its findings are recorded in
`docs/research/paypal.md` section 4.

---

## 5. Acceptance Scenarios

### 5.1 Making a connection and its credential

- **PPL-S01** *(R01, R02)* GIVEN an Owner and the fake, WHEN a client ID and secret the fake accepts are
  pasted with the name *Shop PayPal*, THEN exactly one token request is sent, a `PAYPAL` connection by
  sync named *Shop PayPal* is stored unchecked, and its first read lists its reported accounts.
- **PPL-S02** *(R02)* GIVEN the fake refuses the client ID and secret with `401`, WHEN they are pasted,
  THEN nothing is stored, no second request is sent, and the refusal says PayPal did not accept them.
- **PPL-S03** *(R01, SYN-R06)* GIVEN a household with 3 PayPal connections by sync and 2 by file, WHEN a
  sixth of either way is made, THEN it is refused, nothing is stored, and the refusal names PayPal and 5.
- **PPL-S04** *(R03)* GIVEN `PAYPAL_API_BASE` set to any address other than PayPal's two, WHEN Spendle
  starts, THEN it refuses to start and names the setting; and GIVEN the test-only setting off, WHEN a
  connection is checked, THEN no request is made to the fake's loopback address.
- **PPL-S05** *(R04, SPD-R29)* GIVEN an Owner, WHEN a PayPal connection by file is made and its account is
  mapped, THEN it reports one account in the household's currency, and the fake records no request at all.
- **PPL-S26** *(R04)* GIVEN a PayPal connection whose one reported account is mapped, THEN the account is in
  the household's currency and typed `WALLET`; and GIVEN the same mapping naming the type `CHECKING`, THEN it
  is refused naming `PPL-R04` and no account is created. *(Added on 2026-12-14 by
  `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md`.)*
- **PPL-S06** *(R05)* GIVEN a connection by sync whose run failed, WHEN its API answers, its log lines,
  its audit record and its run record are read, THEN none holds the client ID, the secret, the access
  token or an `Authorization` header.
- **PPL-S07** *(R06)* GIVEN two syncs of one connection inside the token's life, WHEN the fake's requests
  are read, THEN one token request was sent; and GIVEN the token's life has passed, WHEN a third sync
  runs, THEN a new token is asked for.
- **PPL-S08** *(R07)* GIVEN a connection by sync in `NEEDS_REATTACH`, WHEN a new client ID and secret the
  fake accepts are saved on Edit, THEN the connection is `ACTIVE` and its accounts keep their history; and
  GIVEN a connection by file, WHEN its Edit page is opened, THEN it offers no credential field.

### 5.2 What a sync reads and stores

- **PPL-S09** *(R08)* GIVEN a connection that has never synced, WHEN it syncs, THEN the fake records 3
  consecutive pieces of at most 31 days that cover the 90 days with no gap and no overlap, each with
  `page_size=500`, and every page of a piece of 3 pages is read.
- **PPL-S10** *(R09)* GIVEN balances in USD and EUR, WHEN a household in USD syncs, THEN one snapshot is
  written for the mapped USD account, and the EUR balance is reported as an account that cannot be mapped.
- **PPL-S11** *(R10)* GIVEN the fake fails the second page of the second piece, WHEN the sync runs, THEN
  no transaction and no snapshot is stored, and the run is recorded as failed.
- **PPL-S12** *(R11)* GIVEN the fake refuses a piece wider than 10 days as `RESULTSET_TOO_LARGE`, WHEN the
  sync runs, THEN each piece is cut until it is read and every row is stored once; and GIVEN it refuses
  pieces of one day as well, THEN the run fails with a sentence that names the day.
- **PPL-S13** *(R12)* GIVEN rows with the status `S`, `P`, `D` and `V`, WHEN they sync, THEN the `S` and
  `V` rows are stored, and the `P` and `D` rows are neither stored nor counted as rejected.
- **PPL-S14** *(R13)* GIVEN a row at 03:30 UTC on 6 November and a household in New York, WHEN it syncs,
  THEN its date is 5 November, its amount is in minor units, its payee is the other party's name, and its
  source id is its `transaction_id`.
- **PPL-S15** *(R14)* GIVEN a payment received of $100.00 with a fee of −$3.20, WHEN it syncs, THEN two
  rows are stored, +$100.00 and −$3.20 *PayPal fee*, with the source ids `ID` and `ID:fee`, and they add
  up to the net $96.80.
- **PPL-S16** *(R15)* GIVEN a purchase of −$42.00 and its card funding credit of +$42.00 (`T0700`), WHEN
  they sync, THEN the credit is stored left out of reports and the purchase is counted; and GIVEN a member
  clears the flag, WHEN the next sync reads the row again, THEN the flag stays clear.
- **PPL-S17** *(R16)* GIVEN a row in EUR in a household in USD, WHEN it syncs, THEN it is not stored, and
  the run counts 1 rejected and names EUR.
- **PPL-S18** *(R17, SYN-R38)* GIVEN a window synced once, WHEN the same window is synced again, THEN no
  row is added and every row is counted as a duplicate.

### 5.3 Failures

- **PPL-S19** *(R18)* GIVEN the fake answers a read with `401`, WHEN the sync runs, THEN the connection is
  `NEEDS_REATTACH` after exactly one attempt and no stored row has changed; and GIVEN it answers `403`
  `NOT_AUTHORIZED`, THEN the connection is `NEEDS_ATTENTION` after one attempt.
- **PPL-S20** *(R18)* GIVEN the fake answers `429` twice and then the page, WHEN the sync runs, THEN it
  succeeds after the retries; and GIVEN a body that cannot be read, THEN nothing changes but the recorded
  failure, and no PayPal answer sets `PAYMENT_DUE`.
- **PPL-S21** *(R19)* GIVEN a PayPal connection in each state a PayPal answer can leave, WHEN its View
  page is drawn, THEN each state's sentence names PayPal and what the Owner can do.

### 5.4 The activity file

- **PPL-S22** *(R20)* GIVEN a PayPal connection by file whose account is mapped, WHEN *Import file* takes
  a file, THEN the preview shows the first rows and the counts before anything is stored, and the import
  ends with a report; and GIVEN no account is mapped, THEN the file is refused and the refusal says to
  choose the account on Edit first.
- **PPL-S23** *(R21)* GIVEN a file with its columns in another order and with extra columns, WHEN it is
  imported, THEN it is read by its header without a mapping; and GIVEN a file without `Gross` and
  `Transaction ID`, THEN it is refused whole and both names are given.
- **PPL-S24** *(R22)* GIVEN rows dated `11/05/2026` and `2026-11-05`, amounts `1,234.50` and `-3.20`, and
  the statuses `Completed`, `Reversed` and `Pending`, WHEN the file is imported, THEN the first date is
  5 November, the second rejects its row with a reason, the amounts are 123450 and −320 minor units, and
  the pending row is counted as not completed.
- **PPL-S25** *(R23, R17)* GIVEN a file whose rows a sync of the same account already stored, WHEN the
  file is imported, THEN every row is a duplicate and nothing is added; and GIVEN a file imported first,
  WHEN a sync reads the same rows, THEN the sync adds nothing.
