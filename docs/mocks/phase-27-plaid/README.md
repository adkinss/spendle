# Phase 27 mocks — Plaid, a fourth service, and one feed for one account

These are the drawings of phase 27 (D73). **Drafted on 2026-12-15 and awaiting the user's approval**, which is
the gate before any UI test or UI code (`.clinerules` section 7). The words they need in `specs/` are in
`docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md` and
`docs/amendments/016-plaid-spec-draft.md`, approved by the user on 2026-12-15 and not applied yet. The facts
behind them are in `docs/research/plaid.md`.

Every page loads the sheets of the approved connections pages (`../phase-21-connections/change.css` and the
sheets it builds on), the PayPal phase's `../phase-23-paypal/change.css`, the Venmo phase's
`../phase-24-venmo/change.css`, and `../phase-02-accounts/accounts.css` for the dialog. `change.css` here adds
the four-tile row, the saved keys, the new-or-existing choice, the twin's three acts, the stand-in for Plaid's
window, and the account's feed line.

**Every name, amount and date on these pages is made up.** Plaid's Link window runs in Plaid's own frame and
Spendle cannot draw it, so `link.html` shows a plain dashed stand-in labelled as Plaid's.

## 1. The pages, and the spec ids each one shows

| Page | What it draws | Spec ids |
|---|---|---|
| `connections.html` | The box with four tiles in one row (Plaid counts against 10, the others against 5), and eight connections, three of them Plaid: one active, one needing a new sign-in, one disconnected | `SYN-R06`, `SYN-R53` to `SYN-R55`, `PLD-R04`, `PLD-R19` |
| `add-plaid.html` | The Plaid page with the keys saved (the client ID's last four characters, the secret as dots), the three steps, Connect a bank, the count of 10, and the two refusals | `PLD-R01`, `PLD-R02`, `PLD-R04`, `PLD-R05`, `PLD-S01`, `PLD-S05`, `PLD-S06` |
| `add-plaid-no-keys.html` | The same page before any keys: two boxes, and Connect a bank unavailable with the reason | `PLD-R01`, `PLD-R04`, `PLD-S05` |
| `link.html` | The page behind Plaid's window, the connection made, the window closed with nothing stored, and the wait while the server swaps the token | `PLD-R05` to `PLD-R07`, `PLD-S06`, `PLD-S08`, `PLD-S09` |
| `view-plaid.html` | A Plaid connection: Edit and Sync now, the accounts line (and the brokerage account that cannot be read), the history with a *Before the switch* column | `SYN-R56`, `SYN-R62`, `PLD-R09` to `PLD-R16`, `PLD-S11`, `PLD-S16`, `PLD-S19`, `PLD-S20` |
| `edit-plaid.html` | The name, **Reconnect with Plaid**, the accounts table with **Move feed** and *Stop the sync*, a brokerage account that cannot be added, and Disconnect that says Spendle tells Plaid first | `SYN-R57`, `SYN-R61`, `PLD-R08`, `PLD-R12`, `PLD-R20`, `PLD-S10`, `PLD-S15`, `PLD-S24` |
| `edit-plaid-map.html` | The mapping form twice: *Make a new account*, and *Use an account that Spendle already has* with the switch-over sentence; and the twin warning with its three ways out | `SYN-R19`, `SYN-R60`, `SYN-R62`, `SYN-S60`, `SYN-S63`, `SYN-S64` |
| `move-feed.html` | Move feed, step 1: the other connections' accounts that no account uses | `SYN-R61`, `SYN-S61` |
| `move-feed-confirm.html` | Move feed, step 2: the confirmation names both connections, says what stays, and states the price of the switch-over date | `SYN-R61`, `SYN-R62`, `SYN-S61`, `SYN-S62` |
| `account-feed.html` | An account's page: the connection that reads it, the one that read it before, the switch-over date, and the number of rows it kept out | `SYN-R62`, `SYN-S60`, `SYN-S62` |
| `states.html` | Sign in again, keys refused (every Plaid connection stops), history too large, Plaid not ready (not a failure), a sync in progress, a row Plaid changed or withdrew, a row in another currency, and Disconnect with the page's words when Plaid does not answer | `PLD-R15` to `PLD-R20`, `PLD-S19` to `PLD-S24` |

Each page is captured three ways by `scripts/render-mocks.sh`: `mock27-render2` → `finished
name=mock27-render2 exit=0 seconds=40`, 11 pages, 33 captures.

**What the first render showed, fixed.** Four tiles at phase 21's width wrapped to a second row, so
`change.css` narrows the tile to 18.5 rem and four stand in one row at 1440.

**What was read, and what was not.** I looked at 11 of the 33 images: the plain 1440 capture of every page
except `edit-plaid.html`, and the phone capture of `edit-plaid-map.html`. Each shows the top 900 pixels only,
so the lower part of a long page (the history of `view-plaid`, the lower panels of `states`, the second
column of `edit-plaid-map`) was not looked at. Seven of those were looked at only before the second render, which changed only the tile width and one spacing token (`--space-5`, which the tokens do not define, became `--space-6` on `link.html`). No `.frame.png` was looked at, and no other phone capture. The
page words are **not** held to ASD-STE100, which only `../phase-16-tags/` is (`.clinerules` section 7); they
are written in the voice of the phase 23 and 24 pages.

## 2. What the drawing decides, each one the review may move

1. **The keys live on the Plaid page, above Connect a bank.** One panel for the household's keys, one for the
   bank, so an Owner does step 1 once and then only step 2 (the user's answer of 2026-12-15).
2. **The secret is never drawn back.** A saved set shows the client ID's last four characters and dots.
   Replacing the keys needs both again (`PLD-R01`, `PLD-R02`).
3. **A Plaid connection in `NEEDS_REATTACH` has the pill *Sign in again*** and not *Needs attention*, because
   it names the task. The other states keep the pills of the approved pages.
4. **A disconnected Plaid row offers View and Edit, and no Sync now.**
5. **Move feed is two steps**: a choice, then a confirmation that names both connections and the price. The
   price is stated plainly: a row that the old feed never delivered and that is dated on or before the switch
   is not stored (amendment section 3, item 5).
6. **The account's page names its feed.** One line, plus four facts. Nothing else on the page moves.
7. **A twin is warned of with three ways out** (add as its own, ignore, move the feed) and never refused.
8. **The count of skipped rows is a column of the history**, *Before the switch*, drawn only on Plaid's page
   here. The amendment gives the rule to every service, so a SimpleFIN history would draw it too; that is a
   one-column change in slice 27.8.
9. **Move feed and Disconnect confirm with one press**, not a typed phrase. A typed phrase is drawn only for
   archiving an account (phase 20).
10. **Plaid's window is a stand-in.** The page's tests can check only what it sends to Link and what it does
    with the answer. Link itself is checked by hand in slice 27.9.
11. **The Plaid tile's words are as long as the other tiles'.** The review of 2026-12-15 cut the second
    sentence (*Use it when SimpleFIN does not have your bank*), so the tile reads *Reads your bank and card
    accounts.* on one line, the words of SimpleFIN Bridge's tile. The PayPal and Venmo tiles wrap to two lines.
12. **One thing the drawing does not settle.** The Edit page's Reconnect panel stands above the accounts,
    where SimpleFIN's setup-token panel stands.
