# Child Specification 003: Connections, SimpleFIN and the sync

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `SYN`
- **Status:** draft for the user's approval, 2026-11-28.
- **Owns:** the connections of every service, SimpleFIN's own claim, the stored credential, how reported
  accounts are mapped to Spendle accounts, when a sync runs and what it fetches, how synced data is
  stored, what happens when a service fails, and the record of each run. *(Widened on 2026-12-13 by
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`, which gave the connections a
  second service and a way of reading, and again the same day by
  `docs/amendments/015-venmo-the-statement-file-and-the-wallet.md`, which gave them a third, and again on
  2026-12-15 by `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`, which gave them
  a fourth and added the rule that one account has one feed. The PayPal service itself is
  `specs/014-paypal.md`, the Venmo service is `specs/015-venmo.md`, and the Plaid service is
  `specs/016-plaid.md`.)*

---

## 1. Scope

This specification covers everything between the household and the services its connections name: making
a connection, keeping its credential safe, choosing which reported accounts to track, the scheduled and
manual sync, deduplication of what comes back, and the states a connection can be in. It does not cover
the accounts themselves, their balances as records, or the transactions' edit rules (002), categories
(004), or bills (005).

**Out of scope:** any write access to a bank, a service that `SYN-R53`'s list does not name, institution
webhooks (the protocol has none), and pending transactions (not fetched in this version).

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Access URL** — the credential SimpleFIN returns from a claim: an `https` address with Basic-Auth
  user and password embedded in it. It is the whole secret of a connection.
- **Setup token** — the Base64-encoded claim address a member obtains from the SimpleFIN Bridge and
  pastes into Spendle.
- **Sync window** — the inclusive start date and exclusive end date sent to SimpleFIN as
  `start-date` and `end-date`.

---

## 3. Requirements

### 3.1 Making a connection

- **SYN-R01** Only an `ACTIVE` Owner SHALL be able to create, edit or delete a connection. A `MEMBER`
  or a `VIEWER` SHALL be refused by role (`IDN-R11`).
- **SYN-R02** Spendle SHALL accept a pasted setup token that is Base64, SHALL decode it to a claim
  address, and SHALL accept only an address whose scheme is `https`. Anything else SHALL be refused
  with a reason and SHALL make no outbound request.
- **SYN-R03** Spendle SHALL refuse to call a claim address or an Access URL that resolves to a
  loopback, link-local, private or otherwise non-public address, so a crafted token cannot make the
  server reach a machine inside the household's network. The only exception SHALL be a setting that
  is off by default and that the tests use with the local fake server (section 4).
- **SYN-R04** Claiming SHALL be exactly one `POST` to the decoded claim address. The answer's body
  SHALL be read as the Access URL. A `403` answer SHALL be reported as "this token has already been
  used or is not valid", SHALL be worded as something that may mean a leaked token, and SHALL NOT be
  retried.
- **SYN-R05** Spendle SHALL NOT send any other request to the claim address, and SHALL NOT send the
  setup token anywhere else.
- **SYN-R06** *(restated 2026-12-13 and 2026-12-15)* A household SHALL hold at most a fixed number of live
  connections **of each service** (`SYN-R53`), and a new connection beyond its own service's number SHALL
  be refused without storing anything. The number for `SIMPLEFIN` SHALL be 5, the number for `PAYPAL`
  SHALL be 5, counted over its connections of both ways (`PPL-R01`), the number for `VENMO` SHALL be 5,
  counted over its connections, which are all of one way (`VNM-R01`), and the number for `PLAID` SHALL be
  **10**, the number of Items a Plaid Trial team holds (`PLD-R04`). A connection whose state is
  `DISCONNECTED` SHALL NOT count. The refusal SHALL name the service and its number.
- **SYN-R07** *(restated 2026-12-13)* A connection SHALL have: an id, the household id, a name, its
  service (`SYN-R53`), the way it reads (`SYN-R58`), its encrypted credential when it reads by sync, its
  state (section 3.5), the member who created it, a creation time, the time of the last successful sync,
  the time of the last attempt and its outcome (`SPD-R05`).
- **SYN-R08** Before the first sync, the Owner SHALL be able to add a connection and have it
  validated, meaning one successful call that proves the Access URL works, and SHALL be able to
  abandon it, which deletes the staged credential.

### 3.2 The stored credential

- **SYN-R09** The Access URL SHALL be stored encrypted with a key read from the environment, using an
  authenticated cipher, and SHALL be stored nowhere else (`SPD-R30`).
- **SYN-R10** The key SHALL come from the environment (`.env`), SHALL be declared in `.env.example`
  with a dummy value and its purpose, and Spendle SHALL refuse to start when it is missing, malformed
  or of the wrong length, naming the setting.
- **SYN-R11** No API response, log line, error message, exception trace or audit record SHALL contain
  the Access URL, its password, the setup token, or the `Authorization` header. Any of them SHALL be
  redacted wherever a URL is written (`SPD-R30`).
- **SYN-R12** Disconnecting SHALL delete the stored credential in the same transaction that marks the
  connection removed, and SHALL be recorded in the audit trail (`IDN-R51`, `SPD-R30`). *(restated
  2026-12-13: a connection by file holds no credential, and the rule that a removed connection holds none
  is stated for both ways in `SYN-R58`.)*
- **SYN-R13** *(restated 2026-12-13)* After a disconnect, Spendle SHALL make no further request with that
  credential and SHALL take no further file through that connection, and the linked accounts SHALL keep
  their whole history and be marked as no longer syncing.

### 3.3 Mapping reported accounts

- **SYN-R14** A call that succeeds SHALL return the connection's institutions and accounts. Spendle
  SHALL store the source account id, its name, its currency and its `conn_id` for each reported
  account.
- **SYN-R15** Only reported accounts the Owner has mapped SHALL be synced. An Owner SHALL map a
  reported account to a new linked account with a name, a type, a visibility and an owning member
  (002), or mark it ignored. For a service whose one reported account is the household's balance at that
  service, the account SHALL be typed `WALLET` and SHALL NOT be another, a mapping that names another type
  SHALL be refused naming that rule (`VNM-R02`, `PPL-R04`), and the form SHALL offer no other type for such
  an account. *(Restated on 2026-12-14 by
  `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md`.)*
- **SYN-R16** An ignored account SHALL NOT create or change a Spendle account, and SHALL be
  re-offerable later.
- **SYN-R17** A reported account whose currency is not the household's SHALL be refused at mapping
  time, naming the currency, and SHALL NOT be mapped (`SPD-R07`).
- **SYN-R18** A reported account that is mapped twice SHALL be refused: one reported account SHALL map
  to exactly one Spendle account.
- **SYN-R19** *(restated 2026-12-15)* A reported account that looks like an account another live
  connection already feeds SHALL be reported to the Owner as a twin on the mapping form, which names the
  other connection and its Owner, before the Owner chooses. *Looks like* SHALL be the same source account
  id for a service whose ids are the same across connections, and the same institution, the same last
  digits and the same type for `PLAID` (`PLD-R12`). A twin SHALL NOT be refused for being a twin. One
  account SHALL still have one feed (`SYN-R59`).
- **SYN-R20** An Owner SHALL be able to unmap a linked account, which stops it syncing and keeps its
  history (`SYN-R13`).

### 3.4 When a sync runs and what it fetches

- **SYN-R21** A sync SHALL run once a day for each active connection by sync, of every service that
  reads by sync, `PLAID` included, at the household's sync hour, which defaults to 06:00 in the
  household's time zone and is set by an Owner. A connection that reads by file SHALL NOT be synced on
  the schedule or by hand. *(restated 2026-12-13 and 2026-12-15.)*
- **SYN-R22** An Owner SHALL be able to start a sync by hand, at most once per hour per connection. A
  second attempt inside that hour SHALL be refused, and the refusal SHALL say when the next one is
  allowed.
- **SYN-R23** *(restated 2026-12-15)* The window of this rule SHALL be how SimpleFIN and PayPal are
  read. A sync SHALL ask for one window per connection: `start-date` at the start of the day 7 days
  before the date of the connection's last successful sync, so a transaction that posts late is still
  caught, and `end-date` at the start of today. A connection that has never synced SHALL ask for the last
  90 days. A service that reads by a cursor (`PLD-R09`) SHALL be read from the cursor its last successful
  run stored, and from none on its first run, with the 90 days asked for when the connection is made
  (`PLD-R06`).
- **SYN-R24** A sync SHALL fetch balances and transactions together, and SHALL record one balance
  snapshot per reported account it syncs.
- **SYN-R25** A sync SHALL NOT fetch pending transactions: it SHALL leave the `pending` parameter
  unset, because the version 1 data model has no pending state.
- **SYN-R26** A sync SHALL NOT run for a connection whose state is `NEEDS_REATTACH` or `PAYMENT_DUE`
  until the Owner has acted, and an attempted manual sync SHALL say why it is refused.
- **SYN-R27** A second sync for the same connection SHALL NOT run while one is in progress, and the
  second request SHALL be refused rather than queued.
- **SYN-R28** The daily sync SHALL NOT fail the household's other work: a failure SHALL be recorded
  against its connection only.

### 3.5 The states of a connection

- **SYN-R29** A connection's state SHALL be one of `ACTIVE`, `NEEDS_ATTENTION`, `PAYMENT_DUE`,
  `NEEDS_REATTACH` or `DISCONNECTED`. A connection that reads by file SHALL only be `ACTIVE` or
  `DISCONNECTED`, because nothing outside the household can fail it; an import that fails is the import's
  own refusal (`ACC-R45`) and leaves the state alone. *(restated 2026-12-13.)*
- **SYN-R30** *(restated 2026-12-13)* Each state SHALL have a plain-language meaning shown to the Owner,
  in the words of the connection's service (`PPL-R19` for PayPal): `ACTIVE` (syncing normally),
  `NEEDS_ATTENTION` (the last attempt failed; it will retry), `PAYMENT_DUE` (the SimpleFIN
  Bridge subscription has lapsed, which is a billing problem, not a bug), `NEEDS_REATTACH` (the
  credential was refused or revoked, so a new setup token is needed) and `DISCONNECTED` (the member
  removed it).
- **SYN-R31** The state SHALL be shown with text and not by color alone, and the screen SHALL name the
  last successful sync time (`SPD-R24`, `SPD-R34`).
- **SYN-R32** A `402` answer SHALL set `PAYMENT_DUE`, SHALL NOT be retried, and SHALL NOT delete or
  change any stored data. A later success SHALL return the connection to `ACTIVE`.
- **SYN-R33** A `403` answer SHALL set `NEEDS_REATTACH` and SHALL NOT be retried. Only a new setup
  token, claimed successfully, SHALL return the connection to `ACTIVE`.

### 3.6 How synced data is stored

- **SYN-R34** A synced transaction SHALL be keyed by its connection, its source account id and its
  transaction id, and SHALL carry origin `SYNC` with that transaction id as its source id
  (`SPD-R16`, `SPD-R17`).
- **SYN-R35** A transaction's date SHALL be its `posted` instant converted to the household's time
  zone and reduced to a calendar date (`SPD-R04`, `SPD-R06`).
- **SYN-R36** A transaction's amount SHALL be parsed from SimpleFIN's decimal string to minor units by
  the same rounding rule as a file import (`SPD-R02`, `ACC-R42`).
- **SYN-R37** A transaction's description SHALL be stored exactly as reported. When the source
  provides a payee, Spendle SHALL store it as the payee of a transaction that has none. Neither SHALL
  ever overwrite a value a member has set (`SPD-R18`, `ACC-R22`).
- **SYN-R38** A transaction whose key already exists SHALL NOT create a second row, and running the
  same window twice SHALL leave the data identical (`SPD-R17`, `SPD-R19`).
- **SYN-R39** A balance snapshot SHALL record the reported balance, the reported balance date and the
  time of the sync, and the current balance SHALL follow the ordering rule of `ACC-R14`.
- **SYN-R40** A sync SHALL NOT edit or delete a manual account, a manual transaction, a member's
  category, payee, note, splits or "leave out of reports" flag (`SPD-R18`).

### 3.7 Failures

- **SYN-R41** An entry in the answer's `errlist` for one connection SHALL NOT stop the sync of the
  other connections, and each affected connection SHALL be marked `NEEDS_ATTENTION` with that error's
  code and text recorded (`SPD-R27`).
- **SYN-R42** A transport failure or a `5xx` answer SHALL be retried 3 times with increasing waits
  within the same run, and after the last failure the connection SHALL be marked `NEEDS_ATTENTION`
  and every stored row SHALL be unchanged.
- **SYN-R43** A body that cannot be parsed, or that is missing the accounts list, SHALL change
  nothing: no transaction, no balance snapshot and no state beyond the recorded failure (`SPD-R27`).
- **SYN-R44** A failure SHALL NEVER delete a transaction, an account or a balance snapshot, and SHALL
  NEVER move a transaction's date, amount or description.
- **SYN-R45** A mapped account that the source stops reporting in a successful answer SHALL be marked
  as no longer reported by the source, SHALL keep all its history and its last balance, and SHALL be
  shown to the Owner rather than silently dropped (`SPD-R25`).
- **SYN-R46** The sync hour, the daily schedule and the manual limit SHALL be enforced by the server,
  not by the screen.

### 3.8 The record of each run

- **SYN-R47** Each run SHALL be recorded with its connection, its start and end time, its outcome
  (`SUCCEEDED` | `FAILED`), the counts of transactions added, updated and skipped as duplicates, the
  count of balance snapshots written, and the error text when it failed.
- **SYN-R48** An Owner SHALL be able to read the last 30 runs of a connection, and the household's
  members SHALL NOT (`IDN-R11`).
- **SYN-R49** A run record SHALL contain no credential (`SYN-R11`) and SHALL NOT store a full
  transaction description; its counts and error text SHALL be enough to explain what happened.

### 3.9 A redirected read, and what a failed call says

- **SYN-R50** A sync's read of the Access URL's account set (`SYN-R24`) SHALL follow at most one
  redirect, and SHALL follow it only when its target is an `https` address that itself passes
  `SYN-R03`. A target that rule refuses SHALL be refused with `SYN-R03`'s own refusal, before any
  request is made to it, and a second redirect SHALL NOT be followed. Claiming SHALL NOT follow a
  redirect: `SYN-R04` and `SYN-R05` are about the claim address, and a `3xx` from it is the refusal
  they make it.
- **SYN-R51** When a call fails at the transport (`SYN-R42`), the sentence the run is recorded with
  SHALL name the kind of failure — a deadline that passed, a connection that could not be made, a
  name that could not be resolved — and SHALL NOT be blank.
- **SYN-R52** Removing a connection that has never been validated SHALL ask before it is sent and SHALL
  name the connection (`SYN-R08`). A cancelled confirmation SHALL send nothing. *(Added on 2026-12-12 by
  `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

### 3.10 The services, the table, and one page for each connection

*(Added on 2026-12-12 by `docs/amendments/003-simplefin-connections-table-and-services.md`.)*

- **SYN-R53** A connection SHALL record the **service** it was made with, set when it is made and never
  changed afterwards. The services SHALL be a fixed list that a later specification extends; in this
  version the list SHALL be `SIMPLEFIN`, `PAYPAL`, `VENMO` and `PLAID` *(restated 2026-12-15)*. Every
  connection the household held before this rule SHALL be a `SIMPLEFIN` connection. The service SHALL be
  part of the facts every connection read answers with (`SYN-R07`).

- **SYN-R54** The connections screen SHALL list the household's connections in one table, one row each, in
  the order the connections read answers them. A row SHALL name the connection, its service, the member
  who added it as its **Owner**, its state in words (`SYN-R31`), and the time of its last successful sync
  (`SPD-R24`). A row SHALL offer exactly three acts, each an icon that carries its words (`SPD-R37`):
  **View**, **Edit** and the connection's own third act — **Sync now** for a connection by sync, and,
  for a connection by file, the word its own service's file has: **Import file** for PayPal and
  **Import statement** for Venmo, which opens the file page of `PPL-R20` *(restated 2026-12-13)*. Sync
  now SHALL be the same act `SYN-R22` names, refused by the server in its own words. A
  `DISCONNECTED` connection's third act SHALL be drawn and not available, and its words SHALL say that the
  connection is reconnected from Edit first (`SYN-R13`). The *Last synced* cell of a connection by file
  SHALL name the date of its last import and the word *file*. Above the table the
  screen SHALL keep the four totals it shows today: the connections that are active and inactive, the
  accounts synced, the sync hour and the last sync.

- **SYN-R55** Above the table the connections screen SHALL draw a box headed **Add connection**, which
  holds one tile for each service of `SYN-R53`: **SimpleFIN Bridge**, **Plaid**, **PayPal** and **Venmo
  statement** *(restated 2026-12-15)*. The Plaid tile SHALL open the Plaid page of `PLD-R01` to
  `PLD-R05`. A tile SHALL name its service in words beside its mark,
  SHALL say how many of that service's live connections the household holds against its number
  (`SYN-R06`), and SHALL open that service's own page. The SimpleFIN page SHALL hold the claim of
  `SYN-R02` to `SYN-R08`: an optional name, the setup token, and **Connect**; a claim that succeeds SHALL
  land on the new connection's Edit page, where its accounts are chosen. The PayPal page SHALL offer the
  two ways of `PPL-R01` side by side, each with its own form: a name, a client ID and a secret, and
  **Connect** for the way by sync, and a name and **Add** for the way by file. Either SHALL land on the
  new connection's Edit page. The Venmo page SHALL hold a name and **Add**, and SHALL land on the new
  connection's Edit page, where its account is chosen (`VNM-R01`). A refusal that names the token SHALL
  be drawn under the field (`IDN-S05`).
  When the service holds its number of connections, the page SHALL say so and SHALL NOT offer the form.

- **SYN-R56** Each connection SHALL have a **View** page, which SHALL show its name, service and state in
  words, its state's sentence (`SYN-R30`), when it was added and by whom, its last successful sync, its
  last attempt and its outcome (`SYN-R07`), what the source reported and the accounts the connection
  feeds, each a link to that account (`SYN-R14`, `SYN-R45`, `NAV-R17`), and its last 30 runs (`SYN-R47`,
  `SYN-R48`). View SHALL offer **Import file** for any PayPal connection and **Import statement** for any
  Venmo connection, and Sync now only for a connection by sync *(restated 2026-12-13)*. Its runs SHALL
  name each import with its file's name. View
  SHALL offer a `DISCONNECTED` connection the link *Read the accounts* to `/accounts` in place of Sync now
  (`NAV-R17`), and SHALL offer no act that removes anything.

- **SYN-R57** Each connection SHALL have an **Edit** page, which SHALL hold every act that changes the
  connection: its rename (`SYN-R07`), the choice of its accounts (`SYN-R15` to `SYN-R20`), a new setup
  token (`SYN-R33`) — read as **Reconnect** for a `DISCONNECTED` connection — the check of a connection
  never checked (`SYN-R08`), and, apart from the rest, **Disconnect** (`SYN-R12`) and, for a connection
  never checked, **Remove** (`SYN-R52`). Edit SHALL offer **New client ID and secret** in place of the
  setup token for a PayPal connection by sync (`PPL-R07`), neither for a connection by file, and
  **Reconnect with Plaid** in place of the setup token for a Plaid connection (`PLD-R08`). For every
  mapped account Edit SHALL offer **Move feed** (`SYN-R61`) *(restated 2026-12-13 and 2026-12-15)*.
  Each of the two acts that remove SHALL open the confirmation it
  opens today and SHALL send nothing itself (`SPD-R38`).

- **SYN-R58** *(added 2026-12-13)* A connection SHALL record the **way it reads**, `SYNC` or `FILE`, set
  when it is made and never changed afterwards. Every connection the household held before this rule, and
  every `SIMPLEFIN` connection, SHALL read by `SYNC`. A connection by `FILE` SHALL hold no credential, and
  the rule that a removed connection holds no credential (`SYN-R12`) SHALL hold for both ways.

### 3.11 One feed for one account, and moving a feed *(added 2026-12-15)*

- **SYN-R59** A Spendle account SHALL be fed by at most one reported account of one live connection. A
  mapping that would give a fed account a second feed SHALL be refused, naming the connection that feeds
  it, and the database SHALL hold the rule whatever a client sends.
- **SYN-R60** An Owner SHALL be able to map a reported account to an **existing** account: an active
  account of the household that no live connection feeds, in the household's currency, and of a type the
  service may feed (`SYN-R15`). The account's rows, splits, links, categories and tags SHALL be unchanged
  by the mapping.
- **SYN-R61** An Owner SHALL be able to **move** a mapped account's feed to a reported account of another
  live connection that is not mapped, in one act after a confirmation that names both connections. The old
  mapping SHALL end as `SYN-R20` ends one, the account and everything it holds SHALL be unchanged, and the
  act SHALL be recorded in the audit trail with both connections named (`IDN-R51`).
- **SYN-R62** A mapping made by `SYN-R60` or `SYN-R61` SHALL record a **switch-over date**: the newest
  posted date among the account's live rows, or none when it holds none. A sync of that mapping SHALL NOT
  store a row dated on or before the switch-over date, SHALL count each such row as *before the switch* in
  the run's record (`SYN-R47`), and SHALL change nothing else. The account's page SHALL name the date and
  the connection that fed it before.
- **SYN-R63** `GET /api/accounts/{account_id}/feed` SHALL answer, for any `ACTIVE` member who may read the
  account (`ACC-R11`), what feeds it, so that `SYN-R62`'s page can name it. An account the member may not
  read, and an account that does not exist, SHALL get the same `404`. The answer SHALL be `{"feed": null}`
  for an account that no live connection feeds, and otherwise `{"feed": {...}}` holding exactly:
  `connection_id`, `connection_name` and `service` of the connection that feeds it; `switch_over_date`, or
  none for a mapping that has no date; `switched_from`, which is `{connection_id, connection_name, service}`
  of the connection that fed it before, or none (a connection removed since SHALL still be named by the name
  it had); and `skipped_before_the_switch`, the sum of `before_the_switch` over the runs of the feeding
  connection. The answer SHALL hold no credential, no cursor, no Item id and no account number (`SYN-R11`).
  *(Added on 2026-12-16 by `docs/amendments/016-plaid-the-account-names-its-feed.md`.)*

---

## 4. Testing this specification

The bank is one outside system this specification depends on, and it cannot be reached in a test. The
Plan therefore names **two fakes**: `backend/tests/support/simplefin_fake/`, a local HTTP server built on
the standard library, behind the provider port, and used only by tests; and, for the PayPal service of
`specs/014-paypal.md`, `backend/tests/support/paypal_fake/`, built the same way *(added on 2026-12-13 by
`docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`)*. The SimpleFIN fake serves a claim
address that answers `POST /claim/:token` with an Access URL, an `/accounts` endpoint that answers a
fixture Account Set, and a knob for each failure this specification names (`402`, `403`, a partial
`errlist`, a malformed body, a delay, a dropped connection and a `307` redirect). It also proves the loopback refusal of
`SYN-R03`: the fake's address is a loopback one, so it is reachable only while the test-only
`SIMPLEFIN_ALLOW_LOCAL_ADDRESSES` setting is on, and `SYN-S04` shows the same address refused with it
off. A check against the real SimpleFIN Bridge is a manual step at the end of the phase, not a test.

---

## 5. Acceptance Scenarios

### 5.1 Making a connection

- **SYN-S01** *(R01)* GIVEN an active `MEMBER` and an active `VIEWER`, WHEN each attempts to create,
  change or delete a connection, THEN every attempt is refused by role and no connection exists.
- **SYN-S02** *(R02)* GIVEN a setup token that decodes to `http://bridge.example/claim/abc`, WHEN it
  is submitted, THEN it is refused with a reason and no outbound request is made.
- **SYN-S03** *(R02)* GIVEN a setup token that is not Base64, WHEN it is submitted, THEN it is refused
  with a reason and no outbound request is made.
- **SYN-S04** *(R03)* GIVEN the fake SimpleFIN server on a loopback address, WHEN its token is
  submitted with the local-address setting off, THEN it is refused naming the address rule and no
  request reaches the server; WHEN the setting is on, THEN the claim succeeds.
- **SYN-S05** *(R04)* GIVEN a valid setup token whose claim address answers `403`, WHEN it is
  submitted, THEN the message says the token has already been used or is not valid, mentions that it
  may mean a leaked token, and the claim is not retried.
- **SYN-S06** *(R01, R07, R08)* GIVEN an Owner, WHEN they submit a valid setup token, THEN a
  connection exists in state `ACTIVE`, the Access URL is stored encrypted, and one validation call
  proved it works.
- **SYN-S07** *(R06, corrected 2026-12-12)* GIVEN a household with 5 live SimpleFIN connections, WHEN an
  Owner submits a sixth SimpleFIN setup token, THEN it is refused naming SimpleFIN and its number, nothing
  is stored and no request reaches the bridge; and GIVEN one of the five is disconnected, WHEN the token
  is submitted again, THEN it is claimed.
- **SYN-S08** *(R08)* GIVEN a staged connection whose validation succeeded, WHEN the Owner abandons
  it, THEN the connection and the staged credential are gone and no request is made afterwards.
- **SYN-S09** *(R04)* GIVEN a valid setup token, WHEN it is submitted, THEN exactly one `POST` reaches
  the claim address and no other request is made to it.

### 5.2 The stored credential

- **SYN-S10** *(R09)* GIVEN a stored connection, WHEN the database is read directly, THEN the Access
  URL's password appears nowhere in plain text and the stored value does not equal the Access URL.
- **SYN-S11** *(R10)* GIVEN a missing, a short and a wrong-length key in the environment, WHEN
  Spendle starts, THEN each is refused with a message naming the setting; GIVEN a valid key, THEN it
  starts.
- **SYN-S12** *(R11)* GIVEN a sync that fails and one that succeeds, WHEN the log, the error body of
  every route, the audit trail and the run records are read, THEN none contains the Access URL, its
  password, the setup token or an `Authorization` header, and every URL written is redacted.
- **SYN-S13** *(R12)* GIVEN a connection with synced transactions, WHEN the Owner disconnects it,
  THEN the credential is gone in the same transaction, the audit trail holds one record, and the
  linked accounts keep every transaction and are marked as no longer syncing.

### 5.3 Mapping reported accounts

- **SYN-S14** *(R14, R15)* GIVEN the fake server reporting two accounts, WHEN the Owner maps one and
  ignores the other, THEN one linked account exists with the source account id and currency, and the
  ignored one created nothing.
- **SYN-S15** *(R15)* GIVEN a mapped account, WHEN the sync runs, THEN its reported transactions are
  stored; and WHEN the account was ignored, THEN nothing of it is stored.
- **SYN-S16** *(R17)* GIVEN the fake server reporting an account whose currency is `EUR`, WHEN the
  Owner attempts to map it, THEN it is refused naming the currency and no account is created.
- **SYN-S17** *(R18)* GIVEN a mapped reported account, WHEN the same reported account is mapped a
  second time, THEN it is refused and only one linkage exists.
- **SYN-S18** *(R19)* GIVEN two connections that both report the same source account id, WHEN the
  second is mapped, THEN the Owner is told it is a duplicate and only the first mapping syncs.
- **SYN-S19** *(R20)* GIVEN a synced linked account, WHEN the Owner unmaps it, THEN it stops syncing,
  keeps its history, and later syncs create no new row for it.



### 5.4 When a sync runs and what it fetches

- **SYN-S20** *(R21)* GIVEN an active connection and a household sync hour of 06:00, WHEN the day's
  scheduled work runs at 06:00 local time, THEN one sync starts for that connection.
- **SYN-S21** *(R22)* GIVEN a manual sync started at 09:00, WHEN another is requested at 09:30, THEN
  it is refused and the answer names 10:00 as the next allowed time; WHEN it is requested at 10:00,
  THEN it runs.
- **SYN-S22** *(R23)* GIVEN the fake server recording the query it receives, WHEN a connection syncs
  for the first time on 2026-11-28, THEN the request carries a `start-date` 90 days earlier and an
  `end-date` at the start of 2026-11-28.
- **SYN-S23** *(R23)* GIVEN a connection whose last successful sync was 2026-11-27, WHEN it syncs on
  2026-11-28, THEN the `start-date` is the start of 2026-11-20 and the `end-date` the start of
  2026-11-28.
- **SYN-S24** *(R24)* GIVEN the fake server reporting one account with a balance, WHEN the sync
  succeeds, THEN one balance snapshot is stored with the reported balance and balance date.
- **SYN-S25** *(R25)* GIVEN the fake server recording the query, WHEN a sync runs, THEN the request
  carries no `pending` parameter.
- **SYN-S26** *(R26)* GIVEN a connection in state `PAYMENT_DUE` and another in `NEEDS_REATTACH`, WHEN
  the scheduled run reaches each, THEN neither calls the server and the Owner can read why.
- **SYN-S27** *(R27)* GIVEN a sync in progress for a connection, WHEN a second sync is requested for
  it, THEN the second is refused and only one run is recorded.
- **SYN-S28** *(R28, R41)* GIVEN two connections where one fails and one succeeds, WHEN the daily run
  finishes, THEN the second stored its transactions and only the first was marked
  `NEEDS_ATTENTION`.

### 5.5 States and failures

- **SYN-S29** *(R32)* GIVEN an active connection, WHEN the server answers `402`, THEN the state is
  `PAYMENT_DUE`, no retry is made, every stored transaction is unchanged, and the screen explains it
  as a billing problem; WHEN a later sync succeeds, THEN the state is `ACTIVE` again.
- **SYN-S30** *(R33)* GIVEN an active connection, WHEN the server answers `403`, THEN the state is
  `NEEDS_REATTACH` and no retry is made; WHEN a new setup token is claimed, THEN the state is
  `ACTIVE`.
- **SYN-S31** *(R42)* GIVEN a server that drops the connection twice and then answers, WHEN the sync
  runs, THEN it succeeds after the retries and one run is recorded; GIVEN a server that always drops
  it, THEN after 3 retries the state is `NEEDS_ATTENTION` and no stored row changed.
- **SYN-S32** *(R41)* GIVEN an answer whose `errlist` names one connection and whose accounts list
  holds the other's data, WHEN the sync runs, THEN the other connection's transactions are stored and
  only the first is marked `NEEDS_ATTENTION` with the error's code and text.
- **SYN-S33** *(R43)* GIVEN the fake server answering a body that is not JSON and one with no
  accounts list, WHEN each sync runs, THEN nothing is stored or changed and the failure is recorded.
- **SYN-S34** *(R45)* GIVEN a mapped account with transactions and a later answer that omits it, WHEN
  the sync succeeds, THEN the account and its transactions are intact, its last balance is unchanged,
  and it is shown as no longer reported by the source.
- **SYN-S35** *(R31)* GIVEN a connection in each of the five states, WHEN the connection screen is
  read, THEN each state is named in words, the last successful sync time is shown, and the states are
  distinguishable without relying on color.


### 5.6 How synced data is stored

- **SYN-S36** *(R34, R38)* GIVEN the fake server's fixture with three transactions, WHEN the sync
  runs, THEN three transactions exist with origin `SYNC` and the reported ids as their source ids;
  WHEN the same window is fetched again, THEN the run reports three duplicates and three rows exist.
- **SYN-S37** *(R35)* GIVEN the household time zone `America/New_York` and a transaction the server
  reports with a `posted` instant of 03:00 UTC on 1 December, WHEN it is stored, THEN its date is 30
  November.
- **SYN-S38** *(R36)* GIVEN transactions reported as `"100.23"` and `"-4.005"`, WHEN they are stored,
  THEN their amounts are 10023 and -401 minor units; GIVEN one reported as `"0.00"`, THEN it is refused
  like any zero-amount transaction (`ACC-R26`) and counted as rejected in that run's record; GIVEN one
  whose amount is not a decimal number, THEN it is rejected and counted as failed.
- **SYN-S39** *(R37)* GIVEN a reported transaction with a description and a payee, WHEN it is stored,
  THEN the description is stored exactly as reported and the payee is stored; WHEN its description
  differs in a later answer, THEN the stored description still holds the first value.
- **SYN-S40** *(R40)* GIVEN a synced transaction whose category, payee and note a member has set, WHEN
  the next sync returns the same transaction, THEN all three values are unchanged.
- **SYN-S41** *(R39)* GIVEN a balance snapshot dated 2026-11-10 and a later sync reporting one dated
  2026-11-20, WHEN the current balance is read, THEN the 2026-11-20 value is returned with its own
  date and the sync time.
- **SYN-S42** *(R40, R44)* GIVEN a manual account with transactions and a linked account, WHEN a sync
  runs, THEN the manual account and its transactions are exactly as they were.

### 5.7 The record of each run

- **SYN-S43** *(R47)* GIVEN the fixture with five transactions, of which one duplicates an existing
  row and one carries an amount of zero, WHEN the sync runs, THEN three are stored, one is counted as
  a duplicate, one as rejected, and one run record names the connection, a start and end time,
  `SUCCEEDED`, those counts and the number of balance snapshots written.
- **SYN-S44** *(R47)* GIVEN a sync that ends in a transport failure, WHEN the run record is read, THEN
  its outcome is `FAILED` and its error text names the failure without a credential (`SYN-R11`).
- **SYN-S45** *(R48, R01)* GIVEN 31 runs of one connection, WHEN an Owner reads them, THEN 30 are
  returned; WHEN a `MEMBER` or a `VIEWER` asks, THEN each is refused by role.
- **SYN-S46** *(R49)* GIVEN a run that stored a transaction described "ACME STORE 12", WHEN the run
  record is read, THEN it holds no full description and no credential.

### 5.8 A redirected read, and what a failed call says

- **SYN-S47** *(R50)* GIVEN the fake server answering its account set with a `307` whose target is
  another address on the server that was called, WHEN a sync runs, THEN exactly two `GET`s reach the
  server — the first at the Access URL's `/accounts` and the second at the redirect's target — and the
  run succeeds with the transactions the target reported.
- **SYN-S48** *(R50, R03)* GIVEN a `307` whose target is a loopback address that is not the one the
  read called, WHEN a sync runs, THEN the target is refused by the address rule, no request reaches
  it, and the run is recorded as a failure whose sentence names the address rule.
- **SYN-S49** *(R51, R42)* GIVEN a bank that accepts the connection and never answers, WHEN the run
  fails after its retries, THEN the run's recorded sentence names the deadline that passed rather
  than being blank, and the connection is marked `NEEDS_ATTENTION`.

### 5.9 The act that removes asks first (`SYN-R52`, added 2026-12-12)

- **SYN-S50** *(R52, R08)* GIVEN a staged connection whose validation has not been asked for, WHEN
  *Remove* is pressed, THEN the connection is still staged and a confirmation names it; and WHEN the
  confirmation's own press is made, THEN the staged credential is gone and the connection with it.
  *(Added on 2026-12-12 by `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

### 5.10 The services, the table, and one page for each connection

*(Added on 2026-12-12 by `docs/amendments/003-simplefin-connections-table-and-services.md`.)*

- **SYN-S51** *(R53)* GIVEN connections stored before the service was recorded and one claimed after,
  WHEN the connections are read, THEN every one of them names the service `SIMPLEFIN`.
- **SYN-S52** *(R54)* GIVEN connections in each of the five states, made by two members, WHEN the
  connections screen is drawn, THEN one row per connection names it, its service, the member who added it,
  its state in words and its last successful sync; each row carries View, Edit and Sync now as icons whose
  accessible names and tooltips are their words; and the disconnected row's Sync now is not available and
  says why.
- **SYN-S53** *(R54, R22)* GIVEN an active connection, WHEN Sync now is pressed on its row, THEN one sync
  is asked for that connection; and WHEN the server refuses it, THEN the server's own sentence is shown.
- **SYN-S54** *(R55, R06)* GIVEN a household with 4 SimpleFIN connections, WHEN the screen is drawn, THEN
  the Add connection box holds one SimpleFIN tile that reads **4 of 5 in use** and opens the SimpleFIN
  page; and GIVEN 5, WHEN that page is opened, THEN it says all 5 are in use and offers no form.
- **SYN-S55** *(R56)* GIVEN a connection with runs, WHEN its View page is opened, THEN it shows the state's
  sentence, when it was added and by whom, the last sync, the last attempt, what was reported, the
  accounts it feeds and its runs newest first, and offers no act that removes.
- **SYN-S56** *(R57, R52, R12)* GIVEN a connection, WHEN its Edit page is opened, THEN it offers the
  rename, the choice of accounts, a new setup token and Disconnect; GIVEN a connection never checked, THEN
  it also offers the check and Remove; and WHEN Disconnect or Remove is pressed, THEN nothing is sent until
  the confirmation's own press is made.
- **SYN-S57** *(R58, R07)* GIVEN connections stored before the way was recorded, WHEN they are read, THEN
  each one reads by `SYNC`; and GIVEN a connection by `FILE`, WHEN it is stored, THEN it holds no
  credential, and an attempt to store one with it is refused by the database. *(Added on 2026-12-13 by
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`.)*
- **SYN-S58** *(R54, R55, R21)* GIVEN a PayPal connection by sync and one by file, WHEN the connections
  screen is drawn, THEN the box holds the two tiles, the first row's third act is Sync now, the second
  row's is Import file and its Last synced names a file; and WHEN a sync is asked for the second, THEN it is
  refused and says that this connection reads files. *(Added on 2026-12-13 by
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`.)*


### 5.11 One feed for one account, and moving a feed (`SYN-R59` to `SYN-R63`, added 2026-12-15 and 2026-12-16)

- **SYN-S59** *(R59)* GIVEN an account that a SimpleFIN connection feeds, WHEN a Plaid reported account is
  mapped onto it, THEN the mapping is refused naming the SimpleFIN connection and nothing changes; and WHEN
  the same is sent straight to the database, THEN the unique index refuses it. *(Added on 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`.)*
- **SYN-S60** *(R60, R62)* GIVEN an account with no feed that holds rows up to 2026-11-30, WHEN a Plaid
  reported account is mapped onto it, THEN the account keeps every row, split, link, category and tag, and
  the mapping's switch-over date is 2026-11-30. *(Added on 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`.)*
- **SYN-S61** *(R61)* GIVEN *Joint Checking* fed by a SimpleFIN connection, WHEN its feed is moved to a Plaid
  reported account and the confirmation is pressed, THEN the account is fed by Plaid alone, the SimpleFIN
  mapping is ended, nothing the account held has changed, and the audit trail holds one record naming both
  connections; and WHEN the confirmation is cancelled, THEN nothing is sent. *(Added on 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`.)*
- **SYN-S62** *(R62)* GIVEN a moved feed with a switch-over date of 2026-11-30, WHEN the first Plaid sync
  reports rows dated 2026-11-29, 2026-11-30 and 2026-12-01, THEN only the 2026-12-01 row is stored, the run
  counts two *before the switch*, and running it again stores nothing new. *(Added on 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`.)*
- **SYN-S63** *(R19)* GIVEN two Plaid connections of two Owners that both report an account at one bank
  ending in `4821` of type checking, and the first is mapped, WHEN the second's mapping form is read, THEN it
  names the twin, the first connection and its Owner, and still offers to map, to ignore, and to move the
  feed. *(Added on 2026-12-15 by `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`.)*
- **SYN-S64** *(R13, R60)* GIVEN a disconnected SimpleFIN connection whose account kept its history, WHEN a
  Plaid reported account's mapping form is read, THEN that account is offered as an existing account. *(Added
  on 2026-12-15 by `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`.)*
- **SYN-S65** *(R62, R63)* GIVEN *Joint Checking* moved from a SimpleFIN connection to a Plaid connection
  with a switch-over date of 2026-11-30 and a first sync that counted 31 rows *before the switch*, WHEN a
  `MEMBER` who may read the account reads its feed, THEN the answer names the Plaid connection, the SimpleFIN
  connection that read it before, the date and 31; and WHEN the account is private and the member may not
  read it, THEN the answer is the `404` of an account that is not there; and GIVEN an account that nothing
  feeds, THEN the answer is `{"feed": null}`. *(Added on 2026-12-16 by
  `docs/amendments/016-plaid-the-account-names-its-feed.md`.)*
