# Child Specification 012: Getting started

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `GST`
- **Status:** approved by the user on 2026-12-08, with the mocks in
  `docs/mocks/phase-14-getting-started/`. **Built on 2026-12-08**, after spec `011`, in three slices from
  a failing run each — and amended first by
  `docs/amendments/012-getting-started-the-count-the-hiding-and-no-connection.md`, which is the user's
  three answers of that day: the card reads **3 of 8**, hiding stops the **card** while the menu's entry
  stays as the way back, and a household with **no connection** reads steps 2 and 3 as **Optional**.
  `PLAN.md`'s **D51** and its section 7 note carry the record, and **D52** is the date-range words the
  guide's own window needed.
- **Owns:** the guide a household follows when its data is still thin — the steps, the order they are
  offered in, what makes each one count as done, who may do it, where it is drawn, and the one or two
  words each of the screens it opens says to a household that is still getting started. It owns no
  money rule and no figure of its own.
- **Depends on:** `specs/011-accounts-destination.md` for the addresses the guide points at
  (`/accounts`, `/accounts/review`, `/transactions/review`).

---

## 1. Scope

A household that has just connected a bank has transactions and very little else. Its dashboard says
what each empty panel needs — and it says it once a member is looking at that panel
(`DSH-R21`) — but nothing says *what to do first*, or how much of the work is left, or why the
Forecast is thin until a few months of categories exist. Linking a transfer, clearing a queue of
thousands, and confirming a bill are three different jobs on three different screens, and the order
they are best done in is knowledge the application has and the member does not.

This specification adds that guide: nine steps, each one a screen the household already has, each one
ticked off by what is in the household's own data rather than by a press.

**In scope:** the guide's steps and their order, the fact that decides each one is done, who may do
each one, the card on the Dashboard and the page at `/getting-started`, the badge in the header while
setup is unfinished, the one-line hint each of three screens carries, the words that send a Member to
the Owner for a step they cannot do, the hiding of the guide, and the states a household meets
(brand new, part-way, done, a read that failed, a Viewer).

**Out of scope:** every rule of the specs the steps reach — the accounts and the list (`002`), the
connection, the mapping and the sync (`003`), the categories, the queue and the rules (`004`), the
bills (`005`), the forecast (`006`) and the dashboard (`008`). The guide opens those screens and says
where they are; it changes none of them. No money figure is computed here, and nothing on any of those
screens moves because of this specification.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2 and `specs/011-accounts-destination.md`
section 2. Three more are used here:

- **Step** — one of the nine jobs of section 3.1. A step has a title, a sentence saying why it matters,
  the address that opens it, and a fact that decides whether it is done.
- **The guide** — the steps, drawn in one place: the card on the Dashboard, the page at
  `/getting-started`, and the header's badge while any step is not done.
- **Household window** — the three complete months before the month the household is in, plus the
  month it is in, computed in the household's time zone (`SPD-R06`). It is the window the Forecast and
  the Insights read (`FCT-R15`, `INS-R17`), so it is the window the guide asks a household to
  categorize first.
---

## 3. Requirements

### 3.1 The steps

- **GST-R01** The guide SHALL offer these nine steps, in this order:

  | # | Step | Opens | Done when |
  |---|---|---|---|
  | 1 | Add your accounts | `/settings/connections` (a bank, Owner only) · `/transactions/import` (a file) · `/accounts` (by hand) | the household has a connection, or at least one account |
  | 2 | Choose accounts to track | `/settings/connections/{id}/edit` (Owner only) | every account the connection reported has been decided — mapped or ignored (`SYN-R15`, `SYN-R16`) — and at least one is mapped |
  | 3 | Run your first sync | `/settings/connections` (Owner only) | the connection has synced successfully once, or, for a connection by file, has imported a file once (`SYN-R21`, `PPL-R23`) |
  | 4 | Import older history | `/transactions/import` | the household's oldest transaction is older than the household window's first day, or it imported a file that reaches back before it |
  | 5 | Link the pairs between your accounts | `/accounts/review` | no suggested pair of either kind is left to answer (`ACC-R30`, `ACC-R76`) |
  | 6 | Categorize the last 3 months | `/transactions/review?from=…` | no transaction in the household window is waiting for a category (`CAT-R24`) |
  | 7 | Categorize the rest | `/transactions/review` | no transaction anywhere is waiting for a category (`CAT-R26`) |
  | 8 | Confirm your bills | `/bills/candidates` · `/bills/new` | at least one bill exists, and no candidate is waiting to be confirmed or dismissed (`BIL-R11`) |
  | 9 | Add rules | `/settings/categories/rules` | at least one rule is `ACTIVE` (`CAT-R15`) |

  *(Amended on 2026-12-12 by `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`: step
  5's words are **Link the pairs between your accounts**, and it is done when no suggested pair of either
  kind is left to answer. Amended on 2026-12-13 by
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`: step 3 is done when a connection
  by file has imported a file once.)*

- **GST-R02** A step's done fact SHALL be read from what the household's data already holds, and SHALL
  NOT be a press, a checkbox or a note the member makes. A guide that could be ticked by hand would say
  a household had done work it had not done (`SPD-R21`).
- **GST-R03** A step SHALL say in one sentence why it matters, in the words of a household rather than
  of the specification, and SHALL name the figure that is waiting where there is one: how many pairs,
  how many transactions, how many months of history the Forecast still lacks (`FCT-R18`). The words
  SHALL be short enough to read on a phone and SHALL NOT use a word a member would have to look up.
- **GST-R04** The steps SHALL be offered in the order of section 3.1, because each one is cheaper to do
  after the one above it: a linked transfer stops counting as spending, which stops it being read as a
  bill, and a rule written after a category is chosen sweeps the rest.
- **GST-R05** The guide SHALL mark a step it has not been able to read as **Couldn't check**, and
  SHALL NOT mark it as done or as to do: a failed read never says the household is finished, and never
  says it has work it may not have (`SPD-R25`). While the read is still in flight the step SHALL say
  **Checking…** rather than either.

### 3.2 Who may do a step

- **GST-R06** An `OWNER` SHALL be able to do every step. A `MEMBER` SHALL be told that steps 1, 2 and 3
  are the household's Owner's, and SHALL be able to do every other step (`IDN-R10`).
- **GST-R07** A `VIEWER` SHALL NOT be shown the guide: every step of it is a write, and a guide whose
  every step is refused is worse than no guide (`IDN-R12`).
- **GST-R08** A step the member reading cannot do SHALL say **Owner only** and, under it, *Ask your
  household's Owner to do this*, and SHALL NOT offer a control that leads to a refusal.

### 3.3 Where the guide is drawn

- **GST-R09** The Dashboard SHALL carry a **Getting started** card above the month's figures while the
  guide has a step that is not done: the progress as a figure and as words (*3 of 8 done*), the first
  step that is not done opened with its sentence and the address that opens it, and the steps below it
  collapsed. The card SHALL NOT be drawn once every step that can be done is done (`SPD-R25`).
- **GST-R10** The guide SHALL have a page at `/getting-started` holding all nine steps in the order of
  section 3.1, each with its sentence, its figure where it has one, its own state (*To do*, *Done*,
  *Optional*, *Couldn't check*), and a link that opens the screen it is done on; and, once every step
  is done, the words that say so. The card on the Dashboard SHALL link to this page.
- **GST-R11** The guide SHALL be reachable from the member's own menu at the header's end, which SHALL
  carry a **Getting started** entry while any step is not done and SHALL not carry it once every step is
  done.
- **GST-R12** A member SHALL be able to hide the guide from the card and from the page, and the hiding
  SHALL be remembered in that browser, as the theme is (`SPD-R35`). A member SHALL be able to bring the
  guide back by opening `/getting-started` from the menu.
- **GST-R13** Hiding the guide SHALL change no account, no transaction, no bill and no rule; it SHALL
  only stop the card being drawn on that browser. The member's own menu SHALL keep its **Getting
  started** entry while any step is not done, because that entry is the way back to the page
  (`GST-R11`, `GST-R12`). *(restated 2026-12-08, `docs/amendments/012-getting-started-the-count-the-hiding-and-no-connection.md`)*

### 3.4 What the screens it opens say

- **GST-R14** While a step is not done, the screen it opens SHALL carry one line of words about that
  step and, where the screen can act on it, one control that acts:
  - `/accounts/review` SHALL say that a page can be ticked whole and answered in one press, because a
    household with hundreds of pairs has hundreds of presses otherwise (`ACC-R58`);
  - `/transactions/review` SHALL offer the household window as one press — *Show last 3 months* —
    which opens the same queue narrowed to that window (step 6), and SHALL say how many rows wait
    outside it;
  - `/bills/candidates` SHALL say what confirming a bill does for the Forecast, in one sentence.
- **GST-R15** A hint SHALL NOT be drawn once its step is done, and SHALL NOT stop a member who has seen
  it from using the screen: it sits above the screen's own controls and changes none of them.
- **GST-R16** A hint SHALL NOT be drawn to a member who cannot do its step (`GST-R08`), and SHALL NOT be
  drawn to a `VIEWER` (`GST-R07`).

### 3.5 What the guide is read from

- **GST-R17** The guide SHALL be read from the reads the application already makes, and SHALL add no
  route of its own: the accounts and their last sync (`ACC-R01`, `ACC-R16`), the connection's reported
  accounts and their decisions (`SYN-R14`, `SYN-R15`), the pairs waiting (`ACC-R57`), the queue's count
  for the whole scope and for the household window (`CAT-R26`, `CAT-R39`), the bills' candidates
  (`BIL-R11`, `BIL-R12`) and the rules (`CAT-R12`).
- **GST-R18** The guide's own preferences — whether it is hidden — SHALL be held in the browser and not
  in the household's stored data, because it is a way of looking at the application rather than a fact
  about the household (`GST-R12`).
- **GST-R19** No screen SHALL read a missing figure as a done step: while a read is in flight its step
  SHALL say **Checking…**, and a read that failed SHALL say **Couldn't check** (`GST-R05`).
- **GST-R20** Step 4 SHALL be optional: it SHALL be named *Optional*, SHALL NOT be counted in the
  progress the card and the page show, and SHALL NOT keep the guide from being finished. Steps 2 and 3
  SHALL read the same way, and SHALL NOT be counted either, when the connections read has answered that
  the household has no connection: they are about what a connection reported and what it synced, and a
  household that brings its own files in has neither to do. The progress the card and the page show SHALL
  count only the steps that are the household's to finish — eight of the nine, or six when the household
  has no connection — and SHALL leave out of both the figure and the total every step whose read has not
  answered (`GST-R05`, `GST-R19`). *(widened 2026-12-08, `docs/amendments/012-getting-started-the-count-the-hiding-and-no-connection.md`)*

---

## 4. Scenarios

- **GST-S01** *(R01, R02)* GIVEN a household with a connection, two accounts and 214 pairs waiting,
  WHEN the guide is opened, THEN it holds the nine steps in the order of `GST-R01`, steps 1 to 3 read
  **Done**, step 5 reads **To do** with 214 named, step 4 reads **Optional** and is not counted in the
  progress, and no step can be ticked by hand.
- **GST-S02** *(R03)* GIVEN 6,012 transactions waiting for a category, 1,240 of them inside the
  household window, WHEN steps 6 and 7 are read, THEN step 6 names 1,240 and step 7 names the 6,012,
  and both sentences say in a household's words why it matters.
- **GST-S03** *(R05, R19)* GIVEN the reads a step depends on have not answered, WHEN the guide is drawn,
  THEN that step reads **Couldn't check** rather than done or to do, and the household's progress
  counts only the steps that have been read.
- **GST-S04** *(R06, R08)* GIVEN a `MEMBER` whose household has a connection, WHEN the guide is drawn,
  THEN steps 1, 2 and 3 read **Owner only** and offer no control, and steps 4 to 9 are theirs to do.
- **GST-S05** *(R07)* GIVEN a `VIEWER`, WHEN the Dashboard, the menu and `/getting-started` are opened,
  THEN no card, no menu entry and no step is drawn.
- **GST-S06** *(R09, R10)* GIVEN three of the eight steps that count done, WHEN the Dashboard is drawn,
  THEN the card reads **3 of 8 done**, opens the first step that is not done, and links to
  `/getting-started`; and WHEN the page is opened, THEN all nine steps are drawn with their states.
  *(corrected 2026-12-08)*
- **GST-S07** *(R09, R10)* GIVEN every one of the nine steps done, WHEN the Dashboard and the menu are
  drawn, THEN no card and no **Getting started** entry appear, and `/getting-started` says every step is
  done.
- **GST-S08** *(R11, R12, R13)* GIVEN a member who hides the guide, WHEN they reload the application,
  THEN the card is still hidden, the menu's **Getting started** entry is still there, and no account,
  transaction, bill or rule has changed; and WHEN they open `/getting-started`, THEN the guide is drawn
  again. *(corrected 2026-12-08)*
- **GST-S09** *(R14, R15)* GIVEN 6,012 transactions waiting, WHEN `/transactions/review` is opened, THEN
  one line and one press — *Show last 3 months* — offer the household window and name the rows outside it, and WHEN the press is
  taken, THEN the same queue is opened narrowed to that window and nothing else about the screen changes;
  and WHEN the step is done, THEN neither the line nor the press is drawn.
- **GST-S10** *(R14)* GIVEN 214 pairs waiting, WHEN `/accounts/review` is opened, THEN one line says a
  page can be ticked whole and answered in one press, and the presses it describes are the ones already
  there.
- **GST-S11** *(R16)* GIVEN a `MEMBER` at `/transactions/review`, WHEN the hint would name a step they
  cannot do, THEN it is not drawn; and GIVEN a `VIEWER`, THEN no hint is drawn anywhere.
- **GST-S12** *(R17, R18)* GIVEN the guide drawn on the Dashboard, WHEN the requests it makes are read,
  THEN every one of them is a request the application already makes, no route of the guide's own is
  called, and the hiding is found in the browser rather than in an answer.
- **GST-S13** *(R20)* GIVEN a household whose connections read answered with no connection, WHEN the guide
  is drawn, THEN steps 2 and 3 read **Optional**, the progress counts six steps rather than eight, and the
  guide can be finished; and GIVEN a connections read that has not answered or failed, THEN those two
  steps read **Couldn't check** instead, and the progress counts neither of them. *(added 2026-12-08)*
- **GST-S14** *(R01)* GIVEN a household with no suggested transfer and 3 suggested paid-through pairs,
  WHEN the guide is opened, THEN step 5 reads **To do** with 3 named, and WHEN the 3 are answered, THEN
  it reads **Done**. *(Added on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*
- **GST-S15** *(R01)* GIVEN a household whose one connection is a PayPal connection by file that has
  imported a file, WHEN the guide is drawn, THEN step 3 reads **Done**. *(Added on 2026-12-13 by
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`.)*

---

## 5. What this means for the code, said now rather than discovered

- **Frontend, one area of its own** (`frontend/src/features/getting-started/`). A `useGuide` hook reads
  the facts of `GST-R17` and turns them into the nine steps; `GuideSteps.ts` holds the steps themselves —
  their titles, sentences, addresses and the one fact that decides each — so the card, the page and the
  hints draw the same list rather than three copies of it.
- **Frontend, the Dashboard** (`features/dashboard/DashboardScreen.tsx`): the card is drawn above the
  three tiles, and it is the one place on that screen that knows about the guide.
- **Frontend, the shell** (`app/UserMenu.tsx`): one entry, drawn while the guide has a step not done and
  while it is not hidden. The menu's other two entries are unchanged.
- **Frontend, the three screens the hints sit on** (`accounts/AccountsReviewScreen`, the new page of
  `011`; `categories/ReviewQueueScreen.tsx`; `bills/CandidatesScreen.tsx`): each draws one line above
  its own controls. The queue's press is the queue's own narrowing, set in the address, so nothing new
  is read.
- **Frontend, the page** (`features/getting-started/GettingStartedScreen.tsx`, a route of its own outside
  the six destinations, reached from the menu): the nine steps, the progress, Hide, and the words for a
  household whose every step is done.
- **The one thing the frontend must compute** is the household window's first day (`SPD-R06`), from the
  time zone `/api/me` already answers with — the same arithmetic `yearMonth` already does.
- **Backend: nothing.** No route, no answer, no rule. If a read the guide wanted did not exist, the
  guide would say **Couldn't check** rather than a new route be added for it (`GST-R17`), and the two the
  user asked about — a connection with nothing synced, and a queue the member can narrow — are already
  answerable.
- **Tests that move:** `DashboardScreen.test.tsx` (the card is drawn above the tiles for a household
  part-way through, and not at all for one with nothing left), `UserMenu`'s own test (one more entry),
  `ReviewQueueScreen.test.tsx` (the hint and its press, and the hint's absence once the step is done),
  `AccountsReviewScreen.test.tsx` (the line, and its absence for a Viewer) and a new
  `getting-started/Guide.test.tsx` for the page and the hook.

---

## 6. How it is verified: RED, then GREEN

1. **RED.** The tests of section 5's last bullet, written from the scenarios above and run first; their
   failures recorded in `PLAN.md`. The `useGuide` test is the one that proves the nine steps are read
   from stored data and not presses (`GST-S01`, `S12`).
2. **GREEN.** The code of section 5, then `scripts/check-slice.sh` over exactly those files.
3. **The mocks, approved before any of it.** `docs/mocks/phase-14-getting-started/` is drawn, rendered
   and approved first (`.clinerules` section 7).
4. **The phase gate.** `scripts/check.sh` must print `GATE PASSED` with zero failures before this is
   done, and the scenario-coverage check counts this file's twelve scenarios once `GST` is in the run.

---

## 7. What this guide does not do, said here so it is not discovered later

- **It does not change any of the figures it talks about.** An empty dashboard keeps saying what each
  panel needs (`DSH-R21`); the guide sits above that and says what to do first.
- **It does not ask a household to categorize everything at once.** Step 6 is the household window,
  step 7 is the rest, and both are the queue's own press over rows a member ticked (`CAT-R40`) or the
  queue narrowed and answered page by page (`CAT-R38`, `CAT-R39`).
- **It does not decide what is old.** Step 4's fact is the household's oldest transaction against the
  household window: a household whose history already reaches back before it has nothing to bring in,
  and one whose bank gave it only the last 90 days (`SYN-R23`) is the one the step is for.
- **It does not report a household as finished on an unread step** (`GST-R05`).