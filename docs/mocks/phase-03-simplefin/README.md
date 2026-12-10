# Phase 3 mocks — the SimpleFIN connection

These are the screens of `specs/003-simplefin.md` (code `SYN`), drawn before any of them is built.
Phase 3 implements all 49 of the spec's scenarios, and **approval of this folder is the gate before
any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Re-worded on 2026-12-08, and re-rendered (`D54`).** `SYN-R51` now requires a failed call's sentence
to *name the kind of failure* rather than leaving the run record reading "The bank did not answer: .",
and `run-history.html`'s own failure example was one that no longer describes what a run says. Its row
now reads *"The bridge did not answer: the call did not finish inside the deadline."*, which is the
shape the client produces, with the three tries moved to the line beneath it. **No layout, no token and
no other sentence changed**: the screen renders whatever the API answers with, so this is one sentence
of drawn example rather than a drawing of its own.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-03-simplefin
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the buttons, the panels, the banners, the pills, the tiles and the
money table are the ones already approved, and the logo is the same `../phase-00-foundation/logo.svg`.
`simplefin.css` holds only what these screens add: the Settings sub-navigation and the second level
under it, the connection card with its state block and its facts, the one-time value box, the claim
steps, the mapping table, the run table and the state sheet. Five small groups in it are repeated from
`identity.css` and `accounts.css` rather than imported, because a mock folder is read and rendered on
its own; in the application they are components declared once under `frontend/src/components/ui/`.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `connections.html` | Settings → Connections: the two live connections with the state each is in and the sentence that says what it means, the facts an Owner acts on, adding a connection in three steps (get the token, paste it, one claim), the staged connection with Validate and Abandon, the refusals a token meets, disconnect and what it leaves alone, the four-item Settings a member sees instead, and the states a household meets — empty, loading, a failed read | `SYN-R01`, `R02`, `R04`–`R09`, `R12`, `R13`, `R22`, `R29`–`R31`; `SYN-S01`–`S03`, `S05`–`S09`, `S13`, `S35` |
| `map-accounts.html` | Map accounts: the reported accounts table with every outcome in place — mapped, a duplicate two connections share, refused for its currency, ignored, no longer reported, not yet mapped — the mapping form that creates one linked account, the rules that surround it, and the empty, loading and failed states | `SYN-R14`–`R20`, `R45`; `SYN-S14`–`S19`, `S34` |
| `run-history.html` | Run history: the last 30 runs as counts, the manual sync with its hour limit showing, a run in progress, what a run records and what it never holds, why a run did not happen, and the empty, loading and failed states | `SYN-R21`–`R23`, `R26`, `R27`, `R41`–`R43`, `R47`–`R49`, `R51`; `SYN-S21`, `S27`, `S43`–`S46`, `S49` |
| `failure-states.html` | The five states side by side, each with the control it offers and what ends it; one connection's error against the other's success; the three tries; an answer that cannot be read; what a failure never touches; the schedule; and what is never written down | `SYN-R10`, `R11`, `R24`, `R25`, `R28`–`R33`, `R41`, `R42`, `R44`, `R46`; `SYN-S26`, `S28`–`S33`, `S35` |

**The rest of the spec is tested, not drawn**, and that is deliberate: `SYN-S10` (reading the database
directly to prove the credential is not plain text), `S11` (a missing, short or wrong-length key at
startup), `S12` (a log, an error body, an audit record and a run record, all read for a credential),
`S20` (the scheduled run at the household's hour), `S22` and `S23` (the exact `start-date` and
`end-date` a request carries), `S24` (one snapshot stored with the reported balance date), `S25` (the
request carrying no `pending` parameter), `S36` to `S42` (origin `SYNC` and the reported id, an
instant converted to a calendar date, `"100.23"` and `"-4.005"` parsed to minor units, a description
kept as first reported, a member's own fields untouched, a manual account untouched, the ordering of
snapshots), and `S09` (exactly one `POST` reaching the claim address). Each is a fact about a request,
a row or a clock, and no pixel shows it. Each is named by a test, and the coverage check requires it
once `SYN` is in the run.

## Decisions to approve, all reversible

1. **The connection screens live in Settings, as a new item.** Settings gains "Connections" as its
   second entry, after Household. The rail and the header are exactly as phase 0 approved them. The
   alternative — a Connections area beside Transactions — would put an Owner-only screen behind a
   destination every member uses (`SYN-R01`).
2. **A connection is one card, and its state is a sentence.** The pill carries the state's own words
   and a line beside it says what the state means and what happens next; the four facts an Owner acts
   on — the last successful sync, the last attempt and its outcome, the accounts mapped, the accounts
   reported — are always on the card (`SYN-R07`, `SYN-R30`, `SYN-R31`).
3. **A connection has a second level: Map accounts and Run history**, with the connection's name
   carried above them so a screen always says which bank it is about. Choosing what to track and
   reading what happened are two different jobs, and one long page would serve neither.
4. **The reported accounts table takes the full width, and each row states its outcome in a few
   words** — mapped, ignored, refused, a duplicate, no longer reported, not yet mapped — with the
   rules in the hint under the table. That is phase 2's decision 13 rule applied to a six-column
   table, and it is what the first render corrected (below).
5. **A refusal is drawn in the row of the account it refuses.** A reported account in another
   currency carries its refusal where it is listed, with the row tinted, rather than a message at the
   top naming no account (`SYN-R17`).
6. **The run history is a table of counts.** Added, updated, duplicates, rejected and balance
   snapshots, plus the source's own error text when a run failed — and never a transaction
   description, because a run record is not a second copy of the data (`SYN-R47`, `SYN-R49`). The
   "Updated" column stays even though a sync never rewrites a stored row.
7. **The manual sync shows its own limit.** The screen names the time the next manual sync is allowed
   and says the server enforces the hour, rather than hiding the control or failing after the click
   (`SYN-R22`, `SYN-R46`).
8. **The sync hour is drawn on the Connections screen**, as a "Syncs every day at 06:00" figure and a
   line in the schedule panel. The reason is that phase 3 then changes no phase 1 screen: Settings →
   Household stays exactly as approved. If you would rather the sync hour lived in Settings →
   Household, that is a change to an approved page and I will draw it.
9. **Adding a connection is three steps on one screen, not a wizard**: get the token, paste it, and
   one claim that proves the link works. A claimed-but-unvalidated connection is a panel of its own
   with Validate and Abandon, because abandoning it deletes the staged credential (`SYN-R08`).
10. **The credential is drawn as absent.** There is no masked value, no copy control and no reveal:
    the only URL anywhere in these pages is redacted. The screen's job is to say what the link does,
    not to show the secret (`SYN-R11`).
11. **The connection screens are an Owner's entirely**, not just the runs. A member's and a Viewer's
    Settings have four items, drawn on `connections.html` so the difference is visible
    (`SYN-R01`, `SYN-R48`).
12. **The five states are drawn twice**: as the block every connection card carries, and together on
    `failure-states.html` so they can be compared side by side. `SYN-S35` asks for all five named in
    words on the connection screen, and a review asks to see them at once.
13. **On a phone, tables scroll inside their panels and the state cards stack to one column** — the
    phase 1 and phase 2 decisions, unchanged. The mapping table, the run table and the reported
    error list are the ones that scroll.

## What the first render changed

The first render showed a real fault, and it is recorded here rather than quietly fixed: on the
mapping and run history pages the last column of each table — the Actions column on one, the "What
happened" column on the other — sat behind a sideways scrollbar at 1440x900. The cause was the row
prose: a whole sentence of rule explanation inside a table cell is wider than the column it belongs
in, and no amount of panel width fixes that. Both tables now let their cells wrap, and the rule
sentences moved out of the cells into the hint under each table, where they explain the table rather
than crowding a row.

That is the layout rule for this phase, in the words phase 2 used: **a table of many columns takes
the whole width, and a row says its state; the rule goes underneath.** The captures to read for it
are `map-accounts.png` and `run-history.png`, where every column of both tables is visible, and their
`*.phone.png` pairs, where the panel scrolls sideways as the phase 1 decision said it would.

## What is deliberately not here

- **No screen for a linked account itself.** Its balance, its snapshot history, its last-synced time
  and its synced rows are phase 2's account screen, which already draws them.
- **No SimpleFIN Bridge sign-up, billing or institution screen.** The Bridge's own site does all of
  that; Spendle takes one pasted token and sends it nowhere else (`SYN-R05`).
- **No pending transactions anywhere.** Version 1 does not fetch them, and the request carries no
  pending parameter (`SYN-R25`).
- **No provider picker and no second aggregator.** The port exists so another can be added by a later
  spec; a screen for a provider that does not exist yet would be a claim, not a control.
- **No form for the encryption key.** It is read from the environment, and Spendle refuses to start
  when it is missing, malformed or the wrong length (`SYN-R10`). A key typed into a screen is a key
  in a database and in a log.
- **No "choose your accounts" onboarding wizard.** Mapping is a table an Owner returns to whenever
  they like, and an ignored account can be mapped later (`SYN-R16`).
- **No control added to any approved screen.** The Accounts screen's sentence about a linked account
  — "Adding a linked one is an Owner's, because it means managing a connection — that screen arrives
  with phase 3" — is now true as written: the connection screen exists in Settings. If you want a
  "Connect a bank" button on that panel too, that is a one-line change to an approved page and I will
  draw it before writing it.
- **No categories, rules or review queue** (phase 4), **no bills** (5), **no forecast** (6), **no
  insights** (7), **no dashboard** (8), **no backup, export or audit screen** (9), **no narration**
  (10). This folder stops at the bank link and what it brings in.

## What the plain-words pass changed

**Every sentence on these pages was reworded, and every control does what it did before** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, sections 1, 5.7 to 5.9 and 6). *Map accounts*
is **Choose accounts** and *Run history* is **Sync history**, in the connection's second level and on
every page that links there. A card reads **Added 3 Nov 2026 by Sam · 3 accounts**; *Map* / *Unmap* /
*Ignore* are **Add** / **Stop syncing** / **Ignore**; *Validate* and *Abandon* are **Check connection**
and **Remove**; and the five connection states are the sentences of section 6, with the billing one
saying plainly that the fault is SimpleFIN's. The bank's own source ids are gone from
`map-accounts.html`, and the sync history's *Ended* and *Updated* columns are gone, leaving the counts
that mean something.

**What the redraw left behind, and slice 15.4 put right** (2026-12-09). The first pass drew the new
sentences but kept a few of the old ones beside them: the state pill still read *Active · syncing
normally* with its phrase, so the pill is now the state's own word and the sentence under it says the
rest (`SYN-R30`); an attempt's outcome still said *succeeded* and *failed*, where the sheet's own words
are **worked** and **the bank didn't answer**; the refused token's field error was a sentence of the
mock's invention and now reads the server's own — *A setup token names an address, and
`bridge.example` isn't `https`.*; and `map-accounts.html`'s last column had no heading and now says
**Actions**. Two drawings were corrected to what the screen can really show, and both are said out
loud: the sync history's third total read *Next sync* with an instant, which no read answers — the
screen names the household's own daily hour under **Syncs daily at** — and the pill that once carried a
second phrase beside it now carries the state alone.

**The member's second request of 2026-12-09: the count that is not active says *inactive*.** Their words,
beside a picture of the totals row: *"change 'not' to 'inactive'."* The row read **2 active · 1 needs
attention**, which named one of the four non-active states — needs attention, payment due, needs
re-attach and disconnected — for all of them, and the screen beside it had shortened *not active* to
*not*. Both say **2 active · 1 inactive** now, which is the word that covers every state that is not
active (`docs/amendments/000-vision-plain-words-second-pass.md` section 5.7). Three images were
re-rendered and changed — `connections.png`, its `.frame.png` and its `.phone.png` — and every other
page of this folder rendered byte-identical.

