# An amendment to `004-categories.md`: tags, and what the category acts do with them

**Status: approved by the user on 2026-12-10** — *"Recommendations are approved."* to the plan of that
day, whose question 2 named this change's rules and invited a correction. `004` named tags as **out of
scope**; `specs/013-tags.md` now owns them, and this amendment is the four places where a category act
and a tag meet.

## The gap

`004` says three things that a tag now touches, and none of them knows a tag exists:

| Where | What it says today | What a tag adds |
|---|---|---|
| The scope line | "**Out of scope:** budgets and spending targets, sub-categories and category trees, per-merchant memory beyond the rules here, **tags**, and a rule whose action spans several categories." | Tags are in scope, and `013` owns them |
| `CAT-R08` | A delete "SHALL move every transaction, every split part, every rule condition and every bill that names it" | The tags tied to the category are a fifth kind of row that names it |
| `CAT-R22` | An application of a rule "SHALL skip any transaction whose category a member has set, and any transaction that carries a split" | A transaction carrying a tag of another category is a third reason to skip |
| `CAT-R41` | The queue's last column holds "a row's picker and its two presses" | The row gains a third press: an *Edit* control that opens the transaction's editor (`011`'s own change) |

## 1. The scope line

Tags come out of the out-of-scope list, and the sentence names what `013` owns instead:

> **Out of scope:** budgets and spending targets, sub-categories and category trees, per-merchant memory
> beyond the rules here, and a rule whose action spans several categories. **Tags** are `013`'s: a
> transaction carries any number of them, and no figure of this specification is built from one.

## 2. `CAT-R08`: a delete moves the tags tied to the category

The delete moves every tag tied to the category to the delete's target, or makes it global when the
target is uncategorized. Global is the only choice that keeps every transaction's tags in scope: a tag
left tied to a deleted category would be out of scope for every transaction, and removing it would lose
a member's word for no reason the member asked for (`TAG-R18`).

## 3. `CAT-R22`: a third reason to skip a row

An application of a rule skips a transaction carrying a tag tied to a category other than the rule's
own, and the report names how many it skipped for that reason. Skipping rather than removing is the
point: the tag is a member's own word, and an application is the one act of this area that is offered
as an undo rather than as a confirmation (`CAT-R21`, `TAG-R19`).

## 4. `CAT-R41`: the queue's third press

The review queue's row gains an **Edit** control, drawn as the icon the transactions list uses for its
own edit (`SPD-R37`), placed after the row's Save and before its *Make a rule*. It opens the
transaction's own editor, which is where a member adds and removes tags for now; the queue itself is
not changed in any other way, and `011`'s reading of the queue is otherwise untouched.

## The requirements and scenarios this lands

- **`CAT-R08`** is amended in place, naming the tags it moves.
- **`CAT-R22`** is amended in place, naming the third skip reason.
- **`CAT-R41`** is amended in place, naming the third press.
- **`CAT-R42`** is added: the queue's row SHALL offer an Edit control that opens that transaction's
  editor, and a `VIEWER` SHALL NOT be offered it (`CAT-R28`).
- **`CAT-S38`** *(R08, R18 of `013`)* GIVEN the category "Dining" with 2 tags tied to it and 3
  transactions carrying one of them, WHEN "Dining" is deleted with "Groceries" as its target, THEN
  both tags carry "Groceries" and the 3 transactions keep them; and WHEN the same is done with
  uncategorized as the target, THEN both tags are global and the transactions keep them.
- **`CAT-S39`** *(R42)* GIVEN a Member reading the queue and a Viewer reading it, WHEN each row is
  drawn, THEN the Member's row offers an Edit control that opens that transaction's editor and the
  Viewer's does not.
