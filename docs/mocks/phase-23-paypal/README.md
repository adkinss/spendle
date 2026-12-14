# Phase 23 mocks — PayPal: sync a Business account, or import its activity file

These are the drawings of phase 23 (D69). **The user approved them on 2026-12-13**, which is the gate before
any UI test or UI code (`.clinerules` section 7). The words they need
in `specs/` are the amendment `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`, which is
not applied yet. The facts behind both are in `docs/research/paypal.md`.

Every page loads the sheets of the approved connections pages (`../phase-21-connections/change.css` and the
sheets it builds on); `change.css` here adds only the two ways side by side, the *by sync* / *by file* word,
the found columns and the preview's last column.

## 1. The pages, and the spec ids each one shows

| Page | What it draws | Spec ids |
|---|---|---|
| `connections.html` | The box with the SimpleFIN and PayPal tiles, and six connections: a PayPal one by sync with Sync now, two by file with Import file, one of them removed with its act not available | `SYN-R54`, `SYN-R55`, `SYN-R58`, `SYN-S58`, `PPL-R01` |
| `add-paypal.html` | The PayPal page: the two ways side by side, the client ID and secret with PayPal's refusal under them, the way by file with a name alone, the count of 5, and the page when all 5 are in use | `SYN-R55`, `PPL-R01` to `PPL-R04`, `PPL-S01` to `PPL-S03`, `PPL-S05` |
| `import-file.html` | Import file: the file, the account the connection feeds, the columns found by the header, the five counts, a preview with a funding row, a fee row and two skipped rows, and the two refusals that store nothing | `PPL-R20` to `PPL-R23`, `PPL-S22` to `PPL-S25` |
| `view-paypal.html` | A connection by sync: Edit, Import file and Sync now; PayPal's state sentence; a balance in another currency; and the history with a file import in it | `SYN-R56`, `PPL-R09`, `PPL-R16`, `PPL-R19`, `PPL-S10` |
| `edit-paypal.html` | The name, one row per PayPal balance currency (the EUR one cannot be added), New client ID and secret, and Disconnect apart from the rest | `SYN-R57`, `PPL-R07`, `PPL-R09`, `PPL-R16`, `PPL-S08` |
| `states.html` | An import in progress, the three PayPal state sentences, a connection by file on Edit with no credential panel, and the report of an import with its rejected rows | `PPL-R07`, `PPL-R18`, `PPL-R19`, `PPL-R22`, `PPL-S19` to `PPL-S22` |

Each page is captured three ways by `scripts/render-mocks.sh`. `mock23-render2` → `finished
name=mock23-render2 exit=0`, 6 pages, 18 captures, read rather than assumed.

**Two faults the first render showed, fixed.** The PayPal page put its two ways in the wide column of a
split with a side panel, so each way was a third of the page and its form fell below the fold; the ways now
take the whole width and the two side panels stand under them. And the preview's last column (*Spendle
will*) stood at the right edge, because the shared sheet aligns a ledger's last column for its acts; it now
reads from the left, as the run history does.

**One fault the review found, fixed on 2026-12-13.** On `edit-paypal.html` the buttons *Save the name* and
*Replace the client ID and secret* stood level with the fields' titles, not with the boxes, because
`.form--row` lays a row out from the top and the buttons had no title above them. Both now carry
`form__actions--on-band` from `../phase-04-categories/categories.css`, the approved rule that puts a button
in the band an input is. `mock23-render3` → `finished name=mock23-render3 exit=0`, 18 captures. The edges
were measured in a 1440 by 1300 capture of the page rather than judged by eye: the name box and its button
both run from y 340 to 381, and the two credential boxes and their button all run from y 899 to 940.

**One limit of the captures.** A capture stops at the window's height, so the lower half of the forms on
`add-paypal.html`, the last preview rows of `import-file.html`, the credential and Disconnect panels of
`edit-paypal.html` and the last report rows of `states.html` are in the HTML and not in the 1440 by 900
PNG; the review reads them in the page itself.

## 2. Decisions the drawing makes, each one the review may move

1. **The two ways are one page, side by side**, because the way is chosen once and never changes
   (`PPL-R01`). The other drawing is two tiles, *PayPal (sync)* and *PayPal (file)*.
2. **The way is a small word after the service** in the table and every page head (*by sync*, *by file*),
   so a reader knows why one row offers Sync now and another Import file.
3. **The file page asks no column mapping**; it names the columns it found (`PPL-R21`). A file that lacks
   one is refused whole, and the banner names each missing column.
4. **A connection by sync also offers Import file** on View (`PPL-R20`), for history older than the API.
   The table keeps three acts per row, so its third act there is Sync now.
5. **The funding row is drawn with *Add, left out of reports*** in the preview (`PPL-R15`), so the member
   sees before the import that it will not count as income.
6. **The mark is the drawn wallet** of phase 21, not PayPal's logo (amendment, choice 8).

## 3. The words

`scripts/check-ste-text.sh /workspace/docs/mocks/phase-23-paypal` → `mock23-ste2` → **`2 problems`**,
both words the application already says and this phase does not change: the button *Stop syncing* of the
approved Edit page, and the `ACTIVE` sentence *Everything is working* of `SYN-R30`, whose PayPal form
`PPL-R19` keeps. The first reading (`mock23-ste`) found 4; the two of this folder's own (*When a column is
missing*, *The status is Pending.*) were rewritten. **This folder is therefore not pointed at the gate's
style check**, as `phase-17` to `phase-22` are not.

**The registry the folder joins.** `backend/tests/unit/test_plain_messages.py`'s `DRAWN_MOCKS` gains
`phase-23-paypal`, so every page is read for a rule number in its visible text; the rule numbers stand in
comments.

## 3a. The three words this folder lost on 2026-12-14, when the Venmo phase drew its pages

The user's decision of that day holds one page to one wording, and the newer Venmo drawings gave
the words for a connection by file. Three things of this folder are corrected to them:

- *Import file*'s own page reads *Spendle reads the file on your own server. Spendle sends nothing
  to PayPal.* — the file is read where Spendle runs, not on the member's own machine.
- The report's count of a row PayPal has not completed is **Not complete**, not *Not completed*.
- A connection by file on Edit draws no line about the sign-in it does not hold: the page goes from
  the accounts straight to Disconnect, and Disconnect says *Spendle stops the imports for this
  connection. The account and all its transactions stay.*

The history's row for an import is corrected too, to the run's own member-first sentence
(*Sam imported Download.CSV.*). Every page was rendered again: `mock24-render3`.

## 4. The slices this phase lands in, once approved

The amendment's section 10: 23.1 the specs and the pins; 23.2 the fake and the client; 23.3 a connection's
way, the service and the credential; 23.4 what a sync stores; 23.5 the failures; 23.6 the file reader and
Import file; 23.7 the box, the PayPal page and the table; 23.8 View, Edit and the guide's step 3; 23.9 the
settings, the runbook and the whole gate.
