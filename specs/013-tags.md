# Child Specification 013: Tags

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `TAG`
- **Amended:** 2026-12-12, `TAG-R02` and `TAG-S02` (a name may hold spaces):
  `docs/amendments/013-tags-a-name-may-hold-spaces.md`; and 2026-12-12, `TAG-R22` and `TAG-S25` (the
  transaction list may be narrowed by a tag):
  `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`; and 2026-12-12, `TAG-R23` and
  `TAG-S26` to `TAG-S28` (the review queue's press carries tags):
  `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md`.
- **Status:** draft for the user's approval, 2026-12-10. The user asked for it on 2026-12-10 in the
  words of `docs/amendments/013-tags-a-transaction-may-carry-tags.md`, and the same change lands the
  four amendments that name it: `000` (the word *Tag*, and this file as a child), `002` (a
  transaction carries tags, and the two acts on them), `004` (a category's delete moves its tags, a
  rule's application skips a tagged row, and the queue's row gains an Edit control) and `009` (the
  two files an export gains).
- **Owns:** the tag set, its names, colours and scopes, the acts on a tag, and the rules that hold a
  transaction's tags to its category.

> **Tags are not categories.** A category is the one bucket a transaction is counted in, and every
> figure the household reads is built from it (`CAT-R29`). A tag is a word a member puts on a
> transaction as well, as many as they like, and no figure is built from one. A tag never changes
> what a transaction is worth, where it is counted, or what the forecast says about it.

---

## 1. Scope

This specification covers the tag set, the acts on a tag, and which tags a transaction may carry. It
does not cover categories, rules, the review queue or the monthly totals (004), transactions, splits
and imports (002), the review of transactions (011), or what an export contains (009, amended by the
same change as this file).

**Out of scope:** tags on a bill, a split part or an account; a rule whose action adds a tag; a
search or a report by tag, and a tag hierarchy; a tag per member (the set is the household's,
`TAG-R06`); a transaction carrying a tag more than once; and any figure, total or forecast built from
a tag. *(Narrowed on 2026-12-12: a filter by tag left this list, and `TAG-R22` holds it —
`docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`.)*

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Four more are used here:

- **Tag** — a household's own word, with a colour, that a member may put on a transaction.
- **Global tag** — a tag tied to no category. It may go on a transaction whatever category it
  carries, including none at all.
- **Category tag** — a tag tied to one category. It may go on a transaction only while that
  transaction's own category is that category.
- **In scope for a transaction** — a tag is in scope for a transaction when it is global, or when it
  is a category tag whose category is the transaction's own. A tag that is not in scope for a
  transaction is **out of scope** for it, and no transaction ever carries one.

---

## 3. Requirements

### 3.1 The tag set

- **TAG-R01** A tag SHALL have: an id, the household id, a name, an optional category, a color, and a
  creation time (`SPD-R05`).
- **TAG-R02** A tag's name SHALL be 1 to 30 characters once the space around it is removed, SHALL hold
  only the letters `A` to `Z` and `a` to `z`, the digits `0` to `9`, the underscore, the dash and the
  space, SHALL NOT hold two spaces in a row, and SHALL be unique within the household without regard
  to case. *(Spaces added on 2026-12-12: `docs/amendments/013-tags-a-name-may-hold-spaces.md`.)*
- **TAG-R03** A tag's color SHALL come from the project's chart palette (`CAT-R05`), and two tags MAY
  share a color.
- **TAG-R04** A tag SHALL be either global or tied to exactly one category of its household, and that
  scope SHALL NOT change after the tag is created: renaming and recolouring a tag SHALL NOT move its
  scope. A tag SHALL be drawn as its name and its colour together, so a colour alone never names one
  (`SPD-R34`).
- **TAG-R05** A household SHALL hold at most 200 tags, and creating one beyond that SHALL be refused
  naming the limit.
- **TAG-R06** Every member SHALL read the same tag set, with the same names, colours and scopes
  (`CAT-R11`).
- **TAG-R07** An `ACTIVE` member SHALL be able to create, rename, recolour and delete a tag, and a
  `VIEWER` SHALL NOT (`IDN-R12`). A tag's create, rename, recolor and delete SHALL be recorded in the
  audit trail with the acting member (`IDN-R51`).
- **TAG-R08** Deleting a tag SHALL remove it from every transaction that carries it, SHALL refuse a
  delete whose tag names nobody, and SHALL happen in one transaction (`SPD-R26`). The read a delete is
  confirmed from SHALL report how many transactions carry the tag, so a member is never told a smaller
  number than the act removes (`SPD-R25`).

### 3.2 The tags on a transaction

- **TAG-R09** A transaction SHALL carry any number of tags, each at most once, and SHALL carry at
  most 20 of them; adding one beyond that SHALL be refused naming the limit. A tag a transaction
  carries SHALL always be in scope for it (section 2).
- **TAG-R10** A member SHALL be able to add a tag to a transaction and remove a tag from it, on any
  transaction they may see whatever its origin, and no import and no sync SHALL add or remove one
  (`ACC-R22`, `SPD-R18`). A `VIEWER` SHALL NOT add or remove one (`IDN-R12`). Both acts SHALL be
  recorded in the audit trail with the acting member (`IDN-R51`).
- **TAG-R11** A tag SHALL be addable only while it is in scope for the transaction, and a tag
  already on a transaction SHALL be removable at any time.
- **TAG-R12** Adding a tag to a transaction SHALL add it to that transaction and to no other, and
  adding a tag it already carries SHALL leave it carrying the tag once (`SPD-R19`).
- **TAG-R13** The tags a member may add to a transaction SHALL be the tags in scope for it that it
  does not already carry, and they SHALL be offered by name and colour together, ordered by name
  (`TAG-R04`).
- **TAG-R14** Removing a tag from a transaction SHALL be confirmed before it takes effect, because
  the act is not offered as an undo (`SPD-R28`).
- **TAG-R15** A transaction's category changing SHALL leave it carrying exactly the tags in scope for
  the category it is left with: a category tag that the new category does not tie SHALL be removed
  from the transaction, in the same act that sets the category (`SPD-R26`), and the removal SHALL be
  recorded (`IDN-R51`). Where an act would remove one or more tags this way, the member SHALL be told
  which tags it would remove and SHALL confirm before the act takes effect.
- **TAG-R16** Setting a split on a transaction SHALL leave it carrying its global tags and SHALL
  remove its category tags, in the same act that sets the split, because a split clears the
  transaction's own category (`ACC-R33`); the removal SHALL be recorded (`IDN-R51`).
- **TAG-R17** A transaction's tags SHALL be readable wherever the transaction itself is readable, and
  a tag the viewer's household does not hold SHALL NOT be readable (`SPD-R11`).
- **TAG-R22** *(added 2026-12-12)* The transaction list SHALL be narrowable by one tag (`ACC-R36`), and
  the filter SHALL offer the tags in scope for the chosen category — the global tags and the tags tied
  to it — or every tag of the household when no category is chosen (`TAG-R06`, `TAG-R11`). A tag SHALL
  narrow the list as the other filters do and SHALL NOT be a figure of its own (`ACC-R36`, `ACC-R38`).
  *(Added on 2026-12-12: `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md`.)*
- **TAG-R23** *(added 2026-12-12)* The review queue's press over chosen rows SHALL add the tags it carries
  to each chosen row, in the act that answers the row, and each add SHALL be that row's own act
  (`TAG-R10`, `TAG-R12`). The bar's tag picker SHALL offer the tags in scope for the category its own
  picker holds (`TAG-R11`, `TAG-R13`): the global tags and the tags tied to that category, or the global
  tags alone while it holds *Uncategorized*. A tag the press adds SHALL be recorded with the acting member
  (`TAG-R10`, `IDN-R51`); a row that may not take a tag SHALL be refused with its refusal (`TAG-R09`); and
  the press SHALL NOT remove a tag from any row (`TAG-R14`). *(Added on 2026-12-12 by
  `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md`, on the user's request of
  that day.)*

### 3.3 What the other acts do with a tag

- **TAG-R18** Deleting a category SHALL move every tag tied to it to the delete's target, or make it
  global when the target is uncategorized, so no transaction loses a tag to a category's delete and
  every transaction keeps the tags in scope for it (`CAT-R08`).
- **TAG-R19** Applying a rule to transactions that already exist SHALL skip any transaction carrying
  a tag tied to a category other than the rule's own, as a third reason beside a category a member set
  and a row carrying a split, and the report SHALL name how many it skipped for that reason
  (`CAT-R22`).
- **TAG-R20** Undoing an application of a rule SHALL remove from each transaction it restores any tag
  that is not in scope for the category it restores, in the same act, and SHALL record the removal
  (`CAT-R21`, `IDN-R51`).
- **TAG-R21** A tag and the transactions carrying it SHALL be part of the household's export, in a
  file of their own each, and the export's own description SHALL name their columns
  (`OPS-R27`, `OPS-R30`).

---
## 4. Acceptance Scenarios

### 4.1 The tag set

- **TAG-S01** *(R01, R03)* GIVEN an active Member, WHEN they create a tag named `horse` in a colour of
  the palette, THEN it is stored with that name, that colour, a scope and a creation time.
- **TAG-S02** *(R02)* GIVEN a tag named `horse`, WHEN another is created as `Horse`, THEN it is
  refused; WHEN one is created as `horse-2`, `horse_2` or `horse 2`, THEN it is created; WHEN one is
  created as `horse  2` (two spaces), THEN it is refused; and WHEN one is created as `horse!` or
  with a tab in it, THEN each is refused.
- **TAG-S03** *(R02)* GIVEN a tag name of 30 characters, WHEN a 31-character one is created, THEN it
  is refused; and WHEN an empty one is created, THEN it is refused.
- **TAG-S04** *(R04)* GIVEN the category "Dining" and the category "Groceries", WHEN a tag is created
  tied to "Dining" and another tied to nothing, THEN the first carries "Dining" and the second is
  global; and WHEN the first is renamed and recoloured, THEN it still carries "Dining".
- **TAG-S05** *(R04, R06)* GIVEN a global tag and a tag tied to a category, WHEN each is read by an
  Owner, a Member and a Viewer, THEN all three read the same names, colours and scopes.
- **TAG-S06** *(R05)* GIVEN a household holding 200 tags, WHEN a Member creates one more, THEN it is
  refused naming the limit and no row is stored.
- **TAG-S07** *(R07)* GIVEN an active `VIEWER`, WHEN they create, rename, recolour or delete a tag,
  THEN each is refused by role and nothing is stored; and GIVEN an active Member, WHEN they do each,
  THEN the act lands and the audit trail holds a record of it with the Member named.
- **TAG-S08** *(R08)* GIVEN a tag carried by 3 transactions, WHEN the delete is read before it is
  made, THEN it reports 3; and WHEN the delete is made, THEN the tag is gone, the 3 transactions no
  longer carry it, they keep every other tag they had, and the trail holds the act.
- **TAG-S09** *(R08)* GIVEN no tag with the id asked for, WHEN a delete is attempted with it, THEN it
  is refused and nothing changes.
- **TAG-S10** *(R01, R06)* GIVEN a household with no tags, WHEN the set is read, THEN the answer holds
  no rows rather than an error, and WHEN a tag is made and the set is read again, THEN the tag is in
  it.


### 4.2 The tags on a transaction

- **TAG-S11** *(R09, R12)* GIVEN a transaction carrying no tags, WHEN the global tag "Horse" and the
  global tag "Streaming" are added to it, THEN it carries both, in the order they were added; and WHEN
  "Horse" is added a second time, THEN it still carries it once.
- **TAG-S12** *(R09)* GIVEN a transaction carrying 20 tags, WHEN a 21st is added, THEN it is refused
  naming the limit and the transaction keeps the 20 it had.
- **TAG-S13** *(R11, R15)* GIVEN the transaction's category is "Dining", WHEN the tag tied to "Dining"
  and a global tag are each added, THEN both are added; and GIVEN the same transaction, WHEN the tag
  tied to "Groceries" is added, THEN it is refused and the transaction carries neither it nor any
  other change.
- **TAG-S14** *(R13)* GIVEN a transaction whose category is "Dining" and which already carries the
  global tag "Horse", WHEN the tags it may be given are read, THEN the answer holds the global tags
  and the tags tied to "Dining", does not hold "Horse", and does not hold any tag tied to another
  category.
- **TAG-S15** *(R13)* GIVEN a transaction carrying no category, WHEN the tags it may be given are
  read, THEN the answer holds the global tags and no tag tied to a category.
- **TAG-S16** *(R10, R11)* GIVEN a Viewer and a transaction carrying a tag, WHEN the Viewer reads the
  transaction, THEN its tags are returned; and WHEN the Viewer adds or removes one, THEN each attempt
  is refused by role and nothing is stored.
- **TAG-S17** *(R10, R17)* GIVEN a synced transaction and an imported transaction, WHEN a Member adds
  a tag to each, THEN both carry it; and WHEN the same sync runs again, THEN both still carry it.
- **TAG-S18** *(R15)* GIVEN a transaction carrying the global tag "Horse" and the "Dining" tag
  "Takeout", WHEN its category is changed to "Groceries", THEN it carries "Horse", no longer carries
  "Takeout", its category is "Groceries", and the trail holds the removal with the acting member.
- **TAG-S19** *(R15)* GIVEN a transaction carrying the global tag "Horse" and the "Dining" tag
  "Takeout", WHEN the read that would change its category to "Groceries" is answered, THEN it names
  "Takeout" as a tag the act would remove and nothing has changed yet.

### 4.3 What the other acts do with a tag

- **TAG-S20** *(R16)* GIVEN a transaction carrying the global tag "Horse" and the "Dining" tag
  "Takeout", WHEN a split is set on it, THEN it carries "Horse", no longer carries "Takeout", and the
  trail holds the removal.
- **TAG-S21** *(R18)* GIVEN the category "Dining" with 2 tags tied to it and 3 transactions carrying
  one of them, WHEN "Dining" is deleted with "Groceries" as its target, THEN both tags carry
  "Groceries" and the 3 transactions keep the tags they had; and WHEN the same is done with
  uncategorized as the target, THEN both tags are global and the transactions keep them.
- **TAG-S22** *(R19)* GIVEN 40 transactions a rule would match, of which 5 carry a tag tied to
  another category, WHEN the rule is applied to them, THEN 35 change, 5 are reported as skipped for
  carrying a tag of another category, and none of the 5 lost a tag.
- **TAG-S23** *(R20)* GIVEN an application of a rule that changed a transaction from "Dining" to
  "Groceries", and that transaction carries a "Groceries" tag added after the application, WHEN the
  application is undone, THEN the transaction is "Dining" again, no longer carries that tag, and the
  trail holds the removal.
- **TAG-S24** *(R21)* GIVEN a household with two tags, one of them carried by three transactions,
  WHEN a member exports everything they may read, THEN the export holds a file of the tags and a file
  of which transaction carries which tag, with the columns the export's own description names.
- **TAG-S25** *(R22)* GIVEN the global tag "Horse" and the "Dining" tag "Takeout", and transactions
  carrying each, WHEN the list is narrowed by "Takeout", THEN only the rows carrying it are answered;
  and WHEN the filter's tags are read with "Dining" chosen, THEN they are "Horse" and "Takeout" and no
  tag of another category.
- **TAG-S26** *(R23, R09)* GIVEN 3 waiting rows chosen in the queue and the global tag "Horse", WHEN the
  bar holds the category "Groceries" and the tag "Horse" and the press is made, THEN each of the 3 carries
  "Groceries" and "Horse", each add is recorded as that row's own act with the acting member, and the
  queue's count falls by 3. *(Added on 2026-12-12 by
  `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md`.)*
- **TAG-S27** *(R23, R11, R13)* GIVEN the global tag "Horse" and the "Dining" tag "Takeout", WHEN the
  bar's picker holds "Dining", THEN its tag picker offers "Horse" and "Takeout" and no tag of another
  category, and WHEN the picker is changed to "Groceries", THEN a held "Takeout" is dropped from the bar
  and the picker offers the global tags alone. *(Added on 2026-12-12 by the same amendment.)*
- **TAG-S28** *(R23, R09)* GIVEN 2 chosen rows, one of which already carries 20 tags, WHEN the bar holds
  the category "Groceries" and the tag "Horse" and the press is made, THEN the row carrying 20 tags is
  refused with the limit named and carries no category, the other row carries "Groceries" and "Horse", and
  the answer names the refused row with its refusal. *(Added on 2026-12-12 by the same amendment.)*


