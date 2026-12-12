# An amendment to `002-accounts-transactions.md` and `013-tags.md`: the list may be narrowed by a tag

**Status: approved by the user on 2026-12-12, and to be applied to `specs/002` and `specs/013` in the
same change that implements the filter.** Nothing in `specs/` is changed by this file yet. The words and
the test that names them land together because `scripts/check-scenarios.sh` counts every scenario of
`specs/`: a scenario the gate cannot find a test for fails the run, so adding `TAG-S25` to `013` before
its test exists would break the gate — the same reason D59's amendment was applied with its
implementation. On application, `ACC-R36` is re-worded, `013`'s out-of-scope line loses one clause,
`TAG-R22` is added, `ACC-S33` is extended and `TAG-S25` is added. The drawings this was approved with are
`docs/mocks/phase-17-filters-and-tables/`, and the decision is recorded as **D62** in `PLAN.md`.

## The request, in the user's own words

> * "Bills Checking" page, "Recent transactions" filter - Add "Tag" dropdown based on the selected
>   category. I acknowledge only one tag can be selected at a time for the filter, and that is okay.
>   Rearrange the items in the filter so first row contains "Find a description", "Category", "Tag".
>   Second row contains "Source", "From", "To". Third row contains "Amount from", "Amount to" and the
>   buttons.
> * "Transactions" page in the filter box at top of page - Add "Tag" dropdown like for "Bills
>   Checking". Rearrange the fields as follows: First row contains Month, Account and "Find in the
>   description". Second row contains Source, Category and Tag. Third row contains "Amount from",
>   "Amount to" and buttons.

The other three requests of the same message are drawing changes and are recorded in the mock sheet's
`README.md`, not here: the *Actions* column of the categories table and the *Actions* column of the
rules table sit flush at the table's right edge, and the sub-tabs under Settings → Categories read
**Categories**, **Tags**, **Rules**.

## The gap

`013-tags.md` puts a tag filter out of scope in as many words:

> **Out of scope:** tags on a bill, a split part or an account; a rule whose action adds a tag; **a
> filter, a search or a report by tag**; a tag hierarchy; a tag per member (the set is the household's,
> `TAG-R06`); a transaction carrying a tag more than once; and any figure, total or forecast built from
> a tag.

`ACC-R36` names the list's narrowings and a tag is not among them, and `GET /api/transactions` has no
word for one (`spendle.accounts.domain.listing.parse_filters`, `spendle.accounts.adapters.transactions`
and `spendle.accounts.api.listings`). So the request is a change to two specs and to the route, and not
a screen drawn differently.

## 1. The two readings the request did not settle

The request says *based on the selected category* and *only one tag can be selected at a time*. Two
things follow from `013`'s own rules, and each is offered for a yes or a no.

- **Which tags the filter offers — taken: the tags in scope for the chosen category.** `TAG-R13` says
  the tags a member may give a transaction are the ones in scope for it, and `TAG-R11` says a tag is in
  scope when it is global or when it is a category tag of the transaction's own category. The filter
  follows the same rule, so it offers the global tags and the tags tied to the chosen category, and it
  offers every tag when *All categories* is chosen. A category tag that is offered this way can only be
  carried by a row of that category, so the two narrowings agree. Not taken: a flat list of every tag
  whatever the category, which would offer a tag no row of that category can carry.
- **What one tag does — taken: it narrows the list as the other filters do.** `ACC-R36` says the
  filters combine with AND and the answer reports the count of matches, and `ACC-R38` says a monthly
  total is the list's own. A tag is one more AND, so the count and the month are the narrowed list's
  own, exactly as they are for a text or an amount. Not taken: a tag that only groups or highlights,
  which no part of `ACC-R36` describes.

## 2. What is amended

```diff
- - **ACC-R36** The list SHALL be filterable by month or an explicit date range, by account, by
-   category, by text over the description, payee and note, and by an amount range, and by origin.
-   Filters SHALL combine with AND, and the response SHALL report the total count of matches.
+ - **ACC-R36** The list SHALL be filterable by month or an explicit date range, by account, by
+   category, by a tag, by text over the description, payee and note, and by an amount range, and by
+   origin. Filters SHALL combine with AND, and the response SHALL report the total count of matches.
+   *(A tag added on 2026-12-12: `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`.)*
```

```diff
- **Out of scope:** tags on a bill, a split part or an account; a rule whose action adds a tag; a
- filter, a search or a report by tag; a tag hierarchy; a tag per member (the set is the household's,
- `TAG-R06`); a transaction carrying a tag more than once; and any figure, total or forecast built from
- a tag.
+ **Out of scope:** tags on a bill, a split part or an account; a rule whose action adds a tag; a
+ search or a report by tag, and a tag hierarchy; a tag per member (the set is the household's,
+ `TAG-R06`); a transaction carrying a tag more than once; and any figure, total or forecast built from
+ a tag. *(Narrowed on 2026-12-12: a filter by tag left this list, and `TAG-R22` holds it —
+ `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`.)*
```

```diff
+ - **TAG-R22** The transaction list SHALL be narrowable by one tag (`ACC-R36`), and the filter SHALL
+   offer the tags in scope for the chosen category — the global tags and the tags tied to it — or
+   every tag of the household when no category is chosen (`TAG-R06`, `TAG-R11`). A tag SHALL narrow
+   the list as the other filters do and SHALL NOT be a figure of its own (`ACC-R36`, `ACC-R38`).
+   *(Added on 2026-12-12: `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`.)*
```

```diff
- - **ACC-S33** *(R36)* GIVEN transactions across two accounts and three categories, WHEN the list is
-   filtered by account, by category, by text and by an amount range, THEN each filter narrows the
-   answer, the filters combine, and the total count matches the rows returned across all pages.
+ - **ACC-S33** *(R36)* GIVEN transactions across two accounts, three categories and two tags, WHEN the
+   list is filtered by account, by category, by a tag, by text and by an amount range, THEN each filter
+   narrows the answer, the filters combine, and the total count matches the rows returned across all
+   pages.
```

```diff
+ - **TAG-S25** *(R22)* GIVEN the global tag "Horse" and the "Dining" tag "Takeout", and transactions
+   carrying each, WHEN the list is narrowed by "Takeout", THEN only the rows carrying it are answered;
+   and WHEN the filter's tags are read with "Dining" chosen, THEN they are "Horse" and "Takeout" and no
+   tag of another category.
```

## 3. Where the rule is held, and what each place gains

- **The domain** (`spendle.accounts.domain.listing`): `TransactionFilters` gains `tag_id: str | None`,
  and `parse_filters` gains the word. Nothing else moves: a tag is one more AND, and an empty word is
  no filter at all, exactly as an empty text is none.
- **The query** (`spendle.accounts.adapters.transactions`): the clause joins `transaction_tags` for the
  named tag, so the list, its count, its month and the exported file are the narrowed list's own — one
  clause, so they cannot disagree (`SPD-R36`).
- **The route** (`spendle.accounts.api.listings`): `GET /api/transactions` and
  `GET /api/transactions.csv` gain `tag_id`, and the export takes it for the reason it takes every
  other filter (`ACC-R54`).
- **The screens** (`frontend/src/features/accounts/`): the list's filter bar and the account's *Recent
  transactions* bar each gain a **Tag** dropdown, and each is drawn in the three rows the request names.
  The dropdown's options follow the chosen category and are read from the tag set the household already
  offers (`GET /api/tags`), so no new read exists for it.

## 4. What this amendment does not change

No figure is built from a tag (`013`, section 1): a tag narrows which rows a list holds and changes no
figure other than the list's own count and month, which every filter changes. A tag is not a search of
a description and is not the review queue's (`CAT-R39`): the queue's bar is unchanged. And no tag is
offered on the dashboard, the forecast or the export's own pages, which is where `013` still draws the
line.
