# Phase 22 mocks — the `WALLET` type, and one purchase paid through a wallet

These are the drawings of phase 22. **They await the user's approval**, which is the gate before any spec
edit, UI test or UI code (`.clinerules` section 7). The words they need in `specs/` are the amendment
`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, drafted with this folder.

## 1. What phase 22 builds

A card or a bank account pays for a PayPal or a Venmo purchase, so the bank shows `PAYPAL *INST XFER` and
the wallet shows the merchant: one purchase, seen twice. The user's answers of 2026-12-12: the link joins
the two rows, the wallet's row counts and the bank's row is left out, Spendle suggests the pairs the way it
suggests transfers, and the `WALLET` account type moves into this phase so that the row in the wallet is
always the purchase.

## 2. The pages, and the spec ids each one shows

| Page | What it draws | Spec ids |
|---|---|---|
| `review.html` | `/accounts/review` with both tables: the transfers (unchanged, cut to two rows) and the purchases paid through a wallet, two ticked, with the item's count of both | `NAV-R06`, `NAV-R08`, `ACC-R72`, `ACC-R76`, `ACC-R77`, `NAV-S14` |
| `review-states.html` | The second table's five states: a refused pair in a bulk link, all done, loading, the read failed, and a Viewer | `ACC-R77`, `ACC-S82`, `NAV-R09`, `NAV-R11`, `SPD-R25` |
| `transactions.html` | The list with a purchase and its funding marked *Paid through*, each with *Open pair* and *Unlink*, beside a transfer and two ordinary rows; the figures count the purchase once | `ACC-R74`, `ACC-R75`, `ACC-R71`, `ACC-S76` |
| `confirm-and-wallet.html` | The unlink's confirmation, two refusals in the API's words, and the account form with *Wallet* | `ACC-R71`, `ACC-R72`, `ACC-R08`, `ACC-R02`, `ACC-S75`, `ACC-S77`, `ACC-S79`, `ACC-S80` |
| `export.html` | Settings → Export with the thirteenth file, `paid-through-links.csv`, sixth in both lists and described in the README's own panel | `OPS-R27`, `OPS-R30`, `ACC-R72` |

**`export.html` is the one page this folder drew after the four of 22.0 were approved**, and it was drawn in
22.3: the amendment's section 4.3 gives `OPS-R27` a sixth accounts file, and
`backend/tests/unit/test_operations_ui.py` holds the page's own list
(`frontend/src/features/operations/wording.ts`) to the archive's
(`spendle/operations/domain/exporting.py`), so the page moves with the file. The drawing is
`../phase-16-tags/export-with-tags.html` with one row added and the two counts moved, rendered as
`export.png`, `export.frame.png` and `export.phone.png` (`mock22-export` → `finished name=mock22-export
exit=0`, three captures, read rather than assumed). **The user approved it on 2026-12-13**, and the
page's own list then moved with it: `paid-through-links.csv` is sixth in `EXPORT_FILES` and in
`ExportScreen.test.tsx`'s list, and `slice-22-3-page` (`scripts/check-slice.sh
backend/tests/unit/test_operations_ui.py frontend/src/features/operations/ExportScreen.test.tsx`) →
`exit=0`, `3 passed` and vitest `Tests 5 passed`.

Each page is captured three ways by `scripts/render-mocks.sh`: the page at 1440x900, the same page inside a
browser window, and the page at a phone width. `mock22-render5` → `finished name=mock22-render5 exit=0`,
12 captures. The captures were read rather than assumed.

**What the reads of the captures changed, and each was a fault rather than a taste.** The first render gave
the two account columns of each review table the spare width (`col--grow`), which pushed the acts into the
middle of the row; the review tables now size their columns as the approved phase 13 table does. The list's
figures first read −$1,029.95 — the approved page's total plus the purchase — which no row on this page
adds up to; they now read −$287.47, the three rows that count, so every figure is made of the rows drawn.
And the review tables' row acts were first drawn as text presses and the sheets they loaded defined no
`.icon-button` at all, so the transactions list's own icons rendered with the browser's default button
styling. **The row acts of both tables are now icon buttons** — the chain link and the cross of the approved
`../phase-02-accounts/suggestions.html`, which is what the amendment of 2026-12-07 asked for ("'Link as a
transfer' should be an icon that makes sense. Same for 'Dismiss'") — and every page loads
`../phase-02-accounts/accounts.css`, where that control is drawn. **The bar over the table keeps its text
presses** (*Link 2*, *Dismiss 2*), because their label carries a count and `SPD-R37` keeps the words of a
control whose label is a sentence or a count; the two review pages that already exist draw it that way.

**Two limits of the captures.** A capture stops at the window's height, so the third row of the second
table in `review.html`, states C to E of `review-states.html` and the hint under the type in
`confirm-and-wallet.html` are in the HTML and not in the 1440x900 PNG; the review reads them in the page.
At 390 wide the tables scroll sideways (`table-scroll`), as every approved table does.

## 3. Decisions the drawing makes, each one the review may move

1. **The columns are *Purchase* and *Paid by*,** not *From* and *To*, because a paid-through pair is not
   money moving from one side to the other.
2. **The wallet is marked by the drawn wallet** in front of its account name, the glyph phase 21 drew for
   PayPal, so the purchase side is found without a colour to decode.
3. **The title stays *Transfers to review*,** and the subtitle names both kinds (`NAV-R07`).
4. **A count that is not complete is not drawn.** While the second read is in flight, or when it fails,
   the item reads *Loading…* or *Unavailable* rather than the transfers' count alone (`NAV-R11`).
5. **Both ends of a link offer *Open pair* and *Unlink*, and neither offers *Delete*** while it is
   linked, exactly as a transfer's row does (`ACC-R75`).
6. **The funding has no category drawn** (—), as the transfer's row has none: it still waits in
   *Transactions to review*, which is the amendment's choice 3.
7. **The account form lists *Wallet* sixth, before *Other*,** with a hint that says what a wallet is. The
   list is drawn open (`size="7"`) so that the capture shows it; the app keeps a closed select.
8. **A row's two acts are icons that carry their words** (`SPD-R37`): the chain link is *Link as a
   transfer* or *Link as paid through*, and the cross is *Dismiss*, each as its accessible name and its
   tooltip. The transfers' table is drawn this way too, so the page has one way of answering a pair. The
   bar above the table keeps its text presses, whose label carries a count.

## 4. The words

**The words are read by the style check, and they are not clean.** `scripts/check-ste-text.sh
/workspace/docs/mocks/phase-22-paid-through` → **`18 problems`** (`mock22-ste6`), over **322 pieces** of
the four pages' visible text: 39 in `confirm-and-wallet.html`, 75 in `review-states.html`, 116 in
`review.html` and 92 in `transactions.html`, counted with `tests.support.ste_text.pieces_of_page`
(`mock22-pieces3`). Sixteen of the eighteen are the account name *Everyday Checking* and the bank
description *TRANSFER TO CHECKING* of the example data, one is the word *Checking* where the account
form's sentence names the seven types — the application's own label for that type — and one is the
existing form label *Opening balance*. None is a sentence this folder writes. The first reading
(`mock22-ste2`, 22 problems) found five of this folder's own sentences, and they were rewritten: two
passives, an `-ing` noun, and the two refusals, which now say *You cannot link…* and *You cannot archive
PayPal.* **This folder is therefore not one of those the gate's check is pointed at**, which is
`phase-16-tags` alone, and it joins `phase-17` to `phase-21` among the folders the check does not cover.

**The registry the folder joins.** `backend/tests/unit/test_plain_messages.py`'s `DRAWN_MOCKS` gains
`phase-22-paid-through`, so every page is read for a rule number in its visible text; the rule numbers
stand in comments. `mock22-guards` (`scripts/check-slice.sh` over `test_plain_messages.py` and
`test_ste_text.py`) → `finished name=mock22-guards exit=0`, `24 passed`.

## 5. The slices this phase lands in, once approved

22.1 the amendment applied to the eight specs; 22.2 the backend's domain and schema; 22.3 its acts and
routes; 22.4 the readings that leave the funding out; 22.5 the frontend's `WALLET`, the rows' marks and
the unlink; 22.6 the second table, the item's count and the guide's step 5; 22.7 the runbook and the whole
gate. Each slice is a RED run of its own tests and then the least code that passes them.
