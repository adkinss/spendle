# Phase 4 mocks — categories and rules

These are the screens of `specs/004-categories.md` (code `CAT`), drawn before any of them is built.
Phase 4 implements all 30 of the spec's scenarios, and **approval of this folder is the gate before
any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Approved on 2026-12-02**, with the corrections below — the spec won every disagreement, and each
correction is recorded rather than quietly made.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-04-categories
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the panels, the banners, the pills, the tiles and the money table
are the ones already approved, and the logo is the same `../phase-00-foundation/logo.svg`.
`categories.css` holds only what these screens add: the Settings sub-navigation and the second level
under it, the category table with its colour chips, the palette and its picker, the rule table and its
condition rows, the apply-to-existing report, and the review queue's rows. Five small groups in it are
repeated from `identity.css`, `accounts.css` and `simplefin.css` rather than imported, because a mock
folder is read and rendered on its own; in the application they are components declared once under
`frontend/src/components/ui/`.

**The palette was the one thing here that changed an approved file, and it has.** `CAT-R05` says a
category's colour comes from the project's chart palette, and the approved token sheet had two chart
colours (`--chart-1`, `--chart-2`). The six in the middle of `categories.html`'s palette panel are
the addition this phase proposed, named `--chart-3` to `--chart-8`, each measured against the surface
it is drawn on and each clearing the 3:1 a graphic needs (`SPD-R34`). **The user approved them on
2026-12-02, so they are now declared in `docs/mocks/phase-00-foundation/tokens.css`** — values,
ratios and comments together, in that file's own manner — and `frontend/src/app/tokens.css` carries
the same eight (as `--color-chart-1` to `--color-chart-8`, held equal by
`backend/tests/unit/test_tokens.py`). `categories.css` no longer declares them: these pages and the
application draw every swatch from the one sheet.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `categories.html` | Settings → Categories: the fourteen categories setup creates with the colour, kind, rules and month's figures of each, the uncategorized line reported on its own, the palette a colour comes from, creating one, renaming and recolouring, deleting with its required target and the two refusals — the rows it moves being the transactions, the split parts, the rule conditions **and the bills** (`CAT-S37`) — the 100 limit, what a Viewer sees instead, and the states a household meets — empty, loading, a failed read | `CAT-R01`–`R11`, `R29`–`R35`; `CAT-S01`, `S02`, `S03`, `S05`–`S09`, `S26`–`S30`, `S37` |
| `rules.html` | Settings → Categories → Rules: the seven rules in the order they are tried, each with its conditions said in words, its category, its state and what it matched; a rule made from a transaction; the preview of applying one to what already exists; the refusals a rule meets; and what pausing does and does not do | `CAT-R12`–`R15`, `R17`, `R19`; `CAT-S12`, `S13`, `S15`, `S21` |
| `rule-editor.html` | One rule: its category, its priority, its state, its conditions as fields, the normalized form a description and payee are compared in, what it would match, and the three refusals — a taken priority, no conditions, an amount range the wrong way round | `CAT-R12`–`R14`, `R18`; `CAT-S10`, `S11`, `S14`, `S16` |
| `apply-to-existing.html` | Applying a rule to transactions that already exist: the report that changes nothing and counts what would, the 5 it would skip and why, the second confirmation naming the count, the result, the undo as one act, the empty case, and a Viewer's refusal | `CAT-R20`–`R23`; `CAT-S17`–`S20` |
| `review.html` | Transactions → To review: the queue as a paged table with a tick a row and its heading's select-all, the bar above it carrying the two presses over the ticks, the five narrowings as a filter bar, the row's picker with *Choose a category…* first and *Leave uncategorized* second and its Save disabled until one is chosen — the row's Save a tick and Make a rule a wand, each carrying its words on hover — the two figures — the scope's count and the narrowing's total — and the pager with the size selector and First / Previous / Next / Last | `CAT-R24`–`R28`, `R38`–`R41`; `CAT-S22`–`S25`, `S32`–`S35` |
| `review-states.html` | The queue's own states: the page while the read is in flight; an empty queue; a narrowing that matches nothing while the count stays whole; a read that could not be made; a press where some rows were refused and are named row by row; a second page with a live pager and the presses inert; and what a Viewer sees, with the tick column and the presses absent | `CAT-R26`, `R28`, `R38`–`R41`; `CAT-S32`–`S35` |

**The rest of the spec is tested, not drawn**, and that is deliberate: `CAT-S30` (the categories
endpoint, the dashboard's panel and the forecast returning the identical figure, and two members with
the same access receiving it), `CAT-S26`'s split arithmetic landing as exactly −9500 and −1000,
`CAT-S29`'s covered count and zone as fields of an answer, `CAT-S03`'s "no row stored" for a Viewer's
attempt, `CAT-S04`'s refusal of the hundred-and-first category, `CAT-S10`'s and `S11`'s stored
description surviving a match character for character, `CAT-S21`'s transaction that a paused rule had
matched keeping its category, and `CAT-R23`'s count over transactions a member may not see. Each is a
fact about an answer, a row or a database, and no pixel shows it. Each is named by a test, and the
coverage check requires it once `CAT` is in the run.


## Decisions to approve, all reversible

1. **The set lives in Settings, as a new item, and the rules hang under it.** Settings becomes
   Household, Connections, **Categories**, Members, Profile & sessions, Audit trail, and Categories
   opens two screens: The set and Rules. A category is household configuration every member reads
   (`CAT-R11`), and a rule exists only to give a transaction a category — the same arrangement phase
   3 used for a connection's two screens. The alternative, a sixth destination in the rail, would
   change the approved shell.
2. **The review queue lives in the money area, and that adds a third item to an approved
   sub-navigation.** Transactions | Accounts becomes Transactions | Accounts | To review, with the
   count on the item (`CAT-R26`). The queue is about transactions, so it belongs where transactions
   are; a queue of transactions under Settings would be the only working screen there. **This is a
   change to a page phase 2 approved**, which is why it is drawn rather than described.
3. **The count is a figure on the nav item, not a badge dot.** `CAT-R26` asks the queue to show how
   many await review, and `SPD-R34` forbids carrying anything by colour alone.
4. **A category is a colour and a name, everywhere.** Every chip is a swatch with the name beside it:
   the category table, the rule table, the queue's skipped list, the picker. A colour alone would be
   an identity carried by colour.
5. **The kind is a fact, not a control.** `CAT-R07` fixes a category's kind at creation, so the new
   category form draws it in a dashed box with a "Fixed at creation" pill rather than as a select. A
   disabled select invites a click and explains nothing — phase 1's decision 4, kept.
6. **Deleting is a panel with a required target, and the refusal is drawn beside what it refuses.**
   `CAT-R09` refuses a delete with no target rather than guessing, and `CAT-R07` refuses a target of
   the other kind naming both kinds; both refusals are drawn as banners beside the form that caused
   them, and the delete says how much moves (12 transactions, 2 split parts, 1 rule condition, 3
   bills) before it is pressed. *Corrected 2026-12-08, with Reading A of
   `docs/amendments/005-bills-and-a-category-delete.md` (`PLAN.md`, D53): a bill is the fourth kind of
   row that names a category — `BIL-R10` added it after `004` was written — and `CAT-R08` now moves it
   with the rest (`CAT-S37`), so the next line and the rename hint beside it name it.*
7. **The priority is the first column of the rule table, and a paused rule stays visible.** The order
   is the whole of `CAT-R15`, so it is drawn as the leading figure rather than as a rank word; and a
   paused rule is drawn with a Paused pill and a Resume control rather than hidden, because what it
   matched before it was paused keeps its category (`CAT-S21`).
8. **The rule editor shows what a comparison is made against.** `CAT-R14` compares a normalized
   description and payee and never rewrites the stored one, so the editor draws the normalization
   (`Whole Foods, Mkt` → `whole foods mkt`) instead of asserting it in a sentence. This is the one
   place these mocks go past what a screen must show, and it earns its space: the rule is surprising
   until it is seen.
9. **Applying a rule to existing transactions is three steps on one panel, and the count is the
   largest thing on it.** `CAT-R20` asks for a report, a second confirmation and an audit record, and
   `CAT-R22` asks the report to say what it skipped; the member weighs a number, so the number is
   drawn as a figure (`40`) and the second button names it ("Apply to 40 transactions").
10. **The undo is a panel that says what it restores, including what it cannot.** `CAT-R21` restores
    the previous category of every transaction the application changed; the panel says that the 5 the
    report skipped were never part of it, so the undo cannot move them.
11. **A refusal marks what it is about.** A name that is already taken (`CAT-R02`) is shown at the
    name field, as phase 2 settled for a value a member is typing (`IDN-S05`), and the field's own
    hint says so ("a name already in use is refused"). The hundred-and-first category (`CAT-R04`) is
    a refusal of the household's state rather than of what was typed, so it marks the form and not an
    input — the panel's hint carries the limit ("a household may hold 100 in all") — which is why
    slice 4.1's `CategoryLimitReached` has no `field` and `DuplicateCategoryName` has `name`. The
    refusals the delete meets name the act and are drawn as banners; the failed read is a banner too.
12. **On a phone the tables scroll inside their panels** — the phase 1 and phase 2 decisions,
    unchanged — and **D39 corrected the second half of this decision**: the queue used to become two
    lines, five grid cells folding into two, and since the queue is a `money-table` with a tick column
    its columns scroll sideways instead, so a row's tick, its date, what it is, its account and its
    amount stay one reading and the row's controls stay at the end of it. The category table, the rule
    table, the skipped list and the queue are the ones that scroll.

## What the first render changed

Two faults, both mine, both caught by looking at the render rather than by reading the source:

- **The month's figures lost their shape.** The totals panel drew the month's figures as one run-on
  line: a `}` was missing from the rule above the layout block, so every rule in that block nested
  inside `.navcount` and matched nothing. The render showed it as a styling fault; the cause was a
  structural one.
- **The queue's third row lost a control.** An edit landed inside that row's action cell, so the row
  held four children where every other row held five, and the grid shifted by one cell for every row
  below it. The row's "Leave uncategorized" button is back, and the check that would have caught it —
  every `queue__row` must hold exactly five cells — now runs over the folder. **D39 re-said that check
  for the table** (`docs/amendments/004-categories-the-review-queue-at-scale.md`): the queue's rows are
  `<tr>`s in a `money-table` now, so the structural check is that **the table's body rows all hold the
  same number of cells as its head, and that the row's controls sit in the last of them** — one row
  short of a cell would shift the rest of the table the way it shifted the grid.

## What D39 changed, and what it left alone

The queue is read a page at a time, narrowed and answered in bulk since D39, and this folder's two
queue pages are drawn from that. Four things in them are the member's decisions rather than the
spec's, and each is in the amendment:

1. **The page opens at twenty** and the five sizes are the list's own (`CAT-R38`, D40) — so the pager
   in `review.html` shows 20 chosen, and the second-page state shows page 2 of 3 of 47 rows at that
   size.
2. **Select-all ticks the page shown and says so** — the line above the table reads *All 4 on this
   page*, and the heading's checkbox carries the same words, because a tick on a row nobody looked at
   is how a wrong category gets set.
3. **Two figures, two questions**: the scope's count (`CAT-R26`, the sub-navigation's own number) and
   the narrowing's total (`CAT-R38`, what the pager counts in pages). The narrowing-that-matches-
   nothing state is the one that makes the difference visible: 412 waiting, 0 matching, and *not*
   "Nothing to review".
4. **The row's controls are the picker, its Save and Make a rule.** *Leave uncategorized* is the
   picker's second entry rather than a button of its own, the Save is disabled while *Choose a
   category…* is held, and the old instant button is gone — the protection the member asked for.

What D39 left alone: `CAT-R24`'s order (newest first) and scope; `CAT-R26`'s count; `CAT-R27`'s and
`CAT-R36`'s one value for a deliberate leaving; `CAT-R18`'s rule from a row, which is still one row and
still a button of the row's own.

That is why this folder is rendered before it is approved: neither fault is visible in the HTML, and
both are obvious in the PNG.

## What the review against the spec changed

Drawing the screens against `004` word by word, before any of them was built, found two more faults.
Both are in the mocks rather than in the code, and the spec won both times:

- **The default set is fourteen, and these pages said fifteen.** `CAT-R03` names "Salary" and "Other
  Income" and then the twelve expense names, and `CAT-S01` counts them: "the twelve expense names of
  `CAT-R03`". The set is therefore two plus twelve. The pages drew fourteen chips — which is why the
  figure was easy to miss — and stated the total as fifteen in the totals panel, under the table and
  in the empty state; `rules.html` said "8 of 15". All five are corrected to fourteen, and the
  progress note for slice 4.1 records the count the domain asserts.
- **A "Restore the default set" control had no requirement.** The empty state offered it beside
  "Create a category". Nothing in `004` gives a member that act: `CAT-R03` says *setup* creates the
  first categories, and the only acts `CAT-R06` to `CAT-R09` give a member are create, rename,
  recolour and delete. A control with no requirement is a screen inventing a rule, so it is removed
  rather than left for the build to notice.

## What slice 4.7's review changed

Building the screens found four more disagreements between these pages and the spec, and one thing
the build discovered. The spec and the domain won all five; they are listed here rather than quietly
corrected, and the render was repeated after them.

- **`review.html`'s "left alone" line named a member and a time.** It read "Left uncategorized on
  purpose, 26 Nov 2026, by Sam". `CAT-R27` and `CAT-R36` record *that* a row was left alone, not by
  whom or when — the column the act writes is one value — and the trail that could say the rest is an
  active Owner's to read (`IDN-R53`), which the Viewer this screen is drawn for is not. No requirement
  asks for the attribution, so the line drops it rather than two columns being invented for it.
- **The apply report's "Skipped" figure and its list disagreed, and `CAT-R22` asked for more than
  either showed.** The report said "Skipped, a member set the category 5" beside five rows of which
  three read "a member set this" and two "already Groceries". `CAT-R22` names exactly two reasons and
  says the report is to say "how many it skipped **for each reason**", so the report now shows both
  figures — 3 a member set, 2 carrying a split — and the list's two rows say the split, with their
  "Carries" cell reading what such a row actually carries (`ACC-R31`, `ACC-R33`: its parts, not a
  whole). The rows that already carry the rule's own category are a third fact, `Already carrying
  Groceries`, and were already drawn as one.
- **The apply report's largest figure was 40, which no reader would agree with.** `CAT-R20`'s figure
  is the transactions the act *would change*, and in this household's own example that is 35: 5 of the
  rows the rule matched are skipped (`CAT-S18`'s "of 40 matching, the 35 eligible change and the 5 a
  member set do not"). The page already said so in its result ("35 transactions now carry Groceries"),
  its report ("Changed 35"), and its undo ("Undo and restore 35") — so the figures in the first two
  steps and on the confirmation button now say 35, and the hint under the result names the two skip
  reasons instead of explaining a difference that is no longer there.
- **A "Matched, 30 days" column and two "matched" figures had no requirement behind them.**
  `rules.html` drew a per-rule column and a "Matched this month 80" total, and `rule-editor.html` a
  "Matched in the last 30 days 34". Nothing in `004` asks for how many transactions a rule matched in
  a window — `CAT-R20`'s report is about applying a rule to what exists, and a per-rule count over a
  window is a fact no requirement and no computation in this phase produces. A figure with no
  requirement is a screen inventing one, exactly as the "Restore the default set" control was, so the
  column and both items are gone. The editor's panel keeps the fact the API does answer — what
  applying the rule to what already exists would change, and how many accounts it would look at —
  and is titled after that act.
- **The rule editor's Save had nothing behind it, and nothing in the backend changed a rule.** The
  folder has drawn an "Edit" control on every rule row and a "Save" in the editor since the first
  render, and `CAT-R19` names "create, **change**, pause or delete a rule" as the acts a Viewer may
  not make — so "change" is a rule's edit, and this phase had to write it. Slice 4.7 adds it: the
  same conditions, category and priority rules `CAT-R12` and `CAT-R13` fix, with the rule's own
  priority and the rule's own row left out of the comparisons so a member can edit a rule without
  renaming it. It is not a page's invention but a gap the page found.

## What the build found

Building the five screens found three places where a page drew a figure that the screen which owns it
would have to *ask for separately*, and the build moved each figure to the screen of the act that
produces it rather than having a screen make a request on someone else's behalf. Two of the three are
corrections to these pages, made and re-rendered as the section above was; the third is a figure
swapped for one the same answer already holds.

- **`rules.html` drew a preview of applying a rule, with its report.** The panel showed "Would change
  35 / Skipped, a member set them 3 / Skipped, they carry a split 2 / In your scope 2 accounts",
  which is `CAT-R20`'s report — a *request*, one per rule, and the panel did not say which rule it was
  about. The claim that applying is a second, explicit act is what the page has to make (it does, in
  its own words), and the figures belong where the act is: `apply-to-existing.html` draws exactly
  them as its step 1. The panel is now the act's sentence and the way to it, and the re-render follows.
- **`rule-editor.html` drew the same report inside the editor.** "Transactions it would change 35"
  and "Accounts it would look at 2" are the report again, and an editor that made it would be posting
  a report for a rule the member may only be *reading*. The panel keeps its title and its act —
  "Applying this rule to what already exists" and the way to the sheet — and the two figures are gone.
- **`categories.html` reported the queue inside the uncategorized row.** It read "5 transactions ·
  12 to review", and the 12 is `CAT-R26`'s count, which is the *queue's* answer, read from the queue's
  own route on a screen that reads the month's figures. The row now says "5 transactions this month ·
  To review" — the count of uncategorized rows the month's answer itself covers (`CAT-R33`'s
  `counted`) beside the link that opens the queue.

One more thing the build settled, which is not a fault so much as a fact these pages left open: a
rule's row names the account of an account condition by *reading the accounts the viewer may see*, and
falls back to the id where it cannot (decision 9 of the phase 2 sheet, and `CAT-R13`). The sub-line
under a rule's conditions says when the rule was made, from its own `created_at`, because the
transaction a rule was made *from* is not a fact the rule holds (`CAT-R18`).

## What is deliberately not here

- **No budget, planned amount or rollover anywhere.** `004` section 1 puts budgets out of scope for
  version 1: spending is measured against the household's own history and its forecast.
- **No sub-categories, no category tree, no tags.** Also out of scope by the same section.
- **No merchant memory beyond the rules.** A rule is the memory; `004` says so in as many words.
- **No panel for the month's category totals as the dashboard draws it**, and no use of the figure by
  the forecast. `CAT-R34` says the dashboard and the forecast read the same computation, and those
  two screens are phases 8 and 6; what is drawn here is the figure's own home, with its basis.
- **No category column in the split editor or the import mapping**, which phase 2 already draws
  (`ACC-R31`, `ACC-R39`). Those screens offer the set this phase owns; they are not redrawn.
- **No control added to Settings → Household, Members, Profile & sessions or Audit trail.** The only
  change to an approved screen is the money area's third sub-navigation item, decision 2.
- **No screen for the audit trail's category records.** `CAT-R10` writes them into the trail phase 1
  drew, and that screen already lists every act with its member.
- **No bills, forecast, insights, dashboard, operations or narration** (phases 5 to 10). This folder
  stops at the set, the rules that fill it and the queue that asks about it.


## What the icon amendment changed

**The row's two presses are drawn as icons, and nothing else about the row moved** (2026-12-07,
`docs/amendments/000-vision-an-icon-carries-its-words.md`). *Save* is a tick and *Make a rule* is a wand:
each is the same control making the same call, and each carries its words as its accessible name and as
its tooltip (`SPD-R37`). The picker, the bulk presses above the table and their counts keep their words,
because a label that is a sentence, a count or a state is not a name. The one drawn balloon beside the
first row's tick is what the hover looks like — a still image cannot show a browser's own tooltip — and
the page's markup carries the same word on every icon as its `title`.

Two things this deliberately does not touch. *Leave uncategorized* is still the picker's second entry
and *Save* is still disabled until a choice is made (`CAT-R25`, `CAT-R27`): the drawing changed and the
acts did not. And the rest of this folder — a category's *Delete*, the rule table's *Edit* and *Delete*,
the rule editor's *Save* — keeps its words: those are a screen's acts on one whole row of settings rather
than a repeated row of the same two acts on every waiting transaction.


## What the plain-words pass changed

**Every sentence on these pages was reworded** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, sections 1 and 5.10 to 5.13). The
sub-navigation's *The set* is **Categories**; a category's columns are *Category · Kind · Spent ·
Received · Rules*; *Create category* is **Add category**; the rule table's columns are *Order ·
Matches · Category · Status* with no column of controls; *Apply to existing* is **Apply to past
transactions**; and the rule editor's four condition buttons are **+ Description · + Payee · + Amount ·
+ Account**. `apply-to-existing.html` loses its table of the five skipped rows, keeping the counts above
it.

One thing this pass repairs rather than rewords: that page as git held it had two structural faults —
the undo panel's `form__actions` opened and never closed (its buttons and their closing tags stranded
after `</main>`, with the collection panels nested inside it), and step three's report was opened and
never filled, its figures sitting in the same stranded tail. Both are put back where they belong, and
the page now closes once.

**What the redraw left behind, and slice 15.4 put right** (2026-12-09). Three sentences survived the
first pass in the older words: the rules page's refused order read *Priority 20 is taken* where the
column it names is **Order**; its Viewer banner still said *A Viewer reads this list and nothing else*,
which is now **View only.** with the sentence a Viewer is owed; and the rule editor's two refusals were
the sentences of the earlier draft, where the server now says *Order 20 is taken. Choose another.* and
*The minimum is above the maximum. Swap them.* One drawing was corrected to the specification rather
than to the sheet: `categories.html`'s uncategorized row said *To review*, and `NAV-R13` requires a page
outside the money area to name the queue **Transactions to review**.

## The member's request of 2026-12-09

**The spelling, and the new-category row.** The words are section 5.10 of the sheet, and they are the
American ones a member reads there: the new-category field is **Color**, a row's button is **Recolor**,
the passage under the swatches is *Two categories can share a color.*, the note under the table reads
*You can rename, recolor or delete any of them*, and the sub-line beside Health is *shares a color with
Groceries*. Nothing a member reads outside this area says *colour*, so no other folder and no other page
moves; the British spelling of our own comments stays as it is.

**Two drawings were then corrected to the built screen rather than reworded, because the screen had
moved away from them.** `categories.html`'s **New category** panel held a half-width column of stacked
fields beside the Rename and Delete sheets, where the screen draws it full width with its four controls
in one row; it is drawn that way now, and its Kind is a **select** with *Can't be changed later* under
it rather than a fixed value with a pill beside it, which is what the screen has drawn since slice 4.7.
What holds the row level is in `categories.css`: `.form--row` lays it out from the top, so the three
titles share one line whatever stands beneath a control, and `.picker--band` and
`.form__actions--on-band` put the swatches and the two buttons in the band an input is, so all four
controls share one line under those titles. Both were asked for by the member and neither is a
requirement met: no requirement says where a control sits. The panels keep their arrangement — Rename and
Delete are still drawn side by side as review sheets, because the screen opens them inside the row they
belong to rather than beside the table.

The panel stands below the 1440x900 fold of `categories.png` and below the 390x844 fold of its
`.phone.png`, so neither render reaches the row; opening the page reaches it, and the taller 1440x1750
capture this change was checked with — named in `PLAN.md`'s note and deleted afterwards — showed the
three titles on one line and the four controls level. Three images were re-rendered and changed —
`categories.png`, its `.frame.png` and its `.phone.png` — and every other page of this folder rendered
byte-identical, `rules.html`, `rule-editor.html`, `apply-to-existing.html`, `review.html` and
`review-states.html` included.

