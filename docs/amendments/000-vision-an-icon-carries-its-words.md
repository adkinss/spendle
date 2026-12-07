# An amendment to `000-vision.md`: an icon-only control carries its words

**Status: approved by the user on 2026-12-07, with one correction — every act in a row becomes an icon,
including *Note*, *Include* and *Open pair*, which this draft had left as words (decision 1).** The
`SPD-R37` rule is applied to `specs/000-vision.md` in the same change that implements it, which is the next
slice; it is not applied here, because the amended `002` scenarios and this rule land together with the
tests that prove them (`scripts/check-scenarios.sh` reads `specs/`, so a rule whose scenario is written
before its test would fail the guard). It is the second half of the same ask as
`docs/amendments/002-accounts-transactions-confirmed-acts-a-paged-account-and-edit.md`; the drawing of it
is in `docs/mocks/phase-02-accounts/` and `docs/mocks/phase-04-categories/`.

---

## 1. The report

The member, reading the transactions list and the *To review* queue on 2026-12-07:

> *"I would like to move button text to icons as much as possible. On the Transactions page, 'Edit' should
> be a pencil icon. 'Split' should be an icon that makes sense. 'Delete' should be a trashcan. 'Link as a
> transfer' should be an icon that makes sense. Same for 'Dismiss'. On the 'To review' page, 'Save' and
> 'Make as rule' can be icons. Hover-over text for the icons will say what they are in text."*

A row of five word buttons is a row a member reads rather than scans, and the words are the same five in
every row of the page. The ask is right about the drawing. What it also says — *hover-over text for the
icons will say what they are in text* — is the part that has to be a rule rather than a habit, because
this application's own accessibility rule (`SPD-R34`) already forbids carrying a state in a drawing
alone, and a control named only by its drawing is the same mistake in a different place. `SPD-R34` is
about a *state* and says nothing about what *names a control*, so the rule that covers this is a new one.

## 2. The behaviour proposed

**An icon-only control carries the words that name it, twice: as its accessible name and as a tooltip.**
The drawing is a shorthand for a reader's eye; the words are what a screen reader reads out, what a
keyboard user is told, and what appears on hover. So a pencil button is announced and titled "Edit", a
trashcan "Delete", a chain link "Link as a transfer", a cross "Dismiss", a tick "Save" and a wand "Make a
rule". No control in this application is named by its drawing alone, and none is named by a tooltip
without also carrying the accessible name — a tooltip is only visible to a mouse.

**A control that needs to say more than its name keeps its words.** The rule is about icons *replacing*
a word, so it changes nothing about a control whose label is a sentence, a count or a state: *Add a
transaction*, *Export as CSV*, *Dismiss 2*, *Set for 4 rows*, *Undo the delete*, the pager's four buttons
and the failure state's *Try again* all stay as they are. In particular `Dismiss 2` — the suggestions'
bulk press — keeps its count, because the count is part of what the button does rather than part of its
name. **Every act on a transaction row becomes an icon, including the three this draft first left as
words** — *Note*, *Include* and *Open pair* — which is the user's correction of 2026-12-07 (decision 1).

**Nothing about an act changes.** Every one of these controls calls exactly what it calls today: the
pencil is the same link to `/transactions/{id}/edit` that *Edit* is, the tick is the same *Save* press on
a row's picker, and the chain link is the same link act on a suggested pair. The keyboard, the tab order
and the refusal wording are untouched.

**It is the money area's rows and the queue that change, and not the settings tables.** A category's
*Delete* (`categories.html`), a rule's *Edit* and *Delete* (`rules.html`) and the editors' own *Save*
(`rule-editor.html`, `add-transaction.html`) keep their words in this change. Those are a screen's acts
on one whole row of settings rather than a repeated row of the same five acts on every transaction, and
they are not what the ask named. If the same treatment is wanted there, it is the same rule and the same
file of glyphs, and it belongs in its own amendment so that this one stays the thing that was asked for.

---

## 3. What is amended, and what deliberately is not

**Amended — one requirement added to section 7, and nothing else in the file changes.**

```diff
+ - **SPD-R37** A control drawn as an icon alone SHALL carry the words that name it, both as its
+   accessible name and as a tooltip, so that no control in the application is named by its drawing
+   alone and none is named only by a tooltip. A control whose label is a sentence, a count or a state
+   SHALL keep its words (`SPD-R34`).
```

**Not amended**

- `SPD-R34`, `SPD-R35` and `SPD-R36`. The contrast floor, the dark-first tokens and the rule that every
  figure is reproducible from the API are all untouched. `SPD-R37` is the sentence `SPD-R34` does not
  have, beside it rather than inside it: one is about a *state*, the other about a *name*.
- `ACC-R21` and `ACC-R22`. What a synced or imported row does not offer is unchanged; this rule is about
  how the button that opens that screen is drawn.
- Every child spec's own wording. *Edit*, *Split*, *Delete*, *Link as a transfer*, *Dismiss*, *Save* and
  *Make a rule* are the same words after this change — they move from the face of the button to its
  accessible name and its tooltip. `004`'s `CAT-R25` and `CAT-R27`, which name the queue's two presses,
  are not touched: the acts, the picker and the disabled Save are exactly as written, drawn differently.
- The app's three dialogs and keyboard handling. Nothing about focus, Escape or click-outside moves here
  (decision 6 of the `002` amendment of the same date says the same about the two new confirmations).

---

## 4. The scenarios this adds

**None, and that is deliberate.** `000-vision.md` defines no scenarios at all: its section 7 is the
non-functional rules every child inherits, and the scenario guard (`scripts/check-scenarios.sh`) counts
the scenarios the child specs define — it does not require one for a rule stated here. What proves
`SPD-R37` is a frontend test rather than a named scenario: the queue's and the list's own test files gain
the assertion that every icon-only control carries its words, in the shape `SPD-R34` is already held to

---

## 5. The decisions to approve, all reversible

1. **Every act in a transaction row becomes an icon, and the two I offered to leave as words both join
   them. — Settled by the user on 2026-12-07.** The row now draws nine icons: the pencil is *Edit*, the
   halved circle *Split*, the page *Note*, the eye *Include*, the trashcan *Delete*, the outward arrow
   *Open pair*, the broken chain *Unlink*, the chain *Link as a transfer* and the cross *Dismiss*. The
   draft had recommended that *Unlink* join and that *Include* keep its word (its label names the state
   the press moves *from*, which a tick would invert); the user asked for all three of *Note*, *Include*
   and *Open pair* to be icons, so *Include* keeps its own word as its accessible name and its tooltip —
   where the inversion the draft worried about cannot happen, because the words are there — and the eye
   drawing says "show it" rather than "it is shown". What keeps its words is what is not an act on a row:
   the pager, *Undo the delete*, the bulk presses and their counts, and a failed read's *Try again*.
   **The three controls the draft left as words — *Note*, *Include* and *Open pair* — are the glyphs this
   correction adds to the set below, three more than the draft's row drew.**
2. **The glyphs come from `app/icons.tsx`, drawn in the same 24-unit stroke style as the rail's six.** No
   icon font and no icon library is added: the app has one file of hand-drawn glyphs, the mocks draw the
   same paths, and a dependency would be a second drawing of the same pictures with its own licence and
   its own version to pin (`.clinerules` section 2).
3. **The toolbar keeps its buttons and its borders.** An icon button is the same `Button` at the same
   size with a glyph where the word was, not a bare glyph with no box: at a phone width a bare glyph is a
   24-pixel tap target, which is under the floor `SPD-R34` implies.
4. **The tooltip is drawn in the mock so a reviewer can see it.** A rendered PNG cannot show a browser's
   own tooltip, so each mock draws one icon button with its tooltip bubble visible and marks the rest with
   the `title` attribute they will carry. The drawn balloon is the mock's own commentary and is not a
   component the application ships: in the application the tooltip is the `title` and the accessible name.
5. **The words stay in the code, declared once.** The accessible name and the title are the same string,
   held beside the glyph rather than typed twice, so a renamed act cannot end up with a stale tooltip.

---

## 6. What this means for the code, said now rather than discovered

- **`frontend/src/app/icons.tsx`** gains eleven glyphs — pencil, split, note (a folded page), include (an
  eye), trash, open pair (an outward arrow), link, broken link, cross, tick and wand — in the file's
  existing `Glyph` shape, and its comment comes to say that the rail's six and the screens' eleven are all
  drawn there.
- **`frontend/src/features/accounts/TransactionsScreen.tsx`** draws every act in a row as an icon button —
  Edit, Split, Note, Include (on a row left out of reports), Open pair (on a linked row), Unlink and Delete
  — and keeps the same calls and the same links; the *Edit* rename of `ACC-R20`'s own amendment is the same
  change. The pager, *Undo the delete* and the failure state's *Try again* keep their words.
- **`frontend/src/features/accounts/TransferSuggestions.tsx`** draws *Link as a transfer* and *Dismiss* in
  a row as icon buttons and leaves the two bulk presses as words with their counts.
- **`frontend/src/features/categories/ReviewQueueScreen.tsx`** draws the row's *Save* and *Make a rule* as
  icon buttons, with *Save* still disabled until the picker holds a choice (`CAT-R25`) and still carrying
  its accessible name.
- **Mocks.** `docs/mocks/phase-02-accounts/transactions.html`, `.../suggestions.html` and
  `docs/mocks/phase-04-categories/review.html` draw the icons, the `title` attributes and one visible
  tooltip apiece; `accounts.css` and `categories.css` gain the icon-button and tooltip classes; both
  READMEs gain the rule and the decision. The folders are re-rendered.
- **Tests.** `frontend/src/features/accounts/TransactionsScreen.test.tsx`, the suggestions' own tests and
  `frontend/src/features/categories/ReviewQueueScreen.test.tsx` gain one assertion each that every
  icon-only control carries its words — the control is found by its accessible name, which is also how
  every existing test already finds these buttons, so the assertions that exist keep working by
  construction and are not rewritten.

Once this is approved: `specs/000-vision.md` takes `SPD-R37`; the mock pages of section 6 are corrected
and re-rendered; `PLAN.md` gains the decision row; and the files above change.

in the frontend tests. The guard therefore moves to **376 scenarios** with the sibling `002` amendment of
this date — the vision's own rule adds none of them, and the run reported 376 rather than the 373 the
drafts estimated.

