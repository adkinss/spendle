# Phase 22 mocks — the `WALLET` type, and one purchase paid through a wallet

These are the drawings of phase 22. **All six pages are approved**: the four of 22.0 and `export.html` (the
user, 2026-12-12 and 2026-12-13) and **`pair.html`, approved on 2026-12-13**. It was drawn that day, when
the user answered that a row's *Open pair* opens the pair itself. Approval is the gate before any UI code
or UI test for that screen (`.clinerules` section 7). The words the four approved
pages need in `specs/` are the amendment
`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, drafted with this folder; the
words `pair.html` needs are a second, smaller amendment,
`docs/amendments/002-accounts-transactions-the-pair-view.md`, drafted with it.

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
| `pair.html` | One pair opened from a row's *Open pair*: the purchase and the funding side by side with their own facts, what the figures do, the unlink, and four states — the read in flight, the read failed, a Viewer, and the pair gone | `ACC-R78`, `ACC-R79`, `ACC-R74`, `ACC-R71`, `ACC-R75` |

**`pair.html` is the one page drawn after the four of 22.0 were approved**, and it is drawn on the user's
answer of 2026-12-13. The four of 22.0 draw *Open pair* on both ends of a pair and on a transfer's row,
and no requirement named where that press lands: `002` named no read of a link, `/api/paid-through` had
five routes and none of them read one, and phase 2 had recorded *Open pair* as "drawn and deliberately
not built" for exactly that reason (the note of slice 2.7, and this folder's section 3 decision 5). Asked
which way to settle it, the user chose **a page of the pair's own**, so 22.5 draws it before it builds
it, and the read it needs is the amendment's own `ACC-R79`.

**What `pair.html` decides, each one the review may move.**

1. **The two ends are named by their role:** *The purchase* and *The funding*, the words `ACC-R72` gives
   them, rather than *From* and *To*. A paid-through pair is not money moving from one side to the other.
2. **The wallet is marked by the drawn wallet** in front of its account name, as the list's row marks it.
3. **Each end names the other** in its sub line — *Paid with Everyday Checking* on the purchase, *Paid
   through PayPal* on the funding — which is the amendment's decision 4, said in the same words the
   list's row says them.
4. **The funding's sub line also says what it does to the figures** (*not counted as spending*), because
   `ACC-R74` leaves it out of every figure and that is the question a member opens a pair to ask.
5. **The unlink stands above the explanation**, so the page's own act is in the capture. The acts of a
   page are read by a review that may never scroll, and this page's act is one press.
6. **The page has a way back that is not the browser's:** *Back to the transactions*, in the header of
   the page and beside the failed read's *Try again*.
7. **After the unlink the page returns to the list** (state D), because the pair it was showing is gone
   and the two rows are ordinary rows again. The list is where both of them are read.
8. **A Viewer's pair is the same page with the press absent**, as every screen of the money area is for a
   Viewer (`ACC-R13`).

**`export.html` and `pair.html` are the two pages this folder drew after the four of 22.0 were approved**,
and each was drawn in the slice that needed it. `export.html` was drawn in 22.3: the amendment's section
4.3 gives `OPS-R27` a sixth accounts file, and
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

`pair.html` was drawn in 22.5, on the user's answer of 2026-12-13 to the one question the four approved
pages left open. **The user approved it on 2026-12-13**, and the two halves of 22.5 followed: 22.5a applied
the amendment it carries and built the read of a link, and 22.5b built the page it draws — the two ends by
their role, the sub lines, the unlink and the four states — and the row's marks that lead to it.

**22.6 built the second table from `review.html` and its five states from `review-states.html`** — the
purchases paid through a wallet under the transfers' table, each titled with its own count and paged and
answered on its own (`ACC-R76`, `ACC-R77`), the item's figure of both kinds added (`NAV-R06`, `NAV-S14`),
and the guide's step 5 counting both (`GST-R01` as restated, `GST-S14`) — and brought
`docs/mocks/phase-14-getting-started/` level with the specification, whose step 5 has read **Link the
pairs between your accounts** since the amendment was applied in 22.1.

Each page is captured three ways by `scripts/render-mocks.sh`: the page at 1440x900, the same page inside a
browser window, and the page at a phone width. `mock22-pair3` → `finished name=mock22-pair3 exit=0`, **18
captures** — six pages, three apiece. The captures were read rather than assumed.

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
**And `pair.html`'s unlink first stood under the explanation, which put the page's own press below the fold
of every capture**; the reads of `pair.png` showed a heading cut in half at the bottom edge, so the acts now
stand above the explanation and the press is in the 1440x900 capture.

**Three limits of the captures.** A capture stops at the window's height, so the third row of the second
table in `review.html`, states C to E of `review-states.html`, the hint under the type in
`confirm-and-wallet.html`, and in `pair.html` the *What the figures do* panel and the *After the unlink*
state are in the HTML and not in the 1440x900 PNG; the review reads them in the page. At 390 wide the
tables scroll sideways (`table-scroll`), as every approved table does, and `pair.html`'s two ends stack,
one above the other, which its `pair.phone.png` shows.

## 3. Decisions the drawing makes, each one the review may move

1. **The columns are *Purchase* and *Paid by*,** not *From* and *To*, because a paid-through pair is not
   money moving from one side to the other.
2. **The wallet is marked by the drawn wallet** in front of its account name, the glyph phase 21 drew for
   PayPal, so the purchase side is found without a colour to decode.
3. **The title stays *Transfers to review*,** and the subtitle names both kinds (`NAV-R07`).
4. **A count that is not complete is not drawn.** While the second read is in flight, or when it fails,
   the item reads *Loading…* or *Unavailable* rather than the transfers' count alone (`NAV-R11`).
5. **Both ends of a link offer *Open pair* and *Unlink*, and neither offers *Delete*** while it is
   linked, exactly as a transfer's row does (`ACC-R75`). **Where *Open pair* lands** is `pair.html`, and
   it is the one thing this decision left open: the user settled it on 2026-12-13 by asking for a page of
   the pair's own.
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
/workspace/docs/mocks/phase-22-paid-through` → **`24 problems`** (`mock22-ste8`), over **488 pieces** of
the six pages' visible text: 39 in `confirm-and-wallet.html`, 101 in `export.html`, 65 in `pair.html`,
75 in `review-states.html`, 116 in `review.html` and 92 in `transactions.html`, counted with
`tests.support.ste_text.pieces_of_page` (`mock22-pieces4`). **Nineteen of the twenty-four are the word
*Checking***: the example account's own name in sixteen places, the bank description *TRANSFER TO
CHECKING*, the type word where the account form's sentence names the seven types, and the option label
*Checking* in the form itself — every one the application's own word for that account or that type. One
is the existing form label *Opening balance*. **The other four are *the funding***, which is `ACC-R72`'s
own name for that end of a link and not a word this page chose. **All six of `pair.html`'s problems are
among those:** *Everyday Checking* twice and *the funding* four times, so every one of them is a word the
application already uses. None of the twenty-four is a sentence this folder writes. The first reading
(`mock22-ste2`, 22 problems) found five of this folder's own sentences, and they were rewritten: two
passives, an `-ing` noun, and the two refusals, which now say *You cannot link…* and *You cannot archive
PayPal.* **And `pair.html` was written to the same rules rather than around them** (`mock22-ste8` over its
first draft found twelve problems): *nothing is sent* became *it sends nothing*, *the pair is being read*
became *Spendle reads the pair*, *what a Viewer is given* became *what a Viewer reads*, *it may have been
unlinked already* became *you may have unlinked it already*, and *the pair this page was showing is gone*
became *this page has no pair to show*. **This folder is therefore not one of those the gate's check is
pointed at**, which is `phase-16-tags` alone, and it joins `phase-17` to `phase-21` among the folders the
check does not cover.

**The registry the folder joins.** `backend/tests/unit/test_plain_messages.py`'s `DRAWN_MOCKS` gains
`phase-22-paid-through`, so every page is read for a rule number in its visible text; the rule numbers
stand in comments. `mock22-guards` (`scripts/check-slice.sh` over `test_plain_messages.py` and
`test_ste_text.py`) → `finished name=mock22-guards exit=0`, `24 passed`.

## 5. The slices this phase lands in, once approved

22.1 the amendment applied to the eight specs; 22.2 the backend's domain and schema; 22.3 its acts and
routes; 22.4 the readings that leave the funding out; 22.5 the frontend's `WALLET`, the rows' marks and
the unlink — **in two halves, because `pair.html` needs a read the first amendment does not name**: 22.5a
the read of a link and the fact a row carries (`ACC-R78`, `ACC-R79`, the second amendment applied to
`002` with its scenario pins moved), and 22.5b the rows' marks, the pair page and the unlink's
confirmation; 22.6 the second table, the item's count and the guide's step 5; 22.7 the runbook and the
whole gate. Each slice is a RED run of its own tests and then the least code that passes them.

