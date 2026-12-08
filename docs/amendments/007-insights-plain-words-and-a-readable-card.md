# 007 — the Insights list in plain words, and a card that can be read

**Status: approved by the user on 2026-12-07 ("Approved — apply the specs, then the tests and code"),
and applied to `specs/007-insights.md` in the same change.** It amends `INS-R04`, `INS-R11` and
`INS-R30`, and adds `INS-R32` and `INS-R33`. It adds the scenarios `INS-S35` to `INS-S38`. The drawing
of it is `docs/mocks/phase-07-insights/`.

## 1. The report

The member's instruction of 2026-12-07, after the Dashboard and Forecast were reworded:

> "Similarly, update the Insights page with better text descriptions: text directly below the title;
> text at the bottom of the page — the 'each rule reports' text needs to be significantly improved; the
> 'Showing… ordered by severity, then the newest first…' text also should be improved. Review the text
> in each alert as well. The text is actually hard to read with a lot of information run together into
> a long line. Present the data in an easier to digest manner, whether it is a table or in some other
> manner. Space is less of an issue here, since there shouldn't be a lot of alerts at any moment in
> time. The 'Why?' text at the end, which is a link, might be better as a button, like 'Review'. Make
> the Dismiss, Snooze, and Review/Why buttons be icon buttons that are appropriate for what they mean,
> along with hover-overs showing what they are. The 'Open, For You', 'Hidden From You', etc text needs
> improved. It sounds too AI-ish. … Make sure all descriptions are easy to understand by non-technical
> people, does not sound like it was written by an architect, engineer or by AI, and is succinct (less
> is better)."

Asked how far this pass should reach, the member chose: **the Insights list only.** The one-finding
page (reached by the new *Review* button) and the *What each rule looked at* page keep their own text
for now; they take only the new type names and finding sentences, because those are written once by the
server and shown everywhere.

## 2. What is hard to read today, besides the words

- **Everything an insight carries is run into one line of small print.** The sentence is followed by
  `3 transactions · confidence High — three complete months averaged, and the excess is 33.3 per cent of
  the baseline · raised 16 Dec 2026, 06:05 · synced 16 Dec 2026, 06:00` and then three buttons, all in
  one row. Five different facts, one glance, no labels.
- **The rule names are identifiers.** `CATEGORY_ABOVE_USUAL`, `BILL_EARLIER_OR_EXTRA`,
  `NEW_REPEATING_CHARGE` are the spec's own names in monospace. They are what a member would quote to
  an engineer, not what they would read.
- **The words are written for an engineer.** "the amount moved 300 minor units", "the larger being the
  base (INS-R16)", "the average of 3 complete months", "of one fee, under $50.00 a month", dates as
  `2026-11-19`. The *confidence* note is the worst of it, because it is a sentence about the
  implementation rather than about the money.
- **The totals shout in the wrong key.** "Open, for you", "Hidden from you · 1 dismissed, 1 snoozed",
  "Estimated savings, open · not saved yet". Three labels, two of which repeat what the four filter
  buttons beside them already say.
- **The foot is a paragraph of counts.** "Each rule reports what it raised and what you have hidden:
  PRICE_INCREASED 1/0 · DUPLICATE_SUBSCRIPTION 1/0 · CATEGORY_ABOVE_USUAL 1/11 · …" — six identifiers
  and twelve numbers in one sentence.
- **A saved finding keeps the old sentence.** The engine rewrites a finding's explanation only when its
  evidence moves (`INS-R11`), so reworded sentences would never reach a finding already stored.

## 3. The new words

The figures are the mock household's. A line not listed here is unchanged.

| Where | Proposed |
|---|---|
| Under the title | "Things in your spending worth a second look. Last synced 16 Dec 2026, 06:00." Never synced: "Nothing has synced from your bank yet." |
| Filter labels | "Show" and "Type"; the type filter's first choice is "All types" |
| The totals beside the filter | One only: **Could save** — "about $146.00 a month"; the other tabs read "Could save (dismissed)" and "Could save (snoozed)". The two counts go, because the Open 4 / Dismissed 1 / Snoozed 1 buttons already carry them. |
| Under the list | "Showing 1–6 of 6, most urgent first." |
| The foot | A **By type** table — Type · Open · Hidden, six rows — and one link: "How each type is found" |
| Hidden tabs' note | "Hidden only for you. Others in your household still see them." |
| Empty page | "Nothing to look at right now." / "New ones show up here after each sync." |
| A filter with no matches | "Nothing matches this filter." |
| Failed to load | "Couldn't load insights." · **Try again** |

**The plain type names**, used on every page that names a type:

| Now | Proposed |
|---|---|
| `CATEGORY_ABOVE_USUAL` | Spending more than usual |
| `BILL_EARLIER_OR_EXTRA` | Bill paid twice |
| `DUPLICATE_SUBSCRIPTION` | Similar subscriptions |
| `NEW_REPEATING_CHARGE` | New repeating charge |
| `PRICE_INCREASED` | Price went up |
| `BANK_FEES` | Bank fees |

**The finding sentences**, written by the six rules on the server. Every amount a sentence names today
is still named, so the AI summary's check against these figures (`LLM-R19`) is unchanged.

| Type | Proposed |
|---|---|
| Spending more than usual | "You've spent $400.00 on Shopping so far this month, $100.00 more than the usual $300.00 by this date." |
| Bill paid twice | "BROADBAND was paid twice for one bill: $64.50 on 19 Nov 2026 and $64.50 on 23 Nov 2026." |
| Similar subscriptions | "NETFLIX ($18.00 a month) and DISNEY PLUS ($13.99 a month) are similar subscriptions in the same category." |
| New repeating charge | "CLEANPRO has charged $95.00 a month four times since July, and isn't one of your bills yet." |
| Price went up | "NETFLIX went up $2.01, from $15.99 to $18.00 a month, on 30 Nov 2026." |
| Bank fees | "You've paid $90.00 in Fees & charges over the last 90 days, about $30.00 a month." |

**The "How sure" note**, written by the same rules, in plain words:

| Type | Proposed |
|---|---|
| Spending more than usual | "High: 3 full months of history, 33% more than usual" |
| Bill paid twice | "High: the second payment matches the first" |
| Similar subscriptions | "Medium: the two prices are 22% apart" |
| New repeating charge | "Medium: 4 charges, all the same amount" |
| Price went up | "High: 11 payments at the old price, up 12%" |
| Bank fees | "High: the same fee in each of 3 months, under $50.00 a month" |

**The estimate**, from the server's own label: "about $100.00 a month", "about $64.50 once".

**The card**, as `insights.html` draws it:

```
[▲ Alert]  Spending more than usual                      [⌕] [🕒] [✕]
You've spent $400.00 on Shopping so far this month, $100.00 more than the usual $300.00 by this date.
  Could save   about $100.00 a month
  How sure     High: 3 full months of history, 33% more than usual
  Based on     3 transactions, 3 months
  Found        16 Dec 2026, 06:05
```

- A **hidden** finding adds two rows: "Dismissed  5 Dec 2026, 09:12 — 'I have asked Fibre Net for the
  refund'" and "Back  if anything about it changes". A snoozed one reads "Back on  1 Jan 2027".
- The three acts are **icon buttons** with hover text and the same words as their accessible name
  (`SPD-R37`): a magnifier **Review**, a clock **Snooze for 30 days**, a cross **Dismiss**.
- The last sync is said **once, under the title**, rather than on all six cards.


## 4. What changes in the specs

- **INS-R04** *(amended)* A savings estimate SHALL be a whole number of minor units per month, SHALL be
  labelled as an estimate, and SHALL be derived from the evidence rather than guessed (`SPD-R01`).
  **Its label SHALL read "about $X a month" — or "about $X once" for a one-off — so it is short enough
  to fit on a card, and the word "about" is what marks it an estimate.**
- **INS-R11** *(amended)* An insight whose evidence has changed SHALL keep its identity and update its
  evidence, explanation and figures, rather than appear twice. **A change in an insight's wording, its
  severity, or its estimate SHALL also update it in place, for the same reason: the sentence a member
  reads is the rule's own rendering, and a rule reworded must reach a finding already stored. A
  member's dismissal or snooze SHALL NOT be undone by a wording change, because its evidence has not
  moved (`INS-R23`, `INS-R24`).**
- **INS-R30** *(amended)* The list SHALL name when the data behind it was last refreshed, by naming the
  last successful sync (`SPD-R24`), **once for the whole list, because every finding in it rests on the
  same data. An insight's own page SHALL still name it.**
- **INS-R32** *(new)* A rule SHALL be named to a member in plain words ("Spending more than usual"),
  SHALL be shown in those words wherever the list, a card or a filter names it, and SHALL carry its
  identifier ("CATEGORY_ABOVE_USUAL") only where a test or a log needs it.
- **INS-R33** *(new)* An insight's card SHALL set out what it carries as **labelled rows** — the
  estimate, the confidence with its measure, the rows it rests on, when it was found — rather than as
  one line of facts; **an act on a card SHALL be an icon button carrying its words** (`SPD-R37`); and a
  one-off estimate SHALL NOT be presented as a monthly one (`INS-R04`, `SPD-R23`).

The scenarios it adds:

- **INS-S35** *(R11)* GIVEN a stored `BANK_FEES` finding whose explanation was rendered by an older
  wording, WHEN the engine runs with the same evidence, THEN the row keeps its id and its raised time,
  its explanation is the new sentence, and GIVEN a member who dismissed it, THEN it stays dismissed for
  them.
- **INS-S36** *(R32)* GIVEN a list holding one finding per rule, WHEN it is drawn, THEN each card names
  its rule in plain words ("Spending more than usual", "Price went up") and none carries an identifier
  such as `CATEGORY_ABOVE_USUAL`.
- **INS-S37** *(R33)* GIVEN a card with an estimate, a confidence, evidence and a time, WHEN it is
  drawn, THEN each is a labelled row — "Could save", "How sure", "Based on", "Found" — and the three
  acts are buttons whose words are "Review", "Snooze for 30 days" and "Dismiss", each also carrying
  them as its accessible name.
- **INS-S38** *(R30)* GIVEN a list whose findings share one sync, WHEN it is drawn, THEN the last sync
  is named once under the title and not on each card.


## 5. What the change touches

- **Specs.** `007-insights.md` takes the three amendments and the two new rules above, and `INS-S35` to
  `INS-S38`. The scenario count moves from 386 to 390, and `INS` from 34 to 38.
- **Backend.**
  - The six rules' `explanation` and `confidence_measure` are reworded, in `insights/domain/rules/`
    (`price_increased.py`, `duplicate_subscription.py`, `category_above_usual.py`,
    `bill_earlier_or_extra.py`, `new_repeating_charge.py`, `bank_fees.py`). Bill dates are written
    "19 Nov 2026" rather than `2026-11-19`, by a helper beside `rules/wording.py`'s existing ones.
  - `insights/domain/insight.py`: `Estimate.in_words` becomes "about $X a month" / "about $X once".
  - `insights/domain/engine.py`: a stored insight is updated when its wording, severity or estimate
    differs as well as when its evidence moves (`INS-R11`). The fingerprint a dismissal is keyed to
    (`states.py`) is untouched, so a wording change cannot reopen one.
- **Frontend.**
  - `insights/wording.ts`: the plain type names, the card's row labels, the estimate label, the new
    header, the "By type" table's head, and the shortened foot and note lines.
  - `insights/InsightsScreen.tsx`: the header, the one total, the short showing-line, the By-type
    table, the note lines, and the empty and failed states.
  - `insights/InsightCard.tsx`: the card's labelled rows and its three icon buttons.
  - `insights/InsightScreen.tsx`, `insights/EvidenceScreen.tsx` and `insights/RulesScreen.tsx`: the
    plain type names in place of the monospaced identifiers.
  - `app/icons.tsx`: two glyphs, a magnifier and a clock, drawn in the file's existing stroke style.
- **Mocks.** `docs/mocks/phase-07-insights/` is redrawn: `insights.html`, `dismissed.html`,
  `states.html` (the empty and failed views) and `viewer.html`, and `insight.html`, `rules.html` and
  `evidence.html` take the new type names and sentences. `insights.css` gains the card's row list, the
  icon button and the tooltip, and the By-type table. The folder is re-rendered.
- **Tests.** The new scenarios are written first and seen to fail: a backend test for `INS-S35`, and
  frontend tests for `INS-S36` to `INS-S38`. Tests that pin the old wording move to the new wording
  for the same facts — five backend rule test files, and the frontend's `InsightsScreen.test.tsx`,
  `RulesScreen.test.tsx`, `InsightScreen.test.tsx`, `EvidenceScreen.test.tsx` and
  `src/test/insights.ts`. None is loosened.

## 6. Decisions to approve, all reversible

1. **The two count totals go.** "Open, for you 4" and "Hidden from you 2" repeat the Open 4 and the
   Dismissed 1 / Snoozed 1 buttons that sit beside them. `INS-R26` still requires the hidden count and
   why, and keeps it: the Dismissed and Snoozed buttons carry the counts, and the hidden tabs say why.
   If you would rather keep a labelled count, `INS-R26` should say where.
2. **One estimate label stays.** "Could save" names the state being looked at in brackets on the other
   tabs, because `INS-R29` sums the findings in that state and `SPD-R23` forbids reading the total as
   money already saved.
3. **The rules page is not reworded in this pass**, so the list's link to it will lead to a page still
   headed "What each rule looked at". Its own text is the same complaint and belongs in the next pass.
4. **The type names are plain words, and the identifier is kept in the answer** for a test, a log or a
   support question to quote. The card shows the plain name only.
5. **A wording change updates a stored finding, and a dismissal survives it.** This is the one
   behavioural change here, and it is what makes reworded sentences reach the household at all. It is
   keyed to the same fingerprint that a dismissal is, so it cannot bring a hidden finding back.
6. **The clock is the snooze glyph.** It reads "later" without saying a window, so its words — "Snooze
   for 30 days", which is the window the list's one-press snooze takes — carry the number.

