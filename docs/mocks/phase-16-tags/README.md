# Phase 16 mocks — tags

These are the screens of `specs/013-tags.md` (code `TAG`). They are drawn before any of them is built.
Phase 16 builds all 24 scenarios of that spec. **The user's approval of this folder is the gate before
any UI test or UI code** (`.clinerules` section 7, `PLAN.md` section 5 step 2). Three of the pages are
the screens of other specs that this change touches — the split screen (`002`), the apply screen
(`004`) and the export screen (`009`) — and each says in its own notes what it adds to the page it
follows.

The request is the user's of 2026-12-10. `docs/amendments/013-tags-a-transaction-may-carry-tags.md`
records it in full. The rules of this phase are decision **D58** of `PLAN.md`.

## The words in these mocks

**The text follows ASD-STE100, Simplified Technical English.** These rules apply to each sentence that
a member can read:

- One idea in one sentence.
- A maximum of 20 words in an instruction, and 25 words in a description.
- The active voice.
- The simple present, the simple past and the simple future. No present perfect.
- One word for one meaning: *tag*, *category*, *transaction*, *add*, *remove*, *save*.
- No contractions, no gerund as a noun, and no noun of three or more words.

The words of the request are the words of the screen. The user wrote *Add Tag*, *Assigned Tags*,
*No tags assigned* and *Tags (optional)*, and these mocks use them.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-16-tags
```

Each page becomes three PNGs:

- the page alone at 1440x900;
- the page inside a browser-window frame (`*.frame.png`);
- the page at a narrow phone width (`*.phone.png`, 390x844).

Headless Firefox does the rendering in a throwaway container. Thus nothing is installed on the host
(`OPS-R01`).

These pages load the approved phase 0 sheets, `../phase-00-foundation/tokens.css` and `sheet.css`, and
then `nav.css`. The Accounts destination drew `nav.css` for the header-only shell, the panels, the
tables, the forms and the sub-navigation. `tags.css` adds only what a tag needs: the coloured pill, the
row with the picker and the *Add Tag* button, the list of a transaction's tags, the summary of the two
confirmations, and the icon control of the queue's Edit.

A mock folder is read and rendered on its own. Thus the pieces that `nav.css` already holds are not
repeated. `export-with-tags.html` loads `../phase-09-operations/operations.css` as well, because the
export list and the README's own block are that sheet's and this change adds two rows to them rather
than drawing them again.

**No token was added.** A tag's colour is one of the eight chart colours that `CAT-R05` names
(`--chart-1` to `--chart-8`). Thus a tag and a category use one palette, and no sheet declares a new
token.

## The pages

| Page | What it shows | Requirements and scenarios |
|---|---|---|
| `transaction-edit.html` | Edit one transaction with its tags. Above the form's two columns stand the three facts a file gave — posted date, amount, description — as facts and not as controls, and under them the sentence that says which half of the form is the bank's and which is the member's. Left: Payee, Category, then *Leave out of reports*. Right: Note, the **Tags** picker, then **Assigned Tags**. The picker fills the right column, and *Add Tag* is at its right end. Each pill has its colour and its name, and an (x) that removes it. A tag name can hold a space (*Take out*). Save stands below both columns, and nothing under it explains what a tag is: the picker's own hint and the pills say what this page needs, and the Tags screen keeps the rest. `transaction-edit-light.html` is the same page in the light theme. | `ACC-R21`, `R22`, `R67`; `TAG-R02`, `R04`, `R09`, `R11`, `R13`, `R14`; `TAG-S11`, `S14` |
| `tags-row-detail.html` | The right column of the editor, close up: the picker and *Add Tag* on one line, and the pills below them. | `TAG-R04`, `R13`, `R14` |
| `tags-states.html` | *No tags assigned*. *Add Tag* is not available until you choose a tag. A transaction with no category shows only the global tags. Four pills move to the next line. A Viewer's editor shows the pills and no control that changes them. A read that failed. | `TAG-R10`, `R13`; `TAG-S14`, `S15`, `S16` |
| `tags-confirmations.html` | The two dialogs. One for a removal, which names the tag. One for a category change, which names each tag that will come off. Nothing changes before you press the button. | `TAG-R14`, `R15`; `TAG-S18`, `S19` |
| `transactions-review.html` | The queue with **Edit** on each row. Edit comes after Save and before *Make a rule*. Its words are its accessible name and its tooltip. Nothing else on the page changes. | `CAT-R42`, `SPD-R37`; `CAT-S39` |
| `apply-with-tags.html` | Applying a rule to rows that already exist, with the third reason to skip. The report names the count for each reason, one of them *another category's tag*. The panel below names the five rows and the tags they keep. The undo panel says that the undo takes off the tags the restored category does not tie. The rest of the page is the approved apply screen. | `CAT-R22`, `TAG-R19`, `TAG-R20`; `TAG-S22`, `S23` |
| `export-with-tags.html` | Settings → Export, with the two files this change adds. **tags.csv** and **transaction-tags.csv** come after **rules.csv**, so a member's export holds twelve files. An Owner's export holds the same twelve and the three of `OPS-R29`. The Member's panel says the same thirteen files. The README's panel names the columns of the two files. The rest of the page is the approved export screen. | `TAG-R21`, `OPS-R27`, `OPS-R30`; `TAG-S24`, `OPS-S32` |
| `split.html` | Split one transaction, with the one sentence that this change adds. A split clears the category. Thus a tag of a category comes off with it. The other tags stay. | `TAG-R16`; `TAG-S20` |
| `settings-tags.html` | Settings → Categories → **Tags**. The tags of the household, with the scope and the colour of each. The number of transactions that carry each tag. The acts: rename, recolor, delete. | `TAG-R01` to `R08`; `TAG-S01`, `S04`, `S05`, `S08`, `S10` |
| `settings-tags-states.html` | Make a tag: its name, its scope and the palette. The three refusals of the name rule (a character it does not allow, two spaces in a row, a name already here). Rename and recolor, which keep the scope. Delete, with the count first. The 200 limit. The view of a Viewer. A household with no tags. A read on its way. | `TAG-R02`, `R03`, `R05`, `R07`, `R08`; `TAG-S02`, `S03`, `S06`, `S07` |

## Five decisions of this sheet

- **Nothing under the editor's Save button explains what a tag is.** The editor drew the Tags screen's
  own three sentences there until 2026-12-12, when the user asked for them to go: the picker's hint and
  the pills say what this page needs, and what a tag is, that a transaction carries any number of them,
  and that no figure is made from one are the Tags screen's words, where a tag is made. The Tags screen
  keeps them.
- **The three facts a file gave stand above the editor's two columns, with one sentence under them.**
  The facts — the posted date, the amount and the description — are the bank's and are drawn as facts
  and not as controls (`ACC-R21`), and the sentence under them says so and says that everything below
  is the member's, that no later import and no later sync overwrites it, and that one transaction can
  carry several tags (`ACC-R22`, `ACC-R67`). Its home is the user's request of 2026-12-12 and its words
  are an active reading they chose over their own passive wording, because this sheet's rule asks for
  the active voice: *Your bank gives the posted date, the amount and the description, and you cannot
  change them. You give the information below, and a later import or sync will not overwrite it. A
  transaction can carry several tags.* No specification word changes for it — it is the drawing's, the
  way the two columns of the editor are (**D60** of `PLAN.md`).
- **The tags are the right column of the editor.** The first drawing (2026-12-10) put **Assigned Tags**
  on the right of the category and the picker below both. The user moved the picker on 2026-12-12
  (`docs/amendments/013-tags-a-name-may-hold-spaces.md` section 4). Thus the left column is Payee,
  Category and the flag, and the right column is Note, Tags and *Add Tag*, then Assigned Tags. Save is
  below both columns. The picker fills the right column, and the button is at the right end of its
  line. At a phone width the left column comes first.
- **Each pill shows a colour dot and a name.** A colour alone does not name a tag (`SPD-R34`). Thus each
  pill reads *Horse*, *Takeout* and so on, with the colour beside the word. For the same reason, the
  lines of the picker read *Horse (Pink)*: the colour is a word, not a swatch that a member must know.
- **Each confirmation uses the dialog of the application.** A member does not type the words of either
  act. Thus neither dialog uses the typed box of `ACC-R59`. Each dialog has a heading that names the
  thing, a sentence that tells what changes, and the button of the act. A removal names the tag. A
  category change names the new category and each tag that will come off.
