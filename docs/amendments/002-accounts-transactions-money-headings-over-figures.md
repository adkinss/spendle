# 002 — a money column's heading sits over its figures

**Status: approved by the user on 2026-12-07, and applied to `specs/002-accounts-transactions.md` in
the same change.** This is the amendment of `specs/002`'s §3. It adds `ACC-R62` (`ACC-S62`) about how
the tables that hold money draw their heading row.

## 1. The report

The member's instruction of 2026-12-07:

> "Under Transactions tab, the 'Transactions, Newest Posted First' table should have 'Amount' title
> right-justified so it sits above the dollar amounts. Under Accounts tab, the 'Active accounts' table
> should have 'Balance' title right-justified as well. When clicking 'Open' under Accounts tab and
> viewing 'Recent transactions' table, the 'Amount' title should be right-justified as well."

Each of the three tables draws its figures right-aligned but leaves the heading of that column at the
column's left edge, so the word *Amount* or *Balance* sits over the empty width to the left of the
numbers instead of over the numbers themselves.

## 2. What the change is

The heading of a column that holds money is drawn at the column's right edge, over its figures. This is
already the design's own rule: `docs/mocks/phase-00-foundation/sheet.css` gives
`table.money-table th.amount` the same right alignment as `td.amount`, under
`SPD-R08` — "in tabular figures so columns align". The phase-02 mocks had applied `.amount` to the
figures of the two transaction tables but left the *Balance* and *Amount* headings without it, and the
screens right-aligned no heading at all. The change puts the heading over its figures on the three tables
the member named.

## 3. The requirement this adds

- **ACC-R62** *(added 2026-12-07)* A column that holds money SHALL be right-justified in its heading row
  as its figures are in its rows: on the transactions list, on the active accounts list, and on one
  account's recent transactions, the heading of the amount column — *Amount* on the two transaction
  tables and *Balance* on the accounts table — SHALL sit over the figures beneath it rather than at the
  column's left edge (`SPD-R08`).

- **ACC-S62** *(R62)* GIVEN the transactions list, the active accounts list and one account's recent
  transactions, WHEN each table is drawn, THEN the heading of its money column is right-justified, so it
  sits over the figures beneath it and not over the width to their left.

## 4. What the change touches, and what it leaves alone

Only the heading row of the three tables: `frontend/src/features/accounts/TransactionsScreen.tsx`,
`AccountsScreen.tsx` and `AccountScreen.tsx` put `text-right` on the money column's heading cell, and each
screen's existing test gains one assertion that the heading carries it. No read, no act and no backend
file changes; the figures, their formatting and their own right alignment are exactly as `SPD-R08` and the
tables have them.

## 5. Status of the mock

The figures of the three tables were already drawn with `.amount`; adding it to the *Amount* and *Balance*
headings is the mock's own rule applied to the heading, in `transactions.html`, `accounts.html` and
`account.html`, and the phase-02 folder's PNGs are re-rendered with it. A right-aligned heading is visible
in a single rendered page, so the rendered pages are the evidence.