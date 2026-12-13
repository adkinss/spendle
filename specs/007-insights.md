# Child Specification 007: Insights & Savings

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `INS`
- **Status:** draft for the user's approval, 2026-11-28.
- **Amended:** 2026-12-07 by the user's approval of
  `docs/amendments/007-insights-plain-words-and-a-readable-card.md`, which amended `INS-R04`,
  `INS-R11` and `INS-R30`, added `INS-R32` and `INS-R33`, and added `INS-S35` to `S38`. The member
  asked for the list to read plainly, for a card's facts to be set out rather than run together, for
  the three acts to be icon buttons carrying their words, and for the last sync to be named once.
- **Owns:** the rules that produce findings, the evidence each one must carry, the severity and
  confidence they carry, the savings estimate, and how a finding is dismissed or snoozed.

---

## 1. Scope

This specification covers what Spendle notices and tells the household. It does not cover the
underlying data (002), categories (004), bills and price changes (005), the forecast (006), or the
dashboard's arrangement of panels (008).

**Out of scope:** advice about investments, tax or insurance; contacting a provider; cancelling
anything; any finding that cannot show the transactions, bills or averages behind it; and any
provider of a language model, which is `010`.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Rule** — one named, separately tested computation that produces zero or more insights. The six v1
  rules are named in section 3.3.
- **Evidence** — the concrete rows an insight is built from: transaction ids with their dates and
  amounts, bill ids with their amounts, or the months an average covers.
- **Deduplication key** — the stable identity of an insight. Two computations that reach the same
  finding produce one insight with one deduplication key, however often the rules run (`SPD-R19`).

---

## 3. Requirements

### 3.1 An insight

- **INS-R01** An insight SHALL have: an id, the household id, the rule that produced it, a severity
  (`INFO` | `WARNING` | `ALERT`), a confidence, a one-sentence explanation, its evidence, an optional
  savings estimate with the period it applies to, the time it was raised, and a deduplication key.
- **INS-R02** An insight SHALL NOT be produced without evidence a person can read, and every evidence
  row SHALL be resolvable to the transaction, bill or month it names (`SPD-R23`).
- **INS-R03** An insight's explanation SHALL name the figures it rests on, and those figures SHALL be
  those of its evidence, so the two can never disagree (`SPD-R36`).
- **INS-R04** A savings estimate SHALL be a whole number of minor units per month, SHALL be labelled
  as an estimate, and SHALL be derived from the evidence rather than guessed (`SPD-R01`). Its label
  SHALL read "about $X a month" — or "about $X once" for a one-off — so it is short enough to fit on a
  card, and the word "about" is what marks it an estimate. *(Amended on 2026-12-07.)*
- **INS-R05** An insight's confidence SHALL come from the rule's own definition — how many occurrences
  it saw, how far the amount moved, or how many months it averaged.
- **INS-R06** Every rule SHALL be a named, separately tested function, and a rule SHALL be silent when
  its evidence does not meet its threshold (`SPD-R23`).

### 3.2 The engine

- **INS-R07** The engine SHALL compute every active rule over the stored data and SHALL raise one
  insight per finding, keyed by the deduplication key so a repeated run raises nothing new
  (`SPD-R19`).
- **INS-R08** The engine SHALL be deterministic: the same data and the same reference date SHALL
  produce the same insights (`SPD-R21`).
- **INS-R09** The engine SHALL run after each successful sync and each import, and once a day, and
  SHALL also be recomputable on demand.
- **INS-R10** One rule failing SHALL NOT stop the others, and a failing rule SHALL be recorded so that
  silence from it is never mistaken for having nothing to say (`SPD-R27`).
- **INS-R11** An insight whose evidence has changed SHALL keep its identity and update its evidence,
  explanation and figures, rather than appear twice. A change in an insight's wording, its severity or
  its estimate SHALL also update it in place, for the same reason: the sentence a member reads is the
  rule's own rendering, and a rule reworded must reach a finding already stored. A member's dismissal
  or snooze SHALL NOT be undone by a wording change, because its evidence has not moved (`INS-R23`,
  `INS-R24`). *(Amended on 2026-12-07.)*
- **INS-R12** An insight whose evidence has gone SHALL be withdrawn, and the withdrawal SHALL be
  recorded rather than the row silently deleted (`SPD-R28`).
- **INS-R13** An insight built from a private account the viewer may not read SHALL NOT be returned to
  that viewer, and SHALL NOT reveal that account exists (`ACC-R09`, `ACC-R11`).
- **INS-R14** The engine SHALL read only stored data and SHALL change no transaction, bill, category or
  balance (`SPD-R21`).

### 3.3 The rules of version 1

- **INS-R15** `PRICE_INCREASED`: an accepted or recorded price change on a confirmed bill (`BIL-R34`).
  Its estimate SHALL be the monthly difference between the old and the new amount, scaled from the
  bill's cadence, and its confidence SHALL come from the size of the change and the number of
  occurrences seen at the old amount.
- **INS-R16** `DUPLICATE_SUBSCRIPTION`: two confirmed bills of the kind `SUBSCRIPTION` that share a
  category and whose expected amounts are within 25 per cent of each other. Its estimate SHALL be the
  smaller of the two monthly amounts, and its severity SHALL be `WARNING` rather than `ALERT`, because
  two subscriptions in one category may both be wanted.
- **INS-R17** `CATEGORY_ABOVE_USUAL`: a category whose spending so far this month exceeds both its
  3-month baseline by at least 25 per cent and by at least 5000 minor units. The baseline is the
  average of that category's spending in the last 3 complete months from the 1st of the month up to
  the same day of the month, each month's slice capped at that month's length. Its estimate SHALL be
  the difference so far, and its evidence SHALL be the month's transactions in that category.
- **INS-R18** `BILL_EARLIER_OR_EXTRA`: two transactions paying one bill inside a single billing window
  (`BIL-R18`). Its estimate SHALL be the amount of the second payment.
- **INS-R19** `NEW_REPEATING_CHARGE`: a candidate detected in the last 60 days that no member has
  confirmed or dismissed (`BIL-R01`). Its estimate SHALL be the candidate's monthly amount, and its
  evidence SHALL be the candidate's transactions.
- **INS-R20** `BANK_FEES`: spending in the "Fees" category that setup created (`CAT-R03`), tracked by
  that category's id so renaming it keeps the rule working, over the last 90 days. If that category is
  deleted, the rule SHALL stay silent. Its estimate SHALL be the average monthly amount over those 90
  days, and its severity SHALL be `INFO` unless the amount exceeds 5000 minor units a month.
- **INS-R21** A rule SHALL NOT raise an insight about a transaction marked "leave out of reports", a
  transfer, the funding of a paid-through link, a skipped occurrence or a paused bill (`ACC-R23`,
  `ACC-R28`, `ACC-R74`, `BIL-R21`, `BIL-R31`). *(Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*

### 3.4 Lifecycle, states and reading them

- **INS-R22** An insight's state SHALL be `OPEN`, `DISMISSED` or `SNOOZED` for each member separately,
  and the reason SHALL be recorded with the time and the member who set it (`IDN-R51`). One member's
  choice SHALL NOT change what another member sees.
- **INS-R23** A dismissed insight SHALL stay dismissed for that member while its evidence is unchanged,
  and SHALL return to `OPEN` for them when its evidence changes, because the finding is then a new one
  (`INS-R11`).
- **INS-R24** A snoozed insight SHALL be hidden from that member until the snooze expires, at most 90
  days, and SHALL return to `OPEN` for them afterwards, even when its evidence has not changed.
- **INS-R25** Any member may dismiss or snooze an insight they can see, and a `VIEWER` SHALL be able to
  do so, because it is a preference about their own view rather than a change to the money data.
- **INS-R26** A dismissed or snoozed insight SHALL NOT be counted in the open totals a member sees,
  and the totals SHALL be able to say how many are hidden from that member and why (`SPD-R25`).
- **INS-R27** The list SHALL be ordered by severity and then by the time raised, with the newest first
  among equals, and SHALL be pageable with a stable order (`SPD-R36`).
- **INS-R28** The list SHALL be filterable by state and by rule, and SHALL report how many insights
  each rule has raised or withheld.
- **INS-R29** The savings total SHALL be the sum of the monthly estimates of the insights in the state
  the viewer is looking at, and the screen SHALL name the period, so a total is never presented as
  money already saved (`SPD-R23`).
- **INS-R30** Every insight SHALL name when the data behind it was last refreshed, by naming the last
  successful sync (`SPD-R24`). The list SHALL name that sync **once for the whole list**, because every
  finding in it rests on the same data, and an insight's own page SHALL still name it. *(Amended on
  2026-12-07.)*
- **INS-R31** An insight SHALL be readable as text, with its severity named in words and not shown by
  color alone (`SPD-R34`).
- **INS-R32** A rule SHALL be named to a member in plain words ("Spending more than usual"), SHALL be
  shown in those words wherever the list, a card or a filter names it, and SHALL carry its identifier
  ("CATEGORY_ABOVE_USUAL") only where a test or a log needs it.
- **INS-R33** An insight's card SHALL set out what it carries as **labelled rows** — the estimate, the
  confidence with its measure, the rows it rests on, when it was found — rather than as one line of
  facts; an act on a card SHALL be an icon button carrying its words (`SPD-R37`); and a one-off
  estimate SHALL NOT be presented as a monthly one (`INS-R04`, `SPD-R23`).
- **INS-R34** Dismissing a finding SHALL ask before it is sent, SHALL name the finding, and SHALL say
  that the finding stays dismissed while its evidence is unchanged (`INS-R23`). A cancelled
  confirmation SHALL send nothing. *(Added on 2026-12-12 by
  `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*


---

## 4. Acceptance Scenarios

### 4.1 An insight

- **INS-S01** *(R01)* GIVEN a rule that finds something, WHEN the engine runs, THEN the insight
  carries its rule name, severity, confidence, explanation, evidence, the time raised and a
  deduplication key.
- **INS-S02** *(R02)* GIVEN an insight, WHEN its evidence is read, THEN every id it names resolves to
  a stored transaction, bill or month, and GIVEN a rule whose threshold is not met, THEN it raises
  nothing at all.
- **INS-S03** *(R03)* GIVEN a `CATEGORY_ABOVE_USUAL` insight, WHEN its explanation and its evidence are
  compared, THEN the amounts in the explanation equal the amounts of the evidence.
- **INS-S04** *(R04)* GIVEN an insight with a savings estimate, WHEN it is read, THEN the estimate is
  a whole number of minor units per month and is labelled an estimate.
- **INS-S05** *(R05)* GIVEN a price change seen once and one seen at the same old amount for four
  months, WHEN each insight is read, THEN the second carries the higher confidence.
- **INS-S06** *(R06)* GIVEN the six rules of section 3.3, WHEN the test suite is listed, THEN each rule
  has its own named test, and no rule produces an insight without evidence.

### 4.2 The engine

- **INS-S07** *(R07)* GIVEN data that produces two findings, WHEN the engine runs three times, THEN two
  insights exist each time and no third row appears.
- **INS-S08** *(R08)* GIVEN the same data and reference date, WHEN the engine runs twice, THEN the two
  sets of insights are identical.
- **INS-S09** *(R09)* GIVEN a successful sync, an import and a new day, WHEN each of those happens,
  THEN the engine has run and any new finding is present.
- **INS-S10** *(R10)* GIVEN one rule that fails while two others find something, WHEN the engine runs,
  THEN the two findings are raised and the failure is recorded against the rule that failed.
- **INS-S11** *(R11)* GIVEN a `DUPLICATE_SUBSCRIPTION` insight for two bills, WHEN one bill's amount
  changes but the pair still matches, THEN one insight exists with the new amounts and its identity is
  unchanged.
- **INS-S12** *(R12)* GIVEN a `DUPLICATE_SUBSCRIPTION` insight whose two bills are then changed so
  they no longer match, WHEN the engine runs, THEN the insight is withdrawn and the withdrawal is
  recorded rather than the row vanishing.
- **INS-S13** *(R13)* GIVEN a finding built from `sam`'s private account, WHEN another member reads the
  insights, THEN it is absent and nothing about that account is revealed; WHEN `sam` reads them, THEN
  it is present.
- **INS-S14** *(R14)* GIVEN a household with data, WHEN the engine runs, THEN no transaction, bill,
  category or balance is changed.

### 4.3 The rules of version 1

- **INS-S15** *(R15)* GIVEN a confirmed monthly bill whose price rose from -1599 to -1899, WHEN the
  engine runs, THEN one `PRICE_INCREASED` insight names both amounts with a monthly estimate of 300.
- **INS-S16** *(R16)* GIVEN two confirmed subscriptions in "Entertainment" of -1599 and -1799 a month,
  WHEN the engine runs, THEN one `DUPLICATE_SUBSCRIPTION` insight is raised with an estimate of 1599
  and severity `WARNING`.
- **INS-S17** *(R16)* GIVEN two confirmed subscriptions in different categories with the same amount,
  WHEN the engine runs, THEN no duplicate insight is raised.
- **INS-S18** *(R17)* GIVEN "Dining" spending so far this month at 6000 more than the same point in the
  3-month average, WHEN the engine runs on the 20th, THEN one `CATEGORY_ABOVE_USUAL` insight is raised
  naming the month's transactions and an estimate of 6000.
- **INS-S19** *(R17)* GIVEN "Dining" 20 per cent above its average but only 2000 minor units more, WHEN
  the engine runs, THEN no insight is raised, because both thresholds must be met.
- **INS-S20** *(R18)* GIVEN a monthly bill paid twice inside one window, WHEN the engine runs, THEN one
  `BILL_EARLIER_OR_EXTRA` insight names both transactions with an estimate of the second payment.
- **INS-S21** *(R19)* GIVEN a candidate detected 10 days ago that nobody has confirmed or dismissed,
  WHEN the engine runs, THEN one `NEW_REPEATING_CHARGE` insight names its transactions with its
  monthly amount.
- **INS-S22** *(R19)* GIVEN the same candidate dismissed, WHEN the engine runs, THEN no insight about
  it is raised.
- **INS-S23** *(R20)* GIVEN fee-category spending of 9000 over the last 90 days, WHEN the engine runs,
  THEN one `BANK_FEES` insight names the transactions with a monthly estimate of 3000 and severity
  `INFO`.
- **INS-S24** *(R21)* GIVEN a candidate whose transactions are marked "leave out of reports" and a bill
  whose only occurrence is skipped, WHEN the engine runs, THEN neither produces an insight.
- **INS-S40** *(R21)* GIVEN a household whose Shopping spending this month is made of fundings linked
  as paid through, WHEN the rules run, THEN no rule raises a finding about those fundings. *(Added on
  2026-12-12 by `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`.)*


### 4.4 Lifecycle, states and reading them

- **INS-S25** *(R22)* GIVEN an insight, WHEN a member dismisses it, THEN its state is `DISMISSED` and
  the record names the member, the time and the reason.
- **INS-S26** *(R23)* GIVEN a dismissed insight, WHEN the engine runs again with the same evidence,
  THEN it stays dismissed, and WHEN its evidence changes, THEN it is `OPEN` again.
- **INS-S27** *(R24)* GIVEN an insight snoozed by a member for 30 days, WHEN they read the list the
  next day, THEN it is hidden from them, and WHEN 30 days have passed, THEN it is `OPEN` for them even
  though its evidence is unchanged; another member always sees it.
- **INS-S28** *(R25)* GIVEN a `VIEWER` who can see an insight, WHEN they dismiss it, THEN it is
  dismissed for them and still open for every other member, and WHEN they attempt to change a bill or
  a transaction through the insights screen, THEN that is refused by role.
- **INS-S29** *(R26)* GIVEN 5 open insights and 3 dismissed ones, WHEN the list is read, THEN the open
  total is 5 and the answer says 3 are hidden as dismissed.
- **INS-S30** *(R27)* GIVEN insights of each severity raised at different times, WHEN the list is read,
  THEN it is ordered `ALERT` first, then `WARNING`, then `INFO`, newest first within each, and paging
  returns each insight once.
- **INS-S31** *(R28)* GIVEN insights from three rules and a rule that withheld, WHEN the list is
  filtered by rule and by state, THEN each filter narrows the answer and the counts per rule match the
  rows returned.
- **INS-S32** *(R29)* GIVEN open insights with monthly estimates 300, 1599 and 9000, WHEN the savings
  total is read, THEN it is 10899 and the screen names the period as a monthly estimate.
- **INS-S33** *(R30)* GIVEN a last successful sync 5 hours before the reference time, WHEN an insight
  is read, THEN it names that sync.
- **INS-S34** *(R31)* GIVEN insights of each severity, WHEN the list is rendered, THEN each severity is
  readable as text and the rows differ without relying on color.
- **INS-S35** *(R11)* GIVEN a stored `BANK_FEES` finding whose explanation was rendered by an older
  wording, WHEN the engine runs with the same evidence, THEN the row keeps its id and its raised time
  and its explanation is the new sentence, and GIVEN a member who dismissed it, THEN it stays dismissed
  for them.
- **INS-S36** *(R32)* GIVEN a list holding one finding per rule, WHEN it is drawn, THEN each card names
  its rule in plain words ("Spending more than usual", "Price went up") and none carries an identifier
  such as `CATEGORY_ABOVE_USUAL`.
- **INS-S37** *(R33)* GIVEN a card with an estimate, a confidence, evidence and a time, WHEN it is
  drawn, THEN each is a labelled row — "Could save", "How sure", "Based on", "Found" — and the three
  acts are buttons whose words are "Review", "Snooze for 30 days" and "Dismiss", each also carrying
  them as its accessible name.
- **INS-S38** *(R30)* GIVEN a list whose findings share one sync, WHEN it is drawn, THEN the last sync
  is named once under the title and not on each card.

### 4.5 The act that removes asks first (`INS-R34`, added 2026-12-12)

- **INS-S39** *(R34, R23)* GIVEN an open finding, WHEN *Dismiss* is pressed on its card, THEN the
  finding is still open and a confirmation names it; and WHEN the confirmation's own press is made,
  THEN it is dismissed for that member and the open total is one smaller. *(Added on 2026-12-12 by
  `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

