# An amendment to `004-categories.md`: how Spendle knows a member set a category

**Status: applied on 2026-12-02, by the user's instruction, to `specs/004-categories.md`.** The
proposal below was written by slice 4.4, whose requirements hang on a fact the schema did not store;
the user approved it as drafted — the smallest change that satisfies `CAT-R17`, `CAT-R22`, `CAT-R21`
and 4.5's `CAT-R27` together — and it is now the wording of those requirements. What changed,
exactly: `CAT-R36` is added, and `CAT-R16`, `CAT-R17` and `CAT-R22` each gain a cross-reference, with
`CAT-R22` gaining the split-row skip its own schema forces. Slice 4.4 builds on it and its note
records the run that proves each half. The alternative reading below was **not** taken.

## What slice 4.4 has to make true

- **`CAT-R17`** — "A rule SHALL NEVER overwrite a category a member has set".
- **`CAT-R22`** — "An application of `CAT-R20` SHALL skip any transaction whose category a member has
  set, and the report SHALL say how many it skipped for that reason."
- **`CAT-S18`** — "GIVEN 40 matching transactions of which 5 carry a category a member set, WHEN the
  rule is applied to them, THEN 35 change, 5 are reported as skipped."
- **`CAT-R21`** — "An application of `CAT-R20` SHALL be undoable as one act, restoring the previous
  category of every transaction it changed."

## Why they cannot hold as they stand

All four turn on knowing, for one row, **whether a member set its category or a rule did**, and **what
that category was before the application**. Neither fact is stored anywhere:

| Where it would be | What it holds today |
|---|---|
| `transactions` | `category_id` alone — id, household, account, posted date, amount, description, payee, note, `category_id`, origin, source id, fingerprint, the leave-out flag, created at, deleted at, the import's file and member. No column says who put a category there (`spendle.accounts.adapters.tables`). |
| The audit trail | The acts of `IDN-R51` and `CAT-R10`. An edit to a transaction's category is **not** among the recorded kinds — the accounts area records a delete, a restore, a split written, a split cleared, an account deleted and an import, and nothing records a category set (`accounts/application/*.py`). |
| Anywhere else | Nothing. Only two writers ever put a value in `transactions.category_id`: a member's request (`CreateTransaction`, `EditTransaction` — `ACC-R22` puts four facts in the member's hands, `category_id` among them) and a rule (the `CAT-R16` seam of slice 4.3, in the accounts area and in the sync). There is no third source to infer from. |

So `CAT-R22`'s "a category a member has set" cannot be told apart from a category a rule set, and
`CAT-R21`'s undo has no record of what a transaction carried before an application ran. The fact is
missing, not merely unread.

There is a second, smaller gap in the same requirement: **a transaction that carries a split cannot be
given a category at all.** `0006`'s trigger and `ACC-R33` say a transaction carries a category or a
split and never both, so an application that matched a split row would be refused by the schema. No
requirement says what such an application should do with one, and `CAT-R22` names a single skip reason.
## The wording that is proposed

```diff
- - **CAT-R16** A rule SHALL be applied when a transaction is created — by hand, by import or by sync —
-   and SHALL be applied only when the transaction has no category at that moment (`ACC-R22`).
+ - **CAT-R16** A rule SHALL be applied when a transaction is created — by hand, by import or by sync —
+   and SHALL be applied only when the transaction has no category at that moment and has not been left
+   uncategorized on purpose (`ACC-R22`, `CAT-R36`, `CAT-R27`).

- - **CAT-R17** A rule SHALL NEVER overwrite a category a member has set, and no import or sync SHALL
-   apply one to a transaction that already carries a category (`SPD-R18`).
+ - **CAT-R17** A rule SHALL NEVER overwrite a category a member has set (`CAT-R36`), and no import or
+   sync SHALL apply one to a transaction that already carries a category (`SPD-R18`).

- - **CAT-R22** An application of `CAT-R20` SHALL skip any transaction whose category a member has set,
-   and the report SHALL say how many it skipped for that reason.
+ - **CAT-R22** An application of `CAT-R20` SHALL skip any transaction whose category a member has set,
+   and any transaction that carries a split (`ACC-R31`), and the report SHALL say how many it skipped
+   for each reason.

+ - **CAT-R36** A transaction SHALL record how its category came to be set: `MEMBER` when a member set
+   or changed it (`ACC-R22`), `RULE` when a rule did (`CAT-R16`, `CAT-R20`), `REVIEWED` when a member
+   explicitly left it uncategorized (`CAT-R27`), and nothing at all while nothing has set one. The
+   value SHALL travel with the category it describes — `MEMBER` and `RULE` only ever with a category,
+   `REVIEWED` only ever without one — and no rule, and no application of one, SHALL change a
+   transaction whose value is `MEMBER`.
```

`CAT-R36` is a new number; `R01` to `R35` are taken and none is reused. It adds no scenario: `CAT-S18`
already asserts exactly this fact from the outside ("5 are reported as skipped, and no set category
changed"), and `CAT-S13`, `CAT-S21` and slice 4.5's `CAT-S24` lean on it too.

## What the wording costs, in the schema

One revision, `0012_category_source_and_changes`, doing two things:

1. **`transactions.category_source`** — text, nullable, a check over `('MEMBER', 'RULE', 'REVIEWED')`,
   and a check that `MEMBER` and `RULE` come with a category while `REVIEWED` comes with none. Written
   wherever a category is written: `CreateTransaction` and `EditTransaction` write `MEMBER`, the
   `CAT-R16` seam writes `RULE`, and 4.5's "leave uncategorized" writes `REVIEWED`. A category delete
   that moves a row (`CAT-R08`) carries the value with it, and a move to *uncategorized* clears it,
   because nothing has set the row's state any more.
2. **`rule_application_changes`** — the categories area's own table, one row per transaction an
   application changed: the application id (minted by the act, so one act is one id rather than a
   timestamp), the household, the rule, the transaction, the category it was given, the category it had
   before, the member and the instant, and the undo's own instant. This is what `CAT-R21` restores
   from. The trail keeps the act itself — the rule, the count and the member, which is what `CAT-R20`
   asks for — but the trail cannot be the undo's source: `IDN-R53` lets only an `ACTIVE` Owner read it,
   and undoing is not an Owner's act alone (`CAT-R19`).

The accounts area's `transactions` table gains the column, so `accounts/adapters/tables.py` and that
area's schema test gain it too, and the categories area reads and writes it across a port of its own,
as it already does for the four columns a delete moves (`CAT-R08`, slice 4.2's `CategorisedRows`).


## The alternative, which is not recommended

Read `CAT-R17` and `CAT-R22` as **"a rule may only fill a transaction that carries no category at
all"**: no new column, and "skipped" means "already carries a category". It satisfies `CAT-S17` and
`CAT-S18` as written, and it is cheaper by one column.

It is not recommended for three reasons:

- **It makes the approved mock wrong, not merely different.** `apply-to-existing.html` draws the skip
  reason as "a member set this" against "already Groceries" — two reasons and not one — and its report
  counts 5 skipped *plus* 11 already carrying the rule's category, figures that only make sense if a
  category a *rule* set can be changed.
- **A rule could never be corrected.** A member who applies a rule, then spots that it assigned the
  wrong category and edits the rule, could not re-apply it: every row it touched carries a category, so
  every row is skipped. The only remedy left would be editing 40 transactions by hand.
- **4.5 needs the same fact anyway.** `CAT-R27` requires an explicit act to leave a transaction
  uncategorized that "a rule cannot do" — "no rule fills it in on the next sync" (`CAT-S24`) — and
  `review.html` draws it as "Left uncategorized on purpose, 26 Nov 2026, by Sam". A row that carries no
  category and no marker is indistinguishable from one a rule should fill in, so the fact arrives in
  4.5 whatever 4.4 decides; deciding it once, and once only, is the smaller change overall.

## What slice 4.4 would assert, either way

Written as tests named after the scenarios, over the real database and the real acts:

- `CAT-S16` — a rule created from a synced transaction carries that row's description, its payee and
  its account as conditions, and a priority of its own (`CAT-R18`).
- `CAT-S17` — the first request reports 40 and changes no row; the confirmed second request changes the
  40 and records one act in the trail naming the rule and the count (`CAT-R20`).
- `CAT-S18` — of 40 matching, the 35 eligible change and the 5 a member set do not, and the report
  names 5 skipped for that reason (`CAT-R22`).
- `CAT-S19` — undoing the application restores all 35 previous categories and touches no other row
  (`CAT-R21`).
- `CAT-S20` — a member who may see one of two accounts gets a report counting only their account, and
  the application changes only rows in it (`CAT-R23`).

## One thing in the approved mock to correct, whichever way this goes

`apply-to-existing.html` reads "Skipped, a member set the category **5**" beside a list of **5** rows
of which only **3** read "a member set this" and **2** read "already Groceries" — so the figure and the
list it is meant to explain disagree. The mock's four figures (40 would change, 5 skipped, 11 already
carrying, 2 accounts) are internally consistent; the list is the part that is not. Whichever reading is
approved, that list gets one reason per row and the report's figure gets the same reason attached, in
slice 4.7 where the screen is built.

