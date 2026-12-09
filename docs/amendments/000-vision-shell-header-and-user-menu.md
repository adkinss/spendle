# An amendment to the app shell: the header is the whole navigation, and the member's menu carries Settings

**Status: approved by the user on 2026-12-08, and built from this drawing in the same change**
(`PLAN.md`, D48, whose note is in section 7). This one is a change of *design*, not of a
numbered requirement: the icon rail is phase 0's (`docs/mocks/phase-00-foundation/README.md`,
decision 4) and `docs/research/discovery.md` section 4, and the member's menu is new. What it does
touch in `/specs` are the rules that already govern every control — `SPD-R34` (usable at 1280px and at a
phone width, contrast at or above WCAG AA, **never a state in colour alone**), `SPD-R35` (dark first,
a light theme from the same tokens), and `SPD-R37` (a control carries the words that name it) — plus
`IDN-R36` for the sign-out the menu offers. The drawing of it is `docs/mocks/phase-11-shell-header/`.

---

## 1. The report

Reading the running application, the user:

> *"I don't see the value of having a left-side vertical menu bar AND a top menu bar in the app. I
> prefer to keep the top menu and would like the side menu to go away. The settings icon in the side
> menu would need to be added to the top menu. I propose that a user profile be added to the top menu,
> right-justified, and to the right of the light/dark theme button. It would be the name of the logged
> in user and clicking it would have the Settings link in it, as well as the sign out option (don't
> remove the sign out capability under \"Profile & sessions\")."*

Two controls say the same five things twice. The rail draws each money destination as an icon, and the
header draws the same five as words; the rail then has to be learned by hover, and the header already
names every destination. The only thing the rail adds is a second home for the same links, and the
one entry it does keep to itself — Settings — is the one a member reaches for least and, being a
*place you go to configure*, sits more naturally with the member's own name than with the five money
screens. The user's own reading of their application is right, and the phase 0 rationale for the rail
("Settings is a rail entry only, because it is not a money screen") is an argument for taking Settings
*out of the money navigation*, which this change does — it just no longer needs a whole second
navigation bar to hold it.

## 2. The behaviour proposed

**The icon rail is withdrawn.** The header becomes the single navigation. The five money destinations
stay exactly where they were — Dashboard, Transactions, Bills, Forecast, Insights, in the header, in
that order — and the active one keeps its mark: the underline, which is a shape as well as a colour
(`SPD-R34`). Nothing replaces the rail; the page simply gains the column back.

**A member's menu is added at the header's end, right-justified, to the right of the theme control.**
Its button carries the signed-in member's own display name in words (`SPD-R37` — a control is named
by its words, and this one is not an icon alone), and a disclosure caret says it opens something.
Pressing it opens a small panel holding:

1. **Settings** — a link to `/settings`, wearing the settings glyph the rail used, so the drawing is
   the same one the application already draws and no member has to learn a second icon for it.
2. **Sign out** — the same act `IDN-R36` and `signOut()` already provide.

**Settings leaves the money navigation entirely.** It is not a sixth destination in the header row;
it lives, and lives only, in the member's menu. This is the user's own answer to the one question this
amendment asked (`docs/mocks/phase-11-shell-header/README.md`, decision 1).

**Sign out under Settings → Profile & sessions stays.** `IDN-R43` still lists every session of the
member with a control to end one; the *Sign out* button beside *End every other session* is not
touched. The menu's *Sign out* is a second, nearer way to the same act, not a replacement for the
page's.

## 3. What this changes, and what it does not

- **Changes:** `frontend/src/app/AppShell.tsx` (the rail's `<nav>` goes, the grid becomes one column,
  the member's menu arrives), `frontend/src/app/routes.tsx` (no new destination — Settings stays in
  `DESTINATIONS.settings` and is reached from the menu, so `NAV` is unchanged), a new
  `CaretsGlyph`-style disclosure mark in `frontend/src/app/icons.tsx`, and `AppShell.test.tsx` (it
  reads the rail by name today, so it genuinely moves — for the fourth time, and it is said out
  loud).
- **Does not change:** the theme control and its rule (`SPD-R35`), the header's five money
  destinations and their order, every screen behind the shell, the Settings sub-navigation
  (`SettingsLayout`), `OPS-R27`'s Export page, and `IDN-R43`'s sessions table with its own *Sign out*.
- **One token stops being used:** `--rail-width`. It is left in `tokens.css` rather than removed, so
  the mock and the application stay in step, and a later change that reuses a rail has it.
