# 012 — the count the card shows, the hiding, and a household with no connection

**Status: approved by the user on 2026-12-08, and applied to `specs/012-getting-started.md` in the same
change.** This is the amendment of `specs/012`'s §3.3 and §3.5. It corrects `GST-S06`, restates
`GST-R13` and `GST-S08`, widens `GST-R20`, and adds `GST-S13` (`GST-R20`).

## 1. The report

Three questions were put to the user while planning the build of `specs/012`, and the user answered each
one: **1 yes, 2a, and 3 yes.**

**1. The card's count.** `GST-S06` asks the card to read **3 of 9 done**, while `GST-R20` says step 4 is
optional and is not counted, and both approved drawings — `docs/mocks/phase-14-getting-started/dashboard.html`
and `getting-started.html` — read **3 of 8 done**. A scenario cannot both count nine steps and leave one
out, so the scenario was wrong and the drawings were right. **Yes: it reads 3 of 8.**

**2a. The way back to a hidden guide.** `GST-R12` lets a member bring the guide back from the header's
menu, but `GST-R13` and `GST-S08` had hiding remove that very entry, which left typing the address as the
only way back — a rule a member cannot follow and a page nothing points at. The mock's own note had
already said the page is *always reachable from the menu*
(`docs/mocks/phase-14-getting-started/README.md`, decision 3). **2a: hiding stops the Dashboard's card
only; the menu's entry stays while a step is not done.**

**3. A household with no connection.** Steps 2 and 3 are about choosing what a connection reported and
syncing it (`SYN-R15`, `SYN-R21`). A household that imports files or adds accounts by hand has nothing to
choose and nothing to sync, so those two steps could never be done and its card would stand forever,
saying work is left that is not its to do. `GST-R10` already names *Optional* as one of the four states a
step may be in. **Yes: with no connection at all, steps 2 and 3 read Optional and are not counted.**

## 2. What the change is

**The progress counts the steps that are the household's to finish.** Normally that is eight — the nine of
`GST-R01` less the optional step 4. For a household whose connections read answered with none, it is six,
because steps 2 and 3 are about a connection it does not have. A step whose read has not answered is in
neither the count nor the total (`GST-S03`), so a step that could not be checked is still counted "neither
way", as the drawings put it.

**Hiding is a way of looking, and it hides one thing.** The card goes; the menu's **Getting started**
entry stays while any step is not done (`GST-R11`), because that entry is what `GST-R12` promises as the
way back. Hiding still changes no account, no transaction, no bill and no rule (`GST-R13`), and it is
still remembered in the browser alone (`GST-R18`).

**No connection is a fact, not a failure.** The two steps read **Optional** only when the connections read
*answered* and answered with none. A connections read that failed, or has not answered, leaves them
**Couldn't check** (`GST-R05`, `GST-R19`) — a read that failed never says a household has nothing to do.


## 3. The requirements this changes

- **GST-R13** *(restated 2026-12-08)* Hiding the guide SHALL change no account, no transaction, no bill
  and no rule; it SHALL only stop the card being drawn on that browser. The member's own menu SHALL keep
  its **Getting started** entry while any step is not done, because that entry is the way back to the page
  (`GST-R11`, `GST-R12`).

- **GST-R20** *(widened 2026-12-08)* Step 4 SHALL be optional: it SHALL be named *Optional*, SHALL NOT be
  counted in the progress the card and the page show, and SHALL NOT keep the guide from being finished.
  Steps 2 and 3 SHALL read the same way, and SHALL NOT be counted either, when the connections read has
  answered that the household has no connection: they are about what a connection reported and what it
  synced, and a household that brings its own files in has neither to do. The progress the card and the
  page show SHALL count only the steps that are the household's to finish — eight of the nine, or six when
  the household has no connection — and SHALL leave out of both the figure and the total every step whose
  read has not answered (`GST-R05`, `GST-R19`).

- **GST-S06** *(corrected 2026-12-08)* GIVEN three of the eight steps that count done, WHEN the Dashboard
  is drawn, THEN the card reads **3 of 8 done**, opens the first step that is not done, and links to
  `/getting-started`; and WHEN the page is opened, THEN all nine steps are drawn with their states.

- **GST-S08** *(corrected 2026-12-08)* GIVEN a member who hides the guide, WHEN they reload the
  application, THEN the card is still hidden, the menu's **Getting started** entry is still there, and no
  account, transaction, bill or rule has changed; and WHEN they open `/getting-started`, THEN the guide is
  drawn again.

- **GST-S13** *(added 2026-12-08, R20)* GIVEN a household whose connections read answered with no
  connection, WHEN the guide is drawn, THEN steps 2 and 3 read **Optional**, the progress counts six
  steps rather than eight, and the guide can be finished; and GIVEN a connections read that has not
  answered or failed, THEN those two steps read **Couldn't check** instead, and the progress counts
  neither of them.

## 4. What the change touches

`specs/012-getting-started.md` alone, in this change: §3.3's `GST-R13`, §3.5's `GST-R20`, and §4's
`GST-S06`, `GST-S08` and the new `GST-S13`. The scenario count the specs hold moves from 424 to 425, which
`backend/tests/unit/test_scripts.py` pins, and `GST` from twelve to thirteen. No mock page changes for
this amendment: the drawings already read *3 of 8*, already keep the menu entry while a step is not done,
and already draw **Optional** as one of the four states a step may be in.

The card's own *Hide guide* control is not drawn in `dashboard.html`, although `GST-R12` requires a member
to be able to hide the guide from the card as well as from the page. That is a drawing that follows the
spec, corrected in the slice that draws the card (`PLAN.md`, D51) rather than here.
