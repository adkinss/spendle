# Phase 14 mocks — Getting started

This folder is the **design of a new user-facing behavior**, the guide a household follows when its
data is still thin. It is the drawing of `specs/012-getting-started.md` (code `GST`), and **approval of
this folder is the gate before any frontend code changes** (`.clinerules` section 7).

**Approved by the user on 2026-12-08, and its step 4 stays optional.** Step 4 is marked *Optional*, is
not counted in the *n of 8 done* the card and the page show, and never keeps the guide from being
finished (`GST-R20`), which the user confirmed in the same breath. Its wording pass of the same day is
recorded at the foot of this file, and the guide was built from it that day; **the folder was then
corrected and rendered again**, in the four places where the specification won and a drawing had not
followed — the corrections are listed under *What has to move in the code*.

The nine steps are the household's own journey, not a wizard: each one is opened by a screen the
household already has, and each one is done when the household's own data says so. No step is a press.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-14-getting-started
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). The tokens, the font,
the header, the panels, the banners, the pills and the buttons are `../phase-00-foundation/`, linked
rather than copied. `guide.css` holds only what these pages add: the guide's card and steps, the
progress bar, the one-line hint and the small tables.

**One situation per sheet, so that every situation fits a capture.** The situations were one sheet until
2026-12-08, when five of them ran to about 1,500px and no 1440x900 capture could hold them: the capture
showed the first and part of the second, and the rest were read only by opening the page. Every situation
now has a sheet of its own — `state-unchecked.html`, `state-member.html`, `state-done.html`,
`state-viewer.html` and `state-new.html` — and each one is inside its 1440x900 capture with room to
spare, which the `*.phone.png` captures are not: those show the top of a sheet, because the narrow
capture is the responsive check, not a completeness check.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `getting-started.html` | The guide page at `/getting-started`, dark: the nine steps, the progress, the next step opened, each step's title, state and sentence, and every step's own button — a done one included | `GST-R01`, `R03`, `R04`, `R09`, `R10`; `GST-S01`, `S02`, `S06` |
| `getting-started-light.html` | The same page with the light theme and nothing else | `SPD-R35` |
| `dashboard.html` | The Dashboard with the Getting started card above the month's figures: progress as a figure and a bar, the first step that is not done opened with its own sentence, its own **Hide guide**, and the three tiles | `GST-R09`, `R12`; `GST-S06` |
| `hints.html` | The three one-line hints: *Tip: select the whole page, then press Link* with **Select all**; *Tip: start with the last 3 months (1,240). That's what the Forecast uses. 4,772 more are older.* with **Show last 3 months**; and *Tip: confirm your real bills so the Forecast can plan for them.* | `GST-R14`, `R15`, `R16`; `GST-S09`, `S10` |
| `state-unchecked.html` | A step whose read failed: **Couldn't check**, *We couldn't check 1 step. It isn't counted either way.*, and **Try again** rather than an address | `GST-R05`; `GST-S03` |
| `state-member.html` | A Member reading the guide: steps 1, 2 and 3 say **Owner only** with *Ask your household's Owner to do this* and no button, and step 5 is theirs to do and keeps its button | `GST-R06`, `R08`; `GST-S04` |
| `state-done.html` | Everything done: the page's card with no next step, a line saying the Dashboard draws neither the card nor the menu entry, and the words that say the household is set up | `GST-R09`, `R11`; `GST-S07` |
| `state-viewer.html` | A Viewer: nothing is drawn, and the page says why in one line | `GST-R07`; `GST-S05` |
| `state-new.html` | A brand-new household: **0 of 8 done**, step 1 opened with its sentence and the three ways to bring money in | `GST-R01`, `R09`; `GST-S01`, `S08` |

Supporting file: `guide.css` (the header and the menu, the card, the steps, the hint and the small
tables — every value a token of `../phase-00-foundation/tokens.css`).

## The guide's amber — approved and built (2026-12-08)

The member asked for the guide's boxes to stand out from the rest of the page and to be amber rather
than blue. `guide-options.html` (rendered to `guide-options.png`) put the choice of treatment, in
both themes, and **the member approved option A on 2026-12-08**; it is now what every page here
draws.

- **Option A, the one chosen** — a lightly warmed ground with an amber border and a 4px amber edge,
  and a bulb on the hint. `--guide` is `#fbbf24` dark and `#92400e` light; `--guide-soft` is
  `#3a2c10` dark and `#fffbeb` light. Both tokens are in `../phase-00-foundation/tokens.css` and in
  `frontend/src/app/tokens.css`, held in step by `backend/tests/unit/test_tokens.py`.
- **Not chosen** — *Today* (the neutral panel) and *B — amber note* (a light amber fill in both
  themes). They stay in `guide-options.png` only, as the record of what was weighed.

The card's own button and a hint's action stay the app's primary **blue** button, so "blue is the
thing you press" still holds; the amber is the guide's identity, and the 4px edge carries it as a
shape as well as a colour (`SPD-R34`). Nothing here answers to a new requirement: it is `GST-R09`,
`GST-R12` and `GST-R14` drawn in amber, so the spec does not change — only the tokens and the
classes that draw them.

**Two drawings were put right with it**, because they had fallen behind the built screens: the action
beside a hint is the app's own primary **button** (the app draws `Button`, not a text link), and the
bills' hint carries **no** action, because the list it is about is right below it (`GST-R14`). The
built hint's border was also solid where this folder had it dashed; the amber keeps it solid, so the
two now agree.

## Decisions to approve, all reversible

1. **The guide is nine steps in this order, and step 4 is the only optional one.** They are the
   household's own journey from an empty dashboard to a useful one, and each one is cheaper to do after
   the one above it. Step 4 — bringing in older history — cannot be judged from data alone, so it is
   marked **Optional** and is not counted in the *n of 8 done* the card and the page show (`GST-R20`).
   The alternative — a tiny wizard — would hide the work behind three presses and then say the
   Dashboard is still empty.
2. **A step is done because the household's data says so, never because a member pressed a checkbox.**
   A guide that could be ticked by hand would say a household had done work it had not done (`SPD-R21`).
3. **The card sits above the Dashboard, the page at `/getting-started`, the badge in the menu.** The
   card and the menu entry are drawn while at least one step is not done; the page is the whole guide
   and is always reachable from the menu.
4. **A step the member reading cannot do says so: "Your household's Owner does this", and offers no
   control.** Steps 1, 2 and 3 are the Owner's; steps 4 to 9 are any Member's.
5. **A Viewer is shown nothing.** Every step is a write, so a Viewer's Dashboard is the household's
   without the guide above it (`GST-R07`).
6. **The hiding is remembered in the browser, as the theme is** (`SPD-R35`). A household that does not
   want the guide is not asked again on that browser.
7. **The hints are one line each, on the screens the steps open, and they are not drawn once their
   step is done.** The queue's press is its own narrowing, set in the address, so the hint calls
   nothing new.
8. **No backend.** The guide reads facts the API already answers: the accounts and their last sync,
   the connection's reported accounts, the pairs, the queue's count, the bills and the rules. The one
   thing the frontend computes is the household window's first day, from the time zone `/api/me`
   already answers with (`GST-R17`, `R18`).

## What has to move in the code, said here as well as in the spec

- **New:** `frontend/src/features/getting-started/` — `GuideSteps.ts` (the nine steps), `theWindow.ts`
  (the household window's first day), `useGuide.ts` (the facts that decide them), `hiding.ts` (the
  browser-held hiding), `hints.ts` (the three lines), `GuideCard.tsx` (the card, drawn on the Dashboard
  and at the head of the page), `GettingStartedScreen.tsx` (the page) and `routes.tsx`. Styled with the
  application's own Tailwind tokens, so it has no CSS file of its own. A route at `/getting-started`
  outside the six destinations, reached from the menu.
- **Changed:** `features/dashboard/DashboardScreen.tsx` (the card above the three tiles),
  `app/UserMenu.tsx` (one more entry), and the three screens the hints sit on.
- **Tests that move:** `DashboardScreen.test.tsx`, `UserMenu.test.tsx`, `ReviewQueueScreen.test.tsx`,
  `AccountsReviewScreen.test.tsx`, and a new `Guide.test.tsx` for the page and the hook.

  **Built on 2026-12-08**: the member's menu has no test file of its own — it is tested in
  `app/AppShell.test.tsx`, where the menu is drawn — so that is where its four new tests went. The other
  four files were extended as this list says, `CandidatesScreen.test.tsx` gained the bills' line
  (`GST-R14`) as well, and `backend/tests/unit/test_scripts.py`'s scenario pins moved with the amendment.
  `PLAN.md`'s **D51** note names every file and every correction.

  **Four corrections were made to this folder on 2026-12-08**, each a place where the specification won
  and the drawing had not followed, and every page was rendered again with them: the queue's line now
  names the rows *outside* the window, *4,772 more are older* (`GST-R14`); the Dashboard's card draws
  the step's own sentence rather than a paraphrase of it (`GST-R09`); the card carries its own *Hide
  guide* (`GST-R12`); and every step a member may do carries its button, a done one included
  (`GST-R10`) — which meant removing `guide.css`'s `.step--done .step__go { display: none }` and drawing
  steps 1 to 3's own links. The situations sheet — then called `states.html`, since split into one sheet
  per situation below — was corrected with them: a done step and a brand-new
  household's step 1 each carry their button, the all-done situation draws the page's card with no next
  step, and the sheet's own malformed markup — a missing `</section>` and a stray one after `</html>` —
  was fixed. **The situations were then split into one sheet each** — `state-unchecked.html`,
  `state-member.html`, `state-done.html`, `state-viewer.html` and `state-new.html`, replacing
  `states.html` — so that every situation is inside a 1440x900 capture. No wording changed; these were
  the four places a drawing had fallen behind the words.
- **Not touched:** the backend (no route, no answer, no rule), and every screen the steps open.

## The order of the work

1. This folder is drawn, rendered and approved.
2. `specs/012-getting-started.md` takes its final shape and its scenarios are written as failing tests.
3. Implementation begins only when the user says so, slice by slice, from a failing test.

## The wording pass of 2026-12-08

The member asked for the on-screen words to read as ordinary speech: short, plain, and free of the
words an engineer would reach for. Every page here was reviewed line by line. The guide's own words
are now these, and the spec carries them as `GST-R03`'s rule rather than as loose taste.

**The nine steps, in one line each:**

| # | Step | Under it | Button |
|---|---|---|---|
| 1 | Add your accounts | Connect your bank, import a file, or add an account by hand. | Connect a bank |
| 2 | Choose accounts to track | Pick the bank accounts you want Spendle to follow. | Choose accounts |
| 3 | Run your first sync | Bring in your transactions. After that, Spendle syncs every morning. | Go to Connections |
| 4 | Import older history *(optional)* | Your bank sent the last 90 days. Import a file if you want the Forecast to look further back. | Import a file |
| 5 | Link the pairs between your accounts | Paying a card or moving money to savings isn't spending. 214 pairs to review. | Review transfers |
| 6 | Categorize the last 3 months | Start here. The Forecast and Insights use these months. 1,240 to go. | Start categorizing |
| 7 | Categorize the rest | 6,012 left. Select many at once, or filter to find similar ones. | Open the list |
| 8 | Confirm your bills | Spendle found payments that repeat. Confirm the real ones so the Forecast can plan for them. | Review bills |
| 9 | Add rules | Tell Spendle how to sort new transactions, like \"Whole Foods → Groceries\". | Add a rule |

**Every step now has its own button.** The spec asks each step to open the screen it is done on; before
this pass the steps described the work and offered no way to start it. *Corrected 2026-12-08:* the
drawings still left the three done steps without theirs, and now draw every step's button, a done one
included (`GST-R10`).

**Step 5's title moved on 2026-12-13, because the specification did.** `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`
restated `GST-R01` step 5: it is done when no suggested pair **of either kind** is left to answer, and
its words become **Link the pairs between your accounts**. The four pages that draw the step —
`getting-started.html`, `getting-started-light.html`, `state-member.html` and `state-unchecked.html` —
were corrected and re-rendered, and this table with them. The button under it keeps **Review transfers**,
which is the words of the page it opens (`NAV-R07` keeps that page's title).

**The states read as a member's words, not a system's:** *Waiting* is **To do**, *Not read yet* is
**Couldn't check**, and *Your Owner's step* is **Owner only** with *Ask your household's Owner to do
this* under it. A failed check says *We couldn't check 1 step. It isn't counted either way.*

**The hints are one line each, and two of them say what to do first.** The transfers screen says *Tip:
select the whole page, then press Link* with **Select all** beside it; the queue says *Tip: start with
the last 3 months (1,240). That's what the Forecast uses. 4,772 more are older.* with **Show last 3
months** — the older figure added on 2026-12-08, because `GST-R14` asks the line to name what the window
leaves behind; and the bills' hint keeps no button, because the list it is about is right below it. The
invented page subtitles and the *Waiting — 6,012* heading are gone.

**The Dashboard's card is one card, not two.** It reads *3 of 8 done*, one next step, and **Review
transfers** — because two cards said the same thing twice. The month is December 2026, which is when
these captures were drawn, and *Spend* is drawn without its minus, which is what `SPD-R08` asks of
money out under a heading that already says so. *Corrected 2026-12-08, in the two places the
specification won:* the card carries its own **Hide guide** (`GST-R12`, which the page has drawn since
the wording pass), and its next line is **the step's own sentence** — *Paying a card or moving money to
savings isn't spending. 214 pairs to review.* — rather than the paraphrase *link the transfers between
your accounts* (`GST-R09`).

**A fifth situation joined the states sheet.** `state-new.html` draws a brand-new household: *0 of 8
done*, step 1 open, and the three ways to bring money in side by side. The page that used to claim that
situation — a guide saying the first sync had not run while the Dashboard showed figures — is now drawn
in the member's real one, with the transfers waiting to be linked.
