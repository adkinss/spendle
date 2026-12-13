# Child Specification 004: Categories & Rules

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `CAT`
- **Status:** draft for the user's approval, 2026-11-28.
- **Amended:** 2026-12-07 by the user's approval of
  `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md`, which amended `CAT-R33` and
  added `CAT-S36`: money that comes in with no category is reported apart from uncategorized spending.
- **Owns:** the category set, its defaults and its lifecycle, the rules that assign a category, the
  review queue for what no rule could categorize, and the monthly category totals the dashboard,
  forecast and insights read.

> **Version 1 has no budgets.** There is no planned amount per category and no rollover. Spending is
> compared with the household's own history and its forecast (`specs/000-vision.md` section 5).

---

## 1. Scope

This specification covers how a transaction gets a category and how a category's spending is measured
per month. It does not cover transactions, splits or imports (002), the connection (003), bills (005),
the forecast (006), the rules that produce insights (007), or the dashboard's composition (008).

**Out of scope:** budgets and spending targets, sub-categories and category trees, per-merchant
memory beyond the rules here, and a rule whose action spans several categories. **Tags** are
`specs/013-tags.md`'s: a transaction carries any number of them, and no figure of this specification is
built from one. *(Amended on 2026-12-10 by
`docs/amendments/004-categories-tags-and-a-category-delete.md`: this line used to name tags as out of
scope, and `013` now owns them.)*

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Kind** — a category is either `INCOME` or `EXPENSE`, and its kind never changes.
- **Uncategorized** — a transaction with no category. It is shown on screen as a state and is not a
  category row.
- **Spending** — the sum of a category's `EXPENSE` amounts in a period, in minor units. A refund
  carries a positive amount and so reduces spending rather than counting as income.

---

## 3. Requirements

### 3.1 The category set

- **CAT-R01** A category SHALL have: an id, the household id, a name, a kind (`INCOME` | `EXPENSE`), a
  color, and a creation time (`SPD-R05`).
- **CAT-R02** A category's name SHALL be 1 to 40 characters and SHALL be unique within the household
  without regard to case, across both kinds.
- **CAT-R03** Setup SHALL create the household's first categories: the `INCOME` set "Salary" and
  "Other Income", and the `EXPENSE` set "Groceries", "Dining", "Housing", "Utilities",
  "Transportation", "Insurance", "Health", "Entertainment", "Shopping", "Subscriptions", "Fees" and
  "Other Spending". Each SHALL be renameable, recolorable and deletable like any other.
- **CAT-R04** A household SHALL hold at most 100 categories, and creating one beyond that SHALL be
  refused naming the limit.
- **CAT-R05** A category's color SHALL come from the project's chart palette, and two categories MAY
  share a color.
- **CAT-R06** An `ACTIVE` member SHALL be able to create and rename a category, and a `VIEWER` SHALL
  NOT (`IDN-R12`).
- **CAT-R07** A category's kind SHALL NOT change after it is created. Moving a category's transactions
  to a category of the other kind SHALL be refused, naming both kinds.
- **CAT-R08** Deleting a category SHALL require a target of either another category of the same kind
  or uncategorized, SHALL move every transaction, every split part, every rule condition and every
  bill that names it, SHALL move every tag tied to it to that target — or make it global when the
  target is uncategorized (`TAG-R18`) — and SHALL happen in one transaction (`SPD-R26`). A transaction
  and a bill MAY move to uncategorized, because each may carry no category (`ACC-R18`, `BIL-R10`); a
  split part and a rule condition SHALL NOT, because each has to name one (`ACC-R31`, `CAT-R12`), so a
  delete whose target is uncategorized while either of those names the category SHALL be refused rather
  than guessed at. *(Widened on 2026-12-08 by `docs/amendments/005-bills-and-a-category-delete.md`: a
  bill is the fourth kind of row that names a category, added by `BIL-R10` after `004` was written.
  Widened again on 2026-12-10 by
  `docs/amendments/004-categories-tags-and-a-category-delete.md`: a tag tied to the category is the
  fifth kind, and it moves rather than being removed, so no transaction loses a tag.)*
- **CAT-R09** A delete whose target is a category of the other kind SHALL be refused (`CAT-R07`), and
  a delete with no target SHALL be refused rather than guess.
- **CAT-R10** Every category change — create, rename, recolor, delete with its target — SHALL be
  recorded in the audit trail with the acting member (`IDN-R51`).
- **CAT-R11** Every member SHALL read the same category set, with the same names and colors.

### 3.2 Rules that assign a category

- **CAT-R12** A rule SHALL have: an id, the household id, a category, a priority (an integer unique
  within the household), a state (`ACTIVE` | `PAUSED`), and at least one condition.
- **CAT-R13** A rule's conditions SHALL be drawn from: a description test (`CONTAINS` | `EQUALS` |
  `STARTS_WITH`, compared without regard to case or punctuation), a payee test (the same three
  operators), an amount range (a minimum and a maximum in minor units, either optional), and an
  account. Several conditions on one rule SHALL all have to hold.
- **CAT-R14** A rule's description and payee tests SHALL be compared against a normalized form of the
  text, and matching SHALL NOT change the stored description (`ACC-R24`).
- **CAT-R15** Rules SHALL be applied in priority order, lowest first, and the first match SHALL win;
  the remaining rules SHALL NOT be evaluated for that transaction.
- **CAT-R16** A rule SHALL be applied when a transaction is created — by hand, by import or by sync —
  and SHALL be applied only when the transaction has no category at that moment and has not been left
  uncategorized on purpose (`ACC-R22`, `CAT-R36`, `CAT-R27`).
- **CAT-R17** A rule SHALL NEVER overwrite a category a member has set (`CAT-R36`), and no import or
  sync SHALL apply one to a transaction that already carries a category (`SPD-R18`).
- **CAT-R18** A member SHALL be able to create a rule from an existing transaction, prefilling its
  conditions from that transaction's description, payee and account.
- **CAT-R19** A `VIEWER` SHALL NOT create, change, pause or delete a rule (`IDN-R12`).
- **CAT-R20** Applying a rule to transactions that already exist SHALL be explicit: Spendle SHALL
  first report how many transactions it would change, SHALL apply it only on a second confirmation,
  and SHALL record the count and the rule in the audit trail.
- **CAT-R21** An application of `CAT-R20` SHALL be undoable as one act, restoring the previous
  category of every transaction it changed (`SPD-R28`).
- **CAT-R22** An application of `CAT-R20` SHALL skip any transaction whose category a member has set
  (`CAT-R36`), any transaction that carries a split (`ACC-R31`), and any transaction carrying a tag tied
  to a category other than the rule's own (`TAG-R19`), and the report SHALL say how many it skipped for
  each reason. *(Amended on 2026-12-10 by
  `docs/amendments/004-categories-tags-and-a-category-delete.md`, which added the third reason.)*
- **CAT-R23** An application of `CAT-R20` SHALL run over the transactions the acting member may see
  and SHALL NOT count or change a transaction they may not see (`ACC-R12`).
- **CAT-R36** A transaction SHALL record how its category came to be set: `MEMBER` when a member set or
  changed it (`ACC-R22`), `RULE` when a rule did (`CAT-R16`, `CAT-R20`), `REVIEWED` when a member
  explicitly left it uncategorized (`CAT-R27`), and nothing at all while nothing has set one. The value
  SHALL travel with the category it describes — `MEMBER` and `RULE` only ever with a category,
  `REVIEWED` only ever without one — and no rule, and no application of one, SHALL change a transaction
  whose value is `MEMBER`. *(Added on 2026-12-02 by the user's approval of
  `docs/amendments/004-categories-a-member-set-it.md`, which slice 4.4 needed: `CAT-R17` and `CAT-R22`
  turn on telling a category a member set from one a rule set, and the schema held no such fact.)*
- **CAT-R37** A category setup creates for a household SHALL record the name `CAT-R03` gave it, and
  that recorded name SHALL NOT change when the category is renamed. Every other category SHALL record
  nothing, because there is no name setup gave it. *(Added on 2026-12-03 by the user's approval of
  `docs/amendments/004-the-name-setup-recorded.md`, which slice 7.3 needed: `INS-R20` reads spending in
  the "Fees" category setup made and has the rule keep working when that category is renamed, and
  nothing recorded which row setup made as "Fees".)*

### 3.3 The review queue

- **CAT-R24** A transaction that no rule categorized SHALL appear in a "To review" queue, and the
  queue SHALL be ordered by date descending and SHALL be scoped to what the viewer may see.
- **CAT-R25** One action in the queue SHALL set a transaction's category, or leave it uncategorized on
  purpose (`CAT-R27`), and a row of the queue SHALL offer two actions: an Edit control that opens that
  transaction's own editor (`CAT-R42`), which is where its category and its tags are set, and, as a
  second choice, to create a rule from that transaction (`CAT-R18`). A category SHALL be recorded only
  when the member takes an action: a choice in the bar over the chosen rows records nothing until that
  bar's press (`CAT-R40`), and a choice in the transaction's editor records nothing until the editor's
  own Save (`ACC-R22`). The action SHALL be available over several chosen rows at once (`CAT-R40`).
  *(Amended on 2026-12-12 by the user's approval of
  `docs/amendments/004-categories-the-row-edits-and-the-bar-answers.md`: the queue's row offers its
  editor rather than a picker and a Save of its own, and the bar over the chosen rows is what records a
  choice.)*
- **CAT-R26** The queue SHALL show a count of how many transactions await review, and the count SHALL
  reach zero only when every transaction in the viewer's scope carries a category.
- **CAT-R27** A transaction a member has explicitly left uncategorized SHALL leave the queue, and an
  explicit act SHALL be how it leaves: a rule cannot do it (`CAT-R17`).
- **CAT-R28** A `VIEWER` SHALL read the queue and SHALL NOT change a transaction from it
  (`IDN-R12`).
- **CAT-R38** The queue SHALL be readable page by page with a stable order, so paging never repeats or
  skips a row (`CAT-R24`'s order and scope, said of a page). The read SHALL take a page size — 10, 20, 50,
  100 or 500, and 20 when none is named — and the page to answer with, and SHALL answer with that page's
  rows, the shape of the page, and the total number of rows the read holds. `CAT-R26`'s count SHALL be
  reported beside them and SHALL be the count over the whole scope, unchanged by which page is read and by
  what the read was narrowed to.
- **CAT-R39** The queue SHALL be narrowable by a text found in a waiting transaction's description, payee
  or note (`ACC-R36`'s text, said of the queue), by an account, by a source, by a range of posted dates and
  by a range of amounts. A narrowing SHALL change which rows are answered and SHALL NOT change `CAT-R26`'s
  count; a narrowing that holds no row SHALL be answered as a list of no rows rather than as an empty
  queue (`SPD-R25`).
- **CAT-R40** A member SHALL be able to answer several chosen rows at once — to set one category for a
  chosen set of them (`ACC-R22`, `CAT-R36`'s `MEMBER`), to leave a chosen set uncategorized on purpose
  (`CAT-R27`), and to add one or more tags to a chosen set (`TAG-R23`) — and each row's act SHALL be
  applied and recorded as that row's own act. The bar's own picker SHALL hold *Uncategorized* as its first
  entry, above *Choose a category…* and above every category, so a member chooses the leaving there and
  the bar's press records it, and the press SHALL be offered only while the picker holds a category or
  *Uncategorized*: a tag list rides with that choice rather than standing in for it. A row that is
  refused SHALL NOT stop the others, and the answer SHALL name each refused row with its refusal, so a
  member is never told an act they did not get took place; a row whose tag add is refused SHALL be
  refused whole, so the answer never reports a row it answered by half. Only the rows a member chose SHALL
  be answered, and a `VIEWER` SHALL answer none (`CAT-R28`). *(Amended on 2026-12-12 by
  `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md`: the press may carry tags,
  and the leaving is chosen in the picker rather than by a press of its own.)*
- **CAT-R41** The queue's table SHALL draw the same columns on every page, whatever words a page's rows
  carry: its column widths SHALL be taken from the table's heading row (`table-layout: fixed`) rather
  than from the rows beneath it, and the description's column SHALL be the one that takes the width the
  fixed columns leave. The last column, which holds **a row's two actions**, SHALL be no wider than they
  need, and its controls SHALL be right-justified so the column's right edge sits over the pager's
  buttons below it. *(Added on 2026-12-07 by the user's approval of
  `docs/amendments/004-categories-the-review-queue-table-columns.md`, which the member's report of the
  *Waiting* table's shifting columns and last-column gap needed. Amended on 2026-12-10 by
  `docs/amendments/004-categories-tags-and-a-category-delete.md`: the row's third press is the Edit
  control of `CAT-R42`. Amended on 2026-12-12 by
  `docs/amendments/004-categories-the-row-edits-and-the-bar-answers.md`: the column holds the row's two
  actions rather than its picker and its three presses.)*
- **CAT-R42** A row of the queue SHALL offer an Edit control that opens that transaction's own editor,
  drawn as the icon the transactions list uses for its own edit (`SPD-R37`), placed **before the row's
  *Make a rule***; a `VIEWER` SHALL NOT be offered it (`CAT-R28`). *(Added on
  2026-12-10 by `docs/amendments/004-categories-tags-and-a-category-delete.md`: the editor is where a
  member adds and removes a transaction's tags for now. Amended on 2026-12-12 by
  `docs/amendments/004-categories-the-row-edits-and-the-bar-answers.md`: it is placed before the row's
  *Make a rule*, which the row's picker and its Save stood between.)*
- **CAT-R43** Deleting a rule SHALL be confirmed before it is sent, from the rules table and from the
  rule's own page alike: the confirmation SHALL name the rule by what it matches and the category it
  gives, SHALL send nothing on its own, and SHALL say that the categories the rule already gave stay as
  they are. A cancelled confirmation SHALL send nothing. *(Added on 2026-12-12 by
  `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

### 3.4 Monthly totals, which the forecast and dashboard both read

- **CAT-R29** A category's monthly spending SHALL be computed from the transactions of the month, with
  a split counted by its parts (`ACC-R31`), and SHALL be returned in minor units (`SPD-R01`).
- **CAT-R30** A category's monthly spending SHALL exclude the parts of a transfer (`ACC-R28`), the
  funding of a paid-through link (`ACC-R74`) and every transaction marked "leave out of reports"
  (`ACC-R23`), and SHALL be computed in the household's time zone (`SPD-R06`). *(Amended on 2026-12-12
  by `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **CAT-R31** A category's monthly income SHALL be computed the same way from its `INCOME` amounts,
  and income and spending SHALL never be netted against each other.
- **CAT-R32** The answer for a month SHALL name the month, the household time zone, the count of
  transactions it covers, and any part of the viewer's scope it could not read, so an incomplete
  figure is never shown as a complete one (`SPD-R25`).
- **CAT-R33** Uncategorized spending SHALL be reported separately from the categories, and money
  coming in with no category SHALL be reported separately from that spending, so the two are never
  netted against each other (`CAT-R31`), and an incomplete categorization is visible rather than
  hidden (`SPD-R25`). *(Amended on 2026-12-07 by
  `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md`, which added the money coming
  in with no category.)*
- **CAT-R34** A category's monthly figure SHALL be reproducible from the API, and the same figure
  SHALL be returned to the dashboard's panel and to the forecast (`SPD-R36`).
- **CAT-R35** A month's category totals SHALL cover exactly the accounts the viewer may read, so two
  members who may read the same accounts receive identical figures, and the categories endpoint, the
  dashboard and the forecast SHALL return the same figures for the same viewer (`SPD-R36`). A total
  SHALL NOT be described as incomplete because of an account the viewer may not read, because that
  would reveal a private account exists (`ACC-R11`).


---

## 4. Acceptance Scenarios

### 4.1 The category set

- **CAT-S01** *(R03, R01, R02)* GIVEN a household created by setup, WHEN its categories are read,
  THEN "Salary" and "Other Income" are `INCOME`, the twelve expense names of `CAT-R03` are `EXPENSE`,
  each has a color from the palette, and every name is unique without regard to case.
- **CAT-S02** *(R02)* GIVEN a category named "Groceries", WHEN another is created as "groceries", THEN
  it is refused and the count is unchanged.
- **CAT-S03** *(R06, R12)* GIVEN an active `MEMBER` and an active `VIEWER`, WHEN each creates a
  category, THEN the Member's is created and the Viewer's is refused with no row stored.
- **CAT-S04** *(R04)* GIVEN a household with 100 categories, WHEN a Member creates one more, THEN it
  is refused naming the limit.
- **CAT-S05** *(R06, R10)* GIVEN a category "Groceries", WHEN a Member renames it and changes its
  color, THEN both change and the audit trail holds one record of each act with the Member named.
- **CAT-S06** *(R07, R09)* GIVEN an `INCOME` category "Salary" and an `EXPENSE` category "Groceries",
  WHEN "Groceries" is deleted with "Salary" as its target, THEN it is refused naming both kinds and
  nothing moves.
- **CAT-S07** *(R08)* GIVEN an `EXPENSE` category "Dining" with 12 transactions, 2 split parts and one
  rule condition, WHEN it is deleted with "Groceries" as its target, THEN every transaction and part
  now names "Groceries", the rule now names "Groceries", "Dining" is gone, and the audit trail holds
  the target.
- **CAT-S08** *(R08, R09)* GIVEN an `EXPENSE` category with transactions, WHEN it is deleted with
  uncategorized as its target, THEN its transactions carry no category, and WHEN a delete is
  attempted with no target, THEN it is refused.
- **CAT-S09** *(R11, R35)* GIVEN an Owner, a Member and a Viewer, WHEN each reads the category list,
  THEN all three receive the same names and colors.

### 4.2 Rules that assign a category

- **CAT-S10** *(R16)* GIVEN a rule for "Groceries" matching description `STARTS_WITH "WHOLE FOODS"`,
  WHEN a transaction described "WHOLE FOODS MKT 104" is imported, THEN it carries "Groceries" when it
  is stored.
- **CAT-S11** *(R14)* GIVEN the rule of `CAT-S10`, WHEN a transaction described "Whole Foods, Mkt" is
  imported, THEN it matches, and its stored description is still exactly "Whole Foods, Mkt".
- **CAT-S12** *(R15)* GIVEN two rules that both match a transaction, at priority 10 for "Groceries"
  and priority 20 for "Shopping", WHEN the transaction is created, THEN it carries "Groceries" and
  the priority 20 rule was never applied to it.
- **CAT-S13** *(R17)* GIVEN a transaction a member has categorized as "Dining", WHEN a sync returns
  that same transaction and a rule for "Groceries" would match it, THEN it still carries "Dining".
- **CAT-S14** *(R12, R13)* GIVEN a rule with an amount range of -5000 to -1000 and an account, WHEN a
  transaction of -3000 in that account is created, THEN the rule matches; WHEN one of -7000 in that
  account is created, THEN it does not.
- **CAT-S15** *(R19, R06)* GIVEN an active `VIEWER`, WHEN they attempt to create, pause or delete a
  rule, THEN each is refused by role.
- **CAT-S16** *(R18)* GIVEN a synced transaction, WHEN a Member creates a rule from it, THEN the rule's
  conditions are prefilled from its description, payee and account, and the rule carries a priority.
- **CAT-S17** *(R20)* GIVEN 40 existing transactions the rule would match, WHEN the rule is applied,
  THEN the first request reports 40 and changes nothing, and only the confirmed second request changes
  them.
- **CAT-S18** *(R22)* GIVEN 40 matching transactions of which 5 carry a category a member set, WHEN
  the rule is applied to them, THEN 35 change, 5 are reported as skipped, and no set category changed.
- **CAT-S19** *(R21)* GIVEN a rule applied to 35 transactions, WHEN the application is undone, THEN
  every one of the 35 carries the category it had before and the rest are unchanged.
- **CAT-S20** *(R23, R12)* GIVEN a Member who may see one of two accounts, WHEN a rule is applied to
  existing transactions, THEN it counts and changes only the transactions of that account.
- **CAT-S21** *(R15)* GIVEN rules at priorities 10, 20 and 30, WHEN the priority 10 rule is paused,
  THEN a transaction it would have matched is matched by the priority 20 rule instead, and a
  transaction it had matched before it was paused keeps its category; WHEN two rules are given the
  same priority, THEN the second is refused.


### 4.3 The review queue

- **CAT-S22** *(R24, R26)* GIVEN 3 synced transactions, one matched by a rule and two not, WHEN the
  queue is read, THEN it holds the 2 uncategorized ones newest first and reports a count of 2.
- **CAT-S23** *(R25)* GIVEN a transaction in the queue, WHEN a Member sets its category from the
  queue, THEN it leaves the queue and the count falls by one.
- **CAT-S24** *(R27)* GIVEN a transaction in the queue, WHEN a Member explicitly leaves it
  uncategorized, THEN it leaves the queue and no rule fills it in on the next sync.
- **CAT-S25** *(R28)* GIVEN a `VIEWER`, WHEN they read the queue, THEN it is returned; WHEN they set a
  category from it, THEN the attempt is refused.
- **CAT-S32** *(R38, R24, R26)* GIVEN 120 transactions waiting for a category over the accounts a member
  may read, WHEN the queue is read with a page size of 50, THEN the answer names 120 rows in total, the
  count is 120, and the first page holds the 50 newest; and WHEN the next page is read, THEN it holds the
  next 50 with none of the first page repeated and none of the 120 missed; and GIVEN one waiting row lies
  in an account the member may not read, THEN it is in no page and in no total.
- **CAT-S33** *(R39, R26)* GIVEN a queue of 12 waiting rows of which 4 say "Madrones" and 8 do not, WHEN it
  is narrowed by the text "Madrones", THEN only the 4 are answered, the count is still 12, and the page's
  shape is the 4's; and WHEN it is narrowed by a text nothing holds, THEN the answer is no rows, the count
  is still 12, and the queue is not reported as empty (`SPD-R25`).
- **CAT-S34** *(R40, R25, R27, R28)* GIVEN 4 waiting rows a member has narrowed to and chosen, WHEN they
  are given "Dining" in one press, THEN all 4 carry "Dining" as a member's own setting and leave the
  queue, and no other transaction changes; and WHEN a chosen row is refused — it carries a category by the
  time the press lands — THEN the other 3 are answered, the refused row is named with its refusal, and
  nothing about it changed; and WHEN the same four rows are left uncategorized on purpose in one press,
  THEN each records `REVIEWED` as its own act and each leaves the queue; and WHEN a `VIEWER` presses
  either, THEN it is refused and nothing is stored (`ACC-S11`).
- **CAT-S35** *(R41)* GIVEN two pages of the queue whose rows carry descriptions of different lengths,
  WHEN each page is drawn, THEN every column of the first page has the width of the same column of the
  second — the description column taking what the fixed columns leave — and the last column is only as
  wide as its **presses** need, with those presses right-justified. *(Amended on 2026-12-12 by
  `docs/amendments/004-categories-the-row-edits-and-the-bar-answers.md`: the last column holds the row's
  two actions rather than its picker and its three presses.)*
- **CAT-S40** *(R40, R27)* GIVEN 3 waiting rows a member has chosen, WHEN the bar's picker holds
  *Uncategorized* and the press is made, THEN all 3 carry no category, each recorded as left uncategorized
  on purpose (`CAT-R27`), and all 3 leave the queue; and GIVEN the picker holds neither a category nor
  *Uncategorized*, THEN the press is not offered. *(Added on 2026-12-12 by
  `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md`.)*

### 4.4 Monthly totals

- **CAT-S26** *(R29)* GIVEN a month with "Groceries" transactions of -5000, -2500 and a split of
  -3000 into -2000 "Groceries" and -1000 "Dining", WHEN the month's totals are read, THEN "Groceries"
  is -9500 and "Dining" is -1000, in minor units.
- **CAT-S27** *(R30)* GIVEN a transfer pair of -5000 and +5000 between two accounts and a "leave out
  of reports" transaction of -2000, WHEN the month's spending is read, THEN neither the transfer nor
  the -2000 appears in any category's figure.
- **CAT-S28** *(R31)* GIVEN a refund of +1500 in "Shopping" and a purchase of -4000 in the same
  category, WHEN the month's totals are read, THEN "Shopping" spending is -2500 and income is
  unchanged.
- **CAT-S29** *(R32, R33, R25)* GIVEN 5 uncategorized transactions and a household time zone of
  `America/New_York`, WHEN the month's totals are read, THEN the answer names the month and the zone,
  reports the count of transactions it covers, and reports the uncategorized spending separately from
  every category.
- **CAT-S30** *(R34, R35)* GIVEN a month of transactions, WHEN the totals are read once by the
  category endpoint, once by the dashboard's panel and once by the forecast, THEN all three return
  the identical figure for each category; GIVEN two members who may read the same accounts, THEN both
  receive those figures, and GIVEN a member whose private account carries spending, THEN their figures
  include it and another member's do not.
- **CAT-S31** *(R37)* GIVEN a household setup made, WHEN "Fees" is renamed to "Bank charges", THEN
  the category still records the name setup gave it, and a read that looks a category up by that
  recorded name still answers with that category's id.
- **CAT-S36** *(R33)* GIVEN November rows of -4000 and +50000 with no category, WHEN the month's totals
  are read, THEN uncategorized spending is -4000, uncategorized money in is +50000, neither is in the
  other, and the count of uncategorized rows is 2. *(Added on 2026-12-07 by
  `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md`.)*
- **CAT-S37** *(R08, R10)* GIVEN a bill that names "Dining", WHEN "Dining" is deleted with a target
  category of the same kind, THEN the bill names the target and stays; and GIVEN the same bill, WHEN
  "Dining" is deleted with uncategorized as its target, THEN the bill carries no category and stays.
  *(Added on 2026-12-08 by `docs/amendments/005-bills-and-a-category-delete.md`, its Reading A.)*
- **CAT-S38** *(R08)* GIVEN the category "Dining" with 2 tags tied to it and 3 transactions carrying
  one of them, WHEN "Dining" is deleted with "Groceries" as its target, THEN both tags carry
  "Groceries" and the 3 transactions keep them; and WHEN the same is done with uncategorized as the
  target, THEN both tags are global and the transactions keep them. *(Added on 2026-12-10 by
  `docs/amendments/004-categories-tags-and-a-category-delete.md`.)*
- **CAT-S39** *(R42)* GIVEN a Member reading the queue and a Viewer reading it, WHEN each row is
  drawn, THEN the Member's row offers an Edit control that opens that transaction's editor and the
  Viewer's does not. *(Added on 2026-12-10 by the same amendment.)*
- **CAT-S42** *(R30)* GIVEN a purchase of −2500 in "PayPal" categorized Dining and its funding of −2500
  in "Everyday Checking" categorized Shopping, linked as paid through, WHEN the month's spending is
  read, THEN Dining holds −2500, Shopping holds nothing from the funding, and the month's spending holds
  the −2500 once. *(Added on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*

### 4.5 The act that removes asks first (`CAT-R43`, added 2026-12-12)

- **CAT-S41** *(R43)* GIVEN a rule that matches `WHOLE FOODS` and gives *Groceries*, WHEN its Delete is
  pressed in the rules table, THEN the rule is still in the table and a confirmation names its
  conditions and its category; and WHEN the confirmation's own press is made, THEN the rule is gone;
  and WHEN the confirmation is cancelled instead, THEN nothing is sent and the rule is unchanged.
  *(Added on 2026-12-12 by `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

