# 014 — PayPal: its official API, its activity file, and the vision's egress rule

**Status: approved by the user on 2026-12-13, and not yet applied to `specs/`.** (It read *drafted … for the
user's approval* until the same day.) This is the
amendment for phase 23 of `PLAN.md` (D69). It restates `SPD-R29` and `SPD-R30` and the vision's word
*Connection*, adds the child specification `specs/014-paypal.md` (code `PPL`, 23 requirements and 25
scenarios), restates eleven requirements of `specs/003-simplefin.md` and adds `SYN-R58` and two scenarios,
restates step 3 of `GST-R01` in `specs/012-getting-started.md` and adds one scenario, restates `OPS-R20` of
`specs/009-operations.md`, and restates `D4` of `PLAN.md`. The specs gain exactly 28 scenarios, 501 → 529. The facts it rests on are in `docs/research/paypal.md`, and the drawings are
`docs/mocks/phase-23-paypal/`.

## 1. The request, and the answers behind it

The user's request of 2026-12-12 named PayPal and Venmo as services of the connections page, and the
answers of the same day put PayPal in its own phase: *PayPal is read through its official API, and a PayPal
CSV can also be imported* (answer 2), *the owner of a connection is the member who added it* (answer 3), and
*a limit per service* (answer 4). Phase 22 added the `WALLET` type and the paid-through pairs, and left the
vision's egress rule alone.

Two answers of 2026-12-13 settle what the request left open:

1. **Both ways are built.** The official API for a **PayPal Business** account, where the holder pastes in
   the client ID and secret of their own app, and the import of a **PayPal activity file** for an account
   of any kind. PayPal gives the API to Business accounts only (`docs/research/paypal.md` section 1).
2. **A file is read by a connection of its own**, a row in Settings → Connections whose third act is
   *Import file* where a synced row has *Sync now*. This is the shape the approved drawing
   `docs/mocks/phase-21-connections/connections-later.html` gives Venmo, and phase 24 reuses it.

## 2. What the change is

**Spendle calls a second outside service.** The vision allows outbound requests to "the bank aggregator
the household connected" and to a narration provider. PayPal's API is neither, so `SPD-R29` is restated to
name the services of the household's connections, and the one address PayPal is called at is a setting
with two allowed values, PayPal's live host and its sandbox host. A member never types an address, so no
pasted value can make the server call a machine of the member's choosing.

**A connection says how it reads.** Every connection is a synced one today. A PayPal connection reads
either **by sync**, through the API with a stored credential, or **by file**, with no credential and no
outbound request at all. The way is set when the connection is made and never changes, like the service
(`SYN-R53`). Every SimpleFIN connection reads by sync. PayPal's number is 5, and both ways count against
it, because the limit is a limit per service (`SYN-R06`).

**A PayPal account is mapped like a bank account.** The API's balances answer reports one balance per
currency, and each one is a reported account that the Owner maps or ignores on Edit (`SYN-R15` to
`SYN-R20`). A file connection reports one account, the balance in the household's currency, as soon as it
is made. A new linked account is offered the type `WALLET` first (`ACC-R02`).

**A sync reads in pieces.** PayPal answers at most 31 days per request and at most 500 rows a page. A sync
asks for the same window as a SimpleFIN sync (`SYN-R23`), cuts it into pieces of at most 31 days, reads every
page of every piece, and stores nothing until every piece is read (`SPD-R26`).

**A row of PayPal becomes one or two rows of Spendle.** The amount is PayPal's gross amount. A fee that is
not zero becomes a second row, so the two rows add up to what moved. A credit that funds a purchase from a
card or a bank arrives left out of the figures, so a purchase made through PayPal is not also counted as
income. Only completed rows are stored, and only in the household's currency.

**A file and a sync of one account give one row.** The activity file's *Transaction ID* and the API's
`transaction_id` are both PayPal's own id of the event, so both are stored as the row's source id, and the
identity rule that exists today keeps them as one row (`ACC-R25`, `ACC-R46`). A connection that syncs also
takes a file, which is how its account gets history older than the API can reach.

**Nothing about SimpleFIN changes.** Its claim, its credential, its calls, its words and its states are the
same, and every SimpleFIN test keeps its expectations.

## 3. The vision, `specs/000-vision.md`

- **Section 1, the paragraph under the three questions** *(restated)*: "Spendle (`SPD`) runs on hardware the
  household owns. Financial data leaves the machine only when a member explicitly connects a service that
  is read by sync — SimpleFIN Bridge or PayPal (section 4) — and never for any other reason."
- **Section 2, *Connection*** *(restated)*: "**Connection** — the link between the household and one
  service that holds its accounts. A connection is read **by sync**, with a credential that is stored
  encrypted, or **by file**, with no credential at all. It has a state (active, needs attention, removed)
  and the time of its last successful sync or import. One connection may feed many accounts."
- **SPD-R29** *(restated)*: "The only outbound requests Spendle makes on its own initiative SHALL be to the
  services of the connections the household made that are read by sync — SimpleFIN Bridge at the address
  its credential names (`SYN-R03`), and PayPal's API at the one address the deployment's setting names
  (`PPL-R03`) — and to any provider the household explicitly configured for optional insight narration. A
  connection read by file SHALL make no outbound request."
- **SPD-R30** *(restated)*: "A connection's credential SHALL be stored encrypted at rest with a key held
  outside the database, SHALL never be written to a log or an error message, and SHALL be revocable from
  the UI, which also deletes the stored credential."
- **Section 6, the table of child specifications.** The `003-simplefin.md` row reads "The connections and
  their services, the SimpleFIN claim, the stored credential, the scheduled sync, deduplication,
  connection states". A row is added: `014-paypal.md` | `PPL` | "The PayPal service: its two ways of
  reading, its credential and its one address, how a sync reads PayPal, how a PayPal row and its fee are
  stored, and the PayPal activity file".

The vision gains no scenario: it has none today, and each restated rule is proved by the child scenarios
that name it (`PPL-S04`, `PPL-S05`, `PPL-S08`, `PPL-S18`).


## 4. The new child specification, `specs/014-paypal.md` (code `PPL`)

It is written as a child of the vision. The file's head reads: *Child of `specs/000-vision.md`. Where this
file and the parent differ, the parent wins.* It **owns** the PayPal service: its two ways of reading, its
credential and its one address, how a sync reads PayPal and what it stores, and the PayPal activity file.
Everything a connection shares with SimpleFIN — the Owner-only acts, the mapping, the schedule, the states,
the record of each run, the table and its pages — stays in `003`, and this file names the `SYN` rule it
relies on. **Out of scope:** a PayPal Personal account through the API (PayPal does not offer one), payments
or any write to PayPal, webhooks, pending rows, currencies other than the household's, and reading a file
in another format than CSV.

**Definitions.** *Client ID* and *secret*: the two values of the holder's own PayPal REST app, together the
**credential** of a PayPal connection that syncs. *Access token*: the short-lived bearer token PayPal returns
for the credential. *T-code*: PayPal's five-character transaction event code, `T` and a two-digit group and
a two-digit type. *Activity file*: the CSV file PayPal's *Activity download* writes.

### 4.1 Making a PayPal connection

- **PPL-R01** A PayPal connection SHALL be made by an `ACTIVE` Owner (`SYN-R01`) in one of two ways, chosen
  when it is made and never changed afterwards: **by sync**, through PayPal's API with a credential, or **by
  file**, with no credential. Both ways SHALL be the service `PAYPAL` (`SYN-R53`) and SHALL count against
  its number of 5 (`SYN-R06`).
- **PPL-R02** A connection by sync SHALL be made from a pasted client ID and secret and an optional name.
  Spendle SHALL check the two with exactly one token request, and SHALL store nothing when PayPal refuses
  them. A refusal SHALL say in words that PayPal did not accept the client ID and secret, and SHALL be shown
  under the fields. A connection made SHALL stay unchecked until its first read succeeds (`SYN-R08`).
- **PPL-R03** Spendle SHALL call PayPal at exactly one base address, named by the setting
  `PAYPAL_API_BASE`, whose allowed values SHALL be `https://api-m.paypal.com` (the default) and
  `https://api-m.sandbox.paypal.com`. Spendle SHALL refuse to start with any other value, naming the
  setting. Nothing a member enters SHALL change the address called. The one exception SHALL be a setting
  that is off by default and that the tests use with the local fake server (section 4.8).
- **PPL-R04** A connection by file SHALL be made from a name alone. It SHALL make no outbound request, now or
  later, and SHALL report one account at once: the PayPal balance in the household's currency, which the
  Owner maps or ignores as any reported account (`SYN-R15`).

### 4.2 The stored credential

- **PPL-R05** The credential SHALL be stored encrypted by the rule and the key of `SYN-R09` and `SYN-R10`.
  No API response, log line, error message, exception trace, audit record or run record SHALL contain the
  secret, the access token or the `Authorization` header (`SYN-R11`, `SPD-R30`). The client ID SHALL be
  treated as a secret too.
- **PPL-R06** The access token SHALL be held in memory only, for at most the life PayPal gives it, and SHALL
  NOT be stored. A run SHALL ask for a token when it holds none that is still good.
- **PPL-R07** A connection by sync SHALL take a new client ID and secret on Edit, checked as `PPL-R02`
  checks them, and the accounts and their history SHALL stay (`SYN-R33`). Disconnecting SHALL delete the
  credential (`SYN-R12`). A connection by file holds no credential, and its Edit page SHALL offer neither.


### 4.3 What a sync asks PayPal for

- **PPL-R08** A sync of a PayPal connection SHALL ask for the window of `SYN-R23` and SHALL cut it into
  consecutive pieces of at most 31 days, which together cover the window exactly, with no gap and no
  overlap. Each piece SHALL be read with `GET /v1/reporting/transactions`, `fields=transaction_info,payer_info`,
  `balance_affecting_records_only=Y` and `page_size=500`, and SHALL be read **page by page until the last
  page** the answer names.
- **PPL-R09** A sync SHALL read the balances with `GET /v1/reporting/balances` once per run, and SHALL
  record one balance snapshot per mapped account from it (`SYN-R24`, `SYN-R39`). A reported account SHALL be
  one balance currency of the answer, keyed by its currency code.
- **PPL-R10** A sync SHALL store nothing until every page of every piece and the balances have been read. A
  failure in any one of them SHALL leave every stored row as it was (`SPD-R26`, `SYN-R44`).
- **PPL-R11** A piece that PayPal refuses as `RESULTSET_TOO_LARGE` SHALL be cut in half and each half read
  the same way, down to a piece of one day. A piece of one day that is still refused SHALL fail the run with
  a sentence that names the day (`SYN-R51`).

### 4.4 What a sync stores

- **PPL-R12** A row SHALL be stored only when its status is `S`, completed. A row whose status is `P`,
  pending, or `D`, denied, SHALL NOT be stored and SHALL NOT be counted as rejected (`SYN-R25`). A row whose
  status is `V`, reversed, SHALL be stored as completed, because PayPal sends the reversal as a row of its
  own.
- **PPL-R13** A row's source id SHALL be its `transaction_id`. Its date SHALL be its
  `transaction_initiation_date` in the household's time zone, reduced to a calendar date (`SYN-R35`). Its
  amount SHALL be `transaction_amount` parsed to minor units (`SYN-R36`). Its description SHALL be the other
  party's name, the subject or the T-code's words, the first that is not blank, and its payee SHALL be the
  other party's name when there is one (`SYN-R37`).
- **PPL-R14** A row whose `fee_amount` is not zero SHALL also store a **fee row** in the same account: source
  id the `transaction_id` with `:fee` added, the same date, the fee's own amount, and the description *PayPal
  fee*. The row and its fee row together SHALL equal the net amount PayPal moved.
- **PPL-R15** A row whose T-code group is `T03` (bank funding) or `T07` (card funding) and whose amount is a
  credit SHALL be stored with its "leave out of reports" flag set (`ACC-R23`), so the funding of a purchase
  is not counted as income. A member MAY clear the flag. A sync SHALL NOT set it again on a row it has
  already stored (`SPD-R18`).
- **PPL-R16** A row whose currency is not the household's SHALL NOT be stored and SHALL be counted as
  rejected in the run's record, with its currency named (`SPD-R07`, `SYN-R47`). A balance in another
  currency SHALL be reported as an account that cannot be mapped (`SYN-R17`).
- **PPL-R17** A row whose source id the account already holds SHALL NOT be stored a second time, whether a
  sync or a file stored it first, and the run SHALL count it as a duplicate (`SYN-R38`, `ACC-R46`).


### 4.5 Failures

- **PPL-R18** PayPal's answers SHALL move a connection's state by the rules of `003`: a `401` on the token
  request or on a read SHALL set `NEEDS_REATTACH` and SHALL NOT be retried, and only a new client ID and
  secret, checked, SHALL return it to `ACTIVE` (`SYN-R33`); a `403` `NOT_AUTHORIZED` SHALL set
  `NEEDS_ATTENTION` and SHALL NOT be retried in the run; a `429`, a `5xx` or a transport failure SHALL be
  retried as `SYN-R42` retries one; and an answer that cannot be read SHALL change nothing (`SYN-R43`). No
  PayPal answer SHALL set `PAYMENT_DUE`, which is SimpleFIN's alone.
- **PPL-R19** The sentence of a PayPal connection's state SHALL name PayPal and what the Owner can do:
  `NEEDS_REATTACH` *PayPal refuses the client ID and secret that Spendle holds. Paste a new client ID and
  secret on Edit.*; and a `403` *PayPal refuses Transaction search for this app. Turn on Transaction search
  for the app in the PayPal developer dashboard.* The other states keep the words of `SYN-R30`, with
  *PayPal* where they say *the bank*.

### 4.6 The activity file

- **PPL-R20** An Owner SHALL be able to import an activity file through any PayPal connection, by file or by
  sync, with **Import file**. The rows SHALL go to the account the connection's household-currency account
  is mapped to, and a connection with no mapped account SHALL refuse the file and say that its account is
  chosen on Edit first. An import SHALL be previewable and SHALL end with a report, as `ACC-R41` and
  `ACC-R47` say, and SHALL follow the limits and the all-or-nothing rule of `ACC-R44` and `ACC-R45`.
- **PPL-R21** The file SHALL be read by its header row, not by the position of a column, and no column
  mapping SHALL be asked for. The columns `Date`, `Name`, `Type`, `Status`, `Currency`, `Gross`, `Fee` and
  `Transaction ID` SHALL be required, and a file without one of them SHALL be refused whole, naming each one
  that is missing. `Subject` and `Transaction Event Code` SHALL be read when they are there.
- **PPL-R22** A row's date SHALL be its `Date` as written, read as `MM/DD/YYYY`, and a date that does not
  match SHALL reject its row with a reason (`ACC-R40`). `Gross` and `Fee` SHALL be read with a comma as the
  thousands separator and a point as the decimal mark (`ACC-R42`). A row SHALL be stored only when its
  `Status` is `Completed` or `Reversed`, and any other status SHALL be skipped and counted in the report as
  not completed.
- **PPL-R23** A file's rows SHALL be stored by the rules a sync stores PayPal's rows by: the source id from
  `Transaction ID` (`PPL-R13`), the payee and description from `Name`, `Subject` and `Type`, the fee row
  (`PPL-R14`), the funding flag when the file carries `Transaction Event Code` (`PPL-R15`), the currency
  (`PPL-R16`) and one row for one source id (`PPL-R17`). The rows SHALL carry origin `IMPORT` with the
  file's name and the importing member (`ACC-R48`). The import SHALL be recorded as a run of its connection
  (`SYN-R47`), and a successful one SHALL be the connection's last successful sync for a connection by file.

### 4.7 Testing this specification

PayPal is an outside system and cannot be reached in a test. The Plan names **one more fake**:
`backend/tests/support/paypal_fake/`, a local HTTPS server on the standard library, built as the SimpleFIN
fake is. It answers the token request, the transactions search with pages and pieces, and the balances
read, from fixture data, with a knob for each failure this specification names (`401`, `403`
`NOT_AUTHORIZED`, `429`, `5xx`, `RESULTSET_TOO_LARGE` for a range wider than a given number of days, a
malformed body, a delay and a dropped connection). It records every request it is sent, so a test proves
the pieces, the pages and the parameters from what the fake saw. Its address is a loopback one, so it is
reachable only while the test-only setting `PAYPAL_ALLOW_LOCAL_ADDRESSES` is on; with it off, `PPL-R03`'s
two addresses are the only ones allowed. The activity file is read from fixture files written for the
tests from the documented columns. A check against a real PayPal Business account and a real activity
file is a manual step at the end of the phase, not a test, and its findings are recorded in
`docs/research/paypal.md` section 4.


### 4.8 The scenarios

**Making a connection and its credential**

- **PPL-S01** *(R01, R02)* GIVEN an Owner and the fake, WHEN a client ID and secret the fake accepts are
  pasted with the name *Shop PayPal*, THEN exactly one token request is sent, a `PAYPAL` connection by sync
  named *Shop PayPal* is stored unchecked, and its first read lists its reported accounts.
- **PPL-S02** *(R02)* GIVEN the fake refuses the client ID and secret with `401`, WHEN they are pasted, THEN
  nothing is stored, no second request is sent, and the refusal says PayPal did not accept them.
- **PPL-S03** *(R01, SYN-R06)* GIVEN a household with 3 PayPal connections by sync and 2 by file, WHEN a
  sixth of either way is made, THEN it is refused, nothing is stored, and the refusal names PayPal and 5.
- **PPL-S04** *(R03)* GIVEN `PAYPAL_API_BASE` set to any address other than PayPal's two, WHEN Spendle
  starts, THEN it refuses to start and names the setting; and GIVEN the test-only setting off, WHEN a
  connection is checked, THEN no request is made to the fake's loopback address.
- **PPL-S05** *(R04, SPD-R29)* GIVEN an Owner, WHEN a PayPal connection by file is made and its account is
  mapped, THEN it reports one account in the household's currency, and the fake records no request at all.
- **PPL-S06** *(R05)* GIVEN a connection by sync whose run failed, WHEN its API answers, its log lines, its
  audit record and its run record are read, THEN none holds the client ID, the secret, the access token or an
  `Authorization` header.
- **PPL-S07** *(R06)* GIVEN two syncs of one connection inside the token's life, WHEN the fake's requests are
  read, THEN one token request was sent; and GIVEN the token's life has passed, WHEN a third sync runs, THEN
  a new token is asked for.
- **PPL-S08** *(R07)* GIVEN a connection by sync in `NEEDS_REATTACH`, WHEN a new client ID and secret the
  fake accepts are saved on Edit, THEN the connection is `ACTIVE` and its accounts keep their history; and
  GIVEN a connection by file, WHEN its Edit page is opened, THEN it offers no credential field.

**What a sync reads and stores**

- **PPL-S09** *(R08)* GIVEN a connection that has never synced, WHEN it syncs, THEN the fake records 3
  consecutive pieces of at most 31 days that cover the 90 days with no gap and no overlap, each with
  `page_size=500`, and every page of a piece of 3 pages is read.
- **PPL-S10** *(R09)* GIVEN balances in USD and EUR, WHEN a household in USD syncs, THEN one snapshot is
  written for the mapped USD account, and the EUR balance is reported as an account that cannot be mapped.
- **PPL-S11** *(R10)* GIVEN the fake fails the second page of the second piece, WHEN the sync runs, THEN no
  transaction and no snapshot is stored, and the run is recorded as failed.
- **PPL-S12** *(R11)* GIVEN the fake refuses a piece wider than 10 days as `RESULTSET_TOO_LARGE`, WHEN the
  sync runs, THEN each piece is cut until it is read and every row is stored once; and GIVEN it refuses
  pieces of one day as well, THEN the run fails with a sentence that names the day.
- **PPL-S13** *(R12)* GIVEN rows with the status `S`, `P`, `D` and `V`, WHEN they sync, THEN the `S` and `V`
  rows are stored, and the `P` and `D` rows are neither stored nor counted as rejected.
- **PPL-S14** *(R13)* GIVEN a row at 03:30 UTC on 6 November and a household in New York, WHEN it syncs,
  THEN its date is 5 November, its amount is in minor units, its payee is the other party's name, and its
  source id is its `transaction_id`.
- **PPL-S15** *(R14)* GIVEN a payment received of $100.00 with a fee of −$3.20, WHEN it syncs, THEN two rows
  are stored, +$100.00 and −$3.20 *PayPal fee*, with the source ids `ID` and `ID:fee`, and they add up to the
  net $96.80.
- **PPL-S16** *(R15)* GIVEN a purchase of −$42.00 and its card funding credit of +$42.00 (`T0700`), WHEN they
  sync, THEN the credit is stored left out of reports and the purchase is counted; and GIVEN a member clears
  the flag, WHEN the next sync reads the row again, THEN the flag stays clear.
- **PPL-S17** *(R16)* GIVEN a row in EUR in a household in USD, WHEN it syncs, THEN it is not stored, and the
  run counts 1 rejected and names EUR.
- **PPL-S18** *(R17, SYN-R38)* GIVEN a window synced once, WHEN the same window is synced again, THEN no row
  is added and every row is counted as a duplicate.

**Failures**

- **PPL-S19** *(R18)* GIVEN the fake answers a read with `401`, WHEN the sync runs, THEN the connection is
  `NEEDS_REATTACH` after exactly one attempt and no stored row has changed; and GIVEN it answers `403`
  `NOT_AUTHORIZED`, THEN the connection is `NEEDS_ATTENTION` after one attempt.
- **PPL-S20** *(R18)* GIVEN the fake answers `429` twice and then the page, WHEN the sync runs, THEN it
  succeeds after the retries; and GIVEN a body that cannot be read, THEN nothing changes but the recorded
  failure, and no PayPal answer sets `PAYMENT_DUE`.
- **PPL-S21** *(R19)* GIVEN a PayPal connection in each state a PayPal answer can leave, WHEN its View page is
  drawn, THEN each state's sentence names PayPal and what the Owner can do.

**The activity file**

- **PPL-S22** *(R20)* GIVEN a PayPal connection by file whose account is mapped, WHEN *Import file* takes a
  file, THEN the preview shows the first rows and the counts before anything is stored, and the import ends
  with a report; and GIVEN no account is mapped, THEN the file is refused and the refusal says to choose the
  account on Edit first.
- **PPL-S23** *(R21)* GIVEN a file with its columns in another order and with extra columns, WHEN it is
  imported, THEN it is read by its header without a mapping; and GIVEN a file without `Gross` and
  `Transaction ID`, THEN it is refused whole and both names are given.
- **PPL-S24** *(R22)* GIVEN rows dated `11/05/2026` and `2026-11-05`, amounts `1,234.50` and `-3.20`, and the
  statuses `Completed`, `Reversed` and `Pending`, WHEN the file is imported, THEN the first date is
  5 November, the second rejects its row with a reason, the amounts are 123450 and −320 minor units, and the
  pending row is counted as not completed.
- **PPL-S25** *(R23, R17)* GIVEN a file whose rows a sync of the same account already stored, WHEN the file is
  imported, THEN every row is a duplicate and nothing is added; and GIVEN a file imported first, WHEN a sync
  reads the same rows, THEN the sync adds nothing.

## 5. The connections, `specs/003-simplefin.md`

The file keeps its name and its code. Its title becomes *Connections, SimpleFIN and the sync*, its *Owns*
names the connections of every service and SimpleFIN's own claim, and its *Out of scope* reads "any write
access to a bank, a service that `SYN-R53`'s list does not name, institution webhooks, and pending
transactions". The requirements that change, in full:

- **SYN-R06** *(restated)* The second sentence reads: "The number for `SIMPLEFIN` SHALL be 5, and the
  number for `PAYPAL` SHALL be 5, counted over its connections of both ways (`PPL-R01`)."
- **SYN-R07** *(restated)* "A connection SHALL have: an id, the household id, a name, its service
  (`SYN-R53`), the way it reads (`SYN-R58`), its encrypted credential when it reads by sync, its state
  (section 3.5), the member who created it, a creation time, the time of the last successful sync, the time
  of the last attempt and its outcome (`SPD-R05`)."
- **SYN-R13** *(restated)* "After a disconnect, Spendle SHALL make no further request with that credential
  and SHALL take no further file through that connection, and the linked accounts SHALL keep their whole
  history and be marked as no longer syncing."
- **SYN-R21** *(restated)* The rule adds: "A connection that reads by file SHALL NOT be synced on the
  schedule or by hand."
- **SYN-R29** *(unchanged in its list)* The five states stay. A connection by file SHALL only be `ACTIVE` or
  `DISCONNECTED`, because nothing outside the household can fail it; an import that fails is the import's
  own refusal (`ACC-R45`) and leaves the state alone.
- **SYN-R30** *(restated)* "Each state SHALL have a plain-language meaning shown to the Owner, in the words
  of the connection's service (`PPL-R19` for PayPal)." The SimpleFIN sentences are the ones listed today.
- **SYN-R53** *(restated)* "… in this version the list SHALL be `SIMPLEFIN` and `PAYPAL`."
- **SYN-R54** *(restated)* The third act reads: "**Sync now** for a connection by sync, and **Import file**
  for a connection by file, which opens the file page of `PPL-R20`." The disconnected row's third act is
  drawn and not available, whichever it is. The *Last synced* cell of a connection by file names the date
  of its last import and the word *file*.
- **SYN-R55** *(restated)* "… The box SHALL hold the tiles **SimpleFIN Bridge** and **PayPal**. The PayPal
  page SHALL offer the two ways of `PPL-R01` side by side, each with its own form: a name, a client ID and a
  secret, and **Connect** for the way by sync, and a name and **Add** for the way by file. Either SHALL land
  on the new connection's Edit page."
- **SYN-R56** *(restated)* View SHALL offer **Import file** for any PayPal connection, and Sync now only for
  a connection by sync. Its runs SHALL name each import with its file's name.
- **SYN-R57** *(restated)* Edit SHALL offer **New client ID and secret** in place of the setup token for a
  PayPal connection by sync (`PPL-R07`), and neither for a connection by file.
- **SYN-R58** *(added)* "A connection SHALL record the **way it reads**, `SYNC` or `FILE`, set when it is
  made and never changed afterwards. Every connection the household held before this rule, and every
  `SIMPLEFIN` connection, SHALL read by `SYNC`. A connection by `FILE` SHALL hold no credential, and the
  rule that a removed connection holds no credential (`SYN-R12`) SHALL hold for both ways."

Two scenarios are added:

- **SYN-S57** *(R58, R07)* GIVEN connections stored before the way was recorded, WHEN they are read, THEN
  each one reads by `SYNC`; and GIVEN a connection by `FILE`, WHEN it is stored, THEN it holds no credential,
  and an attempt to store one with it is refused by the database.
- **SYN-S58** *(R54, R55, R21)* GIVEN a PayPal connection by sync and one by file, WHEN the connections
  screen is drawn, THEN the box holds the two tiles, the first row's third act is Sync now, the second
  row's is Import file and its Last synced names a file; and WHEN a sync is asked for the second, THEN it is
  refused and says that this connection reads files.

`SYN-S07`, `SYN-S52` and `SYN-S54` keep their words: each is about SimpleFIN, and still true.

## 6. The guide and the operations, `specs/012-getting-started.md` and `specs/009-operations.md`

- **GST-R01, step 3** *(restated)*: *Done when* reads "the connection has synced successfully once, or, for
  a connection by file, has imported a file once (`SYN-R21`, `PPL-R23`)". The step's title, *Run your first
  sync*, is kept, and the step opens the connection's View page.
- **GST-S15** *(R01)* GIVEN a household whose one connection is a PayPal connection by file that has
  imported a file, WHEN the guide is drawn, THEN step 3 reads **Done**.
- **OPS-R20** *(restated)*: "A backup SHALL contain every connection's credential — the SimpleFIN Access URL
  and the PayPal client ID and secret — only in its encrypted form (`SYN-R09`, `PPL-R05`), and SHALL NOT
  contain the encryption key." `OPS-S16` keeps its words and its test gains a PayPal connection.

## 7. `PLAN.md`

- **D4** *(restated)*: "SimpleFIN Bridge and PayPal, behind the provider port; manual entry, CSV and OFX
  import, and the PayPal activity file beside them." Its *Spec* column gains `PPL`.
- **D69** *(added)*: this amendment, the user's two answers of 2026-12-13, and the test-only fake of
  section 4.7.
- **Dependencies.** None. The client is built on `httpx`, which the SimpleFIN client already uses, and the
  fake on the standard library.


## 8. The choices this draft makes, each one the review may move

1. **A funding credit is left out of the figures as it arrives** (`PPL-R15`). The other way is to count it
   and let the member flag it, which counts every PayPal purchase made from a card as income until they do.
   The flag is a member's to clear, and a sync never sets it again.
2. **The fee is a row of its own** (`PPL-R14`), so a purchase keeps its gross amount and a seller's fees
   can be categorised. The other way is to store the net amount alone, which loses the fee.
3. **Only completed rows are stored** (`PPL-R12`). This is the rule SimpleFIN keeps (`SYN-R25`), and a
   pending PayPal payment arrives again as completed when it settles.
4. **Only the household's currency is stored** (`PPL-R16`), because the vision keeps one currency
   (`SPD-R07`). A PayPal account with a EUR balance shows that balance as an account that cannot be mapped.
5. **A connection that syncs also takes a file** (`PPL-R20`), which is how a Business account gets history
   older than the API's three years. The other way is to keep the two ways apart.
6. **The file is read by its header, with US dates and amounts** (`PPL-R21`, `PPL-R22`), because the
   household's currency is USD in every deployment so far and the reference documents the US format. A
   non-US file is refused row by row with the reason, not guessed.
7. **The sandbox is a setting, not a choice on the form** (`PPL-R03`). A household that tries the sandbox
   first sets `PAYPAL_API_BASE`; the form stays one form.
8. **The service mark is a drawn wallet**, as phase 21 drew it, and not PayPal's logo. If the review wants
   PayPal's own mark, say so, and it becomes an image with PayPal's brand rules beside it.

## 9. What the change touches, and the tests that move with it

- **The scenario pins** in `backend/tests/unit/test_scripts.py` move with the approved words, as
  `.clinerules` section 4 allows: the total 501 → 529, `SYN` 56 → 58, `GST` 14 → 15, and a new `PPL` 25,
  with `PPL` added to the set of codes the checker must see.
- **`SYN` tests whose expectations move:** the test of `SYN-R53` that reads the list of services, which now
  holds two; and the database check of `SYN-R12`, whose constraint is restated for a connection by file.
  Each is named in its slice's note with what it said before and what it says now.
- **Tests that do not move:** every SimpleFIN claim, sync, failure, redirect and redaction test; the
  import tests of `ACC-R39` to `ACC-R53`; and the paid-through tests of phase 22.
- **Settings:** `PAYPAL_API_BASE` and `PAYPAL_ALLOW_LOCAL_ADDRESSES` are declared in `.env.example` with
  their purpose, `docker-compose.yml` passes them on, and `backend/tests/unit/test_settings.py` gains their
  refusals.
- **The runbook** `docs/operations.md` gains a section on making a PayPal app, the two settings, and what the
  backup holds.

## 10. The slices this lands in, once approved

23.1 the amendment applied to the specs and the scenario pins moved; 23.2 the PayPal fake and the client
behind the provider port, with the pieces and the pages; 23.3 a connection's way, the `PAYPAL` service, the
migration and the credential check; 23.4 what a sync stores: status, date, amount, fee row, funding flag,
currency and duplicates; 23.5 the failures and the state sentences; 23.6 the activity file reader and Import
file; 23.7 the box, the PayPal page and the table's third act; 23.8 View and Edit for PayPal, and the guide's
step 3; 23.9 the settings, the runbook, and the whole gate. Each slice is a RED run of its own tests and
then the least code that passes them. The check against a real PayPal Business account and a real activity
file follows the gate and is recorded in `docs/research/paypal.md` section 4.

