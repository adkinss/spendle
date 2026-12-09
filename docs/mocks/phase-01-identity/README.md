# Phase 1 mocks — household and identity

These are the screens of `specs/001-household-identity.md` (code `IDN`), drawn before any of them is
built. Phase 1 implements all 49 of the spec's scenarios, and **approval of this folder is the gate
before any UI test or UI code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-01-identity
```

Every page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`, 390x844). Headless Firefox does
the rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

These pages load the approved phase 0 sheets — `../phase-00-foundation/tokens.css` and `sheet.css` —
so the tokens, the font, the shell, the buttons, the panels, the banners and the pills are the ones
already approved, and the logo is the same `../phase-00-foundation/logo.svg`. `identity.css` holds only
what the identity screens add: the centred auth frame, form fields, the one-time link block, the
settings sub-navigation and the two-column layouts.

## The pages

| Page | What it shows | Requirements and scenarios it answers to |
|---|---|---|
| `setup.html` | The first-run setup page at the size a browser gives it, beside the three refusals it can give (a short login name, an email address as a login name, an eleven-character password) and the state a later visitor meets, where setup is closed for good | `IDN-R01`–`R05`, `R14`–`R16`; `IDN-S01`–`S07` |
| `sign-in.html` | Sign-in drawn in the state after a refused attempt, with the one message that answers an unknown login name, a wrong password and a deactivated member; beside it the reset ask of a member who cannot sign in, and its identical answer | `IDN-R31`, `R34`, `R35`, `R37`; `IDN-S26`, `S30`–`S32` |
| `members.html` | Settings → Members: the member list with roles and statuses, the role change, the deactivation and the reactivation, the create-reset-link action, invitation creation with its role, the pending invitations and the reset requests an Owner acts on | `IDN-R07`–`R13`, `R19`–`R22`, `R25`–`R27`, `R44`–`R47`; `IDN-S08`–`S11`, `S13`–`S15`, `S21`, `S22`, `S39`, `S46` |
| `links.html` | The one-time link, both kinds: the invitation link and the reset link, each shown once with its expiry and its copy control, and the recovery command's output for a household whose Owners are locked out | `IDN-R19`–`R21`, `R27`, `R28`, `R32`, `R33`; `IDN-S15`, `S23`, `S27`–`S29` |
| `accept.html` | The receiving side: the accept-an-invitation page, the set-a-new-password page, and the one page that answers a link that is unknown, expired, revoked or already used. This sheet is drawn in the **light** theme, because it is forms, and the same markup has to hold on both grounds (`SPD-R35`) | `IDN-R23`–`R26`, `R29`, `R30`; `IDN-S16`–`S20`, `S25` |
| `sessions.html` | Settings → Profile & sessions: the display name and time zone a member may change, the password change that ends every other session, and the member's own sessions with their last use, their end and the control to end them | `IDN-R13`, `R18`, `R38`–`R43`; `IDN-S34`, `S36`, `S37`, `S40`, `S41` |
| `audit.html` | Settings → Audit trail: every act of `IDN-R51` newest first, filtered, with the member and the time, and the note that only an active Owner may read it and that nothing can change it | `IDN-R51`–`R53`; `IDN-S27`, `S35`, `S47`–`S49` |

Not drawn here because no screen owns them: the request that carries the per-session token
(`IDN-R41`, `IDN-S38`) and the cookie's flags (`IDN-R39`, `IDN-S36`), which are HTTP facts rather than
pixels, and the lockout and expiry times (`IDN-R40`, `IDN-S37`), which are named in words on the
screens but are decided by the clock in the tests.


## Decisions to approve, all reversible

1. **Settings gains a sub-navigation.** The rail's settings entry now opens more than one screen, so
   Settings carries Household, Members, Profile & sessions and Audit trail across the top. Household
   is drawn in phase 9 with backup and instance settings; it is named here so the sub-navigation is
   complete from the first screen.
2. **The refusal is a banner on `sign-in.html`, not a field error.** The requirement is one identical
   answer for three causes (`IDN-R34`), so an error under a field would name the field and break that.
   The banner names neither.
3. **Refusals on `setup.html` are field errors, because there the cause is a form value** and the
   scenario requires the form to say so (`IDN-S05`, `IDN-S06`): the field is marked and the rule is
   stated in words, with a glyph as well as the alert colour (`SPD-R34`).
4. **Currency is text with a "Fixed in this version" pill, not a disabled select** (`IDN-R03`): a
   disabled control invites a click and explains nothing.
5. **One-time links are shown in a monospace stack.** A link is copied by hand, so it is set in the
   system monospace stack; this is a mock-level helper class, and no design token is added for it.
6. **The audit trail is newest first and filterable by member and by kind of act.** The spec requires
   an Owner to read it (`IDN-R53`) and says nothing about arrangement; the order and the filters are
   the design decision.
7. **"You are here" on the current session, with no End button on it.** A member ends their other
   sessions (`IDN-R43`); the session they are using is named rather than offered.
8. **The recovery command is drawn as a terminal block on `links.html`**, because it is the answer when
   no Owner can sign in and it is not a screen. Approving it is approving that the command, not a page,
   carries that case.
9. **On a phone the tables scroll sideways inside their panel.** A member row carries five columns and
   the audit trail three, and a 390px screen cannot hold them; the panel scrolls rather than the page,
   so no column is dropped and every row action stays reachable. Card lists were the alternative and
   are a bigger commitment for four tables; if you prefer them, that is a change to this sheet and to
   the UI.

## What is deliberately not here

- **No email of any kind.** Every invitation and reset link is shown on screen and copied by the
  household (`D3`). Where a member who cannot sign in asks for a reset, the ask appears in the Members
  screen for an Owner to act on; nothing is sent anywhere.
- **No sign-up page, no single sign-on, no multi-factor authentication.** Public self-registration is
  out of scope, and setup is the only way a household comes to exist.
- **No passkey, no "remember me", no theme control on these screens.** The theme control lives in the
  shell header and is drawn in phase 0.
- **No figure of any kind appears anywhere in this folder.** Everything on these screens is a name, a
  role, a state or a time; no money is shown, because no money data exists in phase 1.

## Decision 9, and what its evidence is

Decision 9 was first approved on a description that turned out to be wrong: four of the seven phone
captures were clipped, because the shell's main grid track was a bare `1fr` and a wide table set the
width of the whole column. That is fixed — the track is `minmax(0, 1fr)` in
`../phase-00-foundation/sheet.css`, the sub-navigation wraps instead of scrolling, and the tables hold
their width so their panels scroll.

The captures to read for decision 9 are `members.phone.png`, `audit.phone.png`,
`sessions.phone.png` and `links.phone.png`. In them the header, the sub-navigation and every panel fit
the 390x844 screen, and the wide tables are cut at the panel's edge as they are meant to be: the
record continues inside the panel rather than off the page. The desktop captures are byte-identical to
the ones approved earlier.


## What the plain-words pass changed

**Every sentence on these pages was reworded, and no act moved** (2026-12-09,
`docs/amendments/000-vision-plain-words-second-pass.md`, sections 1 and 5.4 to 5.6). *Profile &
sessions* is **Your profile**, and *Audit trail* is **Activity log** — in the rail, in the
sub-navigation and as a heading. *Reset link* and *Create a reset link* are both **Reset
password**; a member's own sessions end with **Sign out** and **Sign out everywhere else**;
`members.html`'s panels are *Members*, *Password reset requests* and *Invitations* without counting
anything in the title; and `links.html` names its two panels **Invitation link** and **Password reset
link**. The mock comments are the engineering record and are untouched: the spec numbers still live
there.

**First drawn, then built: slice 15.3 of **D56**, 2026-12-09.** The redraw left `members.html`'s
invitations table with a **Role** and an **Expires** column and a *created* sub-line, while the built
screen draws the row section 5.4 asks for — *Member · waiting · expires 3 Dec 2026* — because the sheet
has an invitation's raw state become its own word. The table now draws that row, with the two
invitations waiting, and the folder was re-rendered (`mocks-render exit=0`, forty seconds, both this
folder and `phase-10-narration`) so the drawing and the screen are read as one.

