# An amendment to `009-operations.md`: the tags in an export

**Status: approved by the user on 2026-12-10** — *"Recommendations are approved."* to the plan of that
day. `OPS-R27` names ten files a member's export holds, and the tags of `specs/013-tags.md` are two more
kinds of row: the tags themselves, and which transaction carries which.

## The gap

`OPS-R27` says:

> Any member SHALL be able to download an export of everything they may read as a ZIP of CSV files:
> accounts, balance snapshots, transactions, splits, transfer links, categories, rules, bills,
> occurrences and price history.

`SPD-R20` says data the household entered SHALL be exportable in full. A tag is data a member entered —
a name, a colour, a scope and the transactions carrying it — so an export that leaves it out is not the
full export the parent requires, and a household that restored only from its export would lose every tag
it had made.

## What is added

Two files, each the rows of one table:

- **`tags.csv`** — one row per tag: its id, its name, its colour, the category it is tied to (empty when
  it is global) and its creation time. A global tag's empty category column is the fact itself, so it is
  written rather than left out.
- **`transaction-tags.csv`** — one row per tag a transaction carries: the transaction's id, the tag's
  id, and the instant the tag was put on the row.

They join `THE_FILES_EVERY_MEMBER_GETS` after `rules.csv`, because they are the categories area's files
and that is where its two already sit, and both are named in the README's description of columns
(`OPS-R30`). An `OWNER`'s export is unchanged: the tags are every member's data, not an Owner's alone.

## The requirements and scenarios this lands

- **`OPS-R27`** is amended in place, naming the two files and the count it now holds: twelve.
- **`OPS-S21`** is amended in place, its list naming the two files.
- **`OPS-S32`** is added: GIVEN a household with two tags, one of them carried by three transactions,
  WHEN a member's export is read, THEN it holds a file of the tags and a file of which transaction
  carries which tag, each column of both is described in the README, and the same export taken twice
  holds the same rows in the same order.
