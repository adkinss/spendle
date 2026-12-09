# Phase 7 mocks — insights

These are the screens of `specs/007-insights.md` (code `INS`), drawn before any of them is built.
Phase 7 implements all 34 of the spec's scenarios, and **approval of this folder is the gate before
any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Approved on 2026-12-03.** Every page, figure and decision below was approved on that date, including
`insights.phone.png` once its filter chips wrapped and stayed inside the panel. The folder is
therefore the UI's reference: `frontend/` may be written from these pages and a UI test may name a
screen (`.clinerules` section 7). Where a page and a spec differ, the spec wins and the page is
corrected.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-07-insights
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

**The capture is the first 1440x900 of a page, and that shaped this folder.** The Insights list is six
cards and it reads whole in one capture; the evidence behind one finding is a page of its own, because
the fields of an insight and the rows it rests on do not fit in one; and the two states of
`states.html` and the two panels of `viewer.html` are paired side by side for the same reason. The
phone captures scroll in the way a reader would.

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the panels, the tiles, the banners, the pills, the skeletons and
the money table are the ones already approved, and the logo is the same
`../phase-00-foundation/logo.svg`. `insights.css` holds only what these screens add: a card per
insight with its severity mark, the four-way state filter, the table of what each rule raised and
withheld, the panel a silent rule is drawn in, the fields of one insight, the evidence tables, and the
states a read can be in. The state pills, the scrolling table and the two-members panel are repeated
from `../phase-05-bills/bills.css` and `../phase-06-forecast/forecast.css` rather than imported,
because a mock folder is read and rendered on its own; in the application they are components declared
once under `frontend/src/components/ui/`.

**The household is the one phases 5 and 6 drew**, read at a later clock, so every figure here can be
traced back to a page already approved. The clock is **Wednesday 16 December 2026, 08:00**, in the
zone `America/New_York`; the last successful sync is **16 December 2026, 06:00**, two hours before the
read. The engine runs after each sync (00:00, 06:00, 12:00, 18:00) and once a day at 06:05, and it
reads only — it changes no transaction, bill, category or balance (`INS-R09`, `INS-R14`).

The members are **Sam Rivera (Owner)** and **Robin Ellis (Viewer)**. Six rules fired, one finding
each, and every figure is derived from the evidence beside it:

| Rule | What it found | Severity this folder draws | Estimate | Sam&rsquo;s state |
|---|---|---|---|---|
| `CATEGORY_ABOVE_USUAL` | Shopping: $400.00 in December&rsquo;s first 16 days against a $300.00 three-month baseline (September $320.00, October $280.00, November $300.00, each read the 1st to the 16th) | Alert | $100.00 a month | Open |
| `BILL_EARLIER_OR_EXTRA` | BROADBAND paid twice inside one window: $64.50 on 19 November, $64.50 again on 23 November | Alert | $64.50, one payment | Dismissed 5 December, with his reason |
| `DUPLICATE_SUBSCRIPTION` | NETFLIX $18.00 and DISNEY PLUS $13.99 a month, one category, 22.3 per cent apart | Warning (named by `INS-R16`) | $13.99 a month, the smaller | Open |
| `NEW_REPEATING_CHARGE` | CLEANPRO: four rows of $95.00, monthly on the 31st, nobody has answered it | Warning | $95.00 a month | Snoozed 2 December for 30 days, to 1 January 2027 |
| `PRICE_INCREASED` | NETFLIX rose from $15.99 to $18.00, recorded on 5 November and accepted on 30 November | Warning | $2.01 a month | Open |
| `BANK_FEES` | Fees &amp; charges: $90.00 over the 90 days to 16 December | Info (named by `INS-R20`) | $30.00 a month | Open |

Sam&rsquo;s four open findings are a **$146.00** monthly estimate, with two hidden from him and the
count said; all six come to $241.00 a month plus the one-off $64.50. Robin also sees a seventh,
`PRICE_INCREASED` on THERAPY &mdash; $170.00 to $180.00 on **his own private account** &mdash; which
is absent from Sam&rsquo;s answer and never hinted at; his six open findings are **$301.51** a month.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `insights.html` | The list: the four-way state filter (Open 4, Dismissed 1, Snoozed 1, All 6) with the totals beside it, the six cards in severity order &mdash; each with its severity word, glyph and border, its rule, the sentence, its facts and its monthly estimate &mdash; the paging order, and each rule&rsquo;s raised/withheld counts | `INS-R01`, `R02`, `R04`, `R09`, `R25`, `R26`, `R27`, `R28`, `R29`, `R30`, `R31`; `INS-S01`, `S04`, `S29`, `S30`, `S31`, `S32`, `S34` |
| `rules.html` | One card per rule, in rule order: the bar the rule has to clear, what it found with its confidence measure beside it, its estimate and its own counts &mdash; and what it withheld, named | `INS-R02`, `R04`, `R05`, `R06`, `R10`, `R15`&ndash;`R20`, `R28`; `INS-S02`, `S05`, `S06`, `S15`&ndash;`S24` |
| `insight.html` | One finding taken apart: its rule, severity, confidence, when it was raised, its id and deduplication key, the sync behind its data (`INS-R01`, `R05`, `R07`, `R11`, `R30`), the estimate drawn as the subtraction it is, and the two acts with what brings each back | `INS-R01`, `R03`, `R04`, `R07`, `R11`, `R23`, `R24`, `R25`, `R30`; `INS-S01`, `S25`, `S26`, `S27`, `S33` |
| `evidence.html` | The rows behind that finding: December&rsquo;s three Shopping transactions with their ids and their sum, the three complete months read the 1st to the 16th with their average, and the working | `INS-R02`, `R03`, `R04`, `R14`, `R17`, `R29`; `INS-S02`, `S03`, `S14`, `S18` |
| `dismissed.html` | The two hidden from Sam, each with the act, the member, the time and the reason; and one state each side by side, showing that a snooze hides an insight from one member only | `INS-R22`, `R23`, `R24`, `R25`, `R26`; `INS-S25`, `S26`, `S27`, `S29` |
| `states.html` | The four states a read can be in: loading, "no insights" with every rule having run, a rule that failed and is recorded, and an insight withdrawn with the withdrawal recorded | `INS-R06`, `R10`, `R12`, `R17`; `INS-S02`, `S10`, `S12` |
| `viewer.html` | Who reads what: two members&rsquo; lists side by side with the private-account finding in one and not the other, what a Viewer may do and what is refused by role, and the guarantees behind the list | `INS-R02`, `R08`, `R09`, `R13`, `R14`, `R22`, `R25`, `R30`, `R31`; `INS-S13`, `S28`, `S34` |

**The rest of the spec is tested, not drawn**, and that is deliberate: `INS-S07`&rsquo;s third run
raising no third row, `S08`&rsquo;s two identical sets, `S11`&rsquo;s identity kept while the figures
move, `S16`&rsquo;s estimate from the pair and `S17`&rsquo;s pair in another category, `S19`&rsquo;s
two thresholds, `S21` and `S22`&rsquo;s candidate answered or not, `S23`&rsquo;s 9000 over 90 days,
`S24`&rsquo;s excluded rows, and `S27`&rsquo;s snooze expiring are facts about a row, an answer or a
database, and no pixel shows them. Each is named by a test, and the coverage check requires it.
`INS-S07`&rsquo;s deduplication and `S11`&rsquo;s amended evidence are shown as facts, though: the key
and the id are on `insight.html`, and `rules.html` shows the `PRICE_INCREASED` finding raised on 5
November and updated on 30 November without becoming a second insight.

## Decisions to approve, all reversible

1. **The Insights destination is one list with a four-way state filter, and no sub-navigation.**
   Bills carries four panels and so carries a sub-navigation; the four insight states are one list
   seen four ways (`INS-R28`), so a "Dismissed" destination would be a second copy of the same table.
2. **A card carries its severity as a word, a glyph and a border shape** &mdash; alert filled, warning
   dashed, info dotted &mdash; as the six bill-date states do. Alert and warning share the sheet's one
   alert colour and are still told apart, and nothing is carried by colour alone (`INS-R31`).
3. **Confidence is a word &mdash; High, Medium or Low &mdash; with the measure it came from printed
   beside it.** `INS-R05` defines that measure per rule (occurrences seen, distance moved, months
   averaged), so a bare number would not be comparable between rules.
4. **The savings total follows the state being looked at and is labelled a month's estimate**, with the
   hidden count and its two reasons said beside it (`INS-R26`, `INS-R29`).
5. **What each rule raised and withheld is reported twice**: as a counts line under the list, and as
   each rule's own counts on its card on `rules.html`, where the withheld things are named rather than
   summed.
6. **A rule's own threshold is drawn on its card**, because a finding without the bar it cleared is a
   finding a member cannot weigh (`INS-R15` to `INS-R20`).
7. **The evidence behind a finding is a page of its own**, reached from the sentence it supports. The
   fields of an insight and the two tables of rows behind it do not fit one capture, and a second panel
   below the fold is a panel the review never sees.
8. **An estimate is drawn as the subtraction it is**, in whole minor units, with its two figures named
   by the tables above it (`INS-R04`).
9. **A hidden insight is drawn in full** &mdash; severity, sentence, estimate, the act, the member, the
   time and the reason &mdash; because a count is not an answer to "what did I hide".
10. **The list names each rule** (`CATEGORY_ABOVE_USUAL` and the rest) as an identifier in monospace.
    These are the spec's own names, and they are what a member quotes when asking why one fired.
11. **A rule that failed is drawn as a banner and written against the rule**, and never as a nought in
    its counts, so its silence cannot be read as having nothing to say (`INS-R10`).
12. **A withdrawn insight is drawn apart from a dismissal**, with the time of the withdrawal kept and
    the row not deleted (`INS-R12`).
13. **Severity is proposed for the four rules the spec leaves silent on it** (R15, R17, R18, R19 name
    none): a price rise, a duplicate pair and an unconfirmed repeating charge are warnings; spending
    above the household's own usual and a bill paid twice are alerts; fees are info, as `INS-R20`
    requires. Question 1 asks you to confirm or amend.
14. **Nothing brings a dismissed or snoozed insight back early.** `INS-R23` and `INS-R24` name changed
    evidence and an expiring window and no act, so no screen invents one (question 5).
15. **The clock, the last sync and the engine's runs are drawn on the page** (`INS-R09`, `INS-R30`), so
    a finding is never read as more current than the data behind it.

## What the first render changed

Four faults, all caught by looking at the PNG rather than by reading the source &mdash; the reason this
folder is rendered before it is approved:

- **The list overflowed by two cards.** The fourth card was cut in half and the fifth and sixth were
  below the fold entirely, so two thirds of the findings, including the only info-severity one, were
  invisible. The cards are now as tall as their sentence and one line of facts, with the acts at the end
  of that line; the note under the filter row became the totals' own wording; and the counts line was
  shortened. All six cards read in one capture.
- **`insight.html`'s fields table was clipped and drew a horizontal scrollbar.** The value column holds
  prose but the table had inherited `white-space: nowrap`, so an insight's own explanation was cut
  mid-line. The cells wrap now, two fields to a row.
- **`insight.html`'s two panels could not both fit**, so the evidence moved to `evidence.html` &mdash;
  which also gives the arithmetic a page where it reads beside the tables it comes from.
- **`dismissed.html`, `states.html` and `viewer.html` each overflowed by a row or two.** The loading
  skeletons are shorter, two three-row tables became two rows, a caption and three notes are one line
  each, and the two-member panel's rows are tighter. Nothing was dropped from any page.

## What the review found

One fault, and it needed a phone width to see it, which is why the render alone had not caught it:

- **`insights.phone.png` showed the four state chips running off the panel** &mdash; `Snoozed 1`
  clipped at the panel's edge and `All 6` outside it altogether &mdash; because the row of choices
  could not wrap and the label sat beside it. The chips wrap now, and at a phone width the filter row
  is a column of its own rows: the label, then the state chips over two lines, then the rule filter,
  then the three totals. **The wide captures are unchanged, byte for byte**, which is how the fix is
  shown to be a phone fix and nothing else. **The fix was reviewed and the folder approved on
  2026-12-03.**

## The second pass: plain words and a card that can be read (approved 2026-12-07)

`docs/amendments/007-insights-plain-words-and-a-readable-card.md` (**D47**), **approved by the user on
2026-12-07 ("Approved — apply the specs, then the tests and code")**. `insights.html`, `dismissed.html`
and `states.html` were redrawn with it, and `insight.html`, `rules.html` and `evidence.html` took the
new plain type names and finding sentences. The amendment carries the words and the reasons; in short:

- each card draws its facts as **labelled rows** — Could save · How sure · Based on · Found — instead
  of one line of small print (`INS-R33`);
- each type is named in **plain words** ("Spending more than usual", "Price went up") and never by its
  identifier (`INS-R32`);
- the three acts are **icon buttons** — a magnifier *Review*, a clock *Snooze for 30 days*, a cross
  *Dismiss* — each carrying its words as its hover text and its accessible name (`SPD-R37`);
- the last sync is said **once under the title** (`INS-R30`), and the two count totals become one
  **Could save**;
- the foot becomes a **By type** table of each type's counts, and the "Showing…" line is one short
  sentence.

**The capture now shows fewer cards.** The change the member asked for — a fact per line rather than
five on one — makes a card taller, so the list reads in about three cards per 1440x900 capture where it
used to read in six. That is the cost of the readability, and the member asked for it ("space is less
of an issue here").


- **No budget, no target and no "over budget" state.** Version 1 has no budgets (`000` section 5);
  `CATEGORY_ABOVE_USUAL` is measured against the household's own history instead (`INS-R17`).
- **No advice and no wording on what to do.** `007` section 1 puts cancelling, contacting a provider and
  advice about investments out of scope; a card says what was found and what it rests on, and stops.
- **No narration and no prose from a model.** That is `010`, and every sentence here is drawn from the
  rule's own figures (`INS-R03`).
- **No notification, email or push about an insight**, and nothing that leaves the application.
- **No history of withdrawn insights on a screen.** The withdrawal is recorded (`INS-R12`) and no page
  shows it; `states.html` draws one as an example. Question 7 asks whether a member should be able to
  read that record.
- **No dashboard, forecast or narration panel.** Phases 6, 8 and 10 own those; the dashboard's own
  insights card is `008`'s.
- **No "mark all as read", no bulk dismiss and no per-rule silencer.** No requirement names one, and a
  dismiss is a member's judgement about one finding rather than a rule to quiet (`INS-R25`).
- **No number on the rail or in the navigation.** `005` and `006` carry none, and `007` names none; a
  badge would be a figure with no requirement behind it.

## Open questions this folder puts to you

1. **Four of the six rules are given no severity by the spec** &mdash; `INS-R01` requires one and only
   `INS-R16` and `INS-R20` name one. This folder proposes alert for `CATEGORY_ABOVE_USUAL` and
   `BILL_EARLIER_OR_EXTRA`, warning for `PRICE_INCREASED` and `NEW_REPEATING_CHARGE`, and info for
   `BANK_FEES` (decision 13). If you want those fixed, the spec needs four amendments; otherwise the
   build follows this folder.
2. **What measure does each rule's confidence come from, for the rules `INS-R05`'s list does not
   cover?** It names occurrences seen, distance moved and months averaged, which cover
   `PRICE_INCREASED` and `CATEGORY_ABOVE_USUAL`; `DUPLICATE_SUBSCRIPTION`, `BILL_EARLIER_OR_EXTRA`,
   `NEW_REPEATING_CHARGE` and `BANK_FEES` need one each. The words this folder draws (High, Medium) are
   its own reading of those measures &mdash; if confidence should be a number instead, that changes the
   card.
3. **`INS-R04` says an estimate is a whole number of minor units *per month*, and `INS-R18` says the
   estimate of a double payment is *the second payment*.** This folder draws the one-off as a
   one-payment estimate and keeps it out of the monthly total. Which wins, and does `INS-R29`'s total
   include a one-off at all? It does not change a single figure on `insights.html`, because the
   one-off is the one Sam has dismissed &mdash; which is luck rather than design.
4. **`INS-R16` says the two amounts are "within 25 per cent of each other" and does not say of which.**
   NETFLIX at $18.00 and DISNEY PLUS at $13.99 are 22.3 per cent apart against the larger and 28.7 per
   cent against the smaller, so the pair is a duplicate under one reading and not under the other. This
   folder draws it as a duplicate (the larger is the base); the build needs the answer, and a test will
   pin whichever it is.
5. **Nothing brings a dismissed or snoozed insight back early.** `INS-R23` and `INS-R24` name changed
   evidence and an expiring window, and no act. A member who dismissed the wrong finding has no way
   back until its evidence moves &mdash; phase 5's un-skip gap again, and it needs a requirement if you
   want the act.
6. **`INS-R27`'s "newest first among equals" has no tiebreak.** Two findings raised by the same run
   share an instant, and this household's clock avoids it only by accident (the confirmation that made
   the duplicate pair came three hours after the run that raised the repeating charge). The build needs
   a stable second key &mdash; the id, or the deduplication key &mdash; and it needs to be in the spec
   for the order to be reproducible (`SPD-R36`).
7. **Should a member be able to read what was withdrawn?** `INS-R12` records the withdrawal and no
   screen shows it. If the record is worth keeping, it is worth reading somewhere; if it is not, the
   requirement is doing work for nothing.
8. **The four questions still open from phase 5 and the five from phase 6**
   (`docs/mocks/phase-05-bills/README.md`, `docs/mocks/phase-06-forecast/README.md`) are unchanged by
   this folder.

## What the plain-words pass changed

**Every sentence on these pages was reworded, and no button changes money** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, section 4, parts 4 to 6). A *finding* is an
**insight**; each threshold is drawn as the sentence a member can act on — "when a bill's price goes
up", "when two subscriptions in one category are within 25% of each other" — rather than as a
description of a rule; the counters read **1 open · 0 hidden**, the quiet pill is **Nothing found**, and
the count line keeps the list's own words.

**Finished on 2026-12-09, in slice 15.2.** The three page fragments the first redraw left are corrected
and the folder is rendered again: `insight.html`'s approved sentence ends at its **See what it's based
on** link rather than after a full stop, and `evidence.html` lost both the *"(the finding itself)"*
fragment under its title and the second half of its note, so its note is the one line the sheet names —
*Every row opens the transaction it names.* Nothing else on these seven pages moved: the thresholds,
the counters, the two tables of `evidence.html` and the acts of `insight.html` were already the words
the sheet draws, and the built screens in `frontend/src/features/insights/` are drawn from these pages.

