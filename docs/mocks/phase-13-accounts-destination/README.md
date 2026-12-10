# Phase 13 mocks — the Accounts destination

This folder is a **move of screens already approved**, not a phase of new ones. `Accounts` and the
review of suggested transfers were drawn in `docs/mocks/phase-02-accounts/`, where Accounts was a tab
under Transactions and the transfer pairs were a table at the foot of the transaction list. This sheet
gives Accounts a destination of its own, moves the pairs under it, and names both queues in full. It is
the drawing of `specs/011-accounts-destination.md` (code `NAV`), and **approval of this folder is the
gate before any frontend code changes** (`.clinerules` section 7).

**Approved by the user on 2026-12-08.** Two answers came with the approval: the strings here that the
application already shows are changed in the slice that builds `specs/011-accounts-destination.md`, and
this folder's wording pass of the same day stands. The wording pass is recorded at the foot of this
file.

Nothing in this folder is new behaviour. Every rule the four pages draw — the accounts list, the
snapshots, one account's rows, the pairs and how they are answered — belongs to `002`, `003` and `004`
and is unchanged. What is under review here is *where* the screens live and what they are called.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-13-accounts-destination
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`). The tokens,
the font, the header, the panels, the banners, the pills, the buttons and the money table are
`../phase-00-foundation/`, linked rather than copied, so the sheets cannot drift apart. `nav.css` holds
only what these pages add: the two-item sub-navigation with its figure, the plain tables, the review
bar and the pager.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `accounts.html` | `/accounts`, dark: the header's **six** destinations with Accounts marked, the two-item sub-navigation (Accounts · To review **214**), the net worth with the count of accounts it covers, the active list with owner, visibility, last-synced and balance, and a private account with nothing synced | `NAV-R01`, `R02`, `R04`, `R05`, `R06`, `R07`, `R14`; `NAV-S01`, `S03`, `S04`; `ACC-R01`–`R17` unchanged |
| `accounts-light.html` | The same page with the theme changed and nothing else | `SPD-R35`, `NAV-R01` |
| `account.html` | `/accounts/{id}`: the balance with the day it was taken, the snapshots keeping the one in use apart from the one written later, one account's recent rows read twenty at a time, the **rename form with its refusal and its read-only states**, **the name the bank calls the account**, and the two acts that end an account | `NAV-R14`, `R17`; `NAV-S03`, `S12`; **`ACC-R63`, `R64` and `S63`, `S65`, `S66` (added 2026-12-09)**; `ACC-R14`, `R15`, `R59`, `R60` unchanged |
| `accounts-review.html` | `/accounts/review`, titled **Transfers to review**: the pairs as a paged table with its sizes, a tick a row and the heading's select-all, the review bar's two presses over the ticks, and the pager | `NAV-R07`, `R08`, `R15`; `NAV-S05`, `S06`; `ACC-R57`, `R58` unchanged |
| `accounts-review-states.html` | The five states of that screen: a press that linked eleven pairs and refused one; nothing left to answer (the item carries **0**); a read in flight (the item carries **no figure**); a read that failed; and a Viewer's view with no tick column and no presses | `NAV-R06`, `R09`, `R11`; `NAV-S04`, `S07`, `S09`; `ACC-R13`, `R58` unchanged |
| `transactions.html` | `/transactions` with the transfer table gone: the header, the two-item sub-navigation (Transactions · To review **6,012**), the month's figures and the list | `NAV-R08`, `R12`, `R18`; `NAV-S06`, `S13`; `ACC-R35`–`R38` unchanged |

Supporting file: `nav.css` (the sub-navigation and its figure, the plain tables, the review bar and the
pager — every value a token of `../phase-00-foundation/tokens.css`).


## The pages this folder replaces

These pages of earlier, approved folders are superseded where they differ. They stay on file as the
reference for everything this change does not move, and only the rows below are replaced.

| Earlier page | What this folder replaces | What it keeps |
|---|---|---|
| `../phase-02-accounts/accounts.html` | The money area's three-item sub-navigation, and Accounts as a tab under Transactions | The accounts list itself, the net worth's sentence, the archived list, the add form |
| `../phase-02-accounts/account.html` | Its address, and the sub-navigation it was drawn under | The snapshots, the rows, the visibility control, the ending acts |
| `../phase-02-accounts/suggestions.html`, `suggestions-states.html` | Where the pairs are drawn | Every rule of the table: the pages, the sizes, the ticks, the presses, the refusals, the Viewer's view |
| `../phase-02-accounts/transactions.html` | The *A transfer we found* table, which leaves this screen | The filters, the month's figures, the rows' acts, Recently deleted, the pager |
| `../phase-04-categories/review.html` | Its heading: **To review** becomes **Transactions to review** | The queue, its narrowings, its bulk answers, its counts, its pager |
| `../phase-04-categories/review-states.html` | The same words above its state panels | Everything else |

## Decisions to approve, all reversible

1. **Accounts becomes a destination and stops being a tab under Transactions.** The header reads
   Dashboard · **Accounts** · Transactions · Bills · Forecast · Insights. The reason is that two of the
   three items under Transactions were not the transaction list at all, and the accounts are a place a
   member goes to often rather than a kind of transaction.
2. **The review of suggested transfers moves under Accounts, and leaves the Transactions screen.** A
   suggested pair is about two accounts and a movement between them, so it belongs beside the accounts.
   The consequence, which is the thing to weigh: a member who syncs and wants to link the new pairs now
   opens Accounts rather than Transactions, and the transaction list no longer shows what is waiting.
3. **A count on the item, and never a coloured dot.** The To review item carries the number of pairs a
   read would offer — **214** on these pages — in text (`SPD-R34`, `SPD-R37`), the same rule decision 3
   of the phase 4 sheet settled for the categories queue.
4. **Both items read *To review*; the two pages are titled in full.** Under Accounts the title is
   **Transfers to review**; under Transactions it is **Transactions to review**. The tab labels were
   settled by the user on 2026-12-08: the items keep the short words, and the titles carry the full ones
   so a member who has both names can tell the two queues apart.
5. **Two places outside the money area name the queue in full.** The Uncategorized row's link on
   Settings → Categories and the empty-rules message read **Transactions to review**, because on their
   own they do not say which queue they mean (`NAV-R13`).
6. **The retired addresses answer with the not-found state and do not redirect**
   (`/transactions/accounts`, `/transactions/accounts/{id}`). A redirect would keep a stale bookmark
   working at the cost of teaching a link that is out of date; every link inside the application is
   corrected in the same change (`NAV-R17`).
7. **The page's figure, not a second read.** The item's count and the page's own count are the same
   number from the same read (`ACC-R57`), so the two cannot disagree.
8. **What does not move, and is drawn here so it is not discovered later:** the bank-account mapping
   screen stays under Settings at `/settings/connections/{id}/map-accounts` (`SYN-R15` — only an Owner

## The spec documents this folder answers to

- **New:** `specs/011-accounts-destination.md` (code `NAV`) — the destinations, the two areas, the two
  titles, the count, and the addresses, with thirteen scenarios.
- **Changed:** `specs/000-vision.md` section 6 gains `NAV` as a child specification.
- **Unchanged, and proved to be:** `002` (the accounts, the list, and the pairs' own rules), `003` (the
  connection and the mapping), `004` (the categories and their queue). `NAV-S13` states that both lists
  are answered by the same requests as before this change.

## What has to move in the code, said here as well as in the spec

- The header's `NAV` array gains one entry; `AppShell.tsx` is untouched.
- The money area's route table splits into an Accounts area and a Transactions area.
- `TransferSuggestions.tsx` is mounted on its own page rather than inside `TransactionsScreen.tsx`, and
  the reads an answer asks to be made again change with it (`NAV-R10`).
- Three existing tests are edited — `AccountScreen.test.tsx`, `TransactionsScreen.test.tsx` and
  `categories/navigation.test.tsx` — each named in `specs/011-accounts-destination.md` section 5, and
  each edit is reported when it is made. **Built on 2026-12-08: eight test files were edited, not
  three.** `AppShell.test.tsx`, `AccountsScreen.test.tsx`, `ReviewQueueScreen.test.tsx`,
  `RulesScreen.test.tsx` and `ConnectionsScreen.test.tsx` were edited as well, because the two new
  scenarios that are the header's and the settings screens' own, and the wording pass, are asserted
  there. The transfer table's own eleven tests did not change: they moved, with the table, from
  `TransactionsScreen.test.tsx` to `AccountsReviewScreen.test.tsx`. `PLAN.md`'s D50 note lists each
  file and each correction.
- **The backend is untouched.** No route, no answer and no rule changes.

## The order of the work

1. This folder is drawn, rendered and approved.
2. `docs/mocks/phase-14-getting-started/` follows, redrawn against the addresses this folder settles.
3. Implementation begins only when the user says so, slice by slice, from a failing test.

   **Built on 2026-12-08**, in two slices — the move, then the words — each from its own failing run,
   and the change's gate printed `GATE PASSED`. `PLAN.md`'s **D50** row and its section 7 note carry
   the record, including the six mock strings that are not in the code and the three tests that were
   corrected.

   reaches it), the import screens stay at `/transactions/import`, and the four category screens stay
   under Settings (`CAT-R11`).

## The wording pass of 2026-12-08

The member asked for the on-screen words to read as ordinary speech: short, plain, and free of the
words an engineer would reach for. Every page here was reviewed line by line, and these are the
changes, all of them to words a member reads.

**The header is the one you approved in phase 11.** Every page here drew a `Sam · Owner` pill; it now
carries the theme control and the member's own menu, with **Getting started** and Settings in it.

**Words that were doing two jobs at once are now shorter:**

| Before | Now |
|---|---|
| Every account you may see, with where its balance has got to. | Your accounts and their balances. |
| Net worth · the 4 accounts you may see | Net worth · 4 accounts |
| Nothing has synced | Never synced |
| Balance taken 8 Dec 2026 · synced today at 06:00 | Balance on 8 Dec 2026 · synced today at 06:00 |
| Balances we have / Taken · In use | Balance history / Date · Current |
| Written later, an earlier balance | Older, not used |
| Recent transactions — 20 of 1,842 | Recent transactions |
| A transfer we found — 214 suggested pairs | 214 possible transfers |
| 2 of 20 on this page ticked · Link 2 as transfers | 2 selected · Link 2 |
| The money out · The money in | From · To |
| All the transaction list's subtitle | All your transactions, newest first. |
| Transactions — 8 of 6,014 | Transactions |
| Open pair | View transfer |
| Waiting for a category · Matching what you asked for | Need a category · Match your filters |

**The states say what happened in a member's words.** "A · 11 linked, 1 could not be" replaces "One
press, eleven linked and one refused"; "Linked 11. 1 could not be linked." replaces "Linked 11 as
transfers · 1 refused"; "Already linked to another transaction" replaces "Refused: this row is already
linked to another transaction"; and a failure reads "Couldn't load transfers. Try again in a moment."
instead of naming an API.

**Two things are drawn that were only described.** The queue of transactions to review now shows the
filter bar the real screen has, set to **Posted from 1 Sep 2026**, so the 1,240 beside *Match your
filters* is a figure a member can see the reason for. And one account's two ending acts are the buttons
the application really offers — **Archive this account** and **Delete this account** — rather than a
single invented *End this account…*.

**Where the shared strings change: decided on 2026-12-08.** Some of these strings are the application's
own today: the suggestions' heading and counts, *Waiting for a category* and *Matching what you asked
for* on the queue, and the net worth's sentence. The user's decision is that they change in the slice
that builds `specs/011-accounts-destination.md`, so the mock, the spec and the screen move together
rather than a copy pass changing the app on its own. Section 5 of that specification lists every string
and names the tests that assert them.

## The rename act, added 2026-12-09

**What changed, and why it is here rather than in a folder of its own.** `account.html` already drew a
**Rename** button, and no requirement and no screen backed it: this folder's own preamble says nothing
in it is new behaviour, and the button was the one thing that broke that. The user's question of
2026-12-09 — *"Is it possible to rename accounts?"* — is what the button was waiting for, so the act is
drawn where the button already stood, and the preamble above is corrected by this section rather than by
a rewrite of it.

**Two requirements and three scenarios, all of them `002`'s.** `ACC-R63` gives the rename to the member
who owns an account or to an Owner of the household — `ACC-R10`'s rule for a grant, not `ACC-R04`'s
owner-only visibility — with `ACC-R03`'s name rule, a refusal for an archived account, a Viewer refused
by role, and one record in the trail naming the name before and the name after. `ACC-R64` puts the name
the connection last reported (`SYN-R14`) on a linked account's page, beside the member's own name and
never acted on. `ACC-S63` is the act and its refusals, `ACC-S65` the archived refusal, and `ACC-S66` the
page's two names. The amendment proposing all of it is
`docs/amendments/002-accounts-transactions-rename-an-account.md`.

**What the page draws.** The title is the name the member gave the account — **Personal Loan** — and the
line under the subtitle is the bank's own word for the same account, **NORTHFIELD CHECKING 3365**, so the
two names are visibly different things. The rename panel draws the form, its hint, and the refusal a
taken name gets (`You already have an account named 'Savings'.`); two more panels draw the read-only
states, a Member who does not own the account and a Viewer.

**The decisions this sheet carries**, each reversible and each in the amendment's section 5:

1. The act goes to the owning member or an Owner of the household, not to the owner alone.
2. An Owner cannot rename a private account `ACC-R11` keeps from them: the refusal is absence, as it is
   for every other read and act.
3. An archived account keeps the name it was archived with.
4. The bank's name is shown to anyone who may read the account, not to an Owner alone — the member
   already reads that account's balance and its transactions, so it is no new disclosure.
5. `ACC-R64` is a display rule of `002`'s, reading a fact `003` stores; `003` is unchanged.

**Where the words change in the code.** The rename control and the reported-name line land in
`frontend/src/features/accounts/AccountScreen.tsx`, over `renameAccount` in
`frontend/src/lib/api/accounts.ts` and the `reported_name` field an account's own answer now carries. The
mock, the spec and the screen move together, as the wording pass above did.

**The Save stands level with the input, corrected on 2026-12-09.** The first drawing put the hint inside
the field, so the row's `items-end` pushed the Save to the foot of the hint and the two read as
misaligned — the member reported it from the built screen. The hint is now **below** the row, which is
what the visibility panel has always done, and a button is exactly as tall as an input, so the two stand
level. The refusal is drawn as a banner under the row rather than as a field error, because that is where
the built screen puts it.
