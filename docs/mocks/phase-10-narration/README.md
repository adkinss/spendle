# Phase 10 mocks — optional AI narration

These are the screens of `specs/010-ai-insights.md` (code `LLM`), drawn before any of them is built.
Phase 10 implements all 22 of the spec's scenarios, and **approval of this folder is the gate before
any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Drawn on 2026-12-06: five pages, fifteen images, five decisions and five questions.** The five
decisions were put to the user with the plan for this phase and accepted with it; they are **D30** to
**D34** in `PLAN.md`, and the one that changes a specification — how the payload carries a bill and an
insight — is written out as `docs/amendments/010-narration-payload-text.md`, **approved with this
folder and landed in `specs/010`**. The five questions were answered as drawn, in the table below.

**Reworded on 2026-12-07** with the Dashboard's own plain words (**D46**,
`docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md`, approved). `summary.html`
and `states.html` changed their words only, and no `LLM` requirement moved:
- the head no longer says "asked for, not automatic";
- the line under a summary is "Written by example-small, 15 Nov 2026, 15:00." (`LLM-R22`); the token
  count stays in the Owner's call records (`LLM-R24`);
- the empty card says "Get a short written summary of the numbers on this page.";
- no answer: "The AI service didn't answer. Try again later." (`LLM-R09`);
- discarded: "It mentioned an amount that isn't on this page, so it wasn't shown." (`LLM-R19`), with
  the reason kept in the call record (`LLM-R20`).
The tiles drawn above the card follow the Dashboard's new words and signs.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-10-narration
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`). Every render
goes through the watcher (`scripts/watched-run.sh`), and the verdict of the one this folder now
reflects is **`p10-mocks5 exit=0`**, with fifteen `Screenshot saved to:` lines in
`/tmp/Spendle/p10-mocks5.log`.

**Two things about the captures.** The payload block on `preview.html` scrolls sideways at the phone
width rather than wrapping, because its line breaks are part of what is sent: the phone capture shows
the left of it, and the frame capture shows it whole at 1440. And `preview.html` is the one wide
dialog in the application — the body on the left, the two lists that read it on the right — so the
whole of it reads in one capture rather than below the fold.

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the panels, the banners, the pills, the notes and the states are
the ones already approved, and the logo is the same `../phase-00-foundation/logo.svg`. `narration.css`
holds only what these screens add: the Settings sub-navigation, the settings rows with their read-only
forms, the payload block with its fingerprint, the two lists that say what is sent and what is never
sent, the summary card, and the states a call can be in.

**The household is the one phases 7 and 8 drew**, read at the same clock — 15 Nov 2026, zone
America/New_York — so the payload on `preview.html` holds the dashboard's own category totals, its
three forecast figures, its five upcoming bills and the two insights `insights.html` draws. The
summary card on `summary.html` names only amounts that are in that payload, because `LLM-R19` throws
away any answer that names one of its own.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `settings.html` | Settings → Narration as an Owner sees it: off in a new install, the four settings, the `http://` rule, the preview button, the audit rows a change leaves, the call records, and the same page as a Member reads it | `LLM-R01`–`R03`, `R05`, `R07`, `R08`; `LLM-S01`, `S02`, `S05`, `S06` |
| `preview.html` | The payload preview as a dialog over that page: the exact body, the fingerprint, the instruction sent with it, what is in the body and what is never in it, and *Confirm and turn on* | `LLM-R04`, `R12`–`R16`; `LLM-S04`, `S09`–`S12` |
| `summary.html` | The summary card on the dashboard: labelled *AI-generated summary*, plain text, beside the three tiles, with the model and the time it was made; the insights it describes, unchanged; and the same card as a Viewer reads it | `LLM-R17`, `R21`–`R23`; `LLM-S13`, `S16`–`S18` |
| `states.html` | The six states a request can end in: loading, narration off, unavailable after the deadline and one retry, discarded with its reason, the daily limit reached with the time it resets, and turned on without the preview | `LLM-R01`, `R04`, `R09`, `R10`, `R19`, `R20`; `LLM-S03`, `S07`, `S15` |
| `calls.html` | The record each call leaves: time, member, model, tokens, outcome and payload fingerprint — with what a row holds and what it never holds, and the reuse that leaves no row at all | `LLM-R18`, `R20`, `R24`, `R25`; `LLM-S14`, `S19`, `S20` |

## What this folder deliberately does not draw

- **No screen for the payload itself after it is sent.** `LLM-R24` says the payload is not recorded,
  so there is nothing to show: the record holds a fingerprint, and `preview.html` is the only place
  the body is ever drawn.
- **No control that changes a figure.** `LLM-R21` makes a summary a description and nothing else, so
  every card here is text; the refusal a Viewer meets is drawn on `summary.html` and `settings.html`
  rather than as a control that would do nothing.
- **No schedule and no push.** Nothing calls a provider on its own: a summary is asked for
  (`LLM-R17`), so there is no "run now", no hour to set, and no job.
- **No form for the encryption key.** It is read from the environment and Spendle refuses to start
  without it (`SYN-R10`), exactly as the operations folder says for the bank credential.
- **No test-only surface.** The fake provider (`LLM-R27`) is a test's stand-in and is not drawn: it is
  named in `PLAN.md` section 4 and built in slice 10.1.

## The five decisions these pages are drawn from

All five were put to the user with this phase's plan on 2026-12-06 and accepted with it. They are
**D30** to **D34** in `PLAN.md`; the first is also an amendment, because it changes a requirement.

| The question | The answer, and why | What it changed |
|---|---|---|
| **A bill's name and an insight's sentence carry payee text, which the payload may not.** `LLM-R12` says to send a confirmed bill's name and an open insight's text; `LLM-R13` forbids a payee or a transaction description. A bill's name is prefilled from the merchant (`BIL-R14`) and the merchant is the normalised description (`ACC-R24`), and two rules open their sentence with that same merchant. | **Send neither.** A bill goes out as its category, its amount and its due date; an insight as its rule, its severity and its figures. | `docs/amendments/010-narration-payload-text.md` (**approved and landed in `specs/010`**), **D30**, and the body drawn on `preview.html`. |
| **Where do the four settings come from?** `.env.example` declares `LLM_BASE_URL`, `LLM_MODEL` and `LLM_DAILY_LIMIT` already; `LLM-R03` makes them settings an Owner changes. | **The environment's values are the defaults a new household starts with**, the way `DEFAULT_SYNC_HOUR` is; the stored settings are the real ones, the on/off switch lives only in the database, and these settings belong to `010` rather than widening `OPS-R35`'s five. | **D31**. The existing environment tests stand unchanged. |
| **`LLM-S07`'s 31-second answer cannot fit the suite.** A 30-second deadline plus one retry is about a minute, and `backend/pyproject.toml` stops a test at 60 seconds — a limit the rules forbid raising to fit a test. | **The client's deadline and its one retry are its own constants**, held by a unit test; the integration test that meets a deadline passes a short one and the fake answers just after it. | **D32**. The scenario's "31 seconds" is read as *just beyond the deadline*. |
| **Where does the summary card live?** `LLM-R21` says beside the figures it describes; `LLM-S07` says every other panel keeps working. | **On the dashboard**, under the three tiles, as a panel of its own with its own loading, failure and discarded states. | **D33**, and `summary.html`. |
| **How does the server know the preview was seen?** `LLM-R04` refuses to turn narration on until the Owner has seen and confirmed the payload. | **The preview answers the body with its fingerprint, and turning it on carries that fingerprint back**; the server builds the body again and refuses when it no longer matches. | **D34**, and the note under the dialog on `preview.html`. |

## What a review should look at, and in what order

1. **`preview.html`** — the payload. This is the whole of what leaves the machine, and the amendment
   is about what is in it.
2. **`settings.html`** — the four settings, the off state, the audit rows, and the Member's read-only
   page. This is the page most of the phase's decisions are on.
3. **`summary.html`** — where the card sits, what it says, and that it replaces nothing.
4. **`states.html`** — the six states, in the words the card will use.
5. **`calls.html`** — what a record holds, and the reuse that leaves no row.

## Five questions for the review

| # | The question | The answer drawn here |
|---|---|---|
| 1 | **Is Narration the right section of Settings, in the right place?** It is drawn between Connections and Categories, because those are the two things this instance talks to outside the household. | Narration sits after Connections. If you would rather it sat under Household, say so and it moves. |
| 2 | **Is the payload's shape right?** Amounts are decimal strings (`"-286.14"`), category totals carry the category's name, forecast figures carry their label, bills carry a category, an amount and a due date, and insights carry a rule, a severity and their figures. | Yes — the shape is what makes `LLM-R19`'s check exact, because every amount in an answer has to equal one of these strings. **Corrected in slice 10.3**: an insight's figures are the amounts its own sentence prints and nothing more, because `007` stores the sentence as text rather than as named figures — so the two insights read `"figures": ["15.99", "18.00", "2.01"]` and `["90.00", "30.00"]`, with no label and no minus (`INS-R03` prints a figure as what was spent). The body on `preview.html` is the real one, generated by `the_payload` itself. |
| 3 | **Are the call records a panel or a page?** They are drawn as a panel of Settings → Narration, and `calls.html` is that panel at full size. | A panel, because `LLM-R20` only asks that a discard be *visible to the Owner*, and a screen of its own would be a second place to look. |
| 4 | **Is *Ask for a new summary* the right control, and is the dashboard the right place for it?** A summary is asked for rather than pushed (`LLM-R17`), so the card carries one button. | Yes, on the card. It could equally live on Insights; the dashboard is where the figures it describes are. |
| 5 | **Does a Viewer's card need anything an Owner's does not?** A Viewer asks for a summary of their own figures and reads it; nothing on the screen can change a figure. | No — the same card, and the same button. `summary.html` draws both side by side. |

**This folder is approved, and the screens are built from it.** The approval of 2026-12-06 answered
the five questions above as drawn, and every page of the folder is now a screen: `settings.html` is
`/settings/narration`, `preview.html` is the dialog that page opens, and `summary.html` and
`states.html` are the card the dashboard draws under its three tiles (`D33`). The two places the built
screens differ from these pages are named here rather than left to be found, and neither is a change
to what a page shows:

- **The switch on `settings.html` is drawn as its state in words, with the two acts as buttons.** A
  switch that opened the preview dialog instead of saving would be a control that does not do what it
  looks like it does (`LLM-R04` makes the preview the way in), and turning narration off is an
  ordinary change of a setting (`LLM-R02`) rather than the same control's other end.
- **The *Recent calls* panel carries the whole row** — the six columns of `calls.html` — rather than
  the three columns `settings.html` summarises it into with a link to the full sheet. That follows this
  folder's own answer to question 3: the records are a panel and not a screen, so there is no second
  page for a link to point at, and `LLM-S19` reads all six facts.

Where a page and a spec differ, the spec wins and the page is corrected; these two are pages differing
from each other, and the built screen is the one that was reviewed with the phase's slice 10.6.

## What the plain-words pass changed

**Every sentence on these pages was reworded, and no state and no act moved** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, section 5.14, with sections 1, 2 and 6). The
rail item, the page's headings and the card's name are **AI summaries**; the settings read **AI
summaries · Service address · Model · Key · Summaries a day**; **Review and turn on…** replaces both
*Preview the payload…* and *Show the payload…*; the records panel is **Recent requests** with a
**Fingerprint** column; the preview's caption is **What is sent**, with the address and the
fingerprint beside it and no sentence around them; and the states are drawn in section 5.14's own
words — **AI summaries are off** and "An Owner turns them on in Settings → AI summaries.", **See what
would be sent first.** with "If your figures change, the new body is shown before anything is turned
on.", "20 of 20 summaries made today" with "The limit resets at midnight, 16 Nov 2026, 00:00.", and
the discarded and unavailable sentences, which already read plainly and are kept.

Two lists were removed rather than reworded, as the sheet asks. The call record's *What a row holds*
and *What a row never holds* panels are now the one line "A row keeps the time, who asked, the model,
the token counts, the result and a fingerprint. It never keeps what was sent, the summary, your key,
or any name."; and the settings page's closing note, and its *Call records is the full sheet* link,
are gone, because the panel under the settings carries the whole record.

**One defect is repaired rather than reworded.** The insights panel on `summary.html` carried a
backticked reference to a spec file in its own visible text — a contradiction of section 7's first
test, and one the pass of 2026-12-06 missed. That sentence now reads plainly ("Spendle's own insights,
exactly as they are…"), the table's two columns are **Insight** and **What it's based on**, and no
spec number is on any page of this folder.

**Four readings taken where the sheet was a list of labels rather than a sentence**, so the review can
overrule any of them:

- the eight settings pages that draw this rail are not in this folder, so the rail item is renamed
  only here — `Narration` is the one rail item no other phase draws;
- a setting's coarse name and its field label both map to the same new word in section 5.14, so the
  first row reads **AI summaries** twice, once as the setting and once beside the switch;
- `calls.html` is the panel drawn at full size, so its own heading becomes **Recent requests** to
  match the panel it is;
- the daily-limit card keeps the label **The daily limit is reached** and carries the approved words
  in the banner beneath it, rather than using a count as a heading.

The words **the provider** became **the AI service** wherever a member reads them, and `the API key`
became **the key** (section 2 puts the API away). The one panel that describes this phase's own tests
still says "a local fake provider", because section 6 leaves what only an operator reads alone.

**Redrawn and re-rendered on 2026-12-09.** The render is **`render-phase10 exit=0`** under
`scripts/watched-run.sh`, with fifteen `Screenshot saved to:` lines in
`/tmp/Spendle/render-phase10.log`. No spec, no backend source and no frontend source is touched by
this pass.

**First drawn, then built: slice 15.3 of **D56**, 2026-12-09.** The settings page's token cell reads
section 5.14's own string — **1,284 · 1,000 in · 284 out** — where the redraw left a bare total, and the
sub-navigation's last two items are **Your profile** and **Activity log**, which the redraw left as
their old names. `calls.html`'s four token cells carry the same string. The folder was re-rendered
afterwards (`mocks-render exit=0`, forty seconds, both this folder and `phase-01-identity`), so the
drawing and the built screen are read as one; where the two differ, section 5.14 wins.

