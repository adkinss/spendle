# Child Specification 016: Plaid — the household's keys, Link, and a sync by cursor

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.
>
> **Status:** approved by the user on 2026-12-15, applied from
> `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md` in slice 27.1 of `PLAN.md`.

- **Code:** `PLD`
- **Owns:** the Plaid service: the household's Plaid keys, Link and the access token, the one address,
  how a sync reads Plaid with its cursor, how a Plaid row and balance are stored, and what Plaid's errors
  do to a connection.

---

## 1. Scope

Plaid is a fourth service beside SimpleFIN, PayPal and Venmo (`SYN-R53`). This specification covers the
Plaid service alone. Everything a connection shares with the others — the Owner-only acts, the mapping,
one feed for one account and moving a feed (`SYN-R59` to `SYN-R62`), the schedule, the states, the record
of each run, the connections table and its pages — stays in `003`, and this file names the `SYN` rule it
relies on. The facts behind each rule are `docs/research/plaid.md`.

**Out of scope:** pending rows, investment accounts, webhooks, `/transactions/refresh`,
`/accounts/balance/get`, `/transactions/get`, any write to a bank, and a Plaid team per member.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Five more are used here:

- **Plaid keys** — the client ID and the secret of the household's Plaid team.
- **Item** — one sign-in at one bank through Plaid. One Plaid connection is one Item.
- **Access token** — the secret Plaid gives for one Item, the whole credential of a Plaid connection.
- **Link** — Plaid's own page, run in the member's browser, where the member signs in at the bank.
- **Cursor** — the marker `/transactions/sync` returns, which says what a read has already seen.

---

## 3. Requirements

### 3.1 The household's keys, and the one address

- **PLD-R01** An `ACTIVE` Owner SHALL enter the household's Plaid keys on the Plaid page (`SYN-R01`).
  Spendle SHALL check them with exactly one call to Plaid and SHALL store nothing when Plaid refuses them,
  and the refusal SHALL say in words that Plaid did not accept the client ID and secret. The household
  SHALL hold at most one set of keys. An Owner SHALL be able to replace them, checked the same way, and
  no connection SHALL change when they are replaced.
- **PLD-R02** *(restated 2026-12-15)* The keys and every access token SHALL be stored encrypted by the
  rule and the key of `SYN-R09` and `SYN-R10`. No API response, log line, error message, exception trace,
  audit record or run record SHALL contain the secret, an access token, a public token or the whole client
  ID (`SYN-R11`, `SPD-R30`). **One exception:** the one answer of *Connect a bank* and of *Reconnect with
  Plaid* (`PLD-R05`, `PLD-R08`) SHALL carry the link token that it was asked for, to the `ACTIVE` Owner who
  asked for it, and to nobody else. A link token SHALL NOT be stored, logged, audited or put in any other
  answer.
- **PLD-R03** Spendle SHALL call Plaid at exactly one base address, chosen by the setting `PLAID_ENV`,
  whose allowed values SHALL be `production` (the default, `https://production.plaid.com`) and `sandbox`
  (`https://sandbox.plaid.com`). Spendle SHALL refuse to start with any other value, naming the setting.
  Nothing a member enters SHALL change the address. The one exception SHALL be a setting that is off by
  default and that the tests use with the local fake server (section 4).
- **PLD-R04** A Plaid connection SHALL NOT be made while the household holds no keys, and the Plaid page
  SHALL say that the keys are entered first. The household's number of Plaid connections SHALL be 10
  (`SYN-R06`).
- **PLD-R21** *(added 2026-12-15)* The Plaid page SHALL show what Spendle holds about the household's keys,
  and nothing more: whether keys are held, the last four characters of the client ID, when they were last
  checked, and which Owner checked them. The secret and the rest of the client ID SHALL NOT be shown or
  sent. A household that holds no keys SHALL be told so by the same answer.

### 3.2 Making a connection: Link

- **PLD-R05** *Connect a bank* SHALL ask the server for a link token, and only then SHALL the page load
  Plaid Link from `https://cdn.plaid.com/link/v2/stable/link-initialize.js`. No other page SHALL load it.
  Spendle's Content Security Policy SHALL allow that script, Link's frame at `https://cdn.plaid.com`, and
  the API host of `PLAID_ENV`, and nothing else from outside (`OPS-R39`, `SPD-R29`).
- **PLD-R06** The link token SHALL ask for the product `transactions`, 90 days of history, the country
  `US`, the household's own id as the user's id, and the client name `Spendle`. It SHALL carry a redirect
  URI only when the optional setting `PLAID_REDIRECT_URI` is set. Spendle SHALL refuse to start when that
  setting is an address that is not `https` while `PLAID_ENV` is `production`.
- **PLD-R07** When Link succeeds, the server SHALL exchange its public token for an access token in one
  call, and SHALL store the connection in the same transaction: service `PLAID`, way `SYNC`, the Item's
  id, the institution's name as the connection's default name, the acting Owner as its Owner, and no
  cursor. A public token that Plaid refuses SHALL store nothing. A Link that the member closes SHALL send
  nothing. The connection's first read SHALL list its reported accounts (`SYN-R14`).
- **PLD-R08** *Reconnect with Plaid* on Edit SHALL open Link in update mode for the connection's own Item.
  A success SHALL return the connection to `ACTIVE` (`SYN-R33`) and SHALL keep its access token, its
  cursor, its accounts and their history.

### 3.3 What a sync asks Plaid for

- **PLD-R09** A sync SHALL read `/transactions/sync` from the connection's stored cursor, or from none on
  its first run, page by page until an answer says that `has_more` is false. It SHALL store nothing until
  the last page is read. It SHALL then store the rows, the balances and the new cursor in one transaction
  (`SPD-R26`). A failed run SHALL leave the stored cursor as it was.
- **PLD-R10** An answer of `TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION` SHALL discard every page the run
  holds, and the read SHALL start again from the cursor the run began with, at most 3 times in one run. A
  fourth such answer SHALL fail the run with a sentence that says that the bank's data kept changing.
- **PLD-R11** A sync SHALL read `/accounts/get` once per run and SHALL record one balance snapshot per
  mapped account from it (`SYN-R24`, `SYN-R39`). It SHALL call neither `/transactions/refresh` nor
  `/accounts/balance/get`.
- **PLD-R12** A reported account SHALL be stored with its `account_id` as its source account id, its name,
  its currency, and its institution, `mask`, type and subtype, which `SYN-R19`'s twin rule reads. An
  account whose type is `investment` SHALL be reported and SHALL NOT be mappable, and the form SHALL say
  why.

### 3.4 What a sync stores

- **PLD-R13** A row of `added` SHALL be stored only when `pending` is false (`SYN-R25`). A pending row SHALL
  NOT be stored and SHALL NOT be counted as rejected, and a `removed` entry that names a row Spendle never
  stored SHALL change nothing and SHALL count nothing.
- **PLD-R14** A row's source id SHALL be its `transaction_id`, and its date SHALL be its `date` as written,
  a calendar date with no time-zone conversion. Its amount SHALL be the **negation** of Plaid's `amount`,
  parsed to minor units by the rule of `SYN-R36`, so money out is negative (`SPD-R03`). Its description
  SHALL be `name` as reported, and its payee SHALL be `merchant_name` when there is one (`SYN-R37`).
- **PLD-R15** A row whose currency is not the household's, or that carries only an
  `unofficial_currency_code`, SHALL NOT be stored, and the run SHALL count it as rejected with the currency
  named (`SPD-R07`, `SYN-R47`). An account in another currency SHALL NOT be mappable (`SYN-R17`).
- **PLD-R16** A `modified` or `removed` entry that names a row Spendle holds SHALL NOT change or delete it
  (`SYN-R40`, `SYN-R44`). The run SHALL count each one, as *changed at the bank* or *withdrawn at the
  bank*, and the row's page SHALL say that the bank changed it or withdrew it after Spendle stored it.
- **PLD-R17** A balance SHALL be `balances.current`, stored with the sign `ACC-R02` gives the account's
  type: a negative balance for a `CREDIT_CARD` or a `LOAN` is money owed (`SPD-R03`).


### 3.5 Failures, the states and Disconnect

- **PLD-R18** Plaid's answers SHALL move a connection's state by its `error_code` alone, by the rules of
  `003`:
  - `ITEM_LOGIN_REQUIRED`, `ACCESS_NOT_GRANTED`, `ITEM_NOT_FOUND` and `INVALID_ACCESS_TOKEN` SHALL set
    `NEEDS_REATTACH` and SHALL NOT be retried. Only *Reconnect with Plaid* (`PLD-R08`) SHALL return the
    connection to `ACTIVE` (`SYN-R33`).
  - `INVALID_API_KEYS` SHALL set `NEEDS_ATTENTION` on **every** Plaid connection of the household and SHALL
    NOT be retried. Keys that `PLD-R01` accepts SHALL let the next run proceed.
  - `PRODUCT_NOT_READY` SHALL NOT be a failure. The run SHALL succeed with nothing stored, and the cursor
    SHALL stay as it was.
  - `TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED` SHALL set `NEEDS_ATTENTION` and SHALL NOT be retried.
  - `RATE_LIMIT_EXCEEDED`, `INSTITUTION_DOWN`, `INSTITUTION_NOT_RESPONDING`, a `5xx` answer and a transport
    failure SHALL be retried as `SYN-R42` retries one.
  - An answer that cannot be read SHALL change nothing (`SYN-R43`).
  - No Plaid answer SHALL set `PAYMENT_DUE`, which is SimpleFIN's alone.
- **PLD-R19** The sentence of a Plaid connection's state SHALL name Plaid and the bank, and what the Owner
  can do:
  - `NEEDS_REATTACH`: *Your bank needs you to sign in again. Press Reconnect with Plaid on Edit.*
  - `NEEDS_ATTENTION` after `INVALID_API_KEYS`: *Plaid refuses the client ID and secret that Spendle holds.
    Enter the keys again on the Plaid page.*
  - `NEEDS_ATTENTION` after `TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED`: *This bank has too much history for
    Plaid to send. Spendle cannot read this connection.*

  The other states SHALL keep the words of `SYN-R30`, with *Plaid* where they say *the bank*.
- **PLD-R20** *Disconnect* (`SYN-R12`) SHALL call `/item/remove` for the connection's Item before it
  deletes the access token. A failed `/item/remove` SHALL NOT stop the disconnect, and the page SHALL say
  that the Item can still show in Plaid's Dashboard. Removing a connection that was never checked
  (`SYN-R52`) SHALL do the same.

---

## 4. Testing this specification

Plaid is an outside system and cannot be reached in a test. The Plan names **one more fake**:
`backend/tests/support/plaid_fake/`, a local HTTPS server on the standard library, built as the SimpleFIN
and PayPal fakes are. It answers `/link/token/create`, `/item/public_token/exchange`,
`/transactions/sync` with pages and cursors, `/accounts/get`, `/item/remove` and the keys check, from
fixture data. It has a knob for each failure this specification names, including
`TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION` on a chosen page, a malformed body, a delay and a dropped
connection, and it records every request it is sent. Its address is a loopback one, so it is reachable only
while the test-only setting `PLAID_ALLOW_LOCAL_ADDRESSES` is on. With that setting off, `PLD-R03`'s two
addresses are the only ones allowed.

Link itself runs in Plaid's frame and cannot run in `vitest`. The screen tests give the page a stand-in
`Plaid.create` that answers success, exit or error, and prove what the page sends. The CSP is proved by
`backend/tests/unit/test_headers.py`, which holds nginx and the API in step. The manual check against the
household's own Trial team is section 7 of `docs/research/plaid.md`, at the end of the phase.

---

## 5. Acceptance Scenarios

### 5.1 The keys and the address

- **PLD-S01** *(R01)* GIVEN an Owner and the fake, WHEN keys that the fake accepts are entered, THEN exactly
  one request reaches the fake and the keys are stored; GIVEN keys that the fake refuses, THEN nothing is
  stored, and the refusal says Plaid did not accept the client ID and secret; and GIVEN a `MEMBER`, THEN
  the act is refused by role.
- **PLD-S02** *(R01)* GIVEN stored keys and two Plaid connections, WHEN an Owner replaces the keys with keys
  the fake accepts, THEN both connections keep their state, their token and their cursor.
- **PLD-S03** *(R02, restated 2026-12-15)* GIVEN a connection whose sync failed and one whose sync
  succeeded, and a link token that was asked for, WHEN the database, the log lines, every route's answers,
  the audit trail and the run records are read, THEN none holds the secret, an access token, a public token
  or the whole client ID in plain text; and the link token is in no place except the one answer that
  returned it.
- **PLD-S04** *(R03)* GIVEN `PLAID_ENV` set to `development`, WHEN Spendle starts, THEN it refuses to start
  and names `PLAID_ENV`; and GIVEN the test-only setting off, WHEN a sync runs, THEN no request reaches
  the fake's loopback address.
- **PLD-S05** *(R04, SYN-R06)* GIVEN a household with no keys, WHEN *Connect a bank* is asked for, THEN it
  is refused and says the keys are entered first; and GIVEN 10 live Plaid connections, WHEN an eleventh
  is made, THEN it is refused naming Plaid and 10, and one disconnected frees a place.

### 5.2 Link

- **PLD-S06** *(R05)* GIVEN the Plaid page, WHEN it is drawn, THEN it has not loaded Link's script; and WHEN
  *Connect a bank* is pressed, THEN one link token is asked for and then the script is loaded. And GIVEN
  any response of the web server or the API, THEN its CSP allows `cdn.plaid.com` and the API host of
  `PLAID_ENV`, and no other outside source.
- **PLD-S07** *(R06)* GIVEN the fake recording what it is sent, WHEN a link token is made, THEN it asks for
  `transactions`, 90 days, `US`, the household's id and `Spendle`, and carries no redirect URI; and GIVEN
  `PLAID_ENV=production` with `PLAID_REDIRECT_URI=http://localhost:8080/`, WHEN Spendle starts, THEN it
  refuses and names `PLAID_REDIRECT_URI`.
- **PLD-S08** *(R07)* GIVEN a public token that the fake accepts for *First Platypus Bank*, WHEN it is
  sent, THEN one `PLAID` connection by sync named *First Platypus Bank* exists, owned by the acting Owner,
  holding an encrypted token and no cursor, and its reported accounts are listed. GIVEN a public token that
  the fake refuses, THEN nothing is stored.
- **PLD-S09** *(R07)* GIVEN the Plaid page with a stand-in Link, WHEN the member closes Link, THEN no request
  is sent after the link token, and the page says nothing was connected.
- **PLD-S10** *(R08)* GIVEN a connection in `NEEDS_REATTACH` with synced rows and a stored cursor, WHEN
  *Reconnect with Plaid* succeeds, THEN the connection is `ACTIVE`, and its token, its cursor and its rows
  are unchanged.

### 5.3 What a sync reads

- **PLD-S11** *(R09)* GIVEN the fake answering three pages, WHEN a sync runs, THEN three requests reach
  it, the first with no cursor and each later one with the cursor the page before returned, and the last
  cursor is stored; and WHEN the next sync runs, THEN its first request carries that cursor.
- **PLD-S12** *(R09)* GIVEN the fake failing the third of three pages, WHEN the sync runs, THEN no row, no
  snapshot and no cursor is stored, and the run is recorded as failed.
- **PLD-S13** *(R10)* GIVEN the fake answering the mutation error on page two once, WHEN the sync runs, THEN
  the read starts again from the run's first cursor and succeeds, and every row is stored once; and GIVEN
  it answers the error four times, THEN the run fails with the sentence about the bank's data.
- **PLD-S14** *(R11)* GIVEN two mapped accounts, WHEN a sync runs, THEN `/accounts/get` is asked once, two
  snapshots are written, and no request reaches `/transactions/refresh` or `/accounts/balance/get`.
- **PLD-S15** *(R12)* GIVEN the fake reporting a checking account ending in `4821` and an investment
  account, WHEN the reported accounts are read, THEN the first carries its institution, `4821`, its type
  and subtype, and the second cannot be mapped and says why.

### 5.4 What a sync stores

- **PLD-S16** *(R13)* GIVEN a page with a posted row, a pending row, and a `removed` entry for a pending
  row, WHEN it syncs, THEN only the posted row is stored, and nothing is counted as rejected.
- **PLD-S17** *(R14)* GIVEN a posted row with `amount` `12.34`, `date` `2026-11-05`, `name`
  `SQ *COFFEE CO 1234` and `merchant_name` `Coffee Co`, WHEN it syncs, THEN it is stored at −1234 minor
  units on 5 November, with that description, the payee *Coffee Co* and its `transaction_id` as source id;
  and GIVEN `amount` `-500.00`, THEN it is stored at +50000.
- **PLD-S18** *(R14, SYN-R38)* GIVEN a window synced once, WHEN the fake answers the same rows again from
  an older cursor, THEN no row is added and each is counted as a duplicate.
- **PLD-S19** *(R15)* GIVEN a row in `CAD` and one with only an `unofficial_currency_code` in a household in
  USD, WHEN they sync, THEN neither is stored, and the run counts 2 rejected and names each currency.
- **PLD-S20** *(R16)* GIVEN a stored row whose category, payee and note a member set, WHEN a later page
  names it in `modified` with a new amount and then in `removed`, THEN the row and the member's values are
  unchanged, the run counts one changed and one withdrawn, and the row's page says the bank withdrew it.
- **PLD-S21** *(R17)* GIVEN a credit card account with `current` `250.00`, WHEN it syncs, THEN its snapshot
  is −25000 minor units, money owed; and GIVEN a checking account with `current` `1000.00`, THEN +100000.

### 5.5 Failures, states and Disconnect

- **PLD-S22** *(R18)* GIVEN the fake answering `ITEM_LOGIN_REQUIRED`, WHEN the sync runs, THEN the
  connection is `NEEDS_REATTACH` after exactly one request and no stored row changed. GIVEN
  `INVALID_API_KEYS`, THEN every Plaid connection is `NEEDS_ATTENTION`. GIVEN `PRODUCT_NOT_READY`, THEN the
  run succeeds with nothing stored. GIVEN `INSTITUTION_DOWN` twice and then the page, THEN it succeeds
  after the retries. And no answer sets `PAYMENT_DUE`.
- **PLD-S23** *(R19)* GIVEN a Plaid connection in each state that a Plaid answer can leave, WHEN its View
  page is drawn, THEN each state's sentence names what the Owner can do in the words of `PLD-R19`.
- **PLD-S24** *(R20)* GIVEN a connection with an Item, WHEN it is disconnected and the confirmation is
  pressed, THEN `/item/remove` reaches the fake once before the token is deleted; and GIVEN the fake fails
  `/item/remove`, THEN the connection is still disconnected, its token is gone, and the page says that the
  Item can still show in Plaid's Dashboard.
- **PLD-S25** *(R21, added 2026-12-15)* GIVEN an Owner who entered keys that the fake accepts, WHEN the
  Plaid page reads the keys' facts, THEN it is told that keys are held, the last four characters of the
  client ID, the time of the check and the name of the Owner who checked; and the answer holds neither the
  secret nor the whole client ID. GIVEN a household with no keys, THEN the answer says that none are held
  and holds nothing else. GIVEN a `MEMBER` or a `VIEWER`, THEN the read is refused by role.


