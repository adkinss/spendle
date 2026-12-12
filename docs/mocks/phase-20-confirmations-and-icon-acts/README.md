# Phase 20 mocks — the acts that remove ask first, and the settings tables' acts become icons

These are the drawings of the request of 2026-12-12. **The user approved them on 2026-12-12**, which is the
gate before any UI test or UI code (`.clinerules` section 7, `PLAN.md` section 5 step 2), and the slices that
built them are recorded in the phase's note in `PLAN.md`. The request, in the user's own words:

> * Settings -> Categories -> Rules: The delete button doesn't have a safeguard to confirm deletion. Add
>   the safeguard.
> * Review all remove or delete buttons across the entire app and ensure they have confirmation safeguards
>   in place.
> * Settings -> Categories -> Categories: Change the Rename, Recolor and Delete buttons to appropriate icon
>   buttons.
> * Settings -> Categories -> Rules: Change the Edit, Pause, Resume, and Delete buttons to appropriate icon
>   buttons. Move the 3 buttons to be next to each other. The button to "apply rule to other transactions"
>   should remain text and be the right-most button.

## 1. The review the second point asks for

Every control in the application that removes something, what it does, what it asks today, and what this
change makes it ask. `PLAN.md`'s **D65** is the decision; the amendment named in section 4 is the words.

| # | Where | The control | What it takes away | Today | This change |
|---|---|---|---|---|---|
| 1 | Settings → Categories → Rules, a row | *Delete* | the rule | **nothing** — one press deletes it | a confirmation naming the rule and its category |
| 2 | Settings → Categories → Rules → one rule | *Delete this rule* | the rule | **nothing** — one press deletes it | the same dialog, the same words |
| 3 | Accounts, a row | *Archive* | the account from the list and from new entries | **nothing** — one press archives it | the account's own confirmation, with `Archive this account` typed |
| 4 | One account → who may read it | *Remove* | a member's access to the account | **nothing** — one press removes it | a confirmation naming the member |
| 5 | Transactions, a row | *Unlink* (the alert icon) | the transfer link | **nothing** — one press unlinks it | a confirmation naming the act |
| 6 | A bill's occurrences | *Unlink* | the link between a payment and the bill | **nothing** — one press unlinks it | a confirmation naming the act |
| 7 | Bills → candidates | *Dismiss* | the candidate from the list | **nothing** — one press dismisses it | a confirmation, naming that it can be restored |
| 8 | Insights, a card and a finding's page | *Dismiss* | the finding from the list and from the open count | **nothing** — one press dismisses it | a confirmation naming what the dismissal does |
| 9 | Settings → Connections | *Remove* (a connection never checked) | the setup token | **nothing** — one press forgets it | a confirmation naming the connection |
| 10 | Settings → Your profile → Where you are signed in | *Sign out* (another device) | that session | **nothing** — one press ends it | **unchanged, by the review of 2026-12-12**: signing a session out is the member's own act rather than a removal |
| 11 | The same table's footer | *Sign out everywhere else* | every other session | **nothing** — one press ends them all | **unchanged, by the same review**: the member is ending their own sessions, and the act stays one press |
| 12 | Settings → Members, a row | *Deactivate* | the member's ability to sign in | **nothing** — one press deactivates | a confirmation naming the member |
| 13 | Settings → Members → invitations | *Revoke* | the invitation's link | **nothing** — one press revokes it | a confirmation naming the invitation |
| 14 | One account → Archive or delete | *Archive this account*, *Delete this account* | the account | ✓ a dialog that asks for the act's own word (`ACC-R59`) | unchanged |
| 15 | Transactions, a row | *Delete* (the trashcan) | the transaction | ✓ a dialog naming the row field by field (`ACC-R61`) | unchanged |
| 16 | A transaction's editor | the (x) on a tag pill | a tag off the transaction | ✓ a dialog naming the tag (`TAG-R14`) | unchanged |
| 17 | A transaction's editor | a category change that takes tags off | those tags | ✓ a dialog naming the tags (`ACC-R69`) | unchanged |
| 18 | Settings → Categories → Categories, a row | *Delete* | the category, and its names move to a chosen one | ✓ a panel naming what it names and asking where they move | unchanged, and its press becomes an icon |
| 19 | Settings → Tags, a row | *Delete* | the tag, off every transaction that carries it | ✓ a panel naming how many rows it comes off (`TAG-R08`) | unchanged |
| 20 | Settings → Connections, a row | *Disconnect* | the bank's sign-in | ✓ a panel that says what stays, with *Keep it* beside it | unchanged |

**Rows 1 and 2 are one act offered in two places** — a rule's delete, on its row of the table and on its own
page — so this table holds eleven controls and ten acts that gain a safeguard. **Rows 10 and 11 are read
here and left alone**: the review of 2026-12-12 settled that signing a session out is the member's own act
rather than a removal, so those two controls keep their one press and their two dialogs are not drawn.

**Five acts of the audit are left alone, and each for a reason rather than for want of time.** A rule's
*Apply to past transactions* already asks twice: the first press reports what it would change and the
second applies it (`CAT-R30`). *Skip* on a bill's occurrence removes nothing — the occurrence stays and
reads *Skipped* (`BIL-R30`). *Remove part N* on the split screen edits a form that has not been sent, and
the parts go when the form's own Save is pressed. The *Undo* on the apply screen puts a member's own act
back rather than taking anything away. And *Sign out* in the member's own menu is how a member asks to
leave: it ends the session in use and removes no record.

**Four acts are named here as outside this change, and the review may bring them in.** The *Clear* press on
a filter bar, the *Cancel* of a picker, a snooze of a finding, and the *Dismiss* of a transfer suggestion
each change what a screen shows rather than what the household holds. They are listed so that the review
knows they were read rather than missed.


## 2. What the icons change, and what keeps its words

**Settings → Categories → Categories.** The three acts on a row become three icon buttons, in the order a
member meets them: the pencil is *Rename*, the paint drop is *Recolor*, and the trashcan is *Delete*. Each
carries its word as its accessible name and as its tooltip (`SPD-R37`), so nothing is named by its drawing
alone. The *Uncategorized* row keeps its count and its link to the queue, because neither is an act on a
category.

**Settings → Categories → Rules.** The four acts of a rule become three icons and one press in words, and
the three icons stand next to each other: the pencil is *Edit*, one control wearing the pause glyph or the
play glyph is *Pause* or *Resume* — a rule shows the pause while it is active and the play while it is
paused, which is the one control the table has always drawn — and the trashcan is *Delete*. *Apply to past
transactions* stays in words and is the right-most button, because it opens another page rather than acting
on this row and its sentence is longer than a glyph can carry.

**What keeps its words.** The rule's own page keeps *Save*, *Cancel* and *Delete this rule*: the request
names the table's acts, and a page's own three presses are not a row of repeated acts. The Tags table keeps
*Rename*, *Recolor* and *Delete* as they are, for the same reason. Both are points below.

**One glyph serves two acts, and the words are what tell them apart.** The pencil is *Rename* on a category
and *Edit* on a rule; each control carries its own word, which is why the legend page draws them side by
side. The paint drop is new art in the same 24-unit stroke as every other glyph (`SPD-R37`), and so are the
pause and the play.

## 3. The pages, and the spec ids each one shows

| Page | What it draws | Spec ids |
|---|---|---|
| `categories.html` | Settings → Categories with the three acts of a row as icons | `CAT-R05`, `CAT-R07`, `SPD-R37` |
| `rules.html` | Settings → Categories → Rules with the three icons together and *Apply to past transactions* right-most | `CAT-R15`, `CAT-R30`, `SPD-R37` |
| `icon-acts.html` | The five glyphs, each with the word that names it, and two drawn tooltips | `SPD-R37` |
| `confirmations-settings.html` | Deleting a rule (from the table and from the rule's page), removing a member's access, deactivating a member, revoking an invitation | `CAT-R43`, `ACC-R71`, `IDN-R60`, `SPD-R38` |
| `confirmations-money.html` | Archiving an account from the list, unlinking a transfer, unlinking a payment, dismissing a candidate, dismissing a finding, removing a connection that never attached | `ACC-R59`, `ACC-R71`, `BIL-R39`, `INS-R34`, `SYN-R52`, `SPD-R38` |

Each page is captured three ways by `scripts/render-mocks.sh`: the page at 1440x900, the same page inside a
browser window, and the page at a phone width. `mock20-render` → `finished name=mock20-render exit=0`. The
captures were read rather than assumed: the pencil, the paint drop, the trashcan, the pause and the play all
render, the three icons and the text press stand on one line at the table's right edge, and each dialog
carries its own words.

**One limit of the phone captures, found by looking rather than by assuming.** At 390 wide the two table
pages' heads fill the capture — the shell, the title, the two sub-navigations and the totals — so the table
itself, and with it the acts column, stands below the fold and does not appear in `categories.phone.png` or
`rules.phone.png`. The two confirmation sheets do show their dialogs at that width, and the acts column's
own narrow-width drawing is the 1440-wide capture, where the whole table is on the page. The table already
scrolls sideways at a phone width (`table-scroll`), so the acts are reachable there; **the phone capture of
these two pages does not reach them**, and that is a fact about the capture rather than about the change.

**Two faults the renders showed, and both were fixed rather than explained away.** The first render of
`icon-acts.html` drew the *Rename* bubble over the sentence above the legend, because the bubble stands
above its button and the legend had no room above it. The second drew the *Resume* bubble over the words of
the row above, because a bubble over the second row's button reaches into the first row. `change.css` now
gives the legend the room for a bubble at each end, and the *Resume* bubble is drawn under its button with
its arrow turned. `mock20-render5` → `finished name=mock20-render5 exit=0`, and the captures above were read
after it.

## 4. The requirements this change moves

**One new rule of the vision, and six of the areas.** `SPD-R38` is the principle: an act that removes a
record, a link or an access asks before it is sent, its own control opens a confirmation naming what would
go, an act that cannot be undone asks for the act's own word to be typed, and a cancelled confirmation
leaves everything as it was. Each area then says which of its own acts that is, with a scenario apiece:

| Spec | The rule | The scenario |
|---|---|---|
| `specs/000-vision.md` | `SPD-R38`, new | none — the vision spec holds no scenarios |
| `specs/004-categories.md` | `CAT-R43`, new: deleting a rule, from the table and from the rule's page alike | `CAT-S41` |
| `specs/002-accounts-transactions.md` | `ACC-R71`, new: archiving from the list, removing a member's access, unlinking a transfer | `ACC-S72`, `ACC-S73`, `ACC-S74` |
| `specs/005-bills.md` | `BIL-R39`, new: unlinking a payment, dismissing a candidate | `BIL-S38`, `BIL-S39` |
| `specs/007-insights.md` | `INS-R34`, new: dismissing a finding | `INS-S39` |
| `specs/001-household-identity.md` | `IDN-R60`, new: deactivating a member, revoking an invitation | `IDN-S59` |
| `specs/003-simplefin.md` | `SYN-R52`, new: removing a connection that never attached | `SYN-S50` |

**`SPD-R37` itself does not move.** It already says an icon-only control carries its words as its accessible
name and as its tooltip, and the two tables' new controls do exactly that. What moves is **D42's own
carve-out**, which kept the settings tables' acts in words: the two tables it names — `categories.html` and
`rules.html` — now draw icons, and the rule's own page keeps its words. The amendment records that, and
`backend/tests/unit/test_scripts.py`'s scenario pins move with the nine new scenarios when they land.

The amendment is `docs/amendments/000-vision-an-act-that-removes-asks-first.md`, **drafted with this folder
and not yet approved**. No application code is written until the folder and the amendment are approved
(`.clinerules` sections 6 and 7).

## 5. What the review of 2026-12-12 settled, and what is still open

**Settled by the user's answers of 2026-12-12.** The two points this sheet went to review with are decided,
and the drawing follows the answers:

1. **The archive from the accounts list asks for the act's own word.** *"The typed word is fine."* It is the
   account's own confirmation, with `Archive this account` typed (`ACC-R59`), because it is the account's own
   act.
2. **Signing a session out is not a removal.** *"Signing a session out does NOT count as removal."* Rows 10
   and 11 of the audit are read and left alone: *Sign out* and *Sign out everywhere else* keep their one
   press, their two dialogs are gone from `confirmations-settings.html`, and `IDN-R60` reaches only
   deactivating a member and revoking an invitation.
3. **A rule's delete asks for one press, not a typed word.** *"The delete rule just needs a confirmation box
   for them to confirm deletion. We do not need to type 'Delete the rule' as part of the confirmation."*
   The two rule dialogs on `confirmations-settings.html` stand exactly as drawn, and a rule's delete — from
   the table and from the rule's own page — is the confirmation's own press and nothing else. This answer
   was given on 2026-12-12 while slice 20.3 was being written, because the drawing and `SPD-R38` did not
   agree: the drawing asked for one press and the rule asks for a typed word for an act that cannot be
   undone, and a rule's delete cannot be undone. **`SPD-R38`'s second sentence is read, by that answer, as
   naming the act the drawing shows it for** — the ending of an account, where the act takes a whole history
   with it. Narrowing the sentence's own words is a change of its own; it is named in the amendment's
   section 5 rather than made quietly.

**Still open, and each is a point the review may move:**

4. **One control wears the pause and the play.** The table has always drawn one press that reads *Pause*
   when the rule is active and *Resume* when it is paused, and the drawing keeps that. Two separate icons
   would be a change of its own.
5. **The rule's own page keeps *Save*, *Cancel* and *Delete this rule* in words.** The request names the
   table's four acts. **If the review wants *Delete this rule* as an icon too**, it is the same glyph on one
   more page.
6. **The Tags table keeps its words.** Its three acts are the same three as the Categories table's, so the
   two tables would read differently once this lands. **If the review wants them to match**, that is one
   more page and one more row of the same change.
7. **One act, two skins, today.** The transaction list's *Unlink* is an alert icon and the bill's *Unlink*
   is a plain press, and the confirmation follows the control that opened it. **If the review wants one
   skin for the act**, say which, and both the control and its confirmation move together.
8. **A finding's dismissal promises no undo**, because there is none: the dialog says the finding stays
   dismissed while the figures behind it do not change and comes back if they do (`INS-R23`). A *Restore*
   for a finding is a change of its own.
9. **The five acts left alone, and the four named as out of scope, are in section 1.** Any of them can be
   brought in, and the audit is written so that the review can see each one was read rather than missed.

**Recorded while slice 20.5 was written (2026-12-12), and each is a point the review may move.**

10. **A finding's dismissal asks in both places it is offered.** `INS-R34`'s scenario names the card, and the
    requirement's own words name *the act* — which the list card's icon and the finding's own page both
    perform, through the same route. Both now ask, and each has its own test: `INS-S39` for the card, and a
    second test named after `INS-R34` for the page, which also proves the reason typed on the page is carried
    by the confirmation's own press. **If the review reads the requirement as reaching the card alone**, the
    page's dialog and that one test come out and nothing else moves.
11. **The dialogs name their subject with the drawing's own labels and the application's own words.** *The
    candidate* and *The finding* are the drawing's labels; the values are the facts the cards already carry —
    for a finding, the engine's own sentence (`INS-R03`) and the *Found* instant, and for a candidate, the
    merchant, the cadence with its day, the latest amount and how many payments were seen. The drawing's own
    single lines (`monthly · about −$19.99 · seen 6 times`) print a lower-case cadence and an *about* that
    this application's `cadenceWords` and `money` do not, so the two labelled rows are the application's
    words rather than a second copy of the drawing's line that could drift from them.

**Recorded while slice 20.6 was written (2026-12-12), and it is a point the review may move.**

12. **The invitation is named by the facts the API keeps about one, and not by the address the drawing
    prints.** `confirmations-settings.html` draws its summary as `alex@example.com · Member · expires
    19 Dec 2026`, and this application's invitation carries no address at all: `IDN-R20`'s own facts about
    one are its role, its state, its expiry and who made it, `POST /invites` takes a role and nothing else,
    and the list's row already prints exactly those. The dialog therefore names the invitation by its role,
    the state it stands in now and the day its link stops working, and its body says *you can invite a
    member again* rather than *you can invite the address again*. **If the review wants an address kept**,
    that is a change to what an invitation is — `specs/001-household-identity.md` and the backend — rather
    than a change to this dialog.

## 6. The words, the registry, the slices, and the status

**The words are read, not believed.** `scripts/check-ste-text.sh
/workspace/docs/mocks/phase-20-confirmations-and-icon-acts` → **`28 problems`**, and **it read 352 pieces
of the five pages' visible text** — 106 in `categories.html`, 112 in `rules.html`, 40 in `icon-acts.html`,
45 in `confirmations-settings.html` and 49 in `confirmations-money.html`, counted with
`tests.support.ste_text.pieces_of_page`, so the number is the reading's own rather than mine. **This folder
is not one of those the gate's check is pointed at** — that list is `docs/mocks/phase-16-tags/` alone, and
this sheet joins `phase-17`, `phase-18` and `phase-19` in the folders it is not pointed at, which `PLAN.md`'s
note for this phase names. The reading finds what the check is for: sentences this change inherits word for
word from approved drawings (the rules table's two hints, the account dialog's own body, the pause sentence
a paused rule carries), plus its own uses of the application's own vocabulary — *a finding* is what this
application calls an insight, and the check reads *-ing* as a gerund. **A folder is pointed at that check
when its words have been rewritten to ASD-STE100**, which is a change with its own review; this one is not,
and it says so rather than pretending otherwise.
**The registry the folder has to join.** `backend/tests/unit/test_plain_messages.py`'s `DRAWN_MOCKS` gains
`phase-20-confirmations-and-icon-acts`, because
`test_the_mock_folders_this_pass_does_not_move_are_the_seven_section_8_names` asserts every folder under
`docs/mocks/` is classified as drawn or unmoved, and a page in `DRAWN_MOCKS` is read for a rule number in
its visible text — which is why every rule number in these pages stands in a comment, where the reader
strips it.

**The slices this phase would land in, once approved.** 20.1 the amendment applied to the seven specs;
20.2 the two tables' icons and the three glyphs; 20.3 the rules delete's confirmation, from the table and
from the rule's page; 20.4 the accounts area's three confirmations; 20.5 the bills', the insights' and the
connections'; 20.6 the identity's two. Each slice is a RED run of the screens' own tests and then the
least code that passes them, and the phase's last slice runs the whole gate.

**Status: approved by the user on 2026-12-12, and built slice by slice.** The folder and the amendment were
approved that day, the drawing follows the answers of section 5, and the six slices section 6 lists are built,
each with its RED and GREEN runs recorded in the phase's note in `PLAN.md`. What is still open is the folder's
own words: they are not rewritten to ASD-STE100, which is a change of its own with its own review (section 6).
