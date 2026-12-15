# Plaid, a fourth service, and one feed for one account

**Drafted on 2026-12-15, awaiting the user's approval.** Adds `specs/016-plaid.md` (code `PLD`). Restates
`SPD-R29`, `SPD-R30` and the vision's child-spec table; `SYN-R06`, `SYN-R19`, `SYN-R21`, `SYN-R23`,
`SYN-R53`, `SYN-R55`, `SYN-R57`; `OPS-R20` and `OPS-R39`; and `GST-R01` step 1's words. Adds `SYN-R59` to
`SYN-R62` and `SYN-S59` to `SYN-S64` (one feed for one account, and moving a feed), which hold for every
service. Restates `PLAN.md`'s D4 and takes Plaid off its *Deliberately not added* list. This is phase 27 of
`PLAN.md` (D73). The research is `docs/research/plaid.md`.

---

## 1. The request, and the answers behind it

The user's words of 2026-12-15: *"SimpleFEN doesn't have the coverage that I want. I want to add Plaid
support now. It should provide parity with what SimpleFEN does, including pulling in transactions through
regular syncs and allowing me to link transfers between accounts."* With three questions: whether both
services can be set up at once, whether the same transaction synced by both at different times is found as
a duplicate, and whether Plaid is free.

**What the code does today, read on 2026-12-15, is the reason for section 3.** `MapReportedAccount`
(`spendle/sync/application/mapping.py`) always calls `repositories.linked.add(...)`, so every mapping makes
a **new** account. The two unique indexes of `transactions` are `(account_id, source_id)` and
`(account_id, fingerprint)`, and the fingerprint hashes the account id in (`fingerprint_of`). So a checking
account synced by SimpleFIN and by Plaid would be **two accounts**, the two services' ids differ, and no
rule would see one purchase twice. The transfer finder would not see it either, because a duplicate has
the same amount and a transfer has opposite ones (`ACC-R30`). Every such row would count twice.

**The user's answers of 2026-12-15:**

1. **Overlap:** *one feed per account, with a switch-over* (option A of the planning answer).
2. **HTTPS:** its own phase (D72, `docs/amendments/009-operations-https-by-default.md`). Plaid does not
   wait for it, because a desktop browser needs no redirect URI (`docs/research/plaid.md` section 5).
3. **Who links banks:** *"Need to support multiple members within the household having Plaid accounts
   ... We have shared bank accounts (which I can choose which Plaid account to use for syncing) and we
   have bank accounts that only one of us can access ... Store the credentials within the app in the same
   way that SimpleFEN does it."* On the follow-up: **one set of Plaid keys for the household, entered in
   the app by an Owner and stored encrypted; both spouses are Owners and each links their own banks; no
   role change.**
4. **The number:** *"Make Plaid use 10 connections."* That is the Trial plan's 10 Items exactly.

---

## 2. Plaid in one page

- **Two kinds of secret.** The household's **Plaid keys**, a client ID and a secret, belong to the
  household's Plaid team. They are entered once on the Plaid page by an Owner, checked with one call, and
  stored encrypted by `SYN-R09`. Each **connection** is one Plaid Item, which is one sign-in at one bank,
  and holds that Item's **access token**, encrypted the same way. The Owner who linked the bank is the
  connection's Owner (`SYN-R07`, `SYN-R54`), so the table shows whose sign-in each one is.
- **Linking** is Plaid's own page, *Link*, opened in the member's browser from `https://cdn.plaid.com`.
  The server asks Plaid for a link token, Link answers a one-time public token, and the server exchanges
  it for the access token. The member's bank password never reaches Spendle.
- **Reading** is `/transactions/sync` with a cursor, page by page, and `/accounts/get` for the balances.
  Both are part of the Transactions subscription. Spendle calls neither paid extra
  (`/transactions/refresh`, `/accounts/balance/get`).
- **The schedule is SimpleFIN's:** once a day at the household's sync hour, and *Sync now* at most once an
  hour (`SYN-R21`, `SYN-R22`). There are no webhooks, because a desktop install has no public address.
- **Posted rows only**, as `SYN-R25` says for SimpleFIN. Plaid gives a pending row and its posted row two
  different ids, so a pending row is never stored.
- **Disconnect** removes the Item at Plaid too (`/item/remove`), which ends its billing and frees one of
  the Trial's 10.

---

## 3. One feed for one account, and moving a feed

These rules belong to `003`, because they hold for **every** service, not for Plaid alone: a household
that moves its checking account from SimpleFIN to Plaid, and a household whose two spouses both link one
joint account, meet the same rule.

1. **An account has one feed.** A Spendle account is fed by at most one reported account of one live
   connection at a time. The database holds this with a unique index over the account a mapping names, so
   a second mapping onto a fed account is refused whatever a client sends.
2. **A mapping can name an account that already exists.** Beside *a new account* (today's `SYN-R15`), the
   form offers **an existing account**: an active account of the household with no feed, in the
   household's currency, and of a type the service may feed: a `WALLET` only for a service whose account is
   a balance, and never a `WALLET` for a bank (`SYN-R15`). This is how an account whose SimpleFIN
   connection was disconnected takes a Plaid feed and keeps its history.
3. **Move feed.** On a connection's Edit page, a mapped account offers **Move feed**, which lists the
   reported accounts of the household's **other** live connections that are not yet mapped. Choosing one,
   after a confirmation that names both, is one act: the old mapping is ended (as `SYN-R20` unmaps) and
   the new one names the same account. The account, its rows, its splits, its links, its categories and
   its tags stay exactly as they were (`SPD-R18`). The act is recorded in the audit trail with both
   connections named (`IDN-R51`).
4. **The switch-over date.** When a feed is moved, or an existing account is mapped, the mapping records
   the **switch-over date**: the date of the newest row the account holds, or none when it holds none. A
   later sync of the new feed **does not store** a row dated on or before that date. It counts the row as
   *before the switch* in the run's record (`SYN-R47`) and changes nothing. A row after that date is
   stored as any row is. The account's page names the date and the connection that fed it before.
5. **Why a date and not a match.** The two services give one purchase two ids and often two
   descriptions, and a posted date can differ by a day. Any rule that matched across them would take a
   second coffee of the same price for a duplicate (the reason `ACC-R25` hashes the account in). A date
   makes a duplicate impossible by construction. **The price, stated now:** a row that the old feed never
   delivered and that is dated on or before the switch is not stored by the new feed. The run's count of
   *before the switch* shows how many there were, and the member can enter one by hand (`ACC-R19`).
6. **A twin is said, not guessed.** When a reported account of a live connection looks like an account
   that another connection already feeds, the mapping form says so before the Owner chooses, and it names
   the other connection and its Owner. For SimpleFIN, *looks like* is today's rule (`SYN-R19`, the same
   source account id). For Plaid, whose ids differ between two logins, it is the same institution, the
   same last digits (`mask`) and the same type. A warning refuses nothing: the Owner may map the twin as
   its own account, ignore it, or **move** the feed to it.
7. **A disconnected feed frees its account.** Disconnecting a connection (`SYN-R12`) ends its mappings, so
   its accounts keep their history (`SYN-R13`) and become accounts with no feed, which item 2 can map.



---

## 4. The requirements, as they would read in the specs

### 4.1 `specs/000-vision.md`

- **SPD-R29** *(restated)* The only outbound requests Spendle makes on its own initiative SHALL be to the
  services of the connections the household made that are read by sync — SimpleFIN Bridge at the address
  its credential names (`SYN-R03`), PayPal's API at the one address the deployment's setting names
  (`PPL-R03`), and Plaid's API at the one address the deployment's setting names (`PLD-R03`) — and to any
  provider the household explicitly configured for optional insight narration. A connection read by file
  SHALL make no outbound request. The member's browser SHALL load one script from outside Spendle, Plaid
  Link from `https://cdn.plaid.com`, and only on the page that links or repairs a Plaid connection
  (`PLD-R05`).
- **SPD-R30** *(restated)* A connection's credential, and a service's household keys (`PLD-R01`), SHALL be
  stored encrypted at rest with a key held outside the database, SHALL never be written to a log or an
  error message, and SHALL be revocable from the UI, which also deletes the stored credential.
- **The child-spec table** gains: `016-plaid.md` | `PLD` | *The Plaid service: the household's Plaid keys,
  Link and the access token, how a sync reads Plaid with its cursor, how a Plaid row and balance are
  stored, and what Plaid's errors do to a connection.*

### 4.2 `specs/003-simplefin.md`

- **SYN-R06** *(restated)* The number for `PLAID` SHALL be **10**, the number of Items a Plaid Trial team
  holds. The other three services keep 5.
- **SYN-R19** *(restated)* A reported account that looks like an account another live connection already
  feeds SHALL be reported to the Owner as a twin on the mapping form, which names the other connection and
  its Owner, before the Owner chooses. *Looks like* SHALL be the same source account id for a service whose
  ids are the same across connections, and the same institution, the same last digits and the same type
  for `PLAID` (`PLD-R12`). A twin SHALL NOT be refused for being a twin. One account SHALL still have one
  feed (`SYN-R59`).
- **SYN-R21** *(restated)* The daily sync SHALL run for each active connection by sync, of every service
  that reads by sync, `PLAID` included.
- **SYN-R23** *(restated)* The window SHALL be how SimpleFIN and PayPal are read. A service that reads by a
  cursor (`PLD-R09`) SHALL be read from the cursor its last successful run stored, and from none on its
  first run, with the 90 days of `SYN-R23` asked for when the connection is made (`PLD-R06`).
- **SYN-R53** *(restated)* In this version the list SHALL be `SIMPLEFIN`, `PAYPAL`, `VENMO` and `PLAID`.
- **SYN-R55** *(restated)* The box SHALL hold a fourth tile, **Plaid**, which opens the Plaid page of
  `PLD-R01` to `PLD-R05`.
- **SYN-R57** *(restated)* Edit SHALL offer **Reconnect with Plaid** in place of the setup token for a
  Plaid connection (`PLD-R08`), and **Move feed** for every mapped account (`SYN-R61`).
- **SYN-R59** *(added)* A Spendle account SHALL be fed by at most one reported account of one live
  connection. A mapping that would give a fed account a second feed SHALL be refused, naming the
  connection that feeds it, and the database SHALL hold the rule whatever a client sends.
- **SYN-R60** *(added)* An Owner SHALL be able to map a reported account to an **existing** account: an
  active account of the household that no live connection feeds, in the household's currency, and of a
  type the service may feed (`SYN-R15`). The account's rows, splits, links, categories and tags SHALL be
  unchanged by the mapping.
- **SYN-R61** *(added)* An Owner SHALL be able to **move** a mapped account's feed to a reported account of
  another live connection that is not mapped, in one act after a confirmation that names both connections.
  The old mapping SHALL end as `SYN-R20` ends one, the account and everything it holds SHALL be unchanged,
  and the act SHALL be recorded in the audit trail with both connections named (`IDN-R51`).
- **SYN-R62** *(added)* A mapping made by `SYN-R60` or `SYN-R61` SHALL record a **switch-over date**: the
  newest posted date among the account's live rows, or none when it holds none. A sync of that mapping
  SHALL NOT store a row dated on or before the switch-over date, SHALL count each such row as *before the
  switch* in the run's record (`SYN-R47`), and SHALL change nothing else. The account's page SHALL name
  the date and the connection that fed it before.

The scenarios `003` gains:

- **SYN-S59** *(R59)* GIVEN an account that a SimpleFIN connection feeds, WHEN a Plaid reported account is
  mapped onto it, THEN the mapping is refused naming the SimpleFIN connection and nothing changes; and WHEN
  the same is sent straight to the database, THEN the unique index refuses it.
- **SYN-S60** *(R60, R62)* GIVEN an account with no feed that holds rows up to 2026-11-30, WHEN a Plaid
  reported account is mapped onto it, THEN the account keeps every row, split, link, category and tag, and
  the mapping's switch-over date is 2026-11-30.
- **SYN-S61** *(R61)* GIVEN *Joint Checking* fed by a SimpleFIN connection, WHEN its feed is moved to a Plaid
  reported account and the confirmation is pressed, THEN the account is fed by Plaid alone, the SimpleFIN
  mapping is ended, nothing the account held has changed, and the audit trail holds one record naming
  both connections; and WHEN the confirmation is cancelled, THEN nothing is sent.
- **SYN-S62** *(R62)* GIVEN a moved feed with a switch-over date of 2026-11-30, WHEN the first Plaid sync
  reports rows dated 2026-11-29, 2026-11-30 and 2026-12-01, THEN only the 2026-12-01 row is stored, the run
  counts two *before the switch*, and running it again stores nothing new.
- **SYN-S63** *(R19)* GIVEN two Plaid connections of two Owners that both report an account at one bank
  ending in `4821` of type checking, and the first is mapped, WHEN the second's mapping form is read, THEN it
  names the twin, the first connection and its Owner, and still offers to map, to ignore, and to move the
  feed.
- **SYN-S64** *(R13, R60)* GIVEN a disconnected SimpleFIN connection whose account kept its history, WHEN a
  Plaid reported account's mapping form is read, THEN that account is offered as an existing account.

### 4.3 `specs/009-operations.md`

- **OPS-R20** *(restated)* A backup SHALL contain every connection's credential — the SimpleFIN Access URL,
  the PayPal client ID and secret, and the Plaid access token — and the household's Plaid keys, only in
  their encrypted form (`SYN-R09`, `PPL-R05`, `PLD-R02`), and SHALL NOT contain the encryption key.
- **OPS-R39** *(restated)* Every browser response SHALL carry a Content Security Policy that allows only the
  application's own script and style, **and Plaid Link's script, frame and API host for the environment
  that `PLAID_ENV` names (`PLD-R05`)**, `X-Content-Type-Options: nosniff`, a frame policy that prevents the
  application being embedded in another page, and a referrer policy.

### 4.4 `specs/012-getting-started.md`

**No `GST` word moves.** Step 1's *Opens* column keeps its address, and step 3's *Done when* already reads
*the connection has synced successfully once*, which a Plaid connection meets as any connection by sync
does.

### 4.5 `specs/016-plaid.md`

The new child spec is written beside this amendment, as `docs/amendments/016-plaid-spec-draft.md`. Slice
27.1 moves it to `specs/016-plaid.md` once it is approved. That is phase 24's lesson (D70): a spec placed
in `specs/` before its slice turns the pins red. It holds `PLD-R01` to `PLD-R20` and `PLD-S01` to
`PLD-S24`.

---

## 5. The choices this draft makes, each one the review may move

1. **The keys are the household's and are entered in the app** (the user's answer 3), not set in `.env`.
   That keeps a household's setup to a web page, and `.env` holds no bank secret.
2. **The keys are one record for the household, not one per Owner.** Both spouses link under one Plaid
   team and share its 10 Items. A second Plaid team belongs to a second household.
3. **The switch-over is a date, not a match** (section 3, item 5).
4. **A twin is warned of and never refused** (section 3, item 6), because the user chooses which spouse's
   login feeds their joint account.
5. **Webhooks are not used.** A desktop install has no public address to receive them, and a daily poll is
   SimpleFIN's parity.
6. **No npm package.** Plaid Link is a script tag from Plaid's own address, which Plaid requires anyway.
7. **No redirect URI by default.** `PLAID_REDIRECT_URI` is optional, for a household that opens Spendle on
   a phone, and must be `https` in Production.
8. **Move feed is for every service**, not for Plaid alone, because the rule it serves (one feed for one
   account) is every service's.

---

## 6. What this change does not do

- **No pending rows**, as `SYN-R25` says for every service.
- **No investment accounts.** Plaid says `/transactions/sync` "supports `credit`, `depository`, and
  `loan`-type accounts", so an investment account is reported and cannot be mapped, and the form says why.
- **No `/transactions/get` fallback** for an Item that is too big for sync. Such an Item fails with a
  sentence that says so (`docs/research/plaid.md` section 4).
- **No change to an account's type after it is made**, as D71 left it.
- **No match across services.** The new feed does not recover a row that the old feed missed before the
  switch-over date, and the run's count says how many it did not store.

---

## 7. The pins, and the slices this lands in once approved

`backend/tests/unit/test_scripts.py` pins the scenario count and the per-code map. This amendment adds 24
`PLD` scenarios and 6 `SYN` scenarios. **After phase 26's 552, the count moves 552 → 582**, `SYN` moves by 6
(58 → 64) and `PLD` arrives with 24. If phase 26 lands second, the count moves 547 → 577 here and 577 → 582
there.

1. **27.0** this amendment, the research and the spec draft approved; then the mocks of
   `docs/mocks/phase-27-plaid/` drawn, rendered and approved.
2. **27.1** the amendment applied to `000`, `003` and `009`, `specs/016-plaid.md` placed, and the pins moved.
3. **27.2** the Plaid fake (`backend/tests/support/plaid_fake/`) and the client, RED first.
4. **27.3** the household's keys and the `PLAID` service: the tile, the limit of 10, the settings.
5. **27.4** Link: the link token, the exchange, the connection made, update mode.
6. **27.5** the sync: the cursor, the pages, what is stored, the balances.
7. **27.6** the failures and the state sentences.
8. **27.7** one feed for one account: the index, the existing account, Move feed, the switch-over, the twin.
9. **27.8** the pages: the Plaid page, Link, View and Edit, Move feed, the account's switch-over line.
10. **27.9** the runbook's Plaid section, the manual check of `docs/research/plaid.md` section 7, and the
    whole battery (`scripts/check.sh`).

Each slice is a RED run of its own tests and then the least code that passes them.

