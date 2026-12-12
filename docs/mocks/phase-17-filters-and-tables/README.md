# Phase 17 mocks — the filters and the tables

These are the drawings of the user's request of 2026-12-12, and **the user approved this folder on
2026-12-12**, so the gate before any UI test or UI code (`.clinerules` section 7, `PLAN.md` section 5
step 2) is passed. The spec change the Tag filter needs is
`docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`, approved the same day and applied to
`specs/002` and `specs/013` in the same change that builds the filter. The decision is **D62** in
`PLAN.md`.

The request has five parts, and this folder draws all five:

1. The account's *Recent transactions* filter gains a **Tag** dropdown and is drawn in three rows.
2. The transaction list's filter gains a **Tag** dropdown and is drawn in three rows.
3. The categories table's *Category* column takes the table's spare width, so the *Actions* column sits
   at the table's right edge.
4. The sub-tabs under Settings → Categories read **Categories**, **Tags**, **Rules**.
5. The rules table's *Matches* column takes the table's spare width, so the *Actions* column sits at
   the table's right edge.

Parts 3, 4 and 5 are drawing changes: no specification word moves, and this sheet is their record.
Parts 1 and 2 add a filter, which `specs/013-tags.md` put out of scope in as many words, so they wait on
the amendment above.

## The words in these mocks

**The text follows ASD-STE100, Simplified Technical English**, the rules
`docs/mocks/phase-16-tags/README.md` states. This folder is written to the same rules so that the two
sheets read the same way, and
`scripts/check-ste-text.sh /workspace/docs/mocks/phase-17-filters-and-tables` reads it clean — *0
problems*, over all four pages. It is not yet one of the folders the check is pointed at in the gate:
that list is `docs/mocks/phase-16-tags/`, and `PLAN.md` names which folders are checked.

One word of the example data was chosen to keep the reading clean. The account is *Everyday Account*
rather than *Everyday Checking*, because the checker's list of allowed `-ing` names does not yet hold
*Checking*, the word the application gives a `CHECKING` account
(`frontend/src/features/accounts/wording.ts`). That is a false positive — a name, not an `-ing` noun —
and pointing the check at this folder is a change of its own, to which adding that name belongs.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-17-filters-and-tables
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets (`../phase-00-foundation/tokens.css` and `sheet.css`), the
tags phase's header-only shell and filter bar (`../phase-16-tags/nav.css`), and the categories phase's
sheet (`../phase-04-categories/categories.css`) for the second-level sub-navigation, the category
chips, a rule's priority and its condition list. `change.css` adds only what this change is: the
three-row filter grid, and the one column that takes the table's spare width.

**No token was added.** The tag colours a filter offers are the eight chart colours of `CAT-R05`.

## The pages

| Page | What it shows | Requirements and scenarios |
|---|---|---|
| `transactions-filters.html` | The transaction list's filter bar in three rows: Month, Account and the description search; Source, Category and **Tag**; the amount range and the two presses. The Tag dropdown follows the chosen category, so its list holds the global tags and the tags tied to that category. The month's figures and a page of rows stand under the bar. | `ACC-R36`, `TAG-R22`; `ACC-S33`, `TAG-S25` |
| `account-filters.html` | One account's *Recent transactions* panel with the same three-row bar: the description search, Category and **Tag**; Source, From and To; the amount range and the two presses. There is no month, because the panel is one account (`ACC-R60`). | `ACC-R36`, `ACC-R60`, `TAG-R22`; `ACC-S33`, `TAG-S25` |
| `categories.html` | Settings → Categories → **Categories**, with the sub-tabs reading Categories, Tags, Rules, and the categories table drawn so the *Category* column takes the spare width and the *Actions* column is exactly as wide as its three presses, at the table's right edge. | `CAT-R11`, `CAT-R15`, `TAG-R06` |
| `rules.html` | Settings → Categories → **Rules**, with the same sub-tab order, and the rules table drawn so the *Matches* column takes the spare width and the *Actions* column sits at the table's right edge. The order stays the first column (`CAT-R15`). | `CAT-R15`, `TAG-R06` |

## The decisions of this sheet

- **The filter is three rows of three, and the two bars are the same bar.** The request names the rows
  of each bar, so each is a three-column grid and the controls fall into the rows the request names. The
  account's bar and the list's bar draw the same grid, which is what makes a member's filter one habit
  on both screens.
- **The Tag dropdown follows the chosen category.** `TAG-R11` and `TAG-R13` say which tags a transaction
  may carry, and the filter offers the same set: the global tags, and the tags tied to the chosen
  category. With *All categories* the list holds every tag. A tag a row of that category cannot carry is
  never offered, so the two narrowings cannot disagree. Each option is drawn as a name and a colour
  word — *Horse (Pink)* — because a `<select>` cannot draw a dot and a colour never names a tag alone
  (`TAG-R04`). **No hint stands under the dropdown.** The request of 2026-12-12 took the sentence away,
  and its removal is what lines the three controls of the row up: a hint under one field makes that
  field taller than its neighbours, and a bar whose fields are aligned to their feet then lifts the
  control above them.
- **One tag, and it narrows the list.** A member chooses one tag at a time, which the request accepts.
  The tag is one more AND beside the text and the amount, so the count and the month are the narrowed
  list's own (`ACC-R36`, `ACC-R38`).
- **The sub-tabs read Categories, Tags, Rules.** A tag is household configuration every member reads
  (`TAG-R06`), and the settings section that holds the words a member puts on a transaction is the one
  that already holds the categories. The tags stand beside the categories and before the rules, because
  a rule gives a transaction a category rather than a tag.
- **The column that takes the spare width is the one that holds the long words.** The *Category* column
  of the categories table and the *Matches* column of the rules table carry the longest text in their
  rows, so each takes the table's spare width (`col--grow`). Every other column is then exactly as wide
  as what it holds, and the *Actions* column — three small presses — is no wider than those presses.
- **The last column holds no space after the last press.** The request says there is no space between
  the last button and the edge of the table, so the last cell carries no right padding: the table's
  right edge is the last button's right edge, and the *Actions* heading stands over the presses it
  names. If the drawing should keep the table's usual cell padding instead, this is the one line of
  `change.css` to change, and the review says which.

## What is left

The sheet is approved, so nothing of the drawing is left. The amendment above is applied to `specs/002`
and `specs/013` in the change that builds the filter, and the build runs slice by slice: the domain and
the query first (`tag_id` in `TransactionFilters` and its clause), then the route, then the two filter
bars and the two tables, then the sub-tab order.
