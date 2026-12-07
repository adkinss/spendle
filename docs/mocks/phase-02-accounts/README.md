# Phase 2 mocks — accounts and transactions

These are the screens of `specs/002-accounts-transactions.md` (code `ACC`), drawn before any of them is
built. Phase 2 implements all 52 of the spec's scenarios, and **approval of this folder is the gate
before any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Changed on 2026-12-07, and approved by the user the same day — "everything else is approved", with one
correction: every act in a transaction row is an icon, so *Note*, *Include* and *Open pair* join the set
this folder first drew as words.** Four things the member asked for are drawn here and nowhere else: the
two acts that end an account are confirmed by typing the act's own words (`account-confirm-end.html`, new);
one account's recent rows are read twenty at a time and narrowed by the list's own controls, read-only
(`account.html`, `ACC-R60`); a row's delete is confirmed with the row's own summary
(`transactions-confirm-delete.html`, new, `ACC-R61`); and every act in a row is an icon that carries its
words on hover (`transactions.html`, `suggestions.html`, `SPD-R37`). The spec amendments behind them are
the two `docs/amendments/…2026-12-07` documents, and the decisions are 13 to 17 below. Unchanged from the
approved folder: everything the four changes do not name. **The spec itself is amended and the screens are
built in the next slice**, and the tests of `ACC-S59` to `S61` are written first and run failing, as the
amendments' section 7 says.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-02-accounts
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the buttons, the panels, the banners, the pills, the tiles and the
money table are the ones already approved, and the logo is the same `../phase-00-foundation/logo.svg`.
`accounts.css` holds only what these screens add: the money area's sub-navigation, the filter bar, form
fields, the split editor, the import steps and the wider ledger tables. Three small groups in it are
repeated from `identity.css` rather than imported, because a mock folder is read and rendered on its
own; in the application they are components declared once under `frontend/src/components/ui/`.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `accounts.html` | Accounts: the net worth with the count of accounts it covers, the active list with owner, visibility and a balance that carries when it was taken, the archived list, adding a manual account, and the states a household meets — empty, loading, a failed read, and the two refusals that stop an account going | `ACC-R01`–`R07`, `R15`–`R17`, `R02` (owed money is negative), `R13`, `R62`; `ACC-S01`–`S07`, `S15`, `S16`, `S62` |
| `account.html` | One account: its balance and the snapshots behind it, its recent transactions read twenty rows at a time and narrowed by the list's own five controls, visibility with its Save on the select's own line and the grants on a private one, the two ending acts with their refusals and the words each asks for, and the same screen for a manual account, an archived one and one a Viewer is reading | `ACC-R02`, `R04`, `R06`, `R08`–`R16`, `R59`, `R60`, `R62`; `ACC-S05`–`S11`, `S13`–`S15`, `S59`, `S60`, `S62` |
| `account-confirm-end.html` | **New.** The confirmation both ending acts open: the archive as it really appears, an overlay over the account page with the act's own button unavailable until `Archive this account` has been typed, and the delete's dialog below it with its phrase typed and its button live — the account's name, what the act does, and the refusal a transfer link gives | `ACC-R59`, `R06`–`R08`; `ACC-S59` |
| `transactions.html` | The list: the filter bar, the month's income, spending and net, one row per state (hand-entered, imported with its three locked values, left out of reports, linked as a transfer) with every act in a row drawn as an icon that carries its words on hover, a suggested transfer pair, the recently deleted with Undo, and paging over one crowded day | `ACC-R20`–`R23`, `R28`, `R30`, `R35`–`R38`, `R54`, `R61`, `R62`; `ACC-S19`, `S20`, `S21`, `S25`, `S28`, `S32`–`S35`, `S61`, `S62` |
| `transactions-confirm-delete.html` | **New.** The confirmation a row's Delete opens: the row's own summary named field by field — date, description, payee, account, category and amount — with Cancel and Delete and nothing to type, because this delete is reversible and appears in Recently deleted | `ACC-R61`, `R20`; `ACC-S61` |
| `add-transaction.html` | Adding one by hand, the three refusals the form gives, editing a row that came from a file (its date, amount and description shown and not offered), deleting one and undoing it | `ACC-R06`, `R19`–`R23`, `R33`; `ACC-S18`, `S19`, `S20`, `S21` |
| `split.html` | The split editor with the remainder in front of the member, the two misuse states that are refused, and the rule that a category on the whole and parts are exclusive | `ACC-R31`–`R34`; `ACC-S29`, `S30`, `S31` |
| `import.html` | The four steps of a CSV import: the file and the account, the column mapping with its date format, the first twenty mapped rows with a rejected one in place, and the import button that names how many rows will be stored; beside them the amount rule, the limits, the unclosed-quote refusal, the duplicate rule and the OFX/QFX path | `ACC-R24`–`R26`, `R39`–`R53`; `ACC-S22`, `S23`, `S37`–`S44`, `S46`–`S50` |
| `import-report.html` | What became of the file: imported, duplicates and rejected, each rejected row with its line and its reason, the duplicates naming the row already stored, the same file run twice, and the export with its two promises | `ACC-R26`, `R44`–`R48`, `R54`, `R55`; `ACC-S24`, `S44`, `S45`, `S51`, `S52` |
| `import-report-restored.html` | The report of an import that brought a row back: the restored count beside imported and duplicates, the restored row named with its line and the row it is, why a restore is not a second row and never a sync's act, and the preview's own restored count with the button that still presses | `ACC-R20`, `R22`, `R24`, `R41`, `R45`–`R47`, `R56`; `ACC-S53` |
| `suggestions.html` | The transfer suggestions read a page at a time, one suggested pair to a row with both halves on it, a tick a row and the heading's own select-all, the two presses that answer everything ticked above the table — as icons that carry their words on hover — and the page size at the pager's left with first / previous / next / last at its right | `ACC-R27`, `R28`, `R30`, `R37`, `R57`, `R58`; `ACC-S26`, `S28`, `S54` |
| `suggestions-states.html` | The same table in its states: a press that linked eleven pairs and refused one, its refusal drawn in the row it belongs to, a queue with nothing left to answer, a read in flight, a read that failed, and a Viewer's view with no tick column and no presses | `ACC-R13`, `R30`, `R37`, `R57`, `R58`; `ACC-S26`, `S54`, `S55`, `S56` |

**The rest of the spec is tested, not drawn**, and that is deliberate: `ACC-S12` (a member of another
household asking for these transactions), `ACC-S17` (an amount of −0.01 landing as exactly one minor
unit), `ACC-S22`'s fingerprint, `ACC-S36` (a November transaction reported at 03:00 UTC on 1 December)
and `ACC-S52`'s round trip are facts about an answer, a row and a clock, and no pixel shows them. Each
is named by a test, and the coverage check requires it once `ACC` is in the run.

**The four identity scenarios Phase 1 deferred to this phase** (`IDN-S12`, `S42`, `S44`, `S45`) land
here in the same way. `IDN-S12` — a Viewer creating a transaction — is the absence of every write
control on `transactions.html` and `account.html`; the other three are API facts (which member recorded
a row, another household's accounts, and every write route for money data), named by tests rather than
drawn.


## Decisions to approve, all reversible

1. **The money area gains a sub-navigation: Transactions and Accounts.** The rail and the header stay
   exactly as phase 0 approved them. The reason is the one Settings had in phase 1 — the Transactions
   destination now opens more than one screen, and one spec owns both of them. Accounts is not a sixth
   destination in the rail, which would change the approved shell.
2. **Net worth names how many accounts it covers and says nothing about any other.** `ACC-R17` asks
   for the count so nothing is silently counted or missing, and `ACC-R11` forbids revealing that a
   hidden account exists. The sentence that satisfies both is "Net worth · the 4 accounts you may see",
   and the line under it stops there: no "1 hidden", no asterisk.
3. **The balance snapshots are shown as a table with a "not used" row.** The rule of `ACC-R14` — the
   latest balance date wins, not the latest write — is invisible in a total, so `account.html` draws a
   row written later whose balance date is earlier and marks it as not the one in use. If you would
   rather the screen showed only the balance in use, the table is what would go.
4. **Every row state is shown in place in one list**, rather than in separate views: a hand-entered row,
   an imported row whose date, amount and description are the source's, a row left out of reports, and a
   row linked as a transfer. A member meets all four while reading, and the alternative — four views
   plus a legend — costs more than it explains.
5. **A found transfer is its own panel, and it says nothing is linked until it is accepted**
   (`ACC-R30`). It names both sides with their accounts, amounts and dates, and offers Link or Dismiss.
6. **The month's figures carry a panel that says what is in them and what is not** — ordinary rows in,
   out-of-reports rows and both halves of a transfer out (`ACC-R23`, `ACC-R28`), and never an account
   the viewer may not read (`ACC-R37`).
7. **A delete is offered from the row and undone from a "Recently deleted" panel**, rather than behind
   a confirmation dialog. `ACC-R20` makes the delete reversible and records the restoration, so the
   screen shows the way back rather than asking twice on the way in.
8. **Import is one page of four steps, and the preview shows a rejected row in place.** The file, the
   account, the mapping, the date format and the first twenty rows are one decision, and nothing is
   stored until the last step (`ACC-R39`, `ACC-R41`, `ACC-R45`). The Import button names how many rows
   will be stored, so the all-or-nothing rule is visible before it is applied.
9. **The report is a page, and the CSV export lives at the bottom of it.** Both are about whole files of
   transactions; the list keeps an "Export as CSV" control that carries the current filters with it
   (`ACC-R54`).
10. **The split editor keeps the remainder on screen and turns it into the refusal.** A member cannot
    check "the parts add up to the whole exactly" in their head (`ACC-R32`), so the remainder is a figure
    that becomes the error, and a part of zero and a 21st part are refused where they are entered
    (`ACC-R31`).
11. **The split editor offers the default category set that phase 4 seeds.** Each part carries a
    category (`ACC-R31`), and the set of categories is managed in phase 4 (`004`). This mock offers the
    default set so a member can split a transaction before the categories screen exists. The
    alternative is to hold splits back until phase 4, which `002` does not ask for — **this one is worth
    a sentence of confirmation, because it is the only place a phase 2 screen shows something another
    phase owns.**
13. **Two acts that end an account are confirmed by typing the act's own words, and everything else about
    the acts is untouched.** `ACC-R59`: the press opens a dialog naming the account and what the act does,
    and the act's own button is unavailable until `Archive this account` or `Delete this account` — the
    button's own label — is typed into the box. The two routes send the same single request they send
    today; `ACC-S05` to `S08` keep proving them. The alternative, a token the API checks, is decision 1 of
    `docs/amendments/002-accounts-transactions-confirmed-acts-a-paged-account-and-edit.md`. **This one is
    worth confirming, because it is the first act in Spendle whose confirmation is a typed phrase rather
    than a second press.**
14. **One account's rows are the list's own read, scoped to that account, and the panel is read-only.**
    `ACC-R60`: twenty rows a page with the size and the page a member chooses, and the list's five
    narrowings — text, category, source, an explicit date range and an amount range — with no month,
    because a month is the list's own figure. No tick column, no act on a row and no select-all: a row's
    acts live where the row is read whole. The account route of `ACC-S12`/`ACC-S13` is unchanged and the
    panel no longer calls it (decision 2 of the same amendment).
15. **A transaction's delete is confirmed with the row's own summary, and nothing is typed.** `ACC-R61`:
    date, description, payee, account, category and amount, with Cancel and Delete. The undo stays where
    it is, in Recently deleted, which is why this confirmation does not ask for the row's words.
16. **Every act in a transaction row is an icon that carries its words, and the queue's two presses
    are too. — Settled by the user on 2026-12-07.** `SPD-R37`: the pencil is *Edit*, the halved circle
    *Split*, the page *Note*, the eye *Include*, the trashcan *Delete*, the outward arrow *Open pair*,
    the broken chain *Unlink*, the chain *Link as a transfer*, the cross *Dismiss*, the tick *Save* and
    the wand *Make a rule* — each with its words as its accessible name and its tooltip. *Unlink* joined as
    the draft recommended; *Include* did not stay a word, so the eye drawing carries *Include* as its
    accessible name and its tooltip, which is where the words that say which way the toggle moves belong.
    What keeps its words is what is not an act on a row: the pager's four buttons, *Undo the delete*, the
    bulk presses with their counts, and a failed read's *Try again*.
17. **The row's action reads *Edit* for every origin.** `ACC-R21` and `ACC-R22` are unchanged: a row that
    came from a file or a bank has its date, its amount and its description shown and not offered, and its
    category, payee, note, splits and report flag editable. "Categorize" named only the first of those.


12. **On a phone, tables scroll inside their panels** — the phase 1 decision, unchanged. Here that is
    the transaction list, the snapshot table, the mapping table and the report. The filter bar becomes
    two columns, the sub-navigation wraps, and the split parts stay one row each rather than stacking.

## What is deliberately not here

- **No connection or bank-link screen.** Claiming a SimpleFIN token, mapping the accounts it returns and
  reading a run's history are phase 3 (`docs/mocks/phase-03-simplefin/`). This folder draws a *linked*
  account's shape — its snapshot balance, its last-synced time, its synced rows — because phase 2 stores
  them, and nothing about how they are obtained.
- **No categories screen, no rules, no review queue.** A transaction carries a category and a split part
  requires one (decision 11); the set itself, its rules and its review queue are phase 4.
- **No bills, no forecast, no dashboard, no insights.** The three questions on the dashboard's tiles are
  phases 5 to 8; this folder stops at the transactions those screens will add up.
- **No export screen of its own.** Export is drawn where it is used: as a control on the list, and with
  its column list and its two promises at the foot of `import-report.html` (`ACC-R54`, `ACC-R55`). The
  whole-household export and backup are phase 9 (`OPS-R21`–`OPS-R24`).
- **Nothing multi-currency, no investments, no loans' schedules, no attachments, no bulk edit.** All are
  out of scope in `002` section 1, and the screen for a multi-currency household is not a screen we are
  cutting, it is a product we are not building.
- **No "merge duplicates" screen.** A duplicate is counted and skipped (`ACC-R46`), and phase 2 has no
  requirement to reconcile one.
- **No comparison against a statement balance.** Reconciling is not in the spec, and a screen for it
  would invite a feature.

## Decision 13, added after the first render

The first render showed a real fault, and it is recorded here rather than quietly fixed: on the Accounts
and Transactions pages the wide tables sat in the left hand column of the two column layout, which is
1.45fr of the content width, and at 1440x900 the Balance column and the whole Actions column were cut
off at the panel's edge. The panel was scrolling, as designed, but a screen whose balance is behind a
scrollbar nobody can see is not a screen. Both pages now give the wide table the full content width on
its own row and put the short panels in two columns beneath it.

That is the layout rule for this phase: **a table of seven columns takes the whole width; a table of
three or four shares a row.** The captures to read for it are `accounts.png` and `transactions.png`,
where every column of both tables is visible, and their `*.phone.png` pairs, where the panel scrolls
sideways as the phase 1 decision said it would. Only those two pages were restructured; `import.html`
changed only by dropping a stray class from its mapping table, and the other four pages were not touched
between the two renders.

## The restored outcome, added by the amendment `D35` (`ACC-R56`)

This page was added after phase 2 was closed, by the amendment
`docs/amendments/002-accounts-transactions-deleted-and-duplicates.md`, which the user approved on
2026-12-06 and which `PLAN.md` records as **D35**. It answers a bug report: a member deleted a transaction
and then reimported the file that made it, and the import counted it a duplicate and wrote nothing.

The decision to approve here is the one the page draws: **a restored row is its own count**, a third
outcome beside imported and duplicate, on the report (`ACC-R47`) and on the preview (`ACC-R41`) — never
folded into the duplicate count, because a member told "one duplicate" would not know their transaction is
back. Why a restore rather than a fresh row is drawn in the right hand column: the two identity indexes
are unique over the whole table, so a second row of one identity cannot exist, and the import lifts the
deleted marker — the same change `ACC-R20`'s undo makes — and never a sync's act (`SYN-R38`). The captures
are `import-report-restored.png`, its `.frame.png` and its `.phone.png`; the page reuses `accounts.css`,
whose only two new lines are `tr.row--restored` and `.tile--restored`. None of the phase's other pages or
images changed.

## The suggestions at scale, added by the amendment `D36` (`ACC-R57`, `ACC-R58`)

These two pages were added after phase 2 was closed, by the amendment
`docs/amendments/002-accounts-transactions-transfer-suggestions-at-scale.md`, which the user approved on
2026-12-06 and which `PLAN.md` records as **D36**. A member with thousands of transactions to review asked
for the transfer suggestions as a table with bulk answers, and `002` had neither a window on that read
(one read handed over every pair) nor a plural act (`ACC-R30` was phrased in the singular), so both are
amended rather than a screen built around a gap.

The decisions to approve here, all reversible:

1. **A suggestion is one row, with both halves on it.** A pair is one thing to judge (`ACC-R57`), and each
   half carries its account, its date, its description and its amount. The row's two presses are the same
   two presses a single suggestion had before (`ACC-R27`, `ACC-R30`).
2. **The presses sit above the table and say what they will act on** — *Link 2 as transfers* and
   *Dismiss 2*, beside "2 of 20 on this page ticked" (`ACC-R58`).
3. **"Select all" ticks the page shown, and says so.** The heading's tick and the line under the table
   both say *this page*: the read is paged, so a tick that spans pages a member has not seen has nothing
   honest to show it by. Raising the page size to 500 is the way to answer more at once.
4. **A refusal is drawn in the pair's own row**, as well as named above the table, because a refusal is a
   fact about that pair and the rest of the press stands (`ACC-R58`); `suggestions-states.html` draws it.
5. **The pager is the app's own**: the page size at its left (10, 20, 50, 100 or 500 since `ACC-S58`, the
   twenty drawn in the two pages here) and first / previous /
   next / last at its right. Its first and last buttons are new for the shared pager, so the transaction
   list shows them too — a change to a screen phase 2 already approved, and the one worth a confirming
   word.

`ACC-S54`, `S55` and `S56` are the scenarios these pages are drawn against. The shape of the answer
itself — the page, the order, the count — is proved by tests and not by a pixel, exactly as the other
answer-shaped facts of this folder are.

The captures are `suggestions.png`, `suggestions-states.png` and their `.frame.png` and `.phone.png`
pairs. What is new in `accounts.css` is the `.review-bar`, `table.ledger th.cell--pick` and
`tr.row--refused` rules and the `.pager__size` that puts the page size beside what the page holds.

`transactions.html` itself was corrected to the amendment and re-rendered, because two things in it had
stopped being true of that screen (`ACC-R57`'s pager and `ACC-R58`'s table): its own pager now shows
First and Last as well, and its *A transfer we found* card became the same table drawn on
`suggestions.html`, moved out of the narrow half to the full content width. That correction sits below
the fold of the page's 1440x900 capture, so all three of its images came back byte for byte identical —
the HTML is what changed, and `suggestions.html` is where the new table can be seen.

## The copy pass of 2026-12-06, on the member's own reading

Reviewing the Transactions screen, the member asked for less prose on it and for two words changed, and
the pages here were corrected with the screen:

- **Five explanatory paragraphs went.** The filters' own explanation and the month figures' explanation
  on `transactions.html`; on the suggestions table the hint under its title and the two under its table.
  What the figures are (`ACC-R38`) and what the tick covers (`ACC-R58`) are still said by the figures
  themselves and by the review bar's `2 of 20 on this page ticked`.
- **An imported row no longer names its file.** It says where it came from in its own source column
  (`ACC-R23`'s pill) and nothing more.
- **The press reads *Categorize***, and that is now the only spelling in the product: no screen and no page
  here said *Categorise* once this page was corrected.
- **The page size reads *Rows per page***, in all three pages that draw it.

Not touched, deliberately: the state sheets' commentary under their captions, and the *What is in the
month's figures, and what is not* panel of `transactions.html`. Those are the sheets explaining behaviour
to a reviewer rather than repeating the screen's own copy.

The transaction list's own *Rows per page* picker **is** drawn here, at its pager's left, because the
amendment `docs/amendments/002-accounts-transactions-list-page-size.md` gave the list the size the
suggestions already had — `ACC-R35` re-worded, `ACC-S57` added and recorded as **D37** in `PLAN.md`:
five sizes, 10, 20, 50, 100 and 500, with twenty when none is named.



## What D40 changed in these pages

Twenty became the default page size for every paged table (`docs/amendments/002-accounts-transactions-transfer-suggestions-default-page-size-20.md`,
recorded as **D40**), so this folder's two suggestions pages are re-rendered at that size: the pager's
select shows **20** chosen, the review bar reads "2 of 20 on this page ticked", and the shape of the
page is "Page 1 of 117 · 20 rows of 2,340" — the same 2,340 pairs, in more and shorter pages. The five
sizes are unchanged, and fifty is still one a member may choose. The screen follows the API: a read
that names no size gets the API's `PER_PAGE`, which is twenty.
