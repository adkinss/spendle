# 003 — the connections table, a page per service, and a limit per service

**Status: approved by the user on 2026-12-12, and applied to `specs/003-simplefin.md` and
`specs/012-getting-started.md` in the same change.** This is the amendment of
`specs/003-simplefin.md` and `specs/012-getting-started.md` for phase 21 of `PLAN.md`. It restates
`SYN-R06`, adds `SYN-R53` to `SYN-R57` with the scenarios `SYN-S51` to `SYN-S56`, corrects `SYN-S07`, and
restates `GST-R01`'s step 2.

## 1. The request

The user's request of 2026-12-12, in their own words:

> This may be the right time to reorganize the Settings->Connections page that will make it easier to
> manage many connections within the app. This includes the following:
> * A table summarizing all the connections that doesn't go into too much detail (name, owner, last
>   synced, and several icon buttons (view, edit, sync). View would contain the information currently on
>   the connections page, as well as sync history. Edit would allow rename, choosing accounts, etc.
> * A dedicated box up top labeled "Add connection". The box would then have icons for the services they
>   represent (SimpleFIN, PayPal, Venmo, etc). Assume that there will be additional connections added
>   later as I see need for them. What is currently in the "Add a connection" box is specific to SimpleFIN
>   and that portion should be moved into the SimpleFin connector and would be moved to a separate page.

And the user's answers of the same day to the planning questions: (1) Venmo is read from its statement
file; (2) PayPal is read through its official API, and a PayPal CSV can also be imported; (3) **the owner
of a connection is the member who added it**, and a PayPal account is renamed the way a bank account is;
(4) **a limit per service**; (5) a `WALLET` account type is added; (6) **phase 21, this reorganisation,
comes first.** The user also reported that SimpleFIN does not carry PayPal or Venmo.

Answers 1, 2 and 5 are the work of later phases (`PLAN.md`, phases 22 to 24) and are not amended here.
This document moves only what phase 21 builds.

## 2. What the change is

**A connection knows its service.** Today every connection is a SimpleFIN one, and nothing records that.
The page the request asks for names a service per row and opens a page per service, so the connection
carries the service it was made with. Phase 21 has exactly one service, `SIMPLEFIN`. Every connection
already stored is a SimpleFIN connection, and the migration that adds the field says so.

**The limit is a limit per service.** `SYN-R06` counts every connection of the household against one
limit of 5. With more services, one service would fill the room of another. The limit becomes a number
per service, and SimpleFIN's number stays 5, so no household gains or loses room in phase 21.

**One page lists the connections, and each connection has a View page and an Edit page.** The cards
become rows of a table. What a card showed moves to View, with the sync history. What a card offered
moves to Edit, with Choose accounts. The box that adds a connection holds one tile per service, and the
SimpleFIN form moves to that service's own page.

**Nothing about a sync, a claim, a credential, a mapping or a run changes.** Every route the screens call
today is the route they call after the change, and the one new fact is the service on a connection's
facts. The acts are the same acts, with the same refusals in the same words.

## 3. The requirements this changes

- **SYN-R06** *(restated 2026-12-12)* A household SHALL hold at most a fixed number of live connections
  **of each service** (`SYN-R53`), and a new connection beyond its own service's number SHALL be refused
  without storing anything. The number for `SIMPLEFIN` SHALL be 5. A connection whose state is
  `DISCONNECTED` SHALL NOT count. The refusal SHALL name the service and its number.

- **SYN-R53** *(added 2026-12-12)* A connection SHALL record the **service** it was made with, set when it
  is made and never changed afterwards. The services SHALL be a fixed list that a later specification
  extends; in this version the list SHALL be `SIMPLEFIN` alone. Every connection the household held before
  this rule SHALL be a `SIMPLEFIN` connection. The service SHALL be part of the facts every connection
  read answers with (`SYN-R07`).

- **SYN-R54** *(added 2026-12-12)* The connections screen SHALL list the household's connections in one
  table, one row each, in the order the connections read answers them. A row SHALL name the connection,
  its service, the member who added it as its **Owner**, its state in words (`SYN-R31`), and the time of
  its last successful sync (`SPD-R24`). A row SHALL offer exactly three acts, each an icon that carries
  its words (`SPD-R37`): **View**, **Edit** and **Sync now**. Sync now SHALL be the same act `SYN-R22`
  names, refused by the server in its own words. A `DISCONNECTED` connection's Sync now SHALL be drawn and
  not available, and its words SHALL say that the connection is reconnected from Edit first (`SYN-R13`).
  Above the table the screen SHALL keep the four totals it shows today: the connections that are active
  and inactive, the accounts synced, the sync hour and the last sync.

- **SYN-R55** *(added 2026-12-12)* Above the table the connections screen SHALL draw a box headed **Add
  connection**, which holds one tile for each service of `SYN-R53`. A tile SHALL name its service in
  words beside its mark, SHALL say how many of that service's live connections the household holds
  against its number (`SYN-R06`), and SHALL open that service's own page. The SimpleFIN page SHALL hold
  the claim of `SYN-R02` to `SYN-R08`: an optional name, the setup token, and **Connect**; a claim that
  succeeds SHALL land on the new connection's Edit page, where its accounts are chosen. A refusal that
  names the token SHALL be drawn under the field (`IDN-S05`). When the service holds its number of
  connections, the page SHALL say so and SHALL NOT offer the form.

- **SYN-R56** *(added 2026-12-12)* Each connection SHALL have a **View** page, which SHALL show its name,
  service and state in words, its state's sentence (`SYN-R30`), when it was added and by whom, its last
  successful sync, its last attempt and its outcome (`SYN-R07`), what the source reported and the
  accounts the connection feeds, each a link to that account (`SYN-R14`, `SYN-R45`, `NAV-R17`), and its
  last 30 runs (`SYN-R47`, `SYN-R48`). View SHALL offer Edit and Sync now, SHALL offer a
  `DISCONNECTED` connection the link *Read the accounts* to `/accounts` in place of Sync now (`NAV-R17`),
  and SHALL offer no act that removes anything.

- **SYN-R57** *(added 2026-12-12)* Each connection SHALL have an **Edit** page, which SHALL hold every act
  that changes the connection: its rename (`SYN-R07`), the choice of its accounts (`SYN-R15` to
  `SYN-R20`), a new setup token (`SYN-R33`) — read as **Reconnect** for a `DISCONNECTED` connection —
  the check of a connection never checked (`SYN-R08`), and, apart from the rest, **Disconnect**
  (`SYN-R12`) and, for a connection never checked, **Remove** (`SYN-R52`). Each of the two acts that
  remove SHALL open the confirmation it opens today and SHALL send nothing itself (`SPD-R38`).

- **GST-R01, step 2** *(restated 2026-12-12)* The step **Choose accounts to track** SHALL open the first
  connection's Edit page, `/settings/connections/{id}/edit`, rather than
  `/settings/connections/{id}/map-accounts`. The step's title, its verdict and every other step are
  unchanged.

## 4. The scenarios this adds or corrects

- **SYN-S07** *(corrected 2026-12-12, R06)* GIVEN a household with 5 live SimpleFIN connections, WHEN an
  Owner submits a sixth SimpleFIN setup token, THEN it is refused naming SimpleFIN and its number, nothing
  is stored and no request reaches the bridge; and GIVEN one of the five is disconnected, WHEN the token is
  submitted again, THEN it is claimed.
- **SYN-S51** *(added, R53)* GIVEN connections stored before the service was recorded and one claimed
  after, WHEN the connections are read, THEN every one of them names the service `SIMPLEFIN`.
- **SYN-S52** *(added, R54)* GIVEN connections in each of the five states, made by two members, WHEN the
  connections screen is drawn, THEN one row per connection names it, its service, the member who added it,
  its state in words and its last successful sync; each row carries View, Edit and Sync now as icons whose
  accessible names and tooltips are their words; and the disconnected row's Sync now is not available and
  says why.
- **SYN-S53** *(added, R54, R22)* GIVEN an active connection, WHEN Sync now is pressed on its row, THEN one
  sync is asked for that connection; and WHEN the server refuses it, THEN the server's own sentence is
  shown.
- **SYN-S54** *(added, R55, R06)* GIVEN a household with 4 SimpleFIN connections, WHEN the screen is drawn,
  THEN the Add connection box holds one SimpleFIN tile that reads **4 of 5 in use** and opens the SimpleFIN
  page; and GIVEN 5, WHEN that page is opened, THEN it says all 5 are in use and offers no form.
- **SYN-S55** *(added, R56)* GIVEN a connection with runs, WHEN its View page is opened, THEN it shows the
  state's sentence, when it was added and by whom, the last sync, the last attempt, what was reported, the
  accounts it feeds and its runs newest first, and offers no act that removes.
- **SYN-S56** *(added, R57, R52, R12)* GIVEN a connection, WHEN its Edit page is opened, THEN it offers the
  rename, the choice of accounts, a new setup token and Disconnect; GIVEN a connection never checked, THEN
  it also offers the check and Remove; and WHEN Disconnect or Remove is pressed, THEN nothing is sent until
  the confirmation's own press is made.

## 5. The addresses

| Address | Today | After |
|---|---|---|
| `/settings/connections` | the cards and the token form | the box and the table |
| `/settings/connections/new/simplefin` | — | the SimpleFIN page (`SYN-R55`) |
| `/settings/connections/{id}` | goes to `map-accounts` | View (`SYN-R56`) |
| `/settings/connections/{id}/edit` | — | Edit (`SYN-R57`) |
| `/settings/connections/{id}/map-accounts` | Choose accounts | goes to `edit` |
| `/settings/connections/{id}/runs` | Sync history | goes to `{id}`, View |

The two old addresses keep working, so a bookmark or a link written before the change still arrives at
the screen that now holds what it pointed at.

## 6. What the change touches, and the tests that move with it

**Specs.** `specs/003-simplefin.md`: `SYN-R06` restated; `SYN-R53` to `SYN-R57` added in a new §3.10;
`SYN-S07` corrected; `SYN-S51` to `SYN-S56` added; and §1's sentence that puts every aggregator but
SimpleFIN out of scope reworded to say that a later specification adds a service to `SYN-R53`'s list.
`specs/012-getting-started.md`: step 2's address in `GST-R01`. The scenario total that
`backend/tests/unit/test_scripts.py` pins moves from 479 to 485, and `SYN`'s from 50 to 56. Specs `000`
and `002` do not move in phase 21: the meaning of *connection* in the vision, its data egress rules and
the `WALLET` type are the amendments of phase 23.

**Backend.** A migration adds the service column to `connections`, `SIMPLEFIN` for every row and as the
default; the connection's facts carry it; and the limit is counted per service. No route is added or
removed.

**Tests that move, named now because each is an existing test being edited** (`.clinerules` section 4, an
approved change to the spec):

- `backend/tests/unit/sync/test_claims.py::test_SYN_R06_a_household_holds_five_connections_and_the_sixth_is_refused`
  pins one limit for the household; after the change it pins the `SIMPLEFIN` service's number and a
  refusal that names the service.
- `backend/tests/integration/sync/test_connections.py`, the `SYN-S07` test, claims five and refuses a
  sixth; after, the same, plus a disconnected one that makes room again.
- `frontend/src/features/connections/ConnectionsScreen.test.tsx` mounts the card page. Each of its claims
  is kept and follows its act to the page that now holds it: `SYN-S35`'s five states in words and the
  totals stay on the table; the rename, the staged connection's check and Remove, and Disconnect move to
  Edit; the claim and its refusal under the field move to the SimpleFIN page; the refused sync stays on
  the table; the refused read and the empty state stay; and `NAV-S12`'s *Read the accounts* link to
  `/accounts` moves to View, where a disconnected connection still offers it (`NAV-R17` does not move),
  beside View's links to each account, which use `/accounts/{id}`.
- `ReportedAccountsScreen.test.tsx` and `RunHistoryScreen.test.tsx` mount their screens at
  `map-accounts` and at `runs`; after, inside Edit and inside View. Their assertions about rows, counts,
  refusals and runs are unchanged, because the behaviour is.
- `frontend/src/features/getting-started/Guide.test.tsx`: step 2's address.

**Not in this change, and named so it is not discovered later:** PayPal, Venmo, the `WALLET` type, the
"paid through" link, and any change to the vision's data egress rule. The mock page
`connections-later.html` draws the PayPal and Venmo tiles and rows to show that the layout holds them; it
is a drawing for the review, and its words are written again, with their own specification, in the
phases that build them.
