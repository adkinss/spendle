# An amendment to `000-vision.md`: an act that removes asks first

**Status: approved by the user on 2026-12-12, and applied to `specs/` in slice 20.1 of Phase 20.**
`docs/mocks/phase-20-confirmations-and-icon-acts/` is approved with it, and the two answers of that day
settled the two points section 5 names. `SPD-R38` is in `specs/000-vision.md` after `SPD-R37`, and each
area's own rule and scenarios are in its spec, each with the attribution line naming this amendment. The
application code followed slice by slice, and the six slices of section 6 are built, each with its RED and
GREEN runs recorded in the phase's note in `PLAN.md`. The decision it carries is **D65** of
`PLAN.md` section 1; the drawing of it is the folder above, whose README holds the audit this amendment's
section 5 summarises.

The request, in the user's own words, is four instructions of 2026-12-12:

> * Settings -> Categories -> Rules: The delete button doesn't have a safeguard to confirm deletion. Add the
>   safeguard.
> * Review all remove or delete buttons across the entire app and ensure they have confirmation safeguards
>   in place.
> * Settings -> Categories -> Categories: Change the Rename, Recolor and Delete buttons to appropriate icon
>   buttons.
> * Settings -> Categories -> Rules: Change the Edit, Pause, Resume, and Delete buttons to appropriate icon
>   buttons. Move the 3 buttons to be next to each other. The button to "apply rule to other transactions"
>   should remain text and be the right-most button.

---

## 1. The report

**The second instruction is a review, and the review found ten acts with no safeguard, offered by eleven
controls.** The application already asks before the acts that remove something in these places:
the two acts that end an account (`ACC-R59`, with the act's own word typed), a transaction's delete
(`ACC-R61`, naming the row field by field), a tag taken off a transaction (`TAG-R14`), a category change
that takes tags off with it (`ACC-R69`), a category's delete (a panel naming what the category names and
where those names move), a tag's delete (a panel naming how many rows it comes off), and a connection's
disconnect (a panel that says what stays, with *Keep it* beside it). **Eleven controls were sent by one
press and nothing else**, and they make ten acts, because a rule's delete is offered twice — on its row
of the table and on its own page:

| Where | The control | What it takes away |
|---|---|---|
| Settings → Categories → Rules, a row | *Delete* | the rule |
| Settings → Categories → Rules → one rule | *Delete this rule* | the rule |
| Accounts, a row | *Archive* | the account from the list and from new entries |
| One account → who may read it | *Remove* | a member's access to the account |
| Transactions, a row | *Unlink* | the transfer link |
| A bill's occurrences | *Unlink* | the link between a payment and the bill |
| Bills → candidates | *Dismiss* | the candidate from the list |
| Insights, a card and a finding's page | *Dismiss* | the finding from the list and from the open count |
| Settings → Connections | *Remove* | the setup token of a connection never checked |
| Settings → Members, a row and the invitations | *Deactivate*, *Revoke* | a member's ability to sign in, an invitation's link |

**Two controls were read and left alone by the user's answer of 2026-12-12**, and they are the two session
acts: *Sign out* on one of a member's own sessions, and *Sign out everywhere else*. *"Signing a session out
does NOT count as removal."* Both keep their one press, no dialog is drawn for either, and `IDN-R60` reaches
only the other two acts of that area. The reading is in section 5.

**The report is right, and it is a rule rather than eleven habits.** Each of the safeguards above was
added by its own amendment for its own act, and each says the same thing in its own words; nothing in
`000-vision.md` says it once. The fourth instruction is the same finding from the other side: the settings
tables' acts are words today because `SPD-R37`'s own amendment carved them out (decision 1 of
`docs/amendments/000-vision-an-icon-carries-its-words.md`), and the user now asks for two of those tables to
be drawn as icons like every other row of acts in the application.

**Five acts that remove something are deliberately left alone**, and each for a reason: *Apply to past
transactions* already asks twice (`CAT-R30`), *Skip* on an occurrence removes nothing (`BIL-R30`), *Remove
part N* on the split screen edits a form that has not been sent, the *Undo* on the apply screen puts a
member's own act back rather than taking anything away, and the member's own *Sign out* in their menu is how
they ask to leave. **Four more are named as outside this change**: the *Clear* of a filter bar, the *Cancel*
of a picker, a snooze of a finding, and the *Dismiss* of a transfer suggestion each change what a screen
shows rather than what the household holds. All of them are in the folder's README, so that the review reads
that they were considered rather than missed.

## 2. The rule proposed for `000-vision.md`

One new requirement, `SPD-R38`, added after `SPD-R37`:

> **SPD-R38** An act that removes a record, a link or an access SHALL ask before it is sent: the control
> that offers the act SHALL send nothing itself and SHALL open a confirmation that names what would go, and
> the act SHALL be sent only by the confirmation's own control. An act that cannot be undone SHALL require
> the act's own word to be typed before its control is available; an act that can be undone SHALL require
> one press. A cancelled confirmation SHALL leave everything exactly as it was (added 2026-12-12).

Three readings are taken in those words, and each is a decision the review may move:

1. **It is the act's own control that asks, not the act.** Nothing is sent by the press that offers the act,
   so the safeguard cannot be skipped by pressing twice, and a member who presses by mistake sees what the
   act would do before it does it. That is what `ACC-R59` and `ACC-R61` already require of their own acts.
2. **A typed word is for what cannot be undone, and one press for what can.** The application's existing
   safeguards draw that line already: an account's ending asks for `Archive this account` to be typed
   because the account leaves the list and the deletion has no undo, while a transaction's delete asks for
   one press because the row can be brought back (`ACC-R20`). The rule writes the line down rather than
   leaving it to whichever amendment comes next.
3. **A cancelled confirmation changes nothing.** Said explicitly, because it is the promise that makes the
   ask safe: a member may open a confirmation to read what an act would do and leave it without any
   consequence.

## 3. The rules each area gains, and their scenarios

Each area says which of its own acts `SPD-R38` reaches, in its own words, because a test names an area's
requirement rather than the vision's. The words below are the text the slices will add; the scenario lines
are the shape the specs use, and each lands with the test that proves it.

**`specs/004-categories.md` — `CAT-R43` (new), after `CAT-R42`:**

> **CAT-R43** Deleting a rule SHALL be confirmed before it is sent, from the rules table and from the rule's
> own page alike: the confirmation SHALL name the rule by what it matches and the category it gives, SHALL
> send nothing on its own, and SHALL say that the categories the rule already gave stay as they are. A
> cancelled confirmation SHALL send nothing (added 2026-12-12).

> **CAT-S41** *(R43)* GIVEN a rule that matches `WHOLE FOODS` and gives *Groceries*, WHEN its Delete is
> pressed in the rules table, THEN the rule is still in the table and a confirmation names its conditions
> and its category; and WHEN the confirmation's own press is made, THEN the rule is gone; and WHEN the
> confirmation is cancelled instead, THEN nothing is sent and the rule is unchanged.

**`specs/002-accounts-transactions.md` — `ACC-R71` (new), after `ACC-R70`:**

> **ACC-R71** The three acts of this area that remove something SHALL each ask before they are sent:
> archiving an account from the accounts list SHALL open the same confirmation the account's own page opens,
> with the act's own word typed (`ACC-R59`); removing a member's access to an account SHALL ask first and
> SHALL name the member; and unlinking a transfer SHALL ask first and SHALL name the act (`ACC-R27`). A
> cancelled confirmation SHALL send nothing (added 2026-12-12).

> **ACC-S72** *(R71, R59)* GIVEN an account that may be archived, WHEN *Archive* is pressed in the accounts
> list, THEN the account is still in the list and the account's own confirmation is drawn with the act's
> word to be typed; and WHEN that word is typed and the act's own control is pressed, THEN the account
> leaves the list.

> **ACC-S73** *(R71)* GIVEN an account a member may read, WHEN *Remove* is pressed on that member's access,
> THEN the access is still granted and a confirmation names the member; and WHEN the confirmation's own
> press is made, THEN the access is gone and the account holds one grant fewer.

> **ACC-S74** *(R71, R27)* GIVEN two transactions linked as a transfer, WHEN *Unlink* is pressed on either
> of them, THEN the link still stands and a confirmation names the act; and WHEN the confirmation's own
> press is made, THEN the link is gone and both transactions stay.



**`specs/005-bills.md` — `BIL-R39` (new), after `BIL-R38`:**

> **BIL-R39** Unlinking a payment from a bill and dismissing a candidate SHALL each ask before they are
> sent: each SHALL name what would go, and the dismissal's confirmation SHALL say that the candidate can be
> restored by hand (`BIL-R12`). A cancelled confirmation SHALL send nothing (added 2026-12-12).

> **BIL-S38** *(R39)* GIVEN an occurrence paid by a transaction, WHEN *Unlink* is pressed, THEN the link
> still stands and a confirmation names the act; and WHEN the confirmation's own press is made, THEN the
> occurrence reads as unpaid and the transaction stays in its account.

> **BIL-S39** *(R39, R12)* GIVEN a candidate, WHEN *Dismiss* is pressed, THEN the candidate is still
> proposed and a confirmation names it and says it can be restored; and WHEN the confirmation's own press
> is made, THEN it leaves the list and is in Dismissed.

**`specs/007-insights.md` — `INS-R34` (new), after `INS-R33`:**

> **INS-R34** Dismissing a finding SHALL ask before it is sent, SHALL name the finding, and SHALL say that
> the finding stays dismissed while its evidence is unchanged (`INS-R23`). A cancelled confirmation SHALL
> send nothing (added 2026-12-12).

> **INS-S39** *(R34, R23)* GIVEN an open finding, WHEN *Dismiss* is pressed on its card, THEN the finding is
> still open and a confirmation names it; and WHEN the confirmation's own press is made, THEN it is
> dismissed for that member and the open total is one smaller.

**`specs/001-household-identity.md` — `IDN-R60` (new), after `IDN-R59`:**

> **IDN-R60** The two acts of this area that take an access away SHALL each ask before they are sent:
> deactivating a member SHALL name the member and SHALL say that the member's records stay (`IDN-R47`); and
> revoking a pending invitation SHALL name the invitation and SHALL say that its link stops working at once
> (`IDN-R21`). A cancelled confirmation SHALL send nothing. Ending a member's own session and ending every
> other session SHALL NOT ask, because a member ending their own sessions is not removing anything from the
> household (added 2026-12-12).

> **IDN-S59** *(R60, R21, R47)* GIVEN an active member and a pending invitation, WHEN *Deactivate* is
> pressed on the member, THEN the member is still active and a confirmation names them; and WHEN *Revoke*
> is pressed on the invitation, THEN its link still works and a confirmation names the invitation; and WHEN
> each confirmation's own press is made, THEN the member is deactivated and the invitation's link stops
> working; and WHEN *Sign out* is pressed on one of the member's own sessions, THEN that session is ended
> with no confirmation, because that act removes nothing from the household.

**`specs/003-simplefin.md` — `SYN-R52` (new), after `SYN-R51`:**

> **SYN-R52** Removing a connection that has never been validated SHALL ask before it is sent and SHALL name
> the connection (`SYN-R08`). A cancelled confirmation SHALL send nothing (added 2026-12-12).

> **SYN-S50** *(R52, R08)* GIVEN a staged connection whose validation has not been asked for, WHEN *Remove*
> is pressed, THEN the connection is still staged and a confirmation names it; and WHEN the confirmation's
> own press is made, THEN the staged credential is gone and the connection with it.


## 4. The carve-out that moves, and the rule that does not

**`SPD-R37` itself does not move.** It says an icon-only control carries the words that name it, as its
accessible name and as its tooltip, and the two tables' new controls do exactly that. What moves is the
sentence that its own amendment used to keep the settings tables in words:

> *It is the money area's rows and the queue that change, and not the settings tables. A category's
> Delete (`categories.html`), a rule's Edit and Delete (`rules.html`) and the editors' own Save
> (`rule-editor.html`, `add-transaction.html`) keep their words in this change.*
> — `docs/amendments/000-vision-an-icon-carries-its-words.md`, section 2

That sentence was written as a boundary rather than a rule, and it said so: *if the same treatment is wanted
there, it is the same rule and the same file of glyphs, and it belongs in its own amendment so that this one
stays the thing that was asked for.* **This is that amendment, and it takes two of the tables it named.**
The Categories table's *Rename*, *Recolor* and *Delete* become icons, and the Rules table's *Edit*,
*Pause*/*Resume* and *Delete* become icons. **The rule's own page keeps *Save*, *Cancel* and *Delete this
rule*, and the Tags table keeps its three**, because the request names the two tables and a page's own three
presses are not a row of repeated acts. Both are points of the review.

**The new glyphs are three, drawn in the same 24-unit stroke as every other glyph** (`SPD-R37`'s file of
glyphs): a paint drop for *Recolor*, a pause for *Pause* and a play for *Resume*. The pencil and the
trashcan already exist. The pause and the play are one control — a rule shows the pause while it is active
and the play while it is paused — which is the one press the table has always drawn.

## 5. The readings this change takes, and the points the review settles

Beyond the three readings of `SPD-R38` in section 2, five decisions are made here and each is named so that
the review can move it. **Three of them were put to the user and answered on 2026-12-12**, so they are
settled rather than open; the drawing follows the answers.

1. **Signing a session out is not a removal — settled by the user on 2026-12-12.** *"Signing a session out
   does NOT count as removal."* A member ending their own sessions is not taking anything away from the
   household, so *Sign out* and *Sign out everywhere else* keep their one press, `IDN-R60` reaches only
   deactivating a member and revoking an invitation, and the two dialogs this draft drew are gone from
   `docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-settings.html`.
2. **The archive from the accounts list is the account's own confirmation, with the act's own word typed —
   settled by the user on 2026-12-12.** *"The typed word is fine."* The act is the same act, so the
   safeguard is the same safeguard, and `ACC-R71`'s first clause sends the accounts list's press to the
   confirmation the account's own page opens.
3. **A rule's delete asks for one press, not a typed word — settled by the user on 2026-12-12.** The
   drawing asked for one press while `SPD-R38` says a typed word is for what cannot be undone, and a
   rule's delete cannot be undone: the two did not agree, and the question was put to the user before the
   tests of slice 20.3 were written rather than settled quietly either way. *"The delete rule just needs a
   confirmation box for them to confirm deletion. We do not need to type 'Delete the rule' as part of the
   confirmation."* So the rule's delete — from the table and from the rule's own page alike — is one
   press, `confirmations-settings.html` stands exactly as approved, and `SPD-R38`'s second sentence is
   read as naming the act the drawing does show it for, the ending of an account, where the act takes a
   whole history with it. **Narrowing that sentence's own words is a change of its own** and it is named
   here rather than made on the strength of an answer about one act.
4. **The confirmation's control wears the skin of the control that opened it**, which is what the
   application already does for a row's delete and for a tag's removal. The transfer link's own press is an
   alert icon and so is its confirmation; the other ten acts open from a plain press and confirm in the
   primary skin. **One act carries two skins today** — the transaction list's *Unlink* is an alert icon and
   the bill's *Unlink* is a plain press — and the review may settle that either way.
5. **A finding's dismissal promises no undo, because there is none.** The dialog says what actually
   happens: the finding stays dismissed while the figures behind it do not change and comes back if they do
   (`INS-R23`). A *Restore* for a finding is a change of its own.

**What the folder's README adds to this list**: the two tables' acts that keep their words (the rule's own
page, and the Tags table), the pause-and-play as one control, and the four acts named as outside this change
with the five that are deliberately left alone. The README is where the review reads each of those with the
drawing beside it.


## 6. What is applied where, and when

**Approved on 2026-12-12, and the slices are landing.** The user approved this amendment with
`docs/mocks/phase-20-confirmations-and-icon-acts/`, so the words below are in `specs/` already (slice
20.1). The slices land in this order, and each is a RED run of its own tests and then the least code that
passes them; `PLAN.md`'s phase 20 note is where their status and their runs are recorded.

| Slice | What it does |
|---|---|
| 20.1 | the amendment applied: `SPD-R38` added, and `CAT-R43`, `ACC-R71`, `BIL-R39`, `INS-R34`, `IDN-R60` and `SYN-R52` added with their nine scenarios |
| 20.2 | the two tables' icons, and the three new glyphs |
| 20.3 | the rule's delete confirmed, from the table and from the rule's own page |
| 20.4 | the accounts area's three confirmations |
| 20.5 | the bills', the insights' and the connections' |
| 20.6 | the identity's two, and the phase's full gate |

**Two guards move with them, and both are named here rather than discovered later.** First,
`backend/tests/unit/test_scripts.py` pins the tree's scenario count and each spec's own, so the nine new
scenarios move six pins — `ACC` 71 → 74, `BIL` 37 → 39, `CAT` 40 → 41, `IDN` 58 → 59, `INS` 38 → 39,
`SYN` 49 → 50 — and the tree's total by nine, each with a history line naming this amendment. That is the
one other reason a test's expectation may move (`.clinerules` section 4), and it is the same move D64 made
on 2026-12-12. Second, `backend/tests/unit/test_plain_messages.py`'s `DRAWN_MOCKS` gains
`phase-20-confirmations-and-icon-acts`, because every folder under `docs/mocks/` is classified as drawn or
unmoved by that file's own test.

**The sheet's words are read and not believed, and the reading is not clean.**
`scripts/check-ste-text.sh /workspace/docs/mocks/phase-20-confirmations-and-icon-acts` → **`28 problems`**
over **352 pieces** of the five pages' visible text. **This folder is not pointed at that check in the
gate** — the gate's list is `docs/mocks/phase-16-tags/` alone, and this folder joins `phase-17`, `phase-18`
and `phase-19` in the folders it is not pointed at. The problems are sentences inherited word for word from
approved drawings and the application's own vocabulary read as a gerund (*a finding* is what this
application calls an insight), so rewriting them is a change of its own with its own review rather than a
line of this one. Saying so is the honest report; a folder is pointed at that check when its words have been
rewritten to ASD-STE100.
