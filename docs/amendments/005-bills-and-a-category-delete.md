# An amendment to `004-categories.md`: what a category delete does with a bill that names it

**Status: approved by the user on 2026-12-08 — Reading A, a category's delete moves the bills that
name it — and applied to `specs/004-categories.md` in the same change.** Slice 5.2 built the schema so
that the undecided behaviour was safe and reversible, which is why the answer could be applied without
phase 4's act changing shape: the key moves, one port pair arrives, and `CAT-R08`'s own sentence names
the fourth kind of row. This one is not a defect in a sentence: it is a rule that two specs now meet
and neither of them named.

## The gap

`CAT-R08` says what a category's delete does:

> A category delete SHALL move every transaction and split part that names it to a target category, or
> to uncategorized, and SHALL move every rule that names it to the target. It SHALL refuse when no
> target is given.

It names three kinds of row: transactions, split parts and rules. `BIL-R10` adds a fourth:

> A bill SHALL have: … an optional account, an optional category, …

So from slice 5.2 on, a bill may name a category, and `004`'s delete does not know it does. The category
screens of phase 4 are already built and work as `CAT-R08` says: they move the three kinds they know
about and then delete the row. A fourth kind of row that names the category is therefore either moved by
nobody, or it makes the delete fail.

## What slice 5.2 did, and why

`bills.category_id` is a key to `categories.id` like every other column that names another area's row,
with one difference: it is `ON DELETE SET NULL` where the rest of this area's keys are `ON DELETE
RESTRICT`. Deleting a category a bill names leaves the bill in place, uncategorized — a state
`BIL-R10` allows, since its category is optional, and one that cannot fail the delete. The schema test
holds that behaviour (`tests/integration/bills/test_schema.py`, `BIL-R10`).

The alternative — `ON DELETE RESTRICT`, which is what every other key here is — would turn the category
screen's delete into a key violation, which is a `500` rather than a sentence a member can act on
(`SPD-R27`). Nothing in `004` or `005` says what the member should be told, and the port the categories
area counts what names a category through (`spendle.categories.application.ports.CategorisedRows`) is
satisfied by the *accounts* area, which knows nothing of this area's tables — so this area cannot be
counted or moved by that act as things stand. Choosing `RESTRICT` now would therefore have meant either
a `500` or an unapproved change to phase 4's act.

`SET NULL` is the reversible choice: it is one key in one migration, it fails nothing, and it loses
nothing a member cannot set again in one edit. The `Migration 0013` docstring and
`spendle/bills/adapters/tables.py` record it as the open question it is.

## The two readings, for the user to choose between

**Reading A — a category delete moves bills too.** `CAT-R08`'s list gains the fourth kind of row, and
phase 4's delete counts and moves it: the bills that named the category are moved to the target, or to
no category at all when the target is `uncategorized`. This is the strictest reading of "a delete moves
everything that names it", and it needs, in the code:

- one more method pair on the port the categories area already has (a count and a move for bills),
  satisfied by a new adapter of *this* area, handed in by the composition root over the same
  connection — the arrangement `SqlCategorisedRows` already uses for the other three;
- `bills.category_id` to become `ON DELETE RESTRICT` in a later migration, so a forgotten move fails
  loudly rather than quietly;
- an amendment to `CAT-R08`'s sentence, and to `CAT-R09` if a bill is to make `uncategorized` a target
  it refuses (a bill may carry no category, so unlike a split part it need not).

**Reading B — a category delete leaves bills uncategorized, and says so.** `CAT-R08`'s list stays as it
is, and the screens of phase 4 are left alone. What changes is that the behaviour is named rather than
implicit: `004` gains a sentence saying that a bill which named the category keeps its place and loses
it, and the category screen's delete panel names the bills it will leave uncategorized, beside the
transactions, split parts and rules it counts today. This is what the code does now; the amendment
would only make it a stated rule rather than a consequence of a key.

**A third answer was possible and this proposal did not recommend it:** leave both specs silent and the
key as it was. It would have cost nothing, and it would have read as an accident to whoever next looked
at the schema, which is why it was written down here instead.

**Reading A is the one the user chose, on 2026-12-08.** The reason it is the coherent one is
`CAT-R08`'s own list: it already moves *rules* to the target, and a rule is a record of future
assignment exactly as a bill's category is, so leaving bills behind while rules moved would have made
one act treat two alike things differently with nothing in either spec saying why.

**What it took, and the one thing this proposal got wrong.** `CAT-R08`'s sentence, `CAT-S37`, a
`bills` count in `CategoryUsage` and its facts, and `migration 0024`, which re-creates
`fk_bills_category_id` as `ON DELETE RESTRICT` so that a move a later change forgot fails loudly
rather than quietly uncategorizing a bill. The frontend's half — the delete panel's copy and its mock —
is a slice of its own, and the mock is updated and approved before the screen changes.

The proposal said the count and the move would be "one more method pair on the port the categories
area already has", and **that is not what was built**: that port is satisfied by the *accounts* area's
adapter, and a second area's adapter cannot satisfy a protocol that also asks for the accounts area's
four methods. The build added a port of its own instead — `CategorisedBills`, declared by the
categories area and satisfied by `spendle.bills.adapters.categorised.SqlBillsForCategories`, handed in
by the composition root over the deleting transaction's connection. The behaviour is exactly the one
chosen; only the shape of the seam differs, and it is the arrangement this proposal's own sentence
described.

## What the user's decision changes

Nothing in slice 5.2's code either way except the key's `ON DELETE`, which is a later migration's to
change (`OPS-R08` refuses a downgrade, so a change of behaviour means an upgrade that drops and
re-creates the key, not an edit of `0013`). Reading A also needs `004`'s delete act extended, and that
is a change to a phase that is already complete and was approved screen by screen; Reading B needs only
sentences, in `004` and in the delete panel's own copy.
