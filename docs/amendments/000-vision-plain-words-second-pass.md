# 000 — the second plain-words pass: Bills, the Insight and Forecast detail pages, and Settings

**Status: approved by the user on 2026-12-09, in every part, and being applied.** The member's
instruction of 2026-12-09, after the Dashboard, Forecast, Insights-list and Accounts passes (D45 to
D47, D50):

> "Take a look at the following pages and cleanup any wording, buttons, titles, and formatting so that
> it is easy to understand by a non-technical person, does not sound like it was written by an
> architect, engineer or by the AI, and is succinct (less is better), and ensure no reference to the
> specs remain: `/bills` and its underlying pages; just the underlying pages of `/insights` and
> `/forecast` (the top-level pages were already updated); `/settings` and its underlying pages."

**What the user approved, in their words:** the six menu renames; removing content rather than only
rewording it; the plain export file descriptions, in the page and inside the ZIP; the six defects of
section 5; the call record's payload column kept and renamed *Fingerprint*; **all mocks in one
review**; and **server-written text in scope** — the API's own refusal sentences, the bill and
connection state sentences, the sync-run error text and the export README.

**It is not an amendment to any requirement.** No `SHALL` changes, no route changes and no rule of the
API changes. One spec line moves, because a screen the spec names by its menu word is renamed:
`IDN-S58` says *Settings → Profile & sessions* and becomes *Settings → Your profile*. The
specifications fix what some sentences **must contain** — a role's name (`IDN-R50`), the next time a
manual sync is allowed (`SYN-R22`), the kind of a transport failure (`SYN-R51`), and the meaning of
each connection state, including that a lapsed bridge subscription is a **billing** problem
(`SYN-R30`) — and every one of those survives the rewording.

Every rule and scenario number was already out of every screen and every mock (the pass of
2026-12-06, commit `833bf57`). Two new tests keep it that way, and they are described in section 7.

---

## 1. The six menu renames

| Now | Becomes | Where it shows |
|---|---|---|
| Profile & sessions | **Your profile** | the Settings rail and the page's own heading |
| Audit trail | **Activity log** | the Settings rail, both audit pages |
| Narration | **AI summaries** | the Settings rail, the AI page, the summary card |
| The set | **Categories** | Settings → Categories' sub-navigation |
| Map accounts | **Choose accounts** | a connection's sub-navigation, its heading, every link to it |
| Run history | **Sync history** | a connection's sub-navigation, its heading, every link to it |

Bills' own sub-navigation keeps **Bills / To confirm / Dismissed / Next 30 days**, and the two money
queues keep the names `NAV-R07` and `NAV-R12` gave them.

---

## 2. Shorter words, used everywhere

| Now | Becomes |
|---|---|
| Cadence | **How often** |
| Expected / Expected amount | **Amount** |
| State | **Status** |
| finding (an insight) | **insight** |
| finding (a bill proposal) | **suggestion** |
| One-off | **Once** |
| Annual | **Yearly** |
| minor units / whole minor units | **cents**, or nothing at all |
| per cent | **%** |
| nought | **zero** |
| this instance | **Spendle** |
| the engine, the answer, the API, the server | nothing, or **Spendle** |
| the room, the window, the tolerance, the baseline | **how far off it may be**, **close to the date**, **the allowed difference**, **your usual** |

**Every failed read** becomes one short banner — "Couldn't load your bills." — with a **Try again**
button, never the server's own sentence. A refusal a member can act on keeps its own words (a name
already taken, a date range the wrong way round), because that is the sentence that tells them what
to fix.

---

## 3. Bills — `docs/mocks/phase-05-bills/`

### 3.1 The list (`bills.html`)

| Now | Becomes |
|---|---|
| "What this household pays again: the bill or subscription, how often it comes round, what it is expected to cost and which account it leaves. The list is in the order the next date falls due, soonest first — Monday 30 November 2026, in the household's own zone America/New_York." | "Bills and subscriptions that repeat, soonest due first." |
| "The bills (10)" | "10 bills" |
| "Add a bill by hand" | "Add a bill" |
| Columns: Bill · Cadence · Expected · Next date · State · Actions | Bill · **How often** · **Amount** · **Next due** · **Status** — and no last column, because the bill's name is the link |
| each row's "Open" link | nothing |
| the four-sentence note | "Only bills you confirmed or added by hand are here. A paused bill keeps its dates and its history, and isn't counted in your forecast." |
| Empty: "Detection finds groups to confirm, and a bill can also be added by hand. Until one is confirmed or made, nothing is committed and the forecast has nothing of this area to count." | "No bills yet. Confirm one Spendle found, or add one yourself." — **See suggestions** · **Add a bill** |
| Failed: "The bills could not be read" | "Couldn't load your bills." — **Try again** |

### 3.2 To confirm (`candidates.html`)

| Now | Becomes |
|---|---|
| "Payments that repeat, found among the household's transactions by the last detection run on Sunday 29 November 2026 at 06:20. Each one is a proposal: no bill exists until a member confirms it, and nothing detection does changes a transaction." | "Payments that look like they repeat. Confirm one to turn it into a bill." |
| "Found (4)" | "4 suggestions" |
| Columns: Finding · Cadence · What the run saw · Actions | Suggestion · **How often** · What Spendle saw |
| "merchant normalized to DISNEY PLUS" | "Spendle reads this as DISNEY PLUS" |
| "kept from the group's rows", twice | nothing |
| "3 rows · −$13.99 latest · last posted 9 Nov 2026 · seen 29 Nov 2026" | "3 payments · latest −$13.99 · last paid 9 Nov 2026" |
| the two-sentence note, and the "What a run does, and does not" panel | "Confirm opens it with these details filled in, and every one of them can be changed." |
| Empty: "Detection found no repeating group that no bill has come from yet. A group a member has answered is not here: a confirmed one has a bill, and a dismissed one is away for six months." | "Nothing to confirm. Suggestions appear here after each sync." |
| Failed: "The findings could not be read" | "Couldn't load suggestions." |

### 3.3 One suggestion (`confirm.html`)

| Now | Becomes |
|---|---|
| "Three payments of −$13.99 on Rewards Card, monthly on the 9th, the last of them on 9 November 2026. Confirming makes a bill of this and works out its dates; dismissing instead records that this household does not want it proposed again." | "Three payments of −$13.99 from Rewards Card, every month on the 9th. The last was 9 Nov 2026." |
| the hints "prefilled from the finding's merchant", "prefilled from the group's most recent payment", "prefilled from the finding, and the 9th is the day it keeps", "prefilled from the group", "compared against a transaction's merchant and its description", "the room a payment has around a date's amount; a payment outside it never pays a date on its own", "optional; it does not change what matches a date" | nothing, or "these come from the suggestion" under the first field, and "Optional" on the category |
| "First due date" and "the next 9th after the group's last payment on 9 November — twelve dates are worked out from here" | "First due date" and "Worked out from the last payment, 9 Nov 2026" |
| "Confirm and work out its dates" · "Dismiss this finding" | **Confirm** · **Dismiss** |
| "From a finding: DISNEY PLUS, Rewards Card, monthly · Found 29 Nov 2026 · the bill names it, so a run does not propose it again" | "From a suggestion: DISNEY PLUS, Rewards Card, every month · 29 Nov 2026" |
| "The twelve dates" panel (two sentences) | "Twelve due dates, counting on from the first. A bill dated the 31st falls on the last day of a shorter month." |
| "What confirming writes" panel (four sentences) | "Confirming saves the bill, its twelve due dates and one line in the Activity log." |
| "This finding has already been answered" | "Already answered" |

### 3.4 Dismissed (`dismissed.html`)

| Now | Becomes |
|---|---|
| "Groups a member has answered with \"no\": they are not proposed again for six months, and any member may put one back into the findings by hand, at any time." | "Suggestions you've said no to. They don't come back for six months, and you can restore one at any time." |
| "Away, with the date they come back (3)" | "3 dismissed" |
| Columns: Merchant · Cadence · Account · Dismissed by · Proposed again from · Actions | Merchant · **How often** · Account · Dismissed · **Comes back** |
| "the window has run out" | "back in suggestions" |
| the three-sentence note | "Dismissing is about one merchant, one account and one schedule together, so the same merchant on another account is unaffected. **Restore** puts it back in To confirm." |
| Empty: "Every finding detection makes is waiting on the findings screen, and nothing has been answered with \"no\"." | "Nothing dismissed. Suggestions you say no to are listed here." — **See suggestions** |

### 3.5 Next 30 days (`upcoming.html`)

| Now | Becomes |
|---|---|
| "Every date the household's bills fall due on in the next thirty days, in date order, with the bill, the amount, the date, the state and the account of each." | "Bills due in the next 30 days, in date order." |
| "Coming up (13 dates)" | "13 due dates" |
| Columns: Date · Bill · Amount · State · Account | Date · Bill · Amount · **Status** · Account |
| the two-sentence note | "Paid and skipped dates aren't shown — they need nothing from you." |
| Empty: "No bill falls due in the next thirty days. A date a member has already paid or skipped is not here, because it needs nothing from them." | "Nothing due in the next 30 days." |

### 3.6 One bill (`bill.html`) and the linking panel (`link.html`)

| Now | Becomes |
|---|---|
| "Rewards Card · Subscriptions · monthly on the 5th. Its twelve dates, the state of each, and the payment behind the ones already settled." | "Rewards Card · Subscriptions · every month on the 5th" |
| "Its dates (12)" | "Due dates" |
| Columns: Date · Expected · State · What paid it · Actions | Date · **Amount** · **Status** · **Paid by** |
| "nothing yet" | "—" |
| the five-sentence note under the table | "Twelve due dates, past ones kept. Unlinking a payment reopens the date and changes nothing else." |
| "The bill" | "Details" |
| field names: Description · Kind · Expected amount · Cadence · Next due date · Account · Category · Match text · Amount tolerance · State · Came from · Made by | **Name · Type · Amount · How often · Next due · Account · Category · Matches payments named · Allowed difference · Status · Added · Added by** |
| "a finding of 8 Oct 2026" | "a suggestion, 8 Oct 2026" |
| "10 per cent, −$14.39 to −$17.59" | **10%** — −$14.39 to −$17.59 |
| "Change this bill" · "Pause it" · "Its price history" | **Edit** · **Pause** · **Price history** |
| "Near a date, and did not pay it (4)" | "Possible payments (4)" |
| reasons: "12.6 per cent outside the tolerance" · "another account" · "its text does not match NETFLIX" | "amount is 12.6% out" · "different account" · "name doesn't match NETFLIX" |
| "Link to 5 Nov 2026" | **Link** |
| the long note under the suggestions | "Linking a payment is your own act: a payment the allowed difference refuses never pays a date on its own." |
| the "Where the states come from" panel | "Paid is a payment on the date. Skipped is your own mark. Due soon is within seven days. Overdue is a date past whose window has closed." |

### 3.7 Add a bill, and edit one (`bill-form.html`)

| Now | Becomes |
|---|---|
| "Add a bill, or change one" | "Add a bill" / "Edit NETFLIX" |
| "A bill can come from a finding detection made, or from a member's own hand; and every fact of it stays changeable afterwards." | "Every detail can be changed later." |
| hints: "what the household calls it" · "a one-off carries no cadence and exactly one date" · "the dates already paid stay exactly as they are; the open ones are worked out again from here" · "twelve months of dates are worked out forward from here" · "optional; a bill with no account belongs to the whole household" · "what a transaction's merchant or description is compared against" · "the room a payment has around a date's amount" | "Name it as you'd recognise it" · "Once needs exactly one date" · "Paid dates stay; the open ones are worked out again from here" · "Twelve due dates are set from here" · "**Optional.** No account means the whole household" · "The payment name to match" · "How far off the amount may be" |
| "Description" · "Kind" · "Expected amount" · "Cadence" · "First due date" · "Next due date" · "Amount tolerance" | **Name** · **Type** · **Amount** · **How often** · **First due date** · **Next due** · **Allowed difference** |
| "10 per cent" · "Exact match" · "One-off — no cadence" | **10%** · **Exact amount only** · **Once** |
| "Save the change" · "Add the bill" | **Save** · **Add bill** |
| the "What a pause does, and does not" panel (four sentences) | **Paused bills** — one line: "A paused bill keeps its dates and its history, and isn't counted in your forecast." |

### 3.8 Price history (`prices.html`)

| Now | Becomes |
|---|---|
| "NETFLIX — its price history" | "NETFLIX price history" |
| "What this bill has cost, what it costs now, and which of the two a member has made the bill's own expectation." | "Price changes Spendle has noticed. Nothing changes until you accept one." |
| "Prices it moved to (3)" · "The bill expected" | "3 price changes" · "Amount now" |
| "what the date expected" → "what the payment was" | **Was** → **Now** |
| "recorded 5 Nov 2026" | "noticed 5 Nov 2026" |
| "The bill's amount" pill · "Make it the bill's amount" | **Amount now** · **Use this amount** |
| the two-sentence note | "Only you change a bill's amount. Accepting one moves the due dates that aren't paid yet." |
| Empty: "A price is recorded when a payment outside the bill's tolerance is tied to one of its dates by hand." | "No price changes yet. One appears when you link a payment for a different amount." |

---

## 4. The Forecast's and the Insights' detail pages

The two top-level pages were done in D45 and D47 and do not move. These are the pages they open.

### 4.1 Committed: what a month owes (`committed.html`)

| Now | Becomes |
|---|---|
| "What November commits" | "Bills due in November 2026" |
| "The committed figure taken apart. November's −$1,968.49 is the sum of the unpaid, un-skipped occurrences of confirmed bills falling in the month, and every one of them is named here so the total can be checked." | "The bills November's committed total is made of." |
| "November's committed money, bill by bill" | "6 bills, −$1,968.49" |
| Columns: Bill · Occurrence · State · Why it counts · Counted | Bill · Due · **Amount** · Why it counts |
| "past, unpaid, its window closed" + "counted in the current month so it does not vanish" | "Overdue, still unpaid" + "counted in this month" |
| "unpaid and not skipped" | "due this month" |
| "the bill's current expected amount" | nothing |
| "the bill is paused" + "a paused bill contributes nothing" | "Paused" |
| "Four bills counted" | "Total (6 bills)" |
| the three-sentence note | "Paid and skipped dates aren't counted. **See what's left out**" |

### 4.2 Projected spending and income (`projected.html`, `income.html`)

| Now | Becomes |
|---|---|
| "What December projects" · "Income, projected the same way" | "Estimated spending in December 2026" · "Estimated income in December 2026" |
| "December's projected spending, category by category" · "December's projected income, category by category" | "By category" (both) |
| "The projected figure taken apart. For each category it is the average of the three complete months behind the horizon, less the average committed amount of those same months — so a bill already counted as committed is never counted a second time. The eleven figures below sum to December's −$2,160.00" | "What each category usually spends, less the bills already counted." |
| "Projected income is computed from the `INCOME` categories exactly as spending is — the same three complete months, the same subtraction, the same scaling for the month still running." | "The same arithmetic as spending, over your income categories." |
| Columns: Category · 3-month average · Less committed · Projected for December | Category · 3-month average · **Already counted** · **Estimated** |
| "NETFLIX is committed" | "includes NETFLIX" |
| "Eleven categories" · "Two income categories" | "Total (11 categories)" · "Total (2 income categories)" |
| the long rule notes (scaling, noughts, how many months, never negative) | "Averaged over Aug–Oct 2026." + "Only the 16 days left in November are estimated." + "Housing isn't listed: its bills already account for all of it." + "A bill already counted isn't counted twice." |

### 4.3 What is not counted (`excluded.html`)

| Now | Becomes |
|---|---|
| "What is not counted" | "What's left out" |
| "A committed figure is as much about what it leaves out as what it holds. Four things keep an occurrence out of it, and one of them is not an absence at all." | "Bills the forecast doesn't count, and why." |
| "The four ways an occurrence is not counted" | removed — the table is the page |
| Columns: Occurrence · What happened to it · Counted as committed | Bill · Why it isn't counted |
| "paid by a transaction" + "no — it already happened" | "Already paid" |
| "skipped by Sam Rivera on 3 Dec 2026" + "no — a member said so" | "Skipped by Sam on 3 Dec 2026" |
| "its bill is paused" + "no — the whole bill contributes nothing" | "Bill is paused" |
| the row "A bill on an account this member may not read · invisible to this member · no — and the answer says nothing about it" | **removed.** `FCT-R14` and `SPD-R12` ask that an account the member may not read is not reported as missing at all, and a row about it is the opposite of that: the screen draws nothing, so the mock draws nothing. |
| the two-sentence note | "A bill's amount is the one it expects now. An overdue date is still counted, in this month." |
| "The one that counts although it looks past" | "Overdue, still counted" |
| "yes — it counts in the month in progress" | "counted in November" |
| "Nothing is overdue in the month in progress, so no date is counted for overdue reasons." | "Nothing is overdue." |

### 4.4 One insight, taken apart (`insight.html`)

| Now | Becomes |
|---|---|
| "Why Shopping is above its usual" | "Spending more than usual: Shopping" |
| "One finding taken apart: everything an insight carries, and the subtraction its estimate is. Its rows are on the evidence behind it." | "Found 16 Dec 2026. Last synced 16 Dec 2026, 06:00. **See what it's based on**" |
| "The sentence the engine wrote, carrying the figures of its own evidence — never a figure without the rows behind it." | removed |
| "The estimate." + "Worked out from the rows it rests on, not guessed" | **Could save** + "Worked out from the transactions below." |
| "What has gone out in Shopping this month, less the same point in the last three complete months. It is a monthly estimate in whole cents, and it is not money already saved." | "An estimate for a month, not money already saved." |
| "A savings estimate is optional; this rule always gives one, because the excess above the baseline is the whole of its finding." | removed |
| the rows Rule · Severity · Confidence · Raised · The data behind it · Identity | **How sure** (the confidence sentence) · **Found** (the time) · **Data from** (the last sync). Rule, Severity and Identity go: the type is the page's own title, the severity is the pill above it, and an id means nothing to a member. |
| "Identity: id b41d0e2a-…, kept when its evidence changes…; deduplication key CATEGORY_ABOVE_USUAL:category=shopping:month=2026-12" | removed |
| the table "The two ways you could hide it" (Act · What it does, for you · What brings it back) | removed, replaced by the fields and the one line below |
| (new fields) | **Reason (optional)** — "Saved with your answer" · **Snooze for (days)** — "Up to 90" · **Dismiss** / **Snooze** |
| (new line) | "Dismiss hides it for you until something about it changes. Snooze hides it for you for the days you choose. Neither changes your household's money." |
| "the evidence behind it" | "what it's based on" |

### 4.5 What it's based on (`evidence.html`)

| Now | Becomes |
|---|---|
| "The evidence behind one finding" | "What this is based on" |
| "Shopping, December 2026 — the rows the finding rests on and the arithmetic its estimate is. Nothing here is a summary of the data: these are the rows (the finding itself)." | "The transactions and months behind an insight." |
| "What has gone out, and what it is measured against" | "Dec 2026, so far" |
| "December so far, in Shopping — three rows, and the sum the sentence names" | "3 transactions" |
| Columns: Date · Transaction · Amount, with "Rewards Card · tx_8f21c9" | Date · Description · Amount — the stored id goes |
| "Three rows" + "the $400.00 of the sentence" | "Total · −$400.00" |
| "The three complete months, the 1st to the 16th of each — and their average" | "The same days in each of the last three months" |
| Columns: Month · 1st to the 16th · Spent | Month · Days · Spent |
| "Average of three" + "the $300.00 of the estimate" | **Average** · −$300.00 |
| the two-sentence note about ids and reading rather than recomputing | "Every row opens the transaction it names." |
| "What the estimate is" | **Could save** |
| "a month, an estimate" | "a month — an estimate, not money already saved" |
| the three-sentence note | removed |

### 4.6 How insights are found (`rules.html`)

| Now | Becomes |
|---|---|
| "What each rule looked at" | "How insights are found" |
| "The six rules of version 1, one card each: the bar a rule has to clear, what it found in this household, and what it withheld. A rule with no card on Insights is a rule that looked and found nothing." | "Six kinds of insight. Spendle looks for all of them after each sync. A kind with nothing under it found nothing for you." |
| each threshold sentence, beginning "looks for…" | "when a bill's price goes up" · "when two subscriptions in one category are within 25% of each other" · "when a category is at least 25% and $50 above your usual for this point in the month" · "when one bill is paid twice in its own period" · "when a charge repeats in the last 60 days and isn't a bill yet" · "when bank fees pass $50 in three months" |
| "1 raised · 0 withheld" | "1 open · 0 hidden" |
| the "Silent" pill and its paragraph | **Nothing found** (the pill alone) |
| the closing note ("Six rules ran, six findings were raised, and thirteen things were looked at and withheld: ten categories under their own baseline and Travel 20 per cent above but only $20.00 more…") | removed |
| "Every button here is one of the two acts; none changes money, none is drawn disabled" | "No button here changes your money." |
| "Six insights · 4 open" and "$146.00 a month" | kept — the list's own words, which D47 approved |

---

## 5. Settings

### 5.1 Household (`household.html`)

| Now | Becomes |
|---|---|
| "The settings this household runs by. Every member sees them; only an active Owner may change them, and every change is written down." | "The settings this household runs by. Every member sees them; only an Owner can change them." |
| "Five settings, and the whole of what an Owner may change about this instance. The currency is fixed at USD for this version and is not a field." | removed |
| hints: "What the screens and the printed links call this household." · "Every date a member reads, every month boundary and every job time is this zone's. Changing it moves dates that have already happened, so it is shown and confirmed on its own before it takes effect." · "The hour of the household's own day the bank connection is read. A day whose hour has passed is caught up once, not once for every day missed." · "The hour the daily backup runs, in the same zone. The last fourteen are kept and the oldest of them is deleted by the retention pass." · "Off by default. Turned on for debugging, the log carries the figures it otherwise leaves out — amounts, descriptions and account names. A credential is redacted at every level, and this change is a record like the others." · "Fixed at USD for this version. It is drawn here so nothing changes quietly; no request can set it." | "Used for every date, month and scheduled time." · "When Spendle checks your bank each day." · "When the daily backup runs, in the same time zone. The last 14 are kept." · "Logs include amounts, descriptions and account names. Keys and passwords are never logged." · "**Fixed at USD for this version.**" |
| the field names Name · Time zone · Hour of the day · Detail in the log · Currency | **Household name** · **Time zone** · **Sync hour** / **Backup hour** · **Detailed logging** · **Currency** |
| "Off — normal level" · "On — the log carries the figures" | **Off** · **On** |
| "Save changes" / "Discard" | **Save** / **Cancel** |
| "The settings have been saved" and "Every change is one record in the audit trail." | "Saved." |
| "Only an Owner changes these" and "Your role is Member, and changing household settings is an Owner's. You can read every value on this page." | "Only an Owner can change these." |
| "What a change leaves behind" and its two-sentence note | "**Recent changes**" — and nothing else |
| "Where the backups go" (three sentences naming the cipher text, the key and `docs/operations.md`) | "Backups run daily at the backup hour and the last 14 are kept. The encryption key is **not** in a backup, so keep it somewhere of its own — a backup cannot open a bank connection without it. `docs/operations.md` has the command." |
| "The settings did not load" and "The request failed before it answered. Nothing on this screen has changed." | "Couldn't load settings." — **Try again** |
| "Changing the time zone is the one setting that asks twice…" | "Changing the time zone asks you to confirm." |

### 5.2 The time zone dialog (`time-zone.html`)

| Now | Becomes |
|---|---|
| "Change the display time zone?" | "Change time zone?" |
| "From America/New_York (Eastern Time, UTC−05:00) to America/Chicago (Central Time, UTC−06:00). Nothing has been saved yet. These are the three things that move…" | "**From** America/New_York → **To** America/Chicago. Nothing has changed yet." |
| "Month boundaries — a transaction at 00:30 on 1 December" | "A payment just after midnight lands in a different month" |
| "And one that stays where it is — 23:30 on 30 November" | "A payment before midnight stays where it is" |
| "Days remaining in November, read at 00:30 on 16 November" and "A day is difference in the household's own zone, so the count moves at the boundary" | "Days left in the month" and "Counted in your time zone" |
| "Which month the dashboard opens on, read at 00:15 on 1 December" | "Which month the Dashboard opens on" |
| "What this does not do" and its two sentences | "**Saved dates don't move.** They are shown in the new time zone, so a payment near midnight may land on a different day. The daily sync and backup keep their own hours." |
| "Confirming writes one audit record naming you, the setting, America/New_York and America/Chicago." | "Saving writes one line to the Activity log." |
| "Keep America/New_York" / "Change to America/Chicago" | **Cancel** / **Change time zone** |

### 5.3 Export (`export.html`)

| Now | Becomes |
|---|---|
| "Everything you may read, as CSV files in one ZIP. It is a copy rather than a lock-in: Spendle holds nothing back that you can see on a screen." | "Everything you can see in Spendle, as CSV files in one ZIP." |
| "One ZIP, made when you ask for it. It holds the accounts you may read, and everything that hangs off them; nothing of an account you may not read appears in any file, and the export does not say that such an account exists." | "Made when you ask for it. Nothing about an account you may not read appears in any file." |
| file descriptions: "each account you may read" · "a balance a day" · "every transaction, with its dates" · "the parts a transaction was split into" · "the two sides of a transfer" · "the set, with its kinds" · "the mapping rules" · "each bill and its cadence" · "what was paid, and when" · "what a bill's amount did" · "every column, described" · "the household's members" · "the settings and the log level" · "the acts, newest first" | "your accounts" · "one balance per day" · "every transaction" · "split parts" · "both sides of a transfer" · "your categories" · "the rules that assign categories" · "your bills" · "due dates and payments" · "price changes" · "what every column means" · "your household's members" · "the settings" · "your activity log" |
| "Read as Sam Rivera (Owner), 15 Nov 2026 at 15:02 · America/New_York." | "Read as Sam Rivera (Owner), 15 Nov 2026 at 15:02." |
| "Download the ZIP" | **Download** |
| "What is never in it": "A password hash" · "A session token, or its hash" · "An invitation or reset token, or its hash" · "The SimpleFIN Access URL in clear" · "The encryption key" | **Never included**: "Passwords" · "Sign-in sessions" · "Invite and reset links" · "Your bank login" · "The encryption key" |
| the "Never" pills | removed |
| "The member list carries a name, a login name, a role, a status and the dates that matter — and nothing a person could sign in with. A file is a copy of what a member may read, not a copy of the instance's secrets." | "A file is a copy of what you may read, never of Spendle's own keys." |
| "The README inside" and its two sentences, and the sample CSV line "amount minor units, signed: negative is money out" | "**The README inside** Every file is described inside the ZIP. `amount` is in cents: negative is money out." |
| "Exporting the same data twice gives the same rows in the same order, so two archives can be compared line by line." | removed |
| "A ZIP of this household is about 1.1 MB and takes a moment to make, so the download starts as a file rather than as a page…" | "The ZIP is about 1.1 MB and takes a moment to make." |

### 5.4 Members (`members.html`)

| Now | Becomes |
|---|---|
| "Who may use this household, what each of them may do, and the invitations that are still waiting. A household holds at most 25 members." | "Who can use this household and what each of them can do." |
| caption "The household's members, deactivated ones included" | "Members" |
| the column "These controls" | blank heading (the row's own buttons say what they do) |
| a deactivated row: the word "Deactivated" and the pill beside it | the pill alone |
| "Reset link" · "Create a reset link" | **Reset password** |
| "Invite a member" · "Role for the invited member" · "Create invitation link" | **Invite a member** · **Role** · **Create invite link** |
| "Pending invitations — 2 of 50" | "Invitations" |
| an invitation's raw state ("Member · PENDING · expires 3 Dec 2026") | "Member · **waiting** · expires 3 Dec 2026" |
| "Reset requests — 1" | "Password reset requests" |
| "Rowena Alvarez asked on 29 November 2026 at 14:02, without being signed in. Spendle sends no email, so an Owner turns the ask into a link." | "Rowena Alvarez asked on 29 Nov 2026 at 14:02. Spendle sends no email, so an Owner makes the link." |
| the one-time link box: "Shown once. Copy it now: Spendle stores only a hash of it and cannot show it again." | "Copy it now — Spendle can't show it again." |
| "The invitation link" / "The reset link" | "Invitation link" / "Password reset link" |
| "A link carries Member or Viewer and never Owner. At most 50 invitations wait at once, and none once the household holds 25 members." | "Invitations are for a Member or a Viewer, never an Owner." |
| "An invitation expires seven days after it is created, and revoking one stops its link working at once." | "An invitation expires after seven days." |

### 5.5 Your profile (`sessions.html`)

| Now | Becomes |
|---|---|
| "Profile & sessions" (rail and heading) | **Your profile** |
| "You sign in as sam. Your display name, your time zone and your password are yours to change; nothing else about you is." | "You sign in as **sam**." |
| "Your profile" | "Your details" |
| "Your dates and times use this zone." | "Every time you read is shown in this zone." |
| "Change the password" | **Change password** |
| "A session ends after fourteen days without use, or thirty days in total, whichever comes first." | "A session ends after 30 days, or after 14 days without use." |
| the sessions table's "Browser · Last used · Ends by · Actions" | "Browser · Last used · Ends · —" (the raw session id column goes) |
| "192.168.1.24 · this session" | "192.168.1.24 · this device" |
| "You are here" | "This device" |
| "End" / "End all other sessions" | **Sign out** / **Sign out everywhere else** |

### 5.6 Activity log (`audit.html`, phase-01's own and phase-09's)

| Now | Becomes |
|---|---|
| "Audit trail" (rail, heading, the phase-01 sheet) | **Activity log** |
| "Every act this household has recorded, newest first, with the member who did it and the time it happened. Nothing here can be changed or deleted." | "Everything that has happened in this household, newest first." |
| "What was done to this household's membership, by whom and when. Only an active Owner may read this page, and nothing here can be changed or deleted." | "Everything that has happened in this household, newest first." |
| the filter "Kind of act" / "Every kind of act" | **Activity** / **All activity** |
| the filter "Member" / "Everyone" | **Who** / **Everyone** |
| the kinds "Sign-ins and lockouts" · "Invitations and resets" · "Roles and status" · "Connections and syncs" · "Backups and jobs" | **Sign-ins** · **Invitations and passwords** · **Roles and members** · **Bank connections** · **Backups** |
| "Three records, newest first." / "Showing 4 of 200 records, newest first." | "4 of 200 records, newest first." |
| "Only an Owner reads the audit trail" + "Your role is Member. Ask an Owner if you need to see what was done and when." | **Only an Owner can read this** + "Your role is Member." |
| "Recovered the household: ran the recovery command for sam" | "Recovered access for sam" |
| a narration settings change, which the screen shows as "An act was recorded: narration_settings_changed" | "Changed an AI summary setting" — the sentence that was missing (defect 4) |
| "No act matches that." | "Nothing matches these filters." |

### 5.7 Connections (`connections.html`, `failure-states.html`)

| Now | Becomes |
|---|---|
| "The banks Spendle reads from. A connection is read-only: it can bring balances and transactions in, and it can never move money." | "The banks Spendle reads from. Spendle can read your accounts and never move money." |
| "Accounts fed by them" · "Syncs every day at" · "Last sync" | **Accounts synced** · **Syncs daily at** · **Last sync** |
| totals: the count of what is not active, "1 active · 0 not" | **"1 active · 0 inactive"**, the member's request of 2026-12-09 (below) |
| the note about the server's schedule and the household's zone | removed |
| card line "Created 3 Nov 2026 by Sam · 3 accounts mapped" | "Added 3 Nov 2026 by Sam · 3 accounts" |
| the card's duplicate short line "Syncing normally" beside the state pill | removed — the pill and the sentence are enough |
| "Last successful sync 29 Nov 2026, 06:14 · last attempt 29 Nov 2026, 06:14 — succeeded" | "Last sync 29 Nov 2026, 06:14" |
| "Last attempt" / "Reported by the bank" / "Accounts mapped" | **Last try** / **Reported by the bank** / **Accounts** |
| "6 accounts · 3 mapped · 1 ignored · 2 not tracked" | "6 found · 3 synced · 1 ignored · 2 not set up" |
| "no longer reported" | "no longer at the bank" |
| the note "A manual sync is allowed once an hour per connection… The control is bound by the server, not by this screen." | "You can sync once an hour." |
| outcome words: "succeeded" · "refused: the bridge's subscription has lapsed" · "refused: the credential is no longer accepted" · "the bank did not answer" · "the answer could not be read" | **worked** · **refused — the bridge subscription has lapsed** · **refused — the bank no longer accepts the sign-in** · **the bank didn't answer** · **the bank's reply wasn't readable** |
| the staged panel: "Claimed, and not called yet. Validating makes one call that proves the credential works; abandoning deletes the staged credential and takes Northfield Bank with it." | "Not checked yet. **Check connection** makes one call to prove it works; **Remove** deletes it." |
| "Validate" / "Abandon" | **Check connection** / **Remove** |
| "Use a new setup token" / "Connect this bank again" | **Reconnect** |
| the Disconnect panel (two long sentences about the credential, the audit trail and the accounts' history) | "Spendle forgets the bank's sign-in and stops syncing. The accounts and everything in them stay exactly as they are." — **Disconnect Northfield Bank** / **Keep it** |
| "Add a connection": "You hold 2 of the 5 connections a household may have. Adding a third is these three steps and one outbound request." and the three numbered steps | "2 of 5 connections used. Get a setup token from SimpleFIN Bridge, paste it below, and connect." |
| the Setup token hint ("The token is Base64. Spendle decodes it to one claim address, accepts it only if that address is `https`, and sends the token nowhere else.") | removed |
| "Claim this token" | **Connect** |
| "The answer is the Access URL, which is stored encrypted and never shown again — not here, not masked, not anywhere." | "Your bank sign-in is stored encrypted and never shown again." |
| "No connections yet" + "Spendle works without one: a manual account, an imported file and a hand-entered transaction all live here already." | "No banks connected" + "You can still add an account by hand or import a file." |
| "The connections could not be read" + "The API refused this request (500)." | "Couldn't load connections." |
| "A connection belongs to an Owner, and the runs of one are an Owner's to read. A member's Settings has four items, and a Viewer's the same four." | removed |
| failure-states sheet: "The last run finished on time and nothing needs doing. Spendle asks the bank once a day, because the protocol asks an application to poll no more than daily." | "Everything is working. Spendle checks the bank once a day." |
| "The bank did not answer on time. Nothing was lost, nothing was changed, and Spendle will try again at the next daily run." | "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync." |
| "The Bridge answered 402: this is a billing problem at SimpleFIN, not a fault in Spendle." | "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN, not a fault in Spendle." |
| "The bank answered 403, so the credential Spendle holds is no longer accepted." | "The bank refuses the sign-in Spendle holds. Only a new setup token fixes it." |

**The member's second request of 2026-12-09: the count that is not active says *inactive*.** Their
words, beside a picture of the row: *"change 'not' to 'inactive'."* The first pass had shortened *not
active* to *not*, which reads as a stray negative rather than a state, and the mock beside it said
*1 needs attention*, which names one of the four non-active states for all of them. The word is
**inactive** for every connection that is not active — *needs attention*, *payment due*, *needs
re-attach* and *disconnected* alike — and it is a summary word rather than a state's own, because the
five state words of section 6 each name one state and only a connection in the first of them is active.
`connections.html` says **2 active · 1 inactive** now, so the drawing and the screen count the same
things in the same word. No requirement changes: a `SHALL` never named this total.

### 5.8 Choose accounts (`map-accounts.html`)

| Now | Becomes |
|---|---|
| "Map accounts" (heading, sub-navigation, every link) | **Choose accounts** |
| "Northfield Bank reports six accounts. Spendle tracks the ones you map, and it syncs nothing else." | "Northfield Bank reports 6 accounts. Spendle syncs only the ones you add here." |
| totals: "Reported by Northfield Bank · Mapped · Ignored · Not tracked · Reported again by Coastal" | **Found · Added · Ignored · Not added · Also at Coastal** |
| the note naming source ids and the seventh row | "Last checked 29 Nov 2026, 06:14." |
| columns: Reported account · Reported by · Currency · Balance reported · In Spendle · Actions | Account · Currency · Balance · **In Spendle** (the "Reported by" column goes: every row here is that bank's) |
| "source id 1291-8823" | removed |
| "checking · shared · Sam · syncing" | "synced · shared · Sam" |
| "Ignored · nothing created · can be mapped later" | "Ignored — you can add it later" |
| "Not mapped · nothing stored" | "Not added" |
| "Already mapped from Northfield Bank" + "only the first mapping syncs" | "Already synced from Northfield Bank" |
| "Refused: this household keeps its money in USD" + "cannot be mapped" | "In EUR, and this household keeps its money in USD" |
| "Map" / "Unmap" / "Ignore" | **Add** / **Stop syncing** / **Ignore** |
| "Map Rainy Day Savings" panel: "Mapping creates one new linked account in Spendle and remembers the bank's own id for it. Its balance and transactions arrive with the next sync." | "Add Rainy Day Savings: it becomes a Spendle account, and its balance and transactions arrive at the next sync." |
| hints: "The bank calls it \"Rainy Day Savings\", and the name is yours to change — it is a Spendle account like any other." · "The source reports a name and a currency and no type, so this starts at Checking and is yours to set." · "The owner answers \"whose account is this\"; a Viewer's access is decided by the account's visibility, not by this field." | "The bank's name for it, and yours to change" · "The bank doesn't say which type this is" · "Who the account belongs to" |
| "Visibility": "Shared — every member of the household may see it" / "Private — only you, and the members you grant" | **Shared** — everyone in the household · **Private** — only you and the people you choose |
| "Currency: USD — the bank's own · not an input" | "Currency **USD**" — the bank's own, and not a field |
| "Create the account" / "Ignore this account instead" | **Add account** / **Ignore** |
| "Nothing reported yet" + "The bank answers with its account list on the first sync. Nothing is stored until you map an account, and an account you ignore creates nothing at all." | "Nothing yet" + "The bank sends its account list on the first sync." |
| "The reported accounts could not be read" + "The API refused this request (500)." | "Couldn't load these accounts." |

### 5.9 Sync history (`run-history.html`)

| Now | Becomes |
|---|---|
| "Run history" (heading, sub-navigation, every link to it) | **Sync history** |
| "The last 30 syncs of Northfield Bank, newest first. Every run leaves a record here, whether it worked or not." | "The last 30 syncs of Northfield Bank, newest first." |
| totals: "Last run · Outcome · Next run · Manual sync allowed from" | **Last sync · Result · Next sync · Sync by hand from** |
| the note "The window a run asks for covers 7 days before the last successful sync, so a transaction that posts late is still caught." | removed |
| "Ran at 09:00 today" and its two sentences | "Started by Sam at 09:00: 2 transactions added, 1 duplicate." |
| "A run is in progress for Coastal Credit Union" + "A second request for the same connection while one is running is refused, and only the first is recorded as a run." | "Coastal Credit Union is syncing now." |
| columns: Started · Ended · Outcome · Added · Updated · Duplicates · Rejected · Snapshots · What happened | Started · **Result** · **New** · **Skipped** · **Rejected** · **Balances** · What happened |
| "A quiet day: no new transactions." | "Nothing new." |
| "402 from the bridge — the SimpleFIN Bridge subscription has lapsed." + "Not retried · nothing deleted · a billing problem." | "The bridge's subscription has lapsed. Nothing is retried until it is paid." |
| "The bridge did not answer: the call did not finish inside the deadline." + "Three tries · nothing stored, nothing changed." | "The bridge didn't answer in time, after three tries." |
| "The answer could not be read: it held no accounts list." + "Nothing stored, nothing changed." | "The bridge's reply couldn't be read." |
| "Showing 8 of the last 30 runs · runs older than 30 are not kept" | "8 of the last 30 syncs" |
| the panels "What a run records" and "What a run never holds" | "A run records its times, its result, the counts above and the bank's own error text. It never records a transaction description or a bank sign-in." |
| "No runs yet" + "A connection that has been claimed and validated but never synced has this screen empty and its first run ahead of it. A first sync asks for the last 90 days" | "No syncs yet" + "The first sync brings in the last 90 days." |
| "The runs could not be read" + "The API refused this request (500)." | "Couldn't load sync history." |

### 5.10 Categories (`categories.html`)

| Now | Becomes |
|---|---|
| the sub-navigation item "The set" | **Categories** (the page's heading is already Categories) |
| "The buckets every transaction belongs to. Every member of the household reads the same set, with the same names and colours." | "Group your spending and income. Everyone in the household shares the same list." |
| totals: "Categories 14 of 100 · Income · Expense · November, covered · Uncategorized this month" | **Categories 14 of 100 · Income · Expense · Transactions this month · Uncategorized this month** |
| the note ("November 2026, in the household's own zone America/New_York, over the 214 transactions… from one computation rather than three…") | removed |
| "The set" heading over the table | removed |
| columns: Category · Kind · Spent this month · Income this month · Named by rules · Actions | Category · Kind · **Spent** · **Received** · **Rules** |
| "Health — shares its colour with Groceries" | "shares a color with Groceries" |
| the "Uncategorized" row's sub-line "a state, not a category row" | "not a category" |
| "5 transactions this month · To review" | "5 this month · **To review**" |
| the note under the table ("Fourteen categories is what setup creates… a refund reduces spending rather than counting as income") | "Setup starts you with fourteen. You can rename, recolor or delete any of them, up to 100 in all." |
| "New category": "An active Member may create one; a Viewer may not. The name is unique in the household without regard to case, across both kinds." | "A new category for spending or income." |
| "1 to 40 characters. \"groceries\" would be refused: the name is taken" | "Up to 40 characters, and unlike any other name you have" |
| "Kind · Fixed at creation" and "A category is income or expense and never changes kind, so the kind is a fact and not a control." | **Kind** and "Can't be changed later" |
| "Eight colours, from the project's chart palette. Two categories may share one, so no colour is reserved." | "Two categories can share a color." |
| "Create category" | **Add category** |
| the panels "Rename or recolour", "Delete a category" and their hints | "Rename" / "Recolor" / "Delete", with "Renaming keeps every transaction, rule and bill it names." · "Used by 12 transactions, 1 rule and 3 bills. Everything that names it moves to the category you pick." · "Another category of the same kind, or uncategorized." |
| the refused-delete panels "Those are different kinds" and "No target was given" | "Kinds must match" · "Choose where they go" |
| "Read only" + "A Viewer cannot create, rename, recolour or delete a category, and cannot create, change, pause or delete a rule." | "**View only.** You can read the list, and not change it." |
| Empty: "No categories yet" + "Setup creates fourteen, and a household may delete them all and start again. Until one exists, every transaction is uncategorized." | "No categories yet" + "Every transaction is uncategorized until you add one." |
| "The categories could not be read" + "The API refused this request (500)." | "Couldn't load categories." |

**The member's amendment of 2026-12-09: the spelling is American, and two rows line up.** Their words:

> "…change the name of the 'Recolour' button to 'Recolor' and change the title in the table from
> 'Colour' to 'Color'."

Every word a member reads in this area now spells it the American way: the new-category field is
**Color**, the row's button is **Recolor**, the recolour panel's own button is **Save color**, the
swatches are named *Color Violet* through *Color Slate*, the sentence under them is *Two categories can
share a color.*, the note under the table reads *You can rename, recolor or delete any of them*, and the
mock's own sub-line beside Health is *shares a color with Groceries*. **No other area of the application
says *colour* in anything a member reads** — it is this area's word alone — so no other screen's words
move, and the spelling of our own comments and of this sheet's prose is unchanged. No requirement
changes: a `SHALL` never named a spelling.

**The same message asked for two drawings to line up**, which is not a word and so has no row above: on
**New category** and on the Activity log's filter bar, every title stands on one line and the boxes, the
swatches and the buttons stand in one band under them. No requirement covers where a control sits, so
this is a drawing corrected as the member asked rather than a requirement met; both sheets were redrawn
and re-rendered, and `PLAN.md`'s progress note names the test that holds the two rows level.

### 5.11 Rules, the rule editor and applying a rule

`rules.html`, `rule-editor.html`, `apply-to-existing.html`.

| Now | Becomes |
|---|---|
| "What gives a new transaction its category. A rule runs when a transaction is created, and only when it carries no category at that moment." | "Rules give new transactions a category automatically." |
| totals: "Rules · Active · Paused · Categories no rule names" | **Rules · Active · Paused · Categories without a rule** |
| the note ("Rules are tried in priority order, lowest first, and the first match wins… A rule never overwrites a category a member has set") | "Lower numbers run first and the first match wins. A rule never changes a category you set yourself." |
| columns: Priority · Rule · Category · State · Actions | **Order · Matches · Category · Status** — and no last column |
| "Contains TRADER JOE" | "Name contains TRADER JOE" |
| "Amount between −$200.00 and −$10.00" | "Amount −$200.00 to −$10.00" |
| "Apply to existing" | **Apply to past transactions** |
| the notes under the table (conditions, case and punctuation, the paused priority-60 rule) | "Every condition must match. Matching ignores case and punctuation." |
| "No rules yet" + "Every new transaction lands in To review until someone categorizes it. A rule is how that stops being a daily job." | "Nothing here yet" + "Transactions wait in To review until a rule or a person gives them a category." |
| "The rules could not be read" + "The API refused this request (500)." | "Couldn't load rules." |

### 5.12 The rule editor (`rule-editor.html`)

| Now | Becomes |
|---|---|
| "Priority 10 of 7 rules. A transaction matching every condition below is stored with Groceries, and the rules after this one are not tried for it." | "Transactions that match every condition below get Groceries." |
| "Category it assigns" · "Priority" · "State" | **Set category to** · **Order** · **Status** |
| "Lowest is tried first, and one priority belongs to one rule. Taken: 10, 20, 30, 40, 50, 60, 70." | "Lower numbers run first. Taken: 10, 20, 30, 40, 50, 60, 70." |
| "Pause this rule" and "A paused rule is skipped for new transactions, and what it matched before stays as it is" | **Pause rule** and "Paused rules are skipped." |
| "Conditions" + "Every condition has to hold. A description test, a payee test, an amount range and an account are the four kinds, and one rule may hold several." | **Conditions** + "All of them must match." |
| the four add buttons: "Add a description test" · "Add a payee test" · "Add an amount range" · "Add an account" | **+ Description** · **+ Payee** · **+ Amount** · **+ Account** |
| "An amount range has a minimum and a maximum, either of which may be left out" | "Leave either end of an amount blank." |
| "What a match is compared against" + its note | "How matching works" + "Matching ignores case, punctuation and extra spaces. Your transaction text is never rewritten." |
| "Applying this rule to what already exists" + its three sentences | "Apply this rule to past transactions" + "Nothing changes until you confirm, and you see the count first." |
| "Saving this rule" + "Saving changes what happens to transactions created from now on. It does not touch a transaction already stored, and it does not overwrite a category a member has set" | **Save** — and the note goes |
| the refused panels "Priority 20 belongs to \"Contains TRADER JOE\". One priority, one rule" · "No conditions" · "Amount range" | "Order 20 is taken" · "A rule needs a condition" · "The minimum is above the maximum" |
| "This rule could not be read" + "The API refused this request (404)." | "Couldn't load this rule." |

### 5.13 Applying a rule to past transactions (`apply-to-existing.html`)

| Now | Becomes |
|---|---|
| "Apply \"Starts with WHOLE FOODS\" to existing transactions" + "A rule applies to new transactions by itself. This is the second act: giving it to the ones already stored, with the count in front of you first." | "Apply this rule to past transactions" + "Check what will change, then apply." |
| "The report, which changes nothing" + "This is the answer to the first request. Nothing has been written yet, and asking again would return the same figures." | "What will change" + "Nothing has changed yet." |
| figures: "Transactions it would change · Skipped, a member set the category · Skipped, it carries a split · Already carrying Groceries · Accounts it looked at" | **Will change · Skipped — set by hand · Skipped — split · Already Groceries · Accounts checked** |
| the paragraph "The 5 are skipped for two reasons…" (which also describes what the member may not see) | "5 are skipped: 3 have a category you set yourself, and 2 are split transactions." |
| "The confirmation, which is the second request" and "Applying changes all 35 transactions in one go." | "You can undo this straight after." |
| "Apply to 35 transactions" | **Apply to 35 transactions** (kept) |
| "The result, and the undo" + "After the second request: 35 transactions now carry Groceries and 5 were skipped." | "Done" + "35 transactions now have Groceries. 5 were skipped." |
| the table "The 5 it would skip" (Date · Description · Carries · Because) and each row's monospace transaction id | **removed** — the counts above already say why, and an internal id tells a member nothing |
| "Undo this application" | **Undo** |
| "Nothing to apply" + "Every transaction this rule matches either already carries its category or carries one a member set. The rule still runs on transactions created from now on." | "Nothing to apply" + "Every matching transaction already has this category." |
| "This is a Member's act" — a Viewer's refusal | "Only Members and Owners can do this" |
| the panel "Undoing one application" + its two sentences | "Undo puts every category back the way it was." |

### 5.14 AI summaries (`settings.html`, `calls.html`, `preview.html`, `states.html`)

| Now | Becomes |
|---|---|
| "Narration" (the rail item, the page's heading, the card's fallback) | **AI summaries** |
| "The optional written summary of a month, made by a language model the household points at. This is the only feature of Spendle that sends anything to a system the household does not own." | "An optional written summary of your month, from an AI service you choose. It is the only feature that sends anything outside Spendle." |
| "Off in every new install, and off until an Owner turns it on and confirms what would be sent. A base URL and a model left empty are what \"off\" means in the environment." | removed |
| "Narration is off — nothing has been sent" + "No request has left this instance, and none will until the switch below is on. No summary is shown on any screen while it is off." | "**AI summaries are off.**" + "Nothing has been sent, and none will be until you turn them on." |
| "Narration is on" + "A summary is made only when a member asks for one, from that member's own figures. Nothing is sent on its own." | "**AI summaries are on.**" + "A summary is made only when you ask for one, from your own figures." |
| field labels: Narration · AI narration · Base URL · Address · Model name · Model · Key · Daily limit · Narrations a day | **AI summaries** · **Service address** · **Model** · **Key** · **Summaries a day** |
| the Address hint (OpenAI-style chat completion, Ollama, `http://` loopback) | "Any service with an OpenAI-compatible chat address. Plain `http://` works only for a service on your own network." |
| the Model hint | "The name the service lists. It is shown on each summary." |
| the Key hint | "Saved encrypted, and never shown again. Leave it empty for a service that needs no key." |
| "A saved key is shown as **saved**: its value is never sent back to a browser, and it is stored encrypted with this instance's key." | "A saved key shows as **saved**." |
| the Daily limit hint | "Counted each day from midnight in your time zone. 20 is where a new household starts." |
| "Only an Owner changes narration" + "Your role is Member. You can read these settings, and you can ask for a summary of your own figures — a Viewer can too. Changing a setting is an Owner's." | "**Only an Owner can change these.**" + "Anyone can ask for a summary of their own figures." |
| "What a change leaves behind" + its three sentences about the key | "**Recent changes**" + "The key itself is never recorded." |
| "Recent calls" + "One row per call that reached the provider: its time, the member who asked, the model, the tokens and the outcome…" | "**Recent requests**" + "Last 30 days." |
| the column "Payload fingerprint" | **Fingerprint** (kept: `LLM-S19` names it) |
| a row's token split "1,284 tokens · prompt 1,000 · completion 284" | "1,284 · 1,000 in · 284 out" |
| the lists "What a row holds" and "What a row never holds" | one line: "A row keeps the time, who asked, the model, the token counts, the result and a fingerprint. It never keeps what was sent, the summary, your key, or any name." |
| "A member asking again for the same figures on the same day leaves no row: the stored answer is returned and no call is made…" | "Asking again for the same figures on the same day returns the stored answer: no new request is made." |
| "Call records is the full sheet." and the closing paragraph about narration changing nothing | removed |
| preview dialog: "Narration — The optional written summary of a month. Nothing has been sent yet." | "**AI summaries** — nothing has been sent yet." |
| "The settings page, with **Preview the payload…** just pressed… the switch stays off until the button at the bottom of it is used." | "Turn them on by checking what would be sent." |
| "Preview the payload…" / "Show the payload…" | **Review and turn on…** |
| "Built from this household's own figures, read at 15 Nov 2026, 15:00, zone America/New_York. Nothing has been sent." | "Built from your own figures on 15 Nov 2026. Nothing has been sent." |
| "The exact request body — POST https://api.example.com/v1/chat/completions · Fingerprint 9f2c1d84a6be7c0e…" | "**What is sent**" — the address and the fingerprint stay, with no sentence around them |
| "Sent with it, as the instruction the model is given:" | "Sent with it, as the instruction:" |
| the lists "In the body" / "Never in it" | "What is in it" / "What is never in it" |
| "Confirming carries the fingerprint beside the body. If the figures move before you confirm, the body is built again…" | "If your figures change before you confirm, the new body is shown first." |
| "Confirm and turn on" | **Turn on** |
| summary card states: "Narration is off" + "Nothing is drawn at all: no card, no skeleton, no request… An Owner turns it on in Settings → Narration, and only after seeing the payload." | "AI summaries are off" + "An Owner turns them on in Settings → AI summaries." |
| "The daily limit is reached" + "Counted on the server, in the household's own zone, and refused with the time it lifts rather than with a bare refusal." | "**20 of 20 summaries made today**" + "The limit resets at midnight, 16 Nov 2026, 00:00." |
| "The payload has to be seen first" + "Look at what would be sent and confirm it. If the figures have moved since the last preview…" | "**See what would be sent first.**" + "If your figures change, the new body is shown before anything is turned on." |
| "Summary unavailable" + "The AI service didn't answer. Try again later." · "This summary was discarded" + "It mentioned an amount that isn't on this page, so it wasn't shown." | kept — they already read plainly |

---

## 6. What the server says

Every sentence below is written by the API and shown on a screen, so it is reworded with the screens.

| The rule | Examples |
|---|---|
| **A full sentence** — a capital, a full stop, no code and no field name. A lower-case fragment becomes a sentence. | "pages are counted from 1, and 0 is not one" → "Show 20, 50 or 100 per page." · "it is not Base64" → "This is not a setup token." |
| **No raw codes.** A role is a word, not `VIEWER`; a state is a word, not `NEEDS_REATTACH`; a value a member typed is quoted as they typed it. | "a VIEWER may not change a category" → "Viewers can't change categories." · "there is no rule state 'X': a rule is ACTIVE or PAUSED" → "The status must be Active or Paused." |
| **No engineering words.** "minor units", "nought", "per cent", "this instance", "claim address", "Access URL" and "payload" all go. | "An amount tolerance is 0 to 100 per cent, and 150 is outside that." → "The amount may vary by 0% to 100%." · "A bill expects a signed amount of minor units, and it is not nought." → "Enter an amount other than zero." |
| **A refusal says what to do, or what is wrong with what was sent.** | "A sync runs at most once an hour for each connection: the last one was at…" → "You can sync again at 14:05." · "That candidate is already a bill: change or delete the bill instead." → "This is already a bill. Edit or delete the bill instead." |
| **A transport failure names its kind** (`SYN-R51`), in plain words. | "The bank did not answer: a connection that could not be made." → "The bank couldn't be reached — the connection was refused." |
| **The connection states keep their meanings** (`SYN-R30`), including the billing one. | "The last run finished on time and nothing needs doing." → "Everything is working. Spendle checks the bank once a day." · "The SimpleFIN Bridge subscription has lapsed. This is a billing problem rather than a bug…" → "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN, not a fault in Spendle." |
| **The due-soon text still names the days** (`BIL-R31`), in plain words. | "3 days past" → "3 days late"; "Due in 3 days" and "Due today" stay as they are. |

Two whole groups stay as they are, and section 7's test lets them:

- **messages a member never sees** — the internal checks that raise `ValueError` or `TypeError` for a
  programmer's mistake, which name the rule they enforce;
- **messages only an operator reads** — the backup and database log lines.

---

## 7. The two guard tests

Nothing on a screen may carry a rule or scenario number again, and every sentence the server shows a
member must read as a sentence. Two tests hold both, and both are written to fail first.

**1. `frontend/src/test/visibleText.ts` and its test.** `visibleText.test.ts` is written and run first
(it fails: the module does not exist). `visibleText.ts` then answers three things:

- a regular expression matching a rule or scenario number of this project (`INS-R04`, `BIL-S18`,
  `SPD-S35`), built from the codes the specs really define, so an ordinary hyphenated word is not
  caught;
- `textOnScreen(container)`: every visible text node, the screen-reader-only text, and the
  `aria-label`, `title`, `placeholder` and `alt` attributes of everything inside `container`;
- `specNumbersOnScreen(container)`: the numbers found on that screen, each with the text around it and
  the element it was in, so a failure says exactly where it is.

`frontend/src/test/setup.ts` calls `specNumbersOnScreen(document.body)` in its `afterEach`, **before**
`cleanup()` and only while a test has not already failed, and throws if anything is found. So every
screen any test mounts is checked, without a new test per screen.

**2. `backend/tests/unit/test_plain_messages.py`**, which holds the server's own sentences to section 6.
It reads the source of every module that raises a message a member can see — `spendle/<area>/domain/`
and `spendle/<area>/api/`, plus `spendle/shared/domain/` — and checks each message:

- starts with a capital letter and ends with `.` `!` or `?`;
- contains no rule or scenario number;
- is not interpolated with `role.value`, `state.value` or a `{value!r}` that prints a raw code;
- contains none of the engineering words of section 6.

It runs **one case per area**, so the bills case turns green in slice 15.1 and the rest in theirs; the
whole test is green only when the last slice lands. Two exceptions are named in the test itself, with
the reason written beside them: the internal `ValueError`/`TypeError` guards, and the operator-only
backup and database messages.

**3. The mocks, the same way.** `test_plain_messages.py` also reads every `docs/mocks/phase-*/*.html`
file — with comments, `<style>` and `<script>` bodies stripped, exactly as `docs/mocks` is read for the
tokens — and fails on a rule or scenario number in anything a reader sees: a text node, or a `title`,
`aria-label`, `placeholder` or `alt` attribute. The mock comments are the engineering record and are
untouched.

---

## 8. What changes in the code, and what the change touches

- **Specs.** `001-household-identity.md`: `IDN-S58` says *Settings → Your profile* in place of *Settings
  → Profile & sessions*. Nothing else.
- **Backend.** The refusal and state sentences of `spendle/<area>/domain/errors.py`, the API's own
  refusals, `sync/domain/states.py`'s `MEANING` (five connection sentences), the bill state text in
  `bills/domain/states.py`, the check labels in `identity/domain/time_zone_change.py`, and the export
  README in `operations/domain/exporting.py` — which `ops/operations.md` and
  `backend/tests/unit/test_operations_ui.py` hold to the page's own list.
- **Frontend, per area.**
  - `bills/`: `BillsScreen.tsx`, `CandidatesScreen.tsx`, `ConfirmScreen.tsx`, `DismissedScreen.tsx`,
    `UpcomingScreen.tsx`, `BillScreen.tsx`, `BillFormScreen.tsx`, `PricesScreen.tsx`, `wording.ts`
    (the condition words and the tolerance line), `BillsLayout.tsx`, `cadences.ts`, `StatePill.tsx`.
  - `forecast/`: `CommittedScreen.tsx`, `ProjectedScreen.tsx`, `IncomeScreen.tsx`,
    `ExcludedScreen.tsx`, `monthly.tsx`, `wording.ts` (the status words and the excluded reasons).
  - `insights/`: `InsightScreen.tsx`, `EvidenceScreen.tsx`, `RulesScreen.tsx`, `wording.ts` (the
    thresholds, the hide lines, the row labels, the count line).
  - `identity/`: `SettingsLayout.tsx` (the renamed items), `MembersScreen.tsx`, `ProfileScreen.tsx`,
    `AuditScreen.tsx`, `wording.ts` (the acts, the kinds, the member line).
  - `operations/`: `HouseholdScreen.tsx`, `ExportScreen.tsx`, `TimeZoneChangeDialog.tsx`,
    `wording.ts` (the file list and the setting names).
  - `connections/`: `ConnectionsScreen.tsx`, `ConnectionLayout.tsx`, `ConnectionStateBlock.tsx`,
    `ReportedAccountsScreen.tsx`, `RunHistoryScreen.tsx`, `wording.ts`.
  - `categories/`: `CategoriesLayout.tsx`, `CategoriesScreen.tsx`, `RulesScreen.tsx`,
    `RuleEditorScreen.tsx`, `ApplyScreen.tsx`, `wording.ts`.
  - `narration/`: `NarrationScreen.tsx`, `CallRecordsPanel.tsx`, `PayloadPreviewDialog.tsx`,
    `wording.ts`, `SummaryCard.tsx`.
  - `app/`: nothing, except that the in-scope screens' failed-read banners become the one
    "Couldn't load ___." shape.
- **The six defects of the last review of this pass.**
  1. `TimeZoneChangeDialog.tsx` says "the hour the daily sync and the backup run is **01:00**" whatever
     the real hours are: it hard-codes `hourWords(1)`. The new sentence drops the hour.
  2. `ExportScreen.tsx` shows the raw role code ("Read as Alex (OWNER)"); `wording.ts` names the role.
  3. `MembersScreen.tsx` shows an invitation's raw state; it becomes *waiting*, *accepted*, *revoked*
     or *expired*.
  4. `AuditScreen.tsx` shows `narration_settings_changed` as "An act was recorded: …"; `wording.ts`
     gains its sentence.
  5. `ApplyScreen.tsx` draws a transaction-id column and `ProfileScreen.tsx` a session-id column:
     both go.
  6. `ApplyScreen.tsx`'s skipped rows carry no React `key`.

- **Tests.** Every test that checks today's wording moves to the approved wording and checks the same
  facts; none is loosened and none is deleted. The files, area by area:
  `bills/BillsScreen.test.tsx`, `CandidatesScreen.test.tsx`, `ConfirmScreen.test.tsx`,
  `DismissedScreen.test.tsx`, `UpcomingScreen.test.tsx`, `BillScreen.test.tsx`, `BillFormScreen.test.tsx`,
  `PricesScreen.test.tsx`; `forecast/CommittedScreen.test.tsx`, `ProjectedScreen.test.tsx`,
  `IncomeScreen.test.tsx`, `ExcludedScreen.test.tsx`; `insights/InsightScreen.test.tsx`,
  `EvidenceScreen.test.tsx`, `RulesScreen.test.tsx`; `identity/SettingsScreens.test.tsx`,
  `MembersScreen.test.tsx`; `operations/HouseholdScreen.test.tsx`, `ExportScreen.test.tsx`,
  `routes.test.tsx`; `connections/ConnectionsScreen.test.tsx`, `ReportedAccountsScreen.test.tsx`,
  `RunHistoryScreen.test.tsx`; `categories/CategoriesScreen.test.tsx`, `RulesScreen.test.tsx`,
  `RuleEditorScreen.test.tsx`, `ApplyScreen.test.tsx`, `navigation.test.tsx`;
  `narration/NarrationScreen.test.tsx`, `CallRecordsPanel`'s own cases, `PayloadPreviewDialog.test.tsx`,
  `SummaryCard.test.tsx`; and the fixtures `test/insights.ts`, `test/narration.ts`, `test/dashboard.ts`.
  On the backend, `backend/tests/unit/test_operations_ui.py`, `test_operations_docs.py`,
  `unit/sync/test_states.py`, `unit/bills/*`, `integration/sync/*`, `integration/identity/*`,
  `integration/categories/*` and `integration/bills/*` are the ones that quote a message.

- **Mocks.** Every page of `docs/mocks/phase-01-identity/`, `phase-03-simplefin/`,
  `phase-04-categories/`, `phase-05-bills/`, `phase-06-forecast/`, `phase-07-insights/`,
  `phase-09-operations/` and `phase-10-narration/` that shows one of these screens is corrected and
  re-rendered. `docs/mocks/phase-00-foundation/`, `phase-02-accounts/`, `phase-08-dashboard/`,
  `phase-11-*` to `phase-14-*` do not move.

---

## 9. The order this is built in, and how it is verified

| Slice | What it does | Gate |
|---|---|---|
| 15.0 | The two guard tests, written and run failing | `check-slice.sh` on the two test files |
| 15.1 | Bills: screens, server refusals, bill state text | `check-slice.sh` + the bills cases |
| 15.2 | The Forecast and Insight detail pages, their server text | `check-slice.sh` |
| 15.3 | Household, Export, Members, Your profile, Activity log, AI summaries; identity, operations and narration server text; the time-zone labels | `check-slice.sh` |
| 15.4 | Connections, Choose accounts, Sync history, Categories, Rules; sync, categories and shared server text | the full `scripts/check.sh` |

Each slice writes its tests first, runs them, records the failure in `PLAN.md`, then changes the code,
then runs the slice gate — and the last slice runs the whole battery through the watcher
(`scripts/watched-run.sh`, then `scripts/await-run.sh`).

`PLAN.md` carries decision **D56**, a Phase 15 checklist entry and a progress note per slice.















