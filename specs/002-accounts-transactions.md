# Child Specification 002: Accounts & Transactions

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `ACC`
- **Amended:** 2026-12-12, `ACC-R36` and `ACC-R60` (the list may be narrowed by a tag) and `ACC-S33`:
  `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`.
- **Status:** draft for the user's approval, 2026-11-28.
- **Owns:** accounts, their visibility, balance snapshots, transactions, transfers between accounts,
  splits, manual entry, CSV and OFX/QFX import, and CSV export of transactions.

---

## 1. Scope

This specification covers the money data itself: which accounts exist, what a transaction is, how one
is entered by hand or imported from a file, how duplicates are prevented, and how a member's own
edits are protected from a later import. It does not cover the SimpleFIN connection and its scheduled
sync (003), categories as a managed set (004 — a transaction may carry a category, but this
specification does not define one), bills (005), or the whole-household export and backup (009).

**In scope:** account records and visibility, balance snapshots, manual transactions, the edit rules
for synced and imported ones, transfers, splits, the transaction list and its filters, CSV import
with column mapping, OFX/QFX import, and CSV export.

**Out of scope:** categories as a managed set (004 — a transaction may carry a category, but this
specification does not define one), investment holdings, loans' amortization schedules, attachments,
and multi-currency.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Manual account** — an account whose transactions are entered by hand or imported from a file, and
  whose balance is derived from its opening balance and its transactions.
- **Linked account** — an account fed by a connection (003), whose balance comes from balance
  snapshots reported by the source.
- **Fingerprint** — the duplicate key of `SPD-R17`: a hash of the account, the posted date, the
  amount, and the description normalized by `ACC-R24`. It is used when the source provides no id.

---

## 3. Requirements

### 3.1 Accounts

- **ACC-R01** An account SHALL have: an id, the household id, a name, a type, an optional institution
  name, an owning member, a visibility, a status (`ACTIVE` | `ARCHIVED`), an opening balance in minor
  units, and a creation time (`SPD-R05`). A linked account SHALL also carry the connection and the
  source account id (003).
- **ACC-R02** An account's type SHALL be one of `CHECKING`, `SAVINGS`, `CREDIT_CARD`, `CASH`, `LOAN`,
  `WALLET` or `OTHER`. For `CREDIT_CARD` and `LOAN`, a negative balance means money owed (`SPD-R03`).
  A `WALLET` is an account at a payment service that holds a balance and pays for purchases, and it is
  the purchase side of a paid-through link (`ACC-R72`). *(Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **ACC-R03** An account's name SHALL be 1 to 64 characters and SHALL be unique among the household's
  active accounts, compared without regard to case.
- **ACC-R04** An account's visibility SHALL be `SHARED` or `PRIVATE`, set when it is created. Only the
  account's owning member SHALL be able to change it, and only that member has any way to see it while
  it is `PRIVATE` (`SPD-R12`, `ACC-R09`).
- **ACC-R05** An `ACTIVE` member SHALL be able to create a manual account. Only an `OWNER` SHALL be
  able to create a linked account, because creating one means managing a connection (003).
- **ACC-R06** An account SHALL be archived, never deleted, once it has any transaction. Archiving
  SHALL hide it from new entries and from the default account list, and SHALL keep its whole history.
- **ACC-R07** A manual account with no transactions SHALL be deletable, and the deletion SHALL be
  recorded in the audit trail with the account's full record (`IDN-R51`, `SPD-R28`).
- **ACC-R08** An account SHALL NOT be deleted or archived while it holds a transfer link (`ACC-R27`) or
  a paid-through link (`ACC-R72`); the refusal SHALL name the count of links that block it, both kinds
  counted together. *(Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **ACC-R59** *(added 2026-12-07)* The two acts that end an account SHALL each be confirmed before
  either is sent: the screen SHALL name the account and say what the act does to it, SHALL NOT make the
  act's own control available until the member has typed the act's own label — `Archive this account`,
  or `Delete this account` — into the box the confirmation draws, and SHALL send nothing while that box
  holds anything else, or when the confirmation is cancelled. A confirmation not completed SHALL leave
  the account exactly as it was. The two routes SHALL NOT require the typed words of a client: the
  confirmation is a step on the screen, and the act remains one request (`ACC-R06`, `ACC-R07`).
- **ACC-R60** *(added 2026-12-07)* One account's transactions SHALL be readable at the list's own page
  size and by the list's own narrowings (`ACC-R35`, `ACC-R36`) — by text over the description, payee and
  note, by category, by a tag, by source, by an explicit date range and by an amount range — scoped to
  that one account (`ACC-R12`), and SHALL open at twenty rows a page when no size is named. The
  account's own
  panel of them SHALL be read-only: it SHALL offer no tick, no act on a row, no bulk press and no
  select-all, because the acts on a row belong to the list (`ACC-R20`, `ACC-R28`).
- **ACC-R62** *(added 2026-12-07)* A column that holds money SHALL be right-justified in its heading row
  as its figures are in its rows: on the transactions list, on the active accounts list, and on one
  account's recent transactions, the heading of the amount column — *Amount* on the two transaction
  tables and *Balance* on the accounts table — SHALL sit over the figures beneath it rather than at the
  column's left edge (`SPD-R08`).
- **ACC-R63** *(added 2026-12-09)* An account SHALL be renameable by its owning member or by an
  `OWNER` of the household, and by nobody else. The new name SHALL satisfy `ACC-R03` — 1 to 64
  characters, unique among the household's active accounts compared without regard to case — the
  account's own current name excepted, so fixing a name's capitalisation is an act a member can make.
  An account whose status is `ARCHIVED` SHALL NOT be renamed (`ACC-R06`). A `VIEWER` SHALL be refused
  by role (`ACC-R13`), and an account the viewer may not see SHALL be refused as if it did not exist
  (`ACC-R11`, `ACC-R12`). A rename SHALL change the name and nothing else about the account, and for a
  linked account SHALL make no call to the source and SHALL NOT change what the source reported
  (`SYN-R14`, `003`), so a later sync cannot overwrite it. The act SHALL be recorded in the audit
  trail with the name before and the name after (`IDN-R51`, `SPD-R28`).
- **ACC-R64** *(added 2026-12-09)* An account's own page SHALL show, for a linked account, the name
  the connection last reported for it (`SYN-R14`, `003`), when the source has reported one, and SHALL
  show none for a manual account. It SHALL be drawn as a fact about the account beside the name the
  member gave it, and not as a second name to act on (`ACC-R63`).

### 3.2 Visibility and access to an account

- **ACC-R09** A `PRIVATE` account SHALL be readable and writable only by its owning member, and by
  members that owner has explicitly granted access to. It SHALL NOT appear in any other member's
  account list, balance total or net worth, and SHALL NOT be readable through a request that names
  its id (`SPD-R12`).
- **ACC-R10** A grant SHALL name one member and one account, and only the owning member or an `OWNER`
  of the household SHALL be able to create or remove it.
- **ACC-R11** A member SHALL NOT be able to discover a `PRIVATE` account of another member: it SHALL
  be absent from every list, count and total they can read, and requesting it by its id SHALL be
  refused as if it did not exist. An Owner of the household SHALL have no exception to this rule
  (`SPD-R12`).
- **ACC-R12** Every account read SHALL be scoped to the viewer's household and to their access to that
  account, and a request for an account the viewer may not see SHALL be refused as if it did not
  exist (`SPD-R11`, `IDN-R49`).
- **ACC-R13** A `VIEWER` SHALL be able to read accounts they may see and SHALL NOT be able to change
  any account (`IDN-R12`).

### 3.3 Balances

- **ACC-R14** A linked account's balance SHALL be stored as dated snapshots, and its current balance
  SHALL be the snapshot with the latest balance date, not the latest one written (`SPD-R01`).
- **ACC-R15** A manual account's current balance SHALL be computed as its opening balance plus the sum
  of its non-deleted transactions, and SHALL be recomputed from those rows rather than stored as a
  running total.
- **ACC-R16** A balance SHALL always be shown with the time it was taken, and a linked account's
  balance SHALL also show when it was last synced (`SPD-R24`).
- **ACC-R17** Net worth SHALL be the sum of the current balances of the accounts the viewer may see,
  and the screen SHALL name how many accounts it covers so a hidden one is never silently counted or
  silently missing (`SPD-R25`).

### 3.4 Transactions

- **ACC-R18** A transaction SHALL have: an id, the household id, the account id, a posted date
  (`SPD-R04`), a signed amount in minor units (`SPD-R03`), a description, an optional payee, an
  optional note, an optional category, an origin (`MANUAL` | `IMPORT` | `SYNC`), an optional source
  id, an optional fingerprint, a "leave out of reports" flag, a creation time, and a deleted marker
  (`SPD-R05`, `SPD-R16`). *(Amended on 2026-12-16 by
  `docs/amendments/002-accounts-transactions-a-row-the-bank-changed-or-withdrew.md`, which added an
  optional bank mark: `CHANGED` or `WITHDRAWN`, with the time a sync saw it: `ACC-R80`.)*
- **ACC-R19** A manual transaction SHALL require an account, a date, a non-zero amount and a
  description of 1 to 200 characters.
- **ACC-R20** A member SHALL be able to create, edit and delete a manual transaction they may see. A
  delete SHALL be reversible: the row is marked deleted and its restoration is recorded
  (`SPD-R28`).
- **ACC-R21** For a transaction whose origin is `SYNC` or `IMPORT`, the date, the amount, the
  description and the source id SHALL NOT be changeable by any route (`SPD-R18`).
- **ACC-R22** For any transaction, regardless of origin, a member SHALL be able to set and change its
  category, its payee, its note, its splits and its "leave out of reports" flag, and no import or
  sync SHALL overwrite any of them (`SPD-R18`). *(Amended on 2026-12-10 by
  `docs/amendments/002-accounts-transactions-a-transaction-may-carry-tags.md`, which added the tags a
  member may also add and remove: `ACC-R68`.)*
- **ACC-R23** A transaction whose "leave out of reports" flag is set SHALL still appear in the
  account's list and SHALL still count toward the account's balance, and SHALL be excluded from every
  income, spending and forecast figure.
- **ACC-R24** A description SHALL be stored exactly as the source gave it, and the fingerprint SHALL
  be computed from an uppercase, whitespace-collapsed, punctuation-stripped form of it, so that
  "SQ *COFFEE CO." and "Sq Coffee Co" are one merchant to the duplicate check and two raw
  descriptions in the record.
- **ACC-R25** A transaction SHALL be identified by its connection and source id when the source
  provides one, and otherwise by its account and fingerprint (`SPD-R17`). A second row with the same
  pair SHALL NOT be created by any import.
- **ACC-R26** A transaction whose amount is zero after parsing SHALL be rejected at entry, with the
  reason recorded, and SHALL NOT be stored.
- **ACC-R61** *(added 2026-12-07)* A transaction's delete SHALL be confirmed before it is sent: the
  confirmation SHALL name the row it would remove — its posted date, its description, its account and
  its amount — and SHALL offer the delete beside a way to cancel it and nothing else to type. The act's
  own control SHALL NOT send the delete in a single press, and a cancelled confirmation SHALL send
  nothing. The delete remains reversible exactly as `ACC-R20` says.

### 3.5 Transfers

- **ACC-R27** Two transactions in two different accounts of the household SHALL be linkable as a
  transfer, and the link SHALL be one-to-one: neither transaction may take part in a second link.
- **ACC-R28** A linked transfer pair SHALL be excluded from income and spending totals, and SHALL
  still appear in each account's list and balance, because the money did move (`SPD-R21`).
- **ACC-R29** Removing a transfer link SHALL return both transactions to ordinary income or spending
  and SHALL be recorded in the audit trail.
- **ACC-R30** The system SHALL suggest a transfer link when one transaction's amount is the exact
  opposite of another's, the two are in different accounts, and their dates are within 3 days. A
  suggestion SHALL be accepted or dismissed by a member — one pair at a time, or several chosen at once
  (`ACC-R58`) — and SHALL never be linked on its own.
- **ACC-R57** The transfer suggestions SHALL be readable page by page with a stable order, so paging
  never repeats or skips a pair (`ACC-R35`'s rule, said of them). The read SHALL take a page size —
  10, 20, 50, 100 or 500, and 20 when none is named — and the page to answer with, and SHALL answer
  with that page's pairs, the shape of the page, and the total number of suggestions. The pairs SHALL
  be ordered with the most recent pair first, ties broken by the two transaction ids. Every part of
  the answer SHALL cover exactly the accounts the viewer may read (`ACC-R37`).
- **ACC-R58** A member SHALL be able to answer several suggestions at once — to link a chosen set of the
  pairs as transfers (`ACC-R27`) or to dismiss a chosen set (`ACC-R30`) — and each pair's act SHALL be
  applied and recorded as that pair's own act. A pair that is refused SHALL NOT stop the others, and the
  answer SHALL name each refused pair with its refusal, so a member is never told an act they did not get
  took place. Only the pairs a member chose SHALL be answered, and a `VIEWER` SHALL answer none
  (`ACC-R13`).

### 3.5a Purchases paid through a wallet

- **ACC-R72** Two transactions of the household SHALL be linkable as **one purchase paid through a
  wallet** when the two are in different accounts, exactly one of the two accounts is of type `WALLET`,
  and the two amounts are equal, sign included. The row in the `WALLET` account is the **purchase** and
  the other row is the **funding**. A pair that does not meet all three conditions SHALL be refused, and
  the refusal SHALL name the condition it fails. *(Added on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **ACC-R73** A transaction SHALL be an end of one link at most, whether a transfer (`ACC-R27`) or a
  paid-through link (`ACC-R72`). A request that would make a row an end of a second link of either kind
  SHALL be refused, and the existing link SHALL be unchanged. *(Added on 2026-12-12 by the same
  amendment.)*
- **ACC-R74** The funding of a paid-through link SHALL be excluded from income and spending totals and
  from every reading that excludes a transfer (`ACC-R28`), and SHALL still appear in its account's list
  and balance. The purchase SHALL count as ordinary income or spending, with its own category, so the
  purchase is counted once. *(Added on 2026-12-12 by the same amendment.)*
- **ACC-R75** Removing a paid-through link SHALL return the funding to ordinary income or spending and
  SHALL be recorded in the audit trail (`SPD-R28`). A transaction that is an end of a paid-through link
  SHALL NOT be deleted until the link is removed, as with a transfer. *(Added on 2026-12-12 by the same
  amendment.)*
- **ACC-R76** The system SHALL suggest a paid-through link when two transactions meet `ACC-R72` and
  their dates are within 3 days of each other. A suggestion SHALL be accepted or dismissed by a member —
  one pair at a time, or several chosen at once — and SHALL never be linked on its own. A dismissed pair
  SHALL NOT be offered again. A row that is an end of a link of either kind, and a row whose delete is in
  force, SHALL NOT be offered. *(Added on 2026-12-12 by the same amendment.)*
- **ACC-R77** The paid-through suggestions SHALL be read and answered as `ACC-R57` and `ACC-R58` say of
  the transfer suggestions: page by page in a stable order with the most recent pair first, at a page
  size of 10, 20, 50, 100 or 500 and 20 when none is named, with the total over the whole scope of
  accounts the viewer may read; several pairs answered at once, each pair's act its own and recorded as
  its own, a refused pair named with its refusal without stopping the others; and a `VIEWER` SHALL
  answer none (`ACC-R13`). *(Added on 2026-12-12 by the same amendment.)*
- **ACC-R78** A transaction read by any route that answers transactions SHALL name the paid-through link
  it is an end of, and which end it is, as a transfer's read names its link (`ACC-R27`). The transaction
  list SHALL mark both ends of a paid-through link: each SHALL name the account at the other end — the
  purchase *Paid with* the funding's account, the funding *Paid through* the wallet — and each SHALL offer
  to open the pair (`ACC-R79`) and to unlink it (`ACC-R75`). A row that is an end of a paid-through link
  SHALL NOT offer its delete while the link stands (`ACC-R75`). *(Added on 2026-12-13 by
  `docs/amendments/002-accounts-transactions-the-pair-view.md`.)*
- **ACC-R79** A paid-through link SHALL be readable on its own: the read SHALL name the link's id, the
  instant it was made, and its two ends — the purchase and the funding — each with the facts `ACC-R18`
  gives a transaction. The read SHALL be refused as if the link did not exist when no link has that id, and
  the same way when the viewer may not read either of the two accounts (`ACC-R11`, `ACC-R37`).
  *(Added on 2026-12-13 by the same amendment.)*
- **ACC-R80** A sync SHALL set the bank mark of a row of origin `SYNC`, and SHALL set nothing else on that
  row (`SPD-R18`, `ACC-R21`, `ACC-R22`). `WITHDRAWN` SHALL win over `CHANGED`: a row marked `WITHDRAWN` SHALL
  NOT go back to `CHANGED`, and a second mark of the same word SHALL keep the first time. No member and no
  import SHALL be able to set, change or clear the mark. A read of a row SHALL carry the mark and its time,
  and a row with none SHALL carry none. The row's page SHALL say, for `CHANGED`: *The bank changed this
  transaction after Spendle stored it. Spendle kept your version. Your category, payee and note stay as
  they are.* and for `WITHDRAWN`: *The bank withdrew this transaction after Spendle stored it. Spendle kept
  it. Delete it yourself if it is wrong.* *(Added on 2026-12-16 by
  `docs/amendments/002-accounts-transactions-a-row-the-bank-changed-or-withdrew.md`.)*

### 3.6 Splits

- **ACC-R31** A transaction SHALL be splittable into at least 2 parts, at most 20, each with a
  category and a non-zero amount.
- **ACC-R32** The parts of a split SHALL sum exactly to the transaction's amount, and a split that
  does not SHALL be refused (`SPD-R26`).
- **ACC-R33** A transaction with a category set directly SHALL NOT also carry splits, and setting one
  SHALL clear the other, so a transaction is counted once and in one way (`SPD-R21`). *(Amended on
  2026-12-10 by `docs/amendments/002-accounts-transactions-a-transaction-may-carry-tags.md`: setting
  a split also removes the transaction's category tags, because the category they are tied to is the
  one the split clears — `ACC-R70`, `TAG-R16`.)*
- **ACC-R34** Splits SHALL be changeable on a transaction of any origin (`ACC-R22`).
- **ACC-R67** A transaction SHALL carry any number of tags (`TAG-R09`), and its tags SHALL be readable
  wherever the row itself is readable. *(Added on 2026-12-10 by
  `docs/amendments/002-accounts-transactions-a-transaction-may-carry-tags.md`.)*
- **ACC-R68** For any transaction, regardless of origin, a member SHALL be able to add a tag to it and
  remove a tag from it, and no import and no sync SHALL add or remove one (`ACC-R22`, `SPD-R18`,
  `TAG-R10`). *(Added on 2026-12-10, the same amendment.)*
- **ACC-R69** Setting or changing a transaction's category SHALL leave it carrying exactly the tags in
  scope for the category it is left with, removing any tag the new category does not tie in the same
  act, and where tags would be removed this way the member SHALL be told which ones and SHALL confirm
  first (`TAG-R15`). *(Added on 2026-12-10, the same amendment.)*
- **ACC-R70** Setting a split on a transaction SHALL leave it carrying its global tags and SHALL remove
  its category tags in the same act, because a split clears the transaction's own category
  (`ACC-R33`, `TAG-R16`). *(Added on 2026-12-10, the same amendment.)*
- **ACC-R71** The three acts of this area that remove something SHALL each ask before they are sent:
  archiving an account from the accounts list SHALL open the same confirmation the account's own page
  opens, with the act's own word typed (`ACC-R59`); removing a member's access to an account SHALL ask
  first and SHALL name the member; and unlinking a transfer or a paid-through pair SHALL ask first and
  SHALL name the act (`ACC-R27`, `ACC-R75`). A cancelled confirmation SHALL send nothing. *(Added on
  2026-12-12 by `docs/amendments/000-vision-an-act-that-removes-asks-first.md`; amended the same day by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*


### 3.7 The transaction list

- **ACC-R35** The list SHALL be ordered by posted date descending, then by creation time descending,
  and SHALL be readable page by page with a stable order, so paging never repeats or skips a row. The
  read SHALL take a page size — 10, 20, 50, 100 or 500, and 20 when none is named — and SHALL answer
  with `page.per_page` naming the size it used, so a screen can offer the choice without the size
  becoming a filter.
- **ACC-R36** The list SHALL be filterable by month or an explicit date range, by account, by
  category, by a tag, by text over the description, payee and note, and by an amount range, and by
  origin. Filters SHALL combine with AND, and the response SHALL report the total count of matches.
  *(A tag added on 2026-12-12: `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`.)*
- **ACC-R37** Every figure the list returns — page, count, and any total — SHALL cover exactly the
  accounts and rows the viewer may see (`ACC-R12`).
- **ACC-R38** A monthly total over the list SHALL sum income and spending from the transactions
  themselves, in minor units, and SHALL agree with the same month's dashboard figure (`SPD-R36`).


### 3.8 CSV import

- **ACC-R39** A CSV import SHALL begin with a member-supplied mapping of the file's columns to: a
  posted date column, a description column, and one of either a single signed amount column or a
  separate debit and credit pair; and optionally a payee column, a category column and a memo column.
- **ACC-R40** The mapping SHALL name the file's date format, and the date order (month first or day
  first) where the format is ambiguous. A date that does not match SHALL reject its row with a reason
  and SHALL NOT be guessed.
- **ACC-R41** An import SHALL be previewable: the first 20 mapped rows SHALL be shown with the parsed
  date, the parsed amount in minor units, and the description, before anything is stored, and the
  preview SHALL count the rows it would store, the rows it would restore (`ACC-R56`), the rows it would
  skip as duplicates and the rows it would reject.
- **ACC-R42** An amount SHALL be parsed to minor units by one shared rule that rounds half away from
  zero (`SPD-R02`), so `12.345` becomes 1235 and `-12.345` becomes -1235, and a value that is not a
  number SHALL reject its row with a reason.
- **ACC-R43** A row whose description is empty SHALL reject that row with a reason, and the rest of
  the file SHALL still import.
- **ACC-R44** A file SHALL be limited to 5 MB and 20,000 rows, and a larger one SHALL be refused whole,
  naming the limit it broke.
- **ACC-R45** An import SHALL either store every accepted row or store nothing, in one transaction
  (`SPD-R26`), and a file that cannot be read to its end — for example one with an unclosed quoted
  field — SHALL be refused whole, storing nothing.
- **ACC-R46** A row whose account and fingerprint, or whose account and source id, is already held by a
  *live* row SHALL be counted as a duplicate and SHALL NOT create a second row. A row whose identity is
  held only by a row whose delete is in force SHALL be restored (`ACC-R56`), not counted a duplicate
  and not written a second time. Running the same file twice SHALL leave the data identical (`SPD-R17`,
  `SPD-R19`).
- **ACC-R47** An import SHALL end with a report naming the rows imported, the rows restored
  (`ACC-R56`), the rows skipped as duplicates, and each rejected row with its line number and its
  reason.
- **ACC-R48** An import SHALL target one account, chosen by the member, and SHALL record its origin as
  `IMPORT` with the file's name and the importing member (`SPD-R16`).

### 3.9 OFX and QFX import

- **ACC-R49** An OFX or QFX file SHALL be read for its account, its currency and its transactions, and
  each transaction's `FITID` SHALL become its source id (`SPD-R16`).
- **ACC-R50** An OFX transaction whose `FITID` is already stored for that account SHALL be a
  duplicate, and re-importing the same file SHALL change nothing (`SPD-R19`).
- **ACC-R51** An OFX file whose currency is not the household's SHALL be refused whole, naming the
  currency, rather than importing amounts that would compare wrongly (`SPD-R07`).
- **ACC-R52** An OFX file that is malformed or missing its account block SHALL be refused with the
  reason, and SHALL store nothing (`SPD-R26`).
- **ACC-R53** An OFX import SHALL follow the limits, the all-or-nothing rule and the report of
  `ACC-R44`, `R45` and `R47`.
- **ACC-R56** An import that meets a row of its account whose delete is in force (`ACC-R20`) SHALL
  bring that row back — clearing the deleted marker and keeping every other value exactly as it was —
  rather than counting the row a duplicate or writing a second row, and the restoration SHALL be
  recorded (`SPD-R28`). A sync SHALL NOT do this: a deleted synced row stays deleted (`SYN-R38`).

### 3.10 Export

- **ACC-R54** The transactions a member may see SHALL be exportable as CSV, with the same filters as
  the list (`ACC-R36`), and the columns: account, posted date, amount in minor units, amount as a
  decimal string, description, payee, note, category, origin and source id.
- **ACC-R55** A CSV export SHALL be written with a header row, UTC-independent dates in ISO form, and
  no thousands separators, so a re-import of it into Spendle yields the same transactions
  (`SPD-R20`, `SPD-R19`).


---

## 4. Acceptance Scenarios

### 4.1 Accounts

- **ACC-S01** *(R01, R02, R03)* GIVEN a household with a member `sam`, WHEN `sam` creates a manual
  account "Everyday Checking" of type `CHECKING` with a 0 opening balance, THEN one account exists
  with status `ACTIVE`, visibility `SHARED`, `sam` as its owner, and an amount of 0.
- **ACC-S02** *(R02, R03)* GIVEN an account named "Holiday", WHEN another account is created with the
  name "holiday", THEN it is refused, and WHEN an account is created with an unknown type `BROKERAGE`,
  THEN it is refused. *(Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`: `WALLET` is a type now
  (`ACC-R02`), so the word this scenario refuses is another one that is not a type.)*
- **ACC-S03** *(R05, R13)* GIVEN an active `MEMBER` and an active `VIEWER`, WHEN each creates a manual
  account, THEN the Member's account is created and the Viewer's request is refused without storing
  anything.
- **ACC-S04** *(R05)* GIVEN an active `MEMBER` who is not an Owner, WHEN they attempt to create a
  linked account, THEN it is refused by role.
- **ACC-S05** *(R06)* GIVEN an account with three transactions, WHEN it is archived, THEN it is hidden
  from new entries and from the default list, and all three transactions still read back and still
  count toward its balance.
- **ACC-S06** *(R07, R51)* GIVEN a manual account with no transactions, WHEN it is deleted, THEN it is
  gone and the audit trail holds one record naming the account and the acting member.
- **ACC-S07** *(R06)* GIVEN an account with one transaction, WHEN deletion is attempted, THEN it is
  refused and the account is unchanged.
- **ACC-S08** *(R08)* GIVEN two accounts joined by a transfer link, WHEN either is archived, THEN the
  refusal names one blocking link and nothing changes.

### 4.2 Visibility and access to an account

- **ACC-S09** *(R09, R12)* GIVEN `sam`'s private account, WHEN another member `alex` reads the account
  list, THEN the private account does not appear, and WHEN `alex` requests it by its id, THEN the
  request is refused as if it did not exist.
- **ACC-S10** *(R09, R11)* GIVEN `sam`'s private account and another member `pat` who is an `OWNER`,
  WHEN `pat` reads the account list, the net worth and the account's own route, THEN the account is
  absent from the first two, the third is refused as if it did not exist, and `pat` can discover
  nothing about the account's name, balance or transactions.
- **ACC-S11** *(R10, R12)* GIVEN `sam`'s private account, WHEN `sam` grants `alex` access, THEN `alex`
  reads the account and its transactions and its balance; WHEN the grant is removed, THEN `alex`'s
  next read is refused.
- **ACC-S12** *(R12, R49)* GIVEN a household A account and a household B member, WHEN the household B
  member requests that account's transactions, THEN no row is returned and a request with no viewer
  identity is refused.
- **ACC-S13** *(R13)* GIVEN a `VIEWER` who may see an account, WHEN they read its transactions, THEN
  it is returned, and WHEN they attempt to change the account or a transaction, THEN both are
  refused.

### 4.3 Balances

- **ACC-S14** *(R14, R16)* GIVEN a linked account with a snapshot dated 2026-11-20 and another dated
  2026-11-10, WHEN its current balance is read, THEN the 2026-11-20 snapshot is returned with its own
  time, and the answer also names when the account last synced.
- **ACC-S15** *(R15)* GIVEN a manual account with an opening balance of 10000 minor units (100.00)
  and transactions of -2500, -1500 and 3000, WHEN its balance is read, THEN it is 9000 minor units,
  and WHEN the 3000 transaction is deleted, THEN it is 6000.
- **ACC-S16** *(R17, R25)* GIVEN a household with two shared accounts and one private account of
  another member, WHEN `sam` reads net worth, THEN it is the sum of the two shared balances and the
  answer names that it covers two accounts.
- **ACC-S17** *(R15, R01)* GIVEN a manual account, WHEN a transaction of -0.01 is added, THEN the
  balance falls by exactly 1 minor unit and the stored amount is an integer.

### 4.4 Transactions

- **ACC-S18** *(R19)* GIVEN a manual account, WHEN a transaction is created with an amount of 0, THEN
  it is refused; WHEN it is created with an empty description or one of 201 characters, THEN each is
  refused.
- **ACC-S19** *(R20, R28)* GIVEN a manual transaction, WHEN it is deleted, THEN it leaves the list and
  the balance, and WHEN the deletion is undone, THEN it is back with all its values unchanged.
- **ACC-S20** *(R21, R22)* GIVEN a synced transaction, WHEN a member changes its category, payee and
  note, THEN all three change; WHEN they attempt to change its amount, date or description, THEN each
  is refused; and WHEN the next sync runs, THEN the member's three values are still there.
- **ACC-S21** *(R23)* GIVEN a transaction marked "leave out of reports", WHEN the month total and the
  account balance are read, THEN the amount is absent from the month's income and spending and
  present in the balance and in the account list.
- **ACC-S22** *(R24)* GIVEN two transactions described "SQ *COFFEE CO." and "Sq Coffee Co" on the same
  account, date and amount, WHEN the second is imported, THEN it is a duplicate, the stored
  descriptions still differ exactly as given, and one row exists.
- **ACC-S23** *(R26)* GIVEN a CSV row whose amount is `0.00`, WHEN the file is imported, THEN the row
  is rejected with its reason, it is not stored, and the report names it.
- **ACC-S24** *(R25, R16)* GIVEN a transaction imported with a source id, WHEN the same source id is
  imported again in a later file, THEN no second row is created, and the origin of the stored row is
  still the first file's.


### 4.5 Transfers and splits

- **ACC-S25** *(R27, R28)* GIVEN a checking account and a credit card, WHEN two transactions of -5000
  and +5000 are linked as a transfer, THEN both still appear in their account lists and balances, and
  neither counts as income or spending in the month's totals.
- **ACC-S26** *(R27)* GIVEN a transaction already linked to another, WHEN a third transaction is
  linked to it, THEN the request is refused and the existing link is unchanged.
- **ACC-S27** *(R29)* GIVEN a linked pair, WHEN the link is removed, THEN the pair appears as ordinary
  spending and income again and the audit trail holds one record of the removal.
- **ACC-S28** *(R30)* GIVEN a payment of -12999 in checking on 2026-11-03 and a credit of +12999 in a
  card on 2026-11-05, WHEN the transfer suggestions are read, THEN one suggestion names the pair, and
  until a member accepts it neither transaction is linked.
- **ACC-S29** *(R31, R32)* GIVEN a transaction of -10000, WHEN it is split into -6000 and -4000, THEN
  two parts are stored and the sum equals the whole; WHEN it is split into -6000 and -3999, THEN the
  split is refused and nothing is stored.
- **ACC-S30** *(R33)* GIVEN a transaction split into two parts, WHEN a category is set directly on the
  transaction, THEN the splits are cleared and the transaction counts once.
- **ACC-S31** *(R31)* GIVEN a split of 21 parts, WHEN it is submitted, THEN it is refused naming the
  20-part limit.
- **ACC-S54** *(R57)* GIVEN 120 suggested pairs over the accounts a member may read, WHEN the
  suggestions are read with a page size of 50, THEN the answer names 120 suggestions in total and the
  first 50 begin with the most recent pair, and WHEN the next page is read, THEN it holds the next 50
  with none of the first page repeated and none of the 120 missed; and GIVEN one of the pairs lies in an
  account the member may not read, THEN it is in none of the pages and in no total.
- **ACC-S55** *(R58, R27)* GIVEN three suggested pairs, one of which has a row a member has just linked
  elsewhere, WHEN the three are linked at once, THEN the two still-linkable pairs become transfers, the
  refused pair is named with its refusal, every link is one-to-one, and no other transaction changes.
- **ACC-S56** *(R58, R30, R13)* GIVEN four suggested pairs, WHEN a member dismisses three of them at
  once, THEN those three are answered and are not offered again on the next read while the fourth still
  is, each dismissal is recorded as its own act (`SPD-R28`), and WHEN a `VIEWER` answers any pair, THEN
  it is refused and nothing is stored (`ACC-S11`).
- **ACC-S58** *(R57)* GIVEN 40 suggested pairs over the accounts a member may read, WHEN the suggestions
  are read with a page size of 20, THEN the first page holds 20 pairs, names 40 in total and names the
  size it used as 20, and the second page holds the other 20 with none repeated and none missing; and
  WHEN a size the suggestions do not offer is named, THEN the read is refused with the reason and
  nothing is answered at another size.
- **ACC-S75** *(R02)* GIVEN a member, WHEN they create a manual account of type `WALLET` named "PayPal"
  with a 0 opening balance, THEN the account exists with that type, and WHEN its balance is −1500, THEN
  the balance is not read as money owed. *(Added on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **ACC-S76** *(R72, R74)* GIVEN a purchase of −2500 "Coffee Co" in the wallet "PayPal" and a funding of
  −2500 "PAYPAL *INST XFER" in "Everyday Checking", WHEN the two are linked, THEN both still appear in
  their account lists and balances, the month's spending holds −2500 once, and that −2500 is the
  purchase, in its own category. *(Added on 2026-12-12 by the same amendment.)*
- **ACC-S77** *(R72)* GIVEN two rows of −2500 in "Everyday Checking" and "Rewards Card", neither a
  wallet, WHEN they are linked as paid through, THEN the request is refused naming the wallet condition;
  and GIVEN a row of −2500 in "PayPal" and a row of +2500 in "Everyday Checking", WHEN they are linked as
  paid through, THEN the request is refused naming the amount condition; and in both cases nothing is
  stored. *(Added on 2026-12-12 by the same amendment.)*
- **ACC-S78** *(R73)* GIVEN a row of "Everyday Checking" already linked as a transfer, WHEN it is linked
  as the funding of a paid-through pair, THEN the request is refused and the transfer is unchanged; and
  GIVEN a row already the funding of a paid-through pair, WHEN it is linked as a transfer, THEN that is
  refused too. *(Added on 2026-12-12 by the same amendment.)*
- **ACC-S79** *(R75, R71)* GIVEN a linked paid-through pair, WHEN *Unlink* is pressed on either row,
  THEN a confirmation names the act and nothing is sent, WHEN the confirmation is cancelled, THEN the
  link is unchanged, and WHEN it is confirmed, THEN the funding counts as spending again and the audit
  trail holds one record of the removal. *(Added on 2026-12-12 by the same amendment.)*
- **ACC-S80** *(R75, R08)* GIVEN a linked paid-through pair, WHEN the funding is deleted, THEN the
  request is refused and the row is unchanged, and WHEN the wallet account is archived, THEN the request
  is refused naming 1 link. *(Added on 2026-12-12 by the same amendment.)*
- **ACC-S81** *(R76)* GIVEN a purchase of −4299 in "PayPal" on 2026-11-04 and a funding of −4299 in
  "Rewards Card" on 2026-11-02, WHEN the paid-through suggestions are read, THEN one suggestion names
  the pair with the purchase and the funding each said, and until a member accepts it neither row is
  linked; and GIVEN the same pair five days apart, THEN no suggestion is offered. *(Added on 2026-12-12
  by the same amendment.)*
- **ACC-S82** *(R77, R76, R13)* GIVEN three suggested paid-through pairs, one of which has a row a member
  has just linked as a transfer, WHEN the three are linked at once, THEN the two still-linkable pairs are
  linked, the refused pair is named with its refusal, and no other transaction changes; and WHEN a member
  dismisses a fourth pair, THEN it is not offered on the next read and the dismissal is recorded as its
  own act; and WHEN a `VIEWER` answers any pair, THEN it is refused and nothing is stored. *(Added on
  2026-12-12 by the same amendment.)*
- **ACC-S83** *(R78)* GIVEN a purchase of −2500 in the wallet "PayPal" and its funding of −2500 in
  "Everyday Checking", WHEN the transaction list is read, THEN each of the two rows names the link it is
  an end of and which end it is, each names the account at the other end, each offers to open the pair and
  to unlink it, and neither offers its delete; and WHEN the funding's own delete is requested, THEN it is
  refused and the row is unchanged. *(Added on 2026-12-13 by
  `docs/amendments/002-accounts-transactions-the-pair-view.md`.)*
- **ACC-S84** *(R79)* GIVEN a linked paid-through pair, WHEN the link is read by its id, THEN the answer
  names the link, the instant it was made and its two ends, the purchase and the funding, each with its
  row's own date, description, account, category and amount; and WHEN the link is read by an id no link
  holds, THEN the read is refused as if it did not exist; and WHEN a member who may not read one of the
  two accounts reads it, THEN it is refused the same way and nothing of the pair is named. *(Added on
  2026-12-13 by the same amendment.)*

### 4.6 The transaction list

- **ACC-S32** *(R35)* GIVEN 50 transactions on one day, WHEN the list is paged 20 at a time, THEN the
  three pages hold 20, 20 and 10 rows, no row appears twice, and no row is missing.
- **ACC-S33** *(R36)* GIVEN transactions across two accounts, three categories and two tags, WHEN the
  list is filtered by account, by category, by a tag, by text and by an amount range, THEN each filter
  narrows the answer, the filters combine, and the total count matches the rows returned across all
  pages.
- **ACC-S34** *(R37)* GIVEN a member who may see one of two accounts, WHEN they read the list with no
  filter, THEN every row and the total cover only that one account.
- **ACC-S35** *(R38, R36)* GIVEN a month with income and spending, WHEN the list's month total is read,
  THEN it equals the sum of the month's transactions in minor units, and the same figure is returned
  by the month endpoint the dashboard uses.
- **ACC-S36** *(R36)* GIVEN a household whose time zone is `America/New_York` and transactions dated 30
  November and 1 December, WHEN the list and the month total are read for November, THEN the 30
  November transaction is in November and the 1 December one is not, and a transaction the source
  reported at 03:00 UTC on 1 December is stored as 30 November and is in November.

- **ACC-S57** *(R35, R36)* GIVEN 120 transactions, WHEN the list is read with a page size of 100, THEN
  the first page holds 100 rows and names 120 in total, the second page holds the remaining 20, no row
  appears twice and none is missing; and WHEN a size the list does not offer is named, THEN the read is
  refused with the reason and nothing is answered at another size; and WHEN the same selection is
  exported, THEN the file still holds every match rather than the 100 rows in hand.

### 4.7 CSV import

- **ACC-S37** *(R41)* GIVEN a CSV of 100 rows and a mapping of its columns, WHEN the preview is
  requested, THEN it shows the first 20 rows with parsed dates, amounts in minor units and
  descriptions, and no transaction is stored.
- **ACC-S38** *(R40)* GIVEN a CSV whose date column holds `31/02/2026`, WHEN it is imported, THEN that
  row is rejected with a reason naming the line and the date, and the other rows import.
- **ACC-S39** *(R42)* GIVEN a CSV whose amount column holds `12.345`, WHEN it is imported, THEN the
  stored amount is 1235 minor units, a row of `-12.345` stores -1235, a row of `12.344` stores 1234,
  and a row of `abc` is rejected with a reason naming its line.
- **ACC-S40** *(R39, R42)* GIVEN a CSV with separate debit and credit columns, WHEN the mapping names
  them, THEN a credit of `250.00` becomes +25000 and a debit of `250.00` becomes -25000.
- **ACC-S41** *(R43)* GIVEN a CSV with one row whose description is empty, WHEN it is imported, THEN
  that row is rejected and every other row is stored.
- **ACC-S42** *(R44)* GIVEN a CSV of 20,001 rows, WHEN it is imported, THEN it is refused naming the
  20,000-row limit and nothing is stored; GIVEN a file of 6 MB, THEN it is refused naming the 5 MB
  limit.
- **ACC-S43** *(R45)* GIVEN a CSV whose last row opens a quoted field that is never closed, WHEN it is
  imported, THEN the whole file is refused with a reason and no transaction from it exists afterwards.
- **ACC-S44** *(R46)* GIVEN a CSV of 10 rows imported once, WHEN the same file is imported again, THEN
  the report names 10 duplicates and the account still holds 10 transactions.
- **ACC-S45** *(R47)* GIVEN a CSV with 8 good rows, one duplicate and one bad date, WHEN it is
  imported, THEN the report names 8 imported, 1 duplicate and 1 rejected with its line number.
- **ACC-S46** *(R48, R22)* GIVEN an imported file, WHEN its transactions are read, THEN each carries
  origin `IMPORT`, the file's name and the importing member, and a member may then set their
  categories on them.

### 4.8 OFX import and CSV export

- **ACC-S47** *(R49)* GIVEN an OFX file with two transactions carrying `FITID`s, WHEN it is imported,
  THEN each stored transaction's source id is its `FITID` and its origin is `IMPORT`.
- **ACC-S48** *(R50)* GIVEN the OFX file of `ACC-S47`, WHEN it is imported a second time, THEN the
  report names two duplicates and the account still holds two transactions.
- **ACC-S49** *(R51)* GIVEN an OFX file whose currency is `EUR`, WHEN it is imported, THEN it is
  refused naming the currency and nothing is stored.

### 4.9 The ending acts, one account's own rows, a delete, and a money column's heading (`ACC-R59` to `R62`, added 2026-12-07)

- **ACC-S59** *(R59)* GIVEN an active account that may be archived and a manual account with no
  transactions that may be deleted, WHEN either act's control is pressed, THEN nothing is sent and a
  confirmation names the account, and the act's own button is unavailable until the act's own label has
  been typed into the box; and WHEN it is typed and the button pressed, THEN the act goes through and
  the screen leaves for the account list; and WHEN the box holds anything else, or the confirmation is
  cancelled, THEN nothing is sent and the account is exactly as it was, still active and still listed.
- **ACC-S60** *(R60)* GIVEN 53 transactions in one account, WHEN the account's panel of them is read
  with no size named, THEN it holds the first twenty in `ACC-R35`'s own order and names 53 in total, and
  the second page holds the next twenty with none repeated and none missed; and WHEN a text narrowing is
  applied, THEN only the rows that match it are answered and the total is the narrowing's own; and WHEN
  a Viewer reads the same panel, THEN it draws no tick column, no act on a row and no bulk press.
- **ACC-S61** *(R61)* GIVEN a transaction described "Northfield Coffee Roasters" of −41.20 in
  "Rewards Card" on 20 Nov 2026, WHEN its Delete is pressed, THEN nothing is deleted and the
  confirmation names that date, that description, that account and that amount; and WHEN Delete is
  pressed in the confirmation, THEN the row leaves the list and the account's balance; and WHEN Cancel is
  pressed instead, THEN the row is still listed and still counted in the balance.

- **ACC-S50** *(R52)* GIVEN an OFX file with a broken header or with no account block, WHEN it is
  imported, THEN it is refused with the reason and nothing is stored.
- **ACC-S51** *(R54)* GIVEN transactions across two months, WHEN the November filter is exported as
  CSV, THEN the file's rows are exactly the November transactions the member may see.
- **ACC-S52** *(R55, R46)* GIVEN an exported CSV, WHEN it is imported into an empty account of the
  same household, THEN the transactions are recreated with the same dates, amounts and descriptions,
  and importing it a second time creates nothing.
- **ACC-S53** *(R56, R46)* GIVEN a transaction imported from a file and then deleted, WHEN the same
  file is imported again, THEN that transaction is restored — it is in the account again under the
  same id, with every value it had, a category a member had set among them, unchanged — the report
  names it restored and not a duplicate, and the account still holds one row of that identity, not
  two.
- **ACC-S62** *(R62)* GIVEN the transactions list, the active accounts list and one account's recent
  transactions, WHEN each table is drawn, THEN the heading of its money column is right-justified, so it
  sits over the figures beneath it and not over the width to their left.

### 4.10 Renaming an account, and the name the bank calls it (`ACC-R63` to `R64`, added 2026-12-09)

- **ACC-S63** *(R63)* GIVEN a shared account `sam` owns and a shared account another member owns, WHEN
  `sam` renames the account they own, THEN it reads back under the new name and the old name is free;
  WHEN a Member who owns neither renames the other member's account, THEN it is refused and the name is
  unchanged; WHEN an `OWNER` of the household renames it, THEN it changes and the audit trail holds one
  record naming the name before and the name after; WHEN the new name is one another active account
  already holds, compared without regard to case, THEN it is refused; WHEN the new name is the account's
  own, differently capitalised, THEN it is accepted; and WHEN a `VIEWER` asks, THEN the request is
  refused by role without storing anything.
- **ACC-S64** *(R63, R14)* GIVEN a linked account renamed to "Personal Loan", WHEN the connection's
  next sync runs and reports the account again, THEN the Spendle account still reads "Personal Loan" and
  the name the source reported for it is exactly what it was.
- **ACC-S65** *(R63, R06)* GIVEN an archived account, WHEN a rename is attempted, THEN it is refused and
  the account's name is exactly as it was.
- **ACC-S66** *(R64)* GIVEN a manual account and a linked account whose connection has reported a name
  for it, WHEN each account's page is read, THEN the linked account's page shows the reported name
  beside the member's own, and the manual account's page shows no reported name.

### 4.11 The tags a transaction carries (`ACC-R67` to `R70`, added 2026-12-10)

- **ACC-S67** *(R67, R68)* GIVEN a synced transaction and an imported transaction, WHEN a Member adds a
  tag to each, THEN both carry it; and WHEN the same sync runs again, THEN both still carry it.
- **ACC-S68** *(R69)* GIVEN a transaction carrying the global tag "Horse" and the "Dining" tag
  "Takeout", WHEN its category is changed to "Groceries", THEN it carries "Horse", no longer carries
  "Takeout", and the trail holds the removal.
- **ACC-S69** *(R69)* GIVEN a transaction carrying the global tag "Horse" and the "Dining" tag
  "Takeout", WHEN the read that would change its category to "Groceries" is answered, THEN it names
  "Takeout" as a tag the act would remove and nothing has changed yet.
- **ACC-S70** *(R70)* GIVEN a transaction carrying the global tag "Horse" and the "Dining" tag
  "Takeout", WHEN a split is set on it, THEN it carries "Horse", no longer carries "Takeout", and the
  trail holds the removal.
- **ACC-S71** *(R67, R68)* GIVEN an active Viewer and a transaction carrying a tag, WHEN the Viewer
  reads the row, THEN its tags are returned; and WHEN the Viewer adds or removes one, THEN each attempt
  is refused by role and nothing is stored.

### 4.12 The acts that remove something ask first (`ACC-R71`, added 2026-12-12)

- **ACC-S72** *(R71, R59)* GIVEN an account that may be archived, WHEN *Archive* is pressed in the
  accounts list, THEN the account is still in the list and the account's own confirmation is drawn with
  the act's word to be typed; and WHEN that word is typed and the act's own control is pressed, THEN the
  account leaves the list. *(Added on 2026-12-12 by
  `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*
- **ACC-S73** *(R71)* GIVEN an account a member may read, WHEN *Remove* is pressed on that member's
  access, THEN the access is still granted and a confirmation names the member; and WHEN the
  confirmation's own press is made, THEN the access is gone and the account holds one grant fewer.
  *(Added on 2026-12-12 by the same amendment.)*
- **ACC-S74** *(R71, R27)* GIVEN two transactions linked as a transfer, WHEN *Unlink* is pressed on
  either of them, THEN the link still stands and a confirmation names the act; and WHEN the
  confirmation's own press is made, THEN the link is gone and both transactions stay. *(Added on
  2026-12-12 by the same amendment.)*
- **ACC-S85** *(R18, R80)* GIVEN a stored row of origin `SYNC` whose category, payee and note a member set,
  WHEN a sync marks it `CHANGED` and later `WITHDRAWN`, THEN its date, amount, description, category, payee
  and note are unchanged and its read carries `WITHDRAWN` and the time of that mark; and WHEN a later sync
  names it as `CHANGED` again, THEN the mark stays `WITHDRAWN`; and GIVEN a member's own edit of the row,
  THEN the mark is not among the fields it may change. *(Added on 2026-12-16 by
  `docs/amendments/002-accounts-transactions-a-row-the-bank-changed-or-withdrew.md`.)*
