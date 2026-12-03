# An amendment to `004-categories.md`: the name setup recorded for a category

**Status: approved by the user on 2026-12-03, by their answer to the question slice 7.3 put, and being
applied to `specs/004-categories.md` now.** The proposal below was written by slice 7.3, whose
`INS-R20` hangs on a fact the schema did not store; the user chose it over the cheaper reading
(match the name "Fees" as it stands) and over the no-column reading (infer the setup set from the
household's creation instant). The comment that follows each requirement in the spec records the same
date and the approval, as slice 4.4's amendment does.

## What `INS-R20` has to make true

- **`INS-R20`** — "`BANK_FEES`: spending in the "Fees" category that setup created (`CAT-R03`),
  tracked by that category's id **so renaming it keeps the rule working**, over the last 90 days."

The rule already tracks the category by its id: its row is a category id, the finding's deduplication
key is built from it (`BANK_FEES:category-fees`), and a rename therefore keeps the insight a member had
dismissed. What has no answer today is the step before it: **which id is the category setup made as
"Fees"?**

## Why it cannot hold as it stands

`CAT-R03` has setup create a category *named* "Fees", and it has that name behave like any other — a
member may rename it (`CAT-R02`). Nothing records what setup called it:

| Where it would be | What it holds today |
|---|---|
| `categories` | id, household, name, `name_key` (a generated `lower(btrim(name))`), kind, color, created at (`spendle.categories.adapters.tables`). Every one of the fourteen rows setup makes is ordinary, and no column says "this one is Fees". |
| The id itself | Minted from the clock, as every id is (`SPD-R05`), so it is random and nothing knows which random id was Fees (`categories/adapters/starting.py`). |
| Setup's own act | `setup.py` writes the audit trail with the household name and the time zone and nothing else, and the default set is written through the ordinary categories writer. |
| Anywhere else | Nothing. The only precedent for identifying a category by something other than its name is the bills area's income categories, which are found by the `kind` column (`SqlIncomeCategories`) — and "Fees" has no column of its own. |

So a read can find the row only by the name it happens to have, and `INS-R20`'s own purpose — "so
renaming it keeps the rule working" — is exactly what that lookup gives up: rename "Fees" and the rule
goes silent until it is renamed back.

## The wording that is proposed

```diff
+ - **CAT-R37** A category setup creates for a household SHALL record the name `CAT-R03` gave it, and
+   that recorded name SHALL NOT change when the category is renamed. Every other category SHALL
+   record nothing, because there is no name setup gave it.
```

`CAT-R37` is a new number; `R01` to `R36` are taken and none is reused.

It adds one scenario, `CAT-S31`, because this is the first fact in the file that only a rename can
show: `CAT-S01` reads the set back by the names it still has, and every other scenario of `004` is
about a name a member can change.

```diff
+ - **CAT-S31** *(R37)* GIVEN a household setup made, WHEN "Fees" is renamed to "Bank charges", THEN
+   the category still records the name setup gave it, and a read that looks a category up by that
+   recorded name still answers with that category's id.
+```

## What the wording costs, in the schema

One revision, `0016_the_name_setup_recorded`, doing three things to `categories`:

1. **`default_name`** — text, nullable, holding the name `CAT-R03` gave the row. Nullable, because
   `CAT-R37` says every other category records nothing: a member-made category has no name setup gave
   it, and nothing may invent one.
2. **A check that it is a name when it is there** — `default_name IS NULL OR (default_name =
   btrim(default_name, ...) AND char_length(default_name) BETWEEN 1 AND 40)`, the shape `CAT-R02`
   holds a name to, so the recorded name cannot be a blank or a tab.
3. **A partial unique index**, `uq_categories_the_name_setup_recorded`, over `(household_id,
   default_name)` where `default_name IS NOT NULL`: one row per household per name setup gave, which
   is what makes the lookup one answer rather than a list, and what refuses a second "Fees" however a
   row came by that name. Partial, because the null rows — every member-made category — are not names
   setup gave and must not collide with one another.

**Only the setup writer writes it.** `spendle.categories.adapters.starting.SqlStartingCategories`
already writes the spec's own names, kinds and colours from `DEFAULT_CATEGORIES` rather than through
`new_category`; it now records each row's name beside it, and the ordinary writer writes nothing — so
"which categories have a name setup gave them" is answered by setup and by nothing else. The domain's
`Category` record does not gain the field: a category a member reads is its name, its kind and its
colour, and a fact only setup and one rule of `007` care about does not belong in the record every
screen carries.

The categories area also gains the read the insights area needs — `the id of the category setup
recorded this name for` — beside the income read of `SqlIncomeCategories`, so no area reads another's
metadata (`tests/unit/test_layering.py`) and the insights read is handed a port the composition root
builds.

## The two alternatives, and why they were not taken

- **Match the name as it stands** (`name_key = 'fees'`). No schema change at all, and it works until
  somebody renames the category — at which point the rule goes silent and its insight is withdrawn,
  which is precisely what `INS-R20` says must not happen. Cheapest, and it fails the requirement's own
  stated purpose.
- **Infer the set from the household's creation instant** (setup writes the set at the same instant it
  writes the household, so "the categories created then" is the set). No schema change, and it
  survives a rename, but it leans on an invariant no requirement states and no column records: a
  category created in that same instant by anything else would be swept in, and nothing would fail if
  setup were ever changed to write the set at another instant. Which row is which should be a column,
  not a coincidence of timestamps.

## What slice 7.3 asserts, once this is applied

- `CAT-S31` — the real setup route makes a household, the real rename act renames "Fees" to "Bank
  charges", and the row still records "Fees"; the lookup by that recorded name answers with that
  category's id, and a member-made category answers nothing.
- `CAT-R37` — held in `tests/integration/categories/test_schema.py` the way `CAT-R36` is: the shape of
  the recorded name, the one-per-household key, and that a null is allowed for every other row.
- `INS-R20` — the insights read finds the fees category through that read after a rename, and the
  `BANK_FEES` finding it produces keeps the same deduplication key across the rename.
