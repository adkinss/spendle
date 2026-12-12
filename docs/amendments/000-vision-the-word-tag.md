# An amendment to `000-vision.md`: the word *Tag*, and its child specification

**Status: approved by the user on 2026-12-10** — they answered *"Recommendations are approved."* to the
plan of that day, whose question 1 was whether tags are part of Spendle at all. This amendment adds one
word to the parent's vocabulary, adds `013-tags.md` to its list of child specifications, and records
why a tag is not a category.

## The request, in the user's own words

> I want to expand the categorization system for transactions to allow tags to be assigned to each
> transaction. Unlike a category where a transaction can only be in one, there can be any number of
> tags assigned to a transaction. … Tags can be global or tied to a specific category. Tags have
> colors like categories have colors.

`specs/004-categories.md` names tags in its **Out of scope** line — "budgets and spending targets,
sub-categories and category trees, per-merchant memory beyond the rules here, tags, and a rule whose
action spans several categories" — so this is a change to a specification rather than a detail of one.
The parent has no word for a tag either, and a child may not add one the parent does not define
(`specs/000-vision.md` section 2).

## 1. The word, added to section 2 of the parent

- **Tag** — a household's own word, with a color, that a member may put on a transaction. A tag is
  either **global**, and so may go on a transaction whatever category it carries, or tied to one
  **category**, and then it may go on a transaction only while that transaction's own category is that
  category. A transaction carries any number of tags, and no figure is built from one.

## 2. The child, added to section 6 of the parent

| File | Code | Owns |
|---|---|---|
| `013-tags.md` | `TAG` | The tag set, its names, colours and scopes, the acts on a tag, and the rules that hold a transaction's tags to its category |

## 3. Why a tag is not a category, in the parent's terms

Every figure the household reads — a month's category totals (`CAT-R29`), the dashboard's panels, the
forecast's variable part — is built from a transaction's category, and a split is counted by its parts
because a transaction may be counted in more than one bucket only that way. A tag is a second kind of
word on the same row: many to a transaction, none of them counted, and none of them changing what the
row is worth. `SPD-R18` therefore gains a second list of values a sync must not touch, and `SPD-R28`'s
trail gains two more acts, but no figure and no rule of the parent changes.

## 4. What this amendment does not change

- **A category's delete** still moves every row that names it (`CAT-R08`); the tags tied to it are one
  more thing that moves, and `013` names it (`TAG-R18`).
- **A rule's application** still skips a row a member categorized and a row carrying a split
  (`CAT-R22`); `013` adds a third reason (`TAG-R19`).
- **An export** still holds everything a member may read (`OPS-R27`); `013` adds two files
  (`TAG-R21`).
