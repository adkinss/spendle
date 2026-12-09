# Phase 9 mocks — operations

These are the screens of `specs/009-operations.md` (code `OPS`), drawn before any of them is built.
Phase 9 implements all 31 of the spec's scenarios, and **approval of this folder is the gate before any
UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

**Drawn on 2026-12-05: six pages, eighteen images, and six questions put to the user — beside the two
answered before any page could be drawn.** The two were put to the user the same day and answered —
the dump's tool, and whether detailed logging is a household setting — and both answers are recorded in
`PLAN.md` as **D20** and **D21** and in `docs/amendments/009-operations-log-detail.md`. **All six were
answered with the folder's approval**, in the table below.

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-09-operations
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the panels, the banners, the pills, the notes and the states are the
ones already approved, and the logo is the same `../phase-00-foundation/logo.svg`. `operations.css`
holds only what these screens add: the settings sub-navigation, the settings rows, the confirmation a
time zone change needs, the audit view's filters and pager, the export card and its file list, and the
connection state a restore onto a different key leaves.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `household.html` | Settings → Household: the five settings an Owner may change, the same five as a Member reads them with the refusal beside them, the audit row a change leaves, where the backups go, and the currency as a fixed value | `OPS-R32`–`R35`, `R38`, `R18`, `R20`, `R21`; `OPS-S25`, `S27`, `S30` |
| `time-zone.html` | The second half of a time zone change: what will move, old value beside new, and a confirmation separate from the edit | `OPS-R33`; `OPS-S26` |
| `audit.html` | Settings → Audit trail with filters for act, member and date, paging over 200 records, a settings change drawn as old → new, and the height of the read-only rule | `OPS-R34`, `R36`; `OPS-S27`, `S28` |
| `export.html` | Settings → Export: the ZIP's files, the three an Owner's export adds, what is never in it, the README's shape, and the same page as a Member reads it | `OPS-R27`–`R31`; `OPS-S21`–`S24` |
| `connection-states.html` | The state a restored backup leaves when the encryption key is gone, the fix beside it, the other connection states for comparison, and where the key must be kept | `OPS-R20`, `R21`; `OPS-S16` |
| `states.html` | Loading, nothing to show, a failed read and a refusal by role; and the four jobs with where each one's outcome is read | `OPS-R12`, `R14`, `R15`, `R36`; `OPS-S10`, `S12`, `S13` |

## What this folder deliberately does not draw

- **Backup and restore have no screen.** `OPS-R18` makes a backup a command and a scheduled job, and
  `OPS-R23` to `R26` make a restore one too, run by an operator with the instance stopped. The only
  screen part of a backup is the *Back up now* button on `household.html`, which asks the worker for
  one; the schedule is the backup hour on the same page.
- **A job has no page of its own.** The four jobs' outcomes are already drawn where a member reads
  them: Run history for the syncs (phase 3), Insights for the findings, and the audit trail for the
  backups. `states.html` lists the four and says where each is seen.
- **No form for the encryption key.** It is read from the environment and Spendle refuses to start
  when it is missing, malformed or the wrong length (`SYN-R10`, `OPS-R02`). A key typed into a screen
  is a key in a database, and `OPS-R20` is the requirement that says it stays out of one.

## The questions this folder puts to the user

| # | The question | The recommendation, drawn |
|---|---|---|
| 1 | **Is the fifth setting right, and is it in the right place?** `OPS-R38` says detailed logging is an Owner's switch and `OPS-R35` said only four settings could change; the amendment of 2026-12-05 moved the count to five and this page draws it as one row of the same list. | **Yes** — one list of five, the switch among the settings it belongs to, off by default. If you would rather it sat apart, under a "Debugging" heading, say so and it moves. |
| 2 | **Where does the export live?** It is drawn as a section of Settings, beside Household, reachable by every member. | **Its own section** — Export, between Household and Connections — because it is the one settings page a Viewer uses, and because a member looking for their data should not have to open the household's settings to find it. |
| 3 | **Does the time zone change belong in a dialog?** `OPS-R33` wants the change confirmed separately from the edit; this draws the list of what moves as a dialog over the settings page. | **Yes** — a dialog over the page it came from, confirmed on its own, so the two steps cannot be confused for one. |
| 4 | **Is the connection state the right one for this phase to draw?** `connection-states.html` is the state a restore onto a different key leaves: *Needs re-attach*, with the sentence explaining that the record cannot be read and the fix beside it. Phase 3 drew the other three states. | **Yes** — one state is what a restore can create, and `OPS-R21` asks for the sentence an Owner needs before they lose the key, which is on the same page. |
| 5 | **Is the audit view's date filter enough of a change to re-draw the page?** The identity phase's page already had act and member filters; this adds From and To and the pager, over 200 records. | **Yes** — the filters are one bar, and the pager is under the table. Nothing else about the page moved. |
| 6 | **Is the list of what a time zone change moves the right list?** `OPS-R33` names three things — month boundaries, job times and the days-remaining figures — and the dialog shows six rows covering them, including the two cases where a date near midnight does **not** move. | **Yes** — grouped by the three, with the unchanged case shown so "it may move" is not read as "it will". If you want the rows cut to exactly three, they can be. |

## Two questions answered before a page could be drawn

Both were put to the user on 2026-12-05, because a page could not be drawn honestly without them.

| The question | The user's answer | What it changed |
|---|---|---|
| **How is a backup's dump made?** Debian bookworm ships `pg_dump` 15 and the server is PostgreSQL 16, and `pg_dump` refuses to dump a newer server. | **A pinned `postgresql-client-16` from the PostgreSQL apt repository, installed into the backend image** — the first of three options. | **D20** in `PLAN.md`, and `postgresql-client-16` added to section 2's dependency list. Backup and restore are commands; nothing on a screen moved. |
| **Is detailed logging a household setting?** `OPS-R38` says an Owner turns it on; `OPS-R35` said only the four of `OPS-R32` are changeable. | **Amend `OPS-R32` and `OPS-R35` to five settings, detailed logging being the fifth** — the first of three options. | `docs/amendments/009-operations-log-detail.md` (approved, and `specs/009-operations.md` amended with it), **D21** in `PLAN.md`, and the fifth row of `household.html`. |

## What a review should look at, and in what order

1. **`household.html`** — five settings, the Member's read-only form, and the audit row a change leaves.
   This is the page most of the phase's decisions are on.
2. **`export.html`** — the files, the three an Owner gets, and what is never in any of them.
3. **`time-zone.html`** — the second step of a change that `OPS-R33` says must ask twice.
4. **`audit.html`** — the date filter and the pager the identity phase's page did not have.
5. **`connection-states.html`** — what a lost encryption key costs, and where the key must be kept.
6. **`states.html`** — the four states, and where each job's outcome is read.

**Approved, and the phase was built from it.** The six questions above were answered with the approval,
the pages stand as drawn, and the screens were written from them in slice 9.8 — Settings → Household
with its five settings and the trail a change leaves, the time zone's two steps, the audit view's dates
and pager, the export page with its ten files, and the connection state a restore onto a different key
leaves (`PLAN.md` section 7, "Phase 9, slice 9.8 — the operations UI, and phase 9's full gate").
`states.html` stays a review sheet for comparing the four states, because those states belong to the
screens rather than being screens of their own.

## What the plain-words pass changed

**Every sentence on these pages was reworded, and every control keeps the act it had** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, sections 1 and 5.1 to 5.6). The household's
settings are **Household name · Time zone · Sync hour · Backup hour · Detailed logging · Currency**,
with **Save** and **Cancel**; the export lists its files in plain words and its README line is one
sentence, with **Download** as the button; the time-zone dialog asks **Change time zone?** and says
what moves in words; and both audit pages are **Activity log**, with the filters **Activity** and
**Who** and the kinds named in plain words.

The two pages here that draw the settings rail without being settings screens — `connection-states.html`
and `states.html` — carry the renamed items (*Your profile*, *Activity log*) and name a connection's
**Sync history** by its new name. Every page in this folder that shows one of these screens was redrawn
and re-rendered; `phase-00-foundation`, `phase-02-accounts`, `phase-08-dashboard` and the phases after
this one are untouched.

## The member's request of 2026-12-09: the filter bar stands level

`audit.html`'s four filters are laid out from the top (`operations.css`, `.filters`), so the titles —
*Activity*, *Who*, *From* and *To* — share one line although From and To carry a hint under their dates;
and the two buttons stand in the band an input is, offset by a title's own line (`.filters__actions`), so
their edges meet those of the boxes beside them. The two hints the screen has drawn since slice 9.8 —
*The household's own first day, and the whole of it.* and its *last day* twin — are added to the page
with them, because the drawing did not carry them and the screen did. No requirement covers where a
control sits, so this is a drawing corrected as the member asked rather than a requirement met, and the
words of the six pages are unchanged by it.

`audit.png`, `audit.frame.png` and `audit.phone.png` were re-rendered and changed, the last of which
shows the four fields stacked as a phone must with their hints under them; every other page of this
folder rendered byte-identical.

