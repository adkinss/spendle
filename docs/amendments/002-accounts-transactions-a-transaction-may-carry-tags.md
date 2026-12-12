# An amendment to `002-accounts-transactions.md`: a transaction may carry tags

**Status: approved by the user on 2026-12-10** — *"Recommendations are approved."* to the plan of that
day, whose question 2 listed the rules this change adds and invited a correction. This amendment gives
`002` four requirements and five scenarios, all of them the user's request of the same day, recorded in
`docs/amendments/013-tags-a-transaction-may-carry-tags.md`.

## The gap

`ACC-R18` lists a transaction's facts, and a tag is not among them:

> A transaction SHALL have: an id, the household id, the account id, a posted date, a signed amount in
> minor units, a description, an optional payee, an optional note, an optional category, an origin, an
> optional source id, an optional fingerprint, a "leave out of reports" flag, a creation time, and a
> deleted marker.

`ACC-R22` lists what a member may change on any transaction whatever its origin — "its category, its
payee, its note, its splits and its 'leave out of reports' flag" — and `SPD-R18` lists what no sync may
overwrite, which is the same set. A tag belongs in both lists, and the two acts on a transaction's tags
are this area's, because the row they change is.

## The four requirements

- **ACC-R67** A transaction SHALL carry any number of tags (`TAG-R09`), and its tags SHALL be readable
  wherever the row itself is readable.
- **ACC-R68** For any transaction, regardless of origin, a member SHALL be able to add a tag to it and
  remove a tag from it (`TAG-R10`), and no import and no sync SHALL add or remove one (`SPD-R18`).
- **ACC-R69** Setting or changing a transaction's category SHALL leave it carrying exactly the tags in
  scope for the category it is left with, removing any tag the new category does not tie in the same
  act (`TAG-R15`), and where tags would be removed this way the member SHALL be told which ones and
  SHALL confirm first.
- **ACC-R70** Setting a split on a transaction SHALL leave it carrying its global tags and SHALL
  remove its category tags in the same act, because a split clears the transaction's own category
  (`ACC-R33`, `TAG-R16`).

## The five scenarios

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
