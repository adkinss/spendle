# Phase 24 mocks — Venmo: import the statement you download

These are the drawings of phase 24 (D70). **The user approved them on 2026-12-13**, which is the gate before
any UI test or UI code (`.clinerules` section 7). The words they need in `specs/` are the amendment
`docs/amendments/015-venmo-the-statement-file-and-the-wallet.md`, which the user approved on 2026-12-13
and which is not applied yet — its `VNM-R14` and `VNM-S16` were added by that review. The facts behind both
are in `docs/research/venmo.md`.

Every page loads the sheets of the approved connections pages (`../phase-21-connections/change.css` and
the sheets it builds on) and the PayPal phase's `../phase-23-paypal/change.css`, which draws the way word,
the found columns and the preview's last column. `change.css` here adds only the month of a statement and
the band of its two balances.

**Every name, amount and date on these pages is made up.** None comes from the statement the user
supplied; that file gave the layout and the column names, and nothing else of it is drawn.

## 1. The pages, and the spec ids each one shows

| Page | What it draws | Spec ids |
|---|---|---|
| `connections.html` | The box with three tiles (SimpleFIN Bridge, PayPal, Venmo statement), and eight connections: two Venmo ones by file with Import statement as their third act, one of them with no import yet | `SYN-R53` to `SYN-R55`, `SYN-R06`, `VNM-R01`, `VNM-R03` |
| `add-venmo.html` | The Venmo page: one way, a name and Add, the three steps with Venmo's own words for its statements, the count of 5, and the page when all 5 are in use | `SYN-R55`, `VNM-R01`, `VNM-R02`, `VNM-R04`, `VNM-S01`, `VNM-S02` |
| `import-statement.html` | Import statement: the file and its month, the account the connection feeds, the columns found by the header, the two balances, the five counts, a preview with a fee row and two skipped rows, and the two refusals that store nothing | `VNM-R04` to `VNM-R12`, `VNM-S05` to `VNM-S14` |
| `view-venmo.html` | A Venmo connection: Edit and Import statement, no Sync now; the state sentence; the last import, its month and its balance; the history of the imports | `SYN-R56`, `VNM-R02`, `VNM-R03`, `VNM-R10`, `VNM-R13`, `VNM-R14`, `VNM-S15`, `VNM-S16` |
| `edit-venmo.html` | The name, the one Venmo balance added as a wallet, no credential panel, and Disconnect apart from the rest | `SYN-R57`, `VNM-R01`, `VNM-R02`, `VNM-S01`, `VNM-S03` |
| `states.html` | An import in progress, a connection with no account yet, a household in another currency, and the report of an import with its kept balance, a rejected row, and the words for a file with no closing balance | `VNM-R03`, `VNM-R06`, `VNM-R09`, `VNM-R10`, `VNM-R12`, `VNM-R14`, `VNM-S04`, `VNM-S07`, `VNM-S11`, `VNM-S12`, `VNM-S14`, `VNM-S16` |

Each page is captured three ways by `scripts/render-mocks.sh`. `mock24-render2` → `finished
name=mock24-render2 exit=0`, 6 pages, 18 captures, read rather than assumed.

**Two faults the first render showed, fixed.** The month of the file stood apart from the file's size in a
second, larger type, so it read as a separate field; it now takes the hint's own size and colour, set off by
a dot and its weight. And the history's first row said *a row with no date* while the report on
`states.html` rejects that row for a date in another form; both now say the same thing.

**One fault the review found, fixed on 2026-12-13.** On `import-statement.html` the two fields of step 1,
*The file* and *Into this account*, did not line up: the shared `.filters` grid of
`../phase-04-categories/categories.css` lines its fields up by their bottom edge, and the file field (a box
and a hint of two lines) is taller than the account field (a line of words), so the account's title stood
lower than the file's. Two rules of this folder's `change.css` fix it: `.filters--top` lines the fields up
by their top, so the two titles share one line; and `.field__value--on-band` gives the account's words the
height of an input, so they read on the file box's line and the two hints start on one line. Read from the
`mock24-render6` capture (`finished name=mock24-render6 exit=0`): the titles stand at y 338, the file box
from y 354 to 395 with the account's words centred on it, and both hints start at y 412.

**One limit of the captures.** A capture stops at the window's height, so the preview rows and the import
button of `import-statement.html` and the lower half of the report on `states.html` are in the HTML and not
in the 1440 by 900 PNG; the review reads them in the page itself.

## 2. Decisions the drawing makes, each one the review may move

1. **One form, no second way.** Venmo offers nothing to sync with (`VNM-R01`), so the page does not draw a
   way that is not there, even a disabled one.
2. **The tile keeps phase 21's words and mark**: *Venmo statement*, *Imports the statement file that you
   download from Venmo*, and the import glyph, not Venmo's logo.
3. **The third act is Import statement**, the amendment's choice 1.
4. **The two balances stand in a band above the preview**, not as rows of it, because they are not
   transactions (`VNM-R10`). The band says what Spendle keeps.
5. **The preview's title is the other person's name and its second line is the note** (`VNM-R07`, the
   amendment's choice 2); a fee row is drawn under the row it belongs to.
6. **View names the last import and the newest month** in place of the last sync and the schedule, and
   says *Import a statement from Venmo each month* rather than *Spendle checks … once a day*, because a
   connection by file is never scheduled (`VNM-R03`, `VNM-R14`).
7. **A connection with no account yet is drawn Active**, with a sentence that says to select the account
   first (`VNM-R14`). The application has no other state for a connection that is ready and not yet used.

## 3. The words

**The words are held to ASD-STE100**, the rules `../phase-16-tags/README.md` states: one idea in one
sentence; at most 20 words in an instruction and 25 in a description; the active voice; the simple
present, past and future, with no present perfect and no progressive; one word for one meaning; and no
contraction, no `-ing` word as a noun, and no noun of three or more words.

**The check reads four of those rules, and the review read the rest.** `scripts/check-ste-text.sh` finds
a long sentence, a contraction, an `-ing` word and the common shapes of the passive; it cannot see two
ideas in one sentence, a fragment, the present perfect or two words for one meaning. So every sentence of
the six pages was also read by hand, at the review's request of 2026-12-13: 32 sentences were rewritten,
after the 3 the check itself had found (35 in all):

- **Two ideas in one sentence**, each now two sentences: *You download a statement from Venmo. Spendle
  reads the statement.*; *Spendle reads the file on your own server. Spendle sends nothing to Venmo.*;
  *Open Edit. Add the Venmo balance as an account.*; *Spendle uses one currency. Spendle cannot import
  this file …*; *Spendle added the transactions. Spendle kept no balance.*
- **A sentence that said the one before it again**: *Spendle can read your accounts and never moves
  money* → *Spendle does not move money*, on the connections page and the Add page.
- **Fragments**, each now a sentence: *For a personal Venmo account.* → *Use this for a personal Venmo
  account.*; *Optional.* → *You can leave this empty.*; *The account of this connection.* → *This is the
  account of this connection.*; the history's *The last 30 imports, newest first.* → *This table shows
  the last 30 imports. The newest import is first.*; and a run's *Imported … by Alex.*, which had no
  subject, → *Alex imported …*.
- **The present perfect and the progressive**: *Venmo has not completed it* → *Venmo did not complete
  it*; *Everything is working* → *This connection has no problems*.
- **The passive**: *can be linked* → *Spendle can link*; *When no account is chosen* → *When the
  connection has no account*.
- **One word for one meaning.** *Select* for every *choose* (the headings, the steps, the banners).
  *Transaction* for what an account holds, and *row* only for a line of the file: *its rows* → *its
  transactions*, *Spendle has this row* → *Spendle has this transaction*, *Fee of the row above* → *The
  fee for the transaction above*. *Sends nothing to* for *makes no call to*, the words the import page
  already uses. *Uses* for a household's currency, because *keeps* means what Spendle stores. And *way*
  stays the word for how a connection reads, so *Venmo has no way for Spendle …* → *Venmo gives Spendle
  no access to your account. A statement is the only source.*
- **The `-ing` words**: *Stop importing* → *Stop the imports*; *closing balance* → *balance for the month
  end*.

`scripts/check-ste-text.sh /workspace/docs/mocks/phase-24-venmo` → `mock24-ste3` → **`1 problem`**:
*Ending Balance*, which is Venmo's own column name and is drawn as the statement writes it, because the
page lists the columns the file has. The readings before it found 5 (`mock24-ste`) and 2 (`mock24-ste2`).
**That one name is why this folder is not yet pointed at the gate's style check**; making the check skip a
column name is a change to the check, with its own test, and is not done here.

**Three words this review left, and why.** *Rows* in *22 rows*, *Import 19 rows* and *20,000 rows* counts
the lines of a file, which is the word's one meaning. *Fee rows* is the count's label in the approved phase
23 file page and in the built `ImportFileScreen.tsx`, so it changes with that screen or not at all.

**The state sentence was the one thing that needed the user's word, and it was given.** *This connection
has no problems. Import a statement from Venmo each month.* is new words for a connection by file, which
`SYN-R30` does not give — the same gap the PayPal phase left open. The user approved it on 2026-12-13 as
**`VNM-R14`**, with **`VNM-S16`**, and the rule covers both `ACTIVE` sentences these pages draw (the one
above, and *Select the account of this connection on Edit. Then import a statement from Venmo.* on
`states.html`) and keeps `SYN-R30`'s words for `DISCONNECTED`. **The same gap is still open for PayPal:**
`PPL-R19` keeps `SYN-R30`'s `ACTIVE` words with *PayPal* for *the bank*, so
`../phase-23-paypal/view-paypal.html` still tells a connection by file that *Spendle checks PayPal once a
day*. The amendment's section 5 records it as open and not this phase's to fix.

**The registry the folder joins.** `backend/tests/unit/test_plain_messages.py`'s `DRAWN_MOCKS` gains
`phase-24-venmo`, so every page is read for a rule number in its visible text; the rule numbers stand in
comments.

## 4. The slices this phase lands in, approved on 2026-12-13

The amendment's section 10: 24.1 the specs and the pins; 24.2 the `VENMO` service and its wallet account;
24.3 the statement reader; 24.4 Import statement; 24.5 the pages; 24.6 the runbook and the whole gate.

## 5. The corrections of 2026-12-14, when slice 24.5 drew these pages

**The user's decision of that day: where this folder's words and a built page's words differ, these win,
for both services, and the phase-23 drawing is corrected with them — one page, one wording.** Four things
were drawn differently from what phase 23 built, and a fifth from what phase 23 drew:

- The import page's subtitle was *Spendle reads the file on this computer and sends nothing to PayPal.*
  It is now this folder's own: *Spendle reads the file on your own server. Spendle sends nothing to
  Venmo.* — the file is read where Spendle runs, not on the member's own machine.
- The report's count of a row the file's service has not completed was *Not completed*. It is **Not
  complete**, as this folder draws it, on both services' pages.
- Edit for a connection by file drew one line that this folder does not: *This connection reads files.
  Spendle holds no PayPal sign-in for it, and makes no call to PayPal.* The line is gone from the page and
  from `../phase-23-paypal/states.html`, and the page goes from the accounts straight to Disconnect.
- The run's own sentence was *Imported Download.CSV by Sam.*, with no subject. It is member-first —
  *Sam imported Download.CSV.* — as this folder's history draws it, and it names the rows the import
  refused with **the report's own reason** for each one: the sentence's clause is the reason the report
  states beside that row's line, so the history and the report cannot say different things about one row.
  The folder's history row is corrected where it summarised that reason.
- Disconnect for a connection by file is now *Spendle stops the imports for this connection. The account
  and all its transactions stay.* as this folder draws it, and the account table's press is **Stop the
  imports** where a connection by sync is **Stop syncing** — the way decides which (`SYN-R58`).

**What the drawn pages now show, and the two places they follow the built convention instead.** The
preview's bold name is the row's **description** and the line under it its **payee**, drawn only when the two differ (`VNM-R07` fixes what the two *are*, not which is bold), and the pill list names all twelve
columns the reader reads, both of which this folder is corrected to. A balance carries no sign (`$86.15`,
not `+$86.15`). Everything else is as it was approved.

Each page was rendered again after these corrections: `mock24-render3` → `finished
name=mock24-render3 exit=0`, the two folders' 11 pages and 33 captures.
