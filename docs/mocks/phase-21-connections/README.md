# Phase 21 mocks — the connections table, a page per service, View and Edit

These are the drawings of the request of 2026-12-12. **The user approved them on 2026-12-12**, which is the
gate before any UI test or UI code (`.clinerules` section 7). The words they need in `specs/` are the
amendment `docs/amendments/003-simplefin-connections-table-and-services.md`, approved the same day and
applied to `specs/003-simplefin.md` and `specs/012-getting-started.md` with this folder.

## 1. The request, and what phase 21 builds of it

The user asked for Settings → Connections to be reorganised for many connections: a table with a row for
each connection (name, owner, last synced, and icon buttons for view, edit and sync), a box at the top
headed *Add connection* with one icon for each service, and the SimpleFIN part of today's *Add a
connection* box moved to a page of its own. The request names PayPal and Venmo, and the user's answers of
the same day put them in later phases (`PLAN.md`, phases 22 to 24). **Phase 21 builds the reorganisation
with one service, SimpleFIN Bridge.** `connections-later.html` shows the same page with the later services,
so the review can judge whether the layout holds them; it is not built in this phase.

## 2. The pages, and the spec ids each one shows

| Page | What it draws | Spec ids |
|---|---|---|
| `connections.html` | The *Add connection* box with the SimpleFIN tile, the four totals, and the table of five connections in four states, with View, Edit and Sync now as icons | `SYN-R54`, `SYN-R55`, `SYN-R06`, `SYN-R31`, `SPD-R24`, `SPD-R37` |
| `add-simplefin.html` | The SimpleFIN page: the four steps, the name, the token with the API's refusal under it, and the same page when all 5 connections are in use | `SYN-R55`, `SYN-R02` to `SYN-R08`, `SYN-R11` |
| `view.html` | One connection: its state and sentence, the facts of a card, the accounts it feeds as links, and its sync history | `SYN-R56`, `SYN-R07`, `SYN-R30`, `SYN-R47`, `SYN-R48` |
| `edit.html` | One connection's acts: rename, Choose accounts, a new setup token, and Disconnect apart from the rest | `SYN-R57`, `SYN-R07`, `SYN-R15` to `SYN-R20`, `SYN-R33`, `SYN-R12` |
| `states.html` | Loading, no connection yet, the read failed, and a connection page that is not there | `SYN-R01`, `SPD-R25` |
| `connections-later.html` | **Not built in phase 21.** The box with SimpleFIN, PayPal and Venmo tiles, and seven connections owned by two members, with Import statement as a Venmo row's third act | none yet; phases 23 and 24 |

Each page is captured three ways by `scripts/render-mocks.sh`: the page at 1440x900, the same page inside a
browser window, and the page at a phone width. `mock21-render5` → `finished name=mock21-render5 exit=0`,
18 captures. The captures were read rather than assumed: the tile, the five rows and their three icons,
the pages of one connection and the four states all render, and the acts stand flush at the table's right
edge.

**Three faults the renders showed, fixed rather than explained away.** The first render drew a tooltip
bubble over the disconnected row; the bubble is gone, and the button keeps its words as its tooltip and its
name. View's facts ran together on one line, because the facts grid lives in the SimpleFIN sheet, which
these pages do not load; `change.css` now repeats it, with the reason beside it. And the sync history's
sentences stood at the right edge, because the shared sheet aligns a table's last column for its acts;
that table now aligns its last column to the left.

**Two limits of the captures.** At 390 wide the page's head and the box fill the capture, so the table
stands below the fold in `connections.phone.png`; the table scrolls sideways at that width
(`table-scroll`), and the 1440-wide capture is where its acts are drawn. And a capture stops at the
window's height, so the lower panels of `edit.html` (the setup token and Disconnect) and the last rows of
`view.html` and `connections-later.html` are in the HTML and not in the PNG; the review reads them in the
page itself.

**A fault the review of phase 23 found here, fixed on 2026-12-13.** *Save the name* on `edit.html` stood
level with the field's title rather than its box, because `.form--row` lays a row out from the top and the
button had no title above it. It now carries `form__actions--on-band` from
`../phase-04-categories/categories.css`, the approved rule that puts a button in the band an input is.
`mock21-render6` → `finished name=mock21-render6 exit=0`; the three `edit` captures changed and the other
fifteen are byte-identical. Measured in `edit.png`: the box and the button both run from y 340 to 381.
*Replace setup token* stands under its box rather than beside it, so it was not out of line and is
unchanged. The built screen had the same fault the other way round — its row was laid out from the bottom,
so the button stood level with the hint — and `ConnectionEditScreen.tsx` was fixed with it.

## 3. Decisions the drawing makes, each one the review may move

1. **The Owner column is the member who added the connection**, which is the user's answer 3 and the fact
   `SYN-R07` already stores. A household that wants "Sam's PayPal" renames the connection on Edit.
2. **A tile says how many of its service's connections are in use** (*4 of 5 in use*), because the limit
   is per service (answer 4) and a member should see a full service before a refusal says so.
3. **Sync now on a disconnected row is drawn but not available**, so the columns line up, and its words
   say why: *Sync now. Reconnect it from Edit first.* The other states keep the press, and the server
   refuses a state that may not sync in its own words (`SYN-R26`), as the card does today.
4. **View offers no act that removes.** Disconnect and Remove are on Edit, in their own panel apart from
   the rest, and each opens the confirmation it opens today (`SPD-R38`).
5. **A claim that succeeds lands on Edit**, where its accounts are chosen, because that is the next thing
   a member does (`SYN-R15`, `GST-R01` step 2).
6. **The second level is gone.** *Choose accounts* and *Sync history* were two tabs under one connection;
   each now has one home, on Edit and on View, and the old addresses lead there.
7. **The service mark is a drawn bank**, in the same 24-unit stroke as every other glyph, with the
   service's name beside it everywhere it stands. It is not SimpleFIN's own logo, because Spendle draws its
   own glyphs. **If the review wants a service's own logo**, say so, and the mark becomes an image.

## 4. The words

**The words are read by the style check, and they are not clean.** `scripts/check-ste-text.sh
/workspace/docs/mocks/phase-21-connections` → **`9 problems`** (`mock21-ste2`), and it read **471 pieces**
of the six pages' visible text: 50 in `add-simplefin.html`, 126 in `connections-later.html`, 98 in
`connections.html`, 74 in `edit.html`, 36 in `states.html` and 87 in `view.html`, counted with
`tests.support.ste_text.pieces_of_page`. Every one of the nine is a sentence the page carries over from the
application or from an approved drawing: the API's own refusal (*has already been used*), the server's
state sentence (*Everything is working*), the account names of the example data (*Everyday Checking*),
the existing button *Stop syncing*, the failed read's banner (*Couldn't load connections.*) and a run's
sentence (*didn't answer*). Changing those is a change to the application's words, not to this layout.
**This folder is therefore not one of those the gate's check is pointed at**, which is `phase-16-tags`
alone, and it joins `phase-17` to `phase-20` among the folders the check does not cover. Two sentences of
this folder's own that the first reading found (`mock21-ste`, 12 problems) were rewritten.

**The registry the folder joins.** `backend/tests/unit/test_plain_messages.py`'s `DRAWN_MOCKS` gains
`phase-21-connections`, so every page is read for a rule number in its visible text; the rule numbers stand
in comments. `mock21-guards` (`scripts/check-slice.sh` over `test_plain_messages.py` and
`test_ste_text.py`) → `finished name=mock21-guards exit=0`, `24 passed`.

## 5. The slices this phase lands in, once approved

21.1 the amendment applied to `003` and `012`; 21.2 the backend: the service on a connection, its
migration, and the limit per service; 21.3 the table and the box; 21.4 the SimpleFIN page; 21.5 View;
21.6 Edit; 21.7 the old addresses, the guide's step 2, and the whole gate. Each slice is a RED run of its
own tests and then the least code that passes them.
