# Tags: a transaction may carry any number of them

**Status: approved by the user on 2026-12-10** — they answered *"Recommendations are approved."* to the
plan of that day, including its two questions: where Save returns to, and the thirteen rules the plan
proposed. This is the change's own record, and the three amendments it landed with are
`docs/amendments/000-vision-the-word-tag.md`, `002-accounts-transactions-a-transaction-may-carry-tags.md`,
`004-categories-tags-and-a-category-delete.md` and `009-operations-the-tags-in-an-export.md`.

## The request, in the user's own words

> I want to expand the categorization system for transactions to allow tags to be assigned to each
> transaction. Unlike a category where a transaction can only be in one, there can be any number of tags
> assigned to a transaction. Adding tags should be done in the same places where categories can be
> selected.
>
> Tag requirements:
> * Contains only alpha-numeric characters, underline or dash (upper/lower case is okay)
> * Tags can be global or tied to a specific category
> * Tags have colors like categories have colors
>
> When editing a transaction (`/transactions/<transaction_id>`), add a dropdown under Category and above
> Save button for "Add Tag". … Next to the dropdown should be an "Add Tag" button. … Under notes, list all
> the tags currently assigned to that transaction with a small (x) next to them that allows removal of
> tag (with confirmation popup). Tags should be drawn as pills in the color assigned. If no tags are
> assigned, it should say "No tags assigned". …
>
> When reviewing transactions (`/transactions/review`), add an edit button (same button used for edit on
> `/transactions`) that opens the transaction for editting. For now, this is where tags can be added. We
> will update the review page at another time and I don't want any further changes made to this page.
> Place the edit button after the save button and before the add rule button.

## 1. What this lands

| File | What it now says |
|---|---|
| `specs/013-tags.md` | New: `TAG-R01` to `TAG-R21` and `TAG-S01` to `TAG-S24` |
| `specs/000-vision.md` | The word *Tag* in section 2, and `013` in section 6's list |
| `specs/002-accounts-transactions.md` | `ACC-R67` to `R70`, `ACC-S67` to `S71`, and `R22` and `R33` amended |
| `specs/004-categories.md` | `CAT-R42`, `CAT-S38` and `CAT-S39`, and `R08`, `R22` and `R41` amended |
| `specs/009-operations.md` | `OPS-R27` and `OPS-S21` amended, and `OPS-S32` added |
| `PLAN.md` | Decision **D58**, and Phase 16's checklist |

## 2. The rules the user approved, and the one reading taken of them

The plan of 2026-12-10 listed thirteen rules, and the user approved them with *"Recommendations are
approved."* Two of them decide more than the request says, and both are recorded here rather than
invented in code:

- **A tag's scope is settled when it is made.** The request does not say whether a tag's category can be
  changed later. Moving one would silently strip it from every transaction whose category is not the
  new one — an act no member asked for — so renaming and recolouring a tag are offered and its scope is
  not (`TAG-R04`).
- **Deleting a category moves its tags rather than removing them.** The request does not say what a
  category's delete does with the tags tied to it. Removing them would lose a member's own word, and
  leaving them tied to a category that no longer exists would make them out of scope for every
  transaction, so they move to the delete's target, or become global when the target is uncategorized
  (`TAG-R18`, `CAT-R08`).

## 3. Where a tag is added, and where it is not

The request says tags are added "in the same places where categories can be selected", and then names
one: the edit screen of a transaction. This change lands the edit screen and the review queue's Edit
control, and no other screen:

- **`/transactions/<id>/edit`** gains the Tags row: the picker, the Add Tag button, and the assigned
  pills under the note.
- **`/transactions/review`** gains one Edit control per row, after Save and before *Make a rule*, and
  nothing else about that screen changes.
- **Add a transaction** gains no tags section, because there is no transaction to tag until it exists.
- **The list's filter, the split editor, the bulk act on the queue and the bills area** are unchanged.
  A tag is not a filter, a rule's action or a bill's fact in this change (`013` section 1).

## 4. Question 1's answer: where Save returns to

Save on the edit screen returns to the address the screen was opened from — the transactions list, or
the review queue at the page and narrowing it was opened at — rather than always to the list. The plan
asked whether to do this; the user approved it, and it is the one thing this change does to a screen
the request did not name, so it is recorded here.

## 5. What was found while building it, and said out loud

Written as each slice lands, in `PLAN.md` section 7 rather than here.
