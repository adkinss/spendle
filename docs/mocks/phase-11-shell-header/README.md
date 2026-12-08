# Phase 11 mocks — the header-only shell and the member's menu

This folder is a **revision of phase 0's app shell**, not a new feature phase. Phase 0 built the shell
as an icon rail beside a header (`docs/mocks/phase-00-foundation/`); this sheet withdraws the rail,
leaves the header as the whole navigation, and adds the member's own menu at the header's end. It is
the drawing of `docs/amendments/000-vision-shell-header-and-user-menu.md`, and **approval of this
folder is the gate before any frontend code changes** (`.clinerules` section 7).

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-11-shell-header
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`). Headless Firefox does the
rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`). The tokens and
the logo are the phase 0 folder's, linked rather than copied, so the two shells cannot drift apart.

## The pages

| Page | What it shows | Requirements it answers to |
|---|---|---|
| `shell-dark.html` | The shell in the theme Spendle ships first, with the rail withdrawn: the five money destinations in the header, the screen you are on marked by the underline, and the member's menu (closed) to the right of the theme control | `SPD-R34` (usable at 1280px and at a phone width, never a state in colour alone), `SPD-R35` (dark first), `SPD-R37` (a control is named by its words) |
| `shell-menu.html` | The same shell with the member's menu open beside the member's name | `SPD-R34` (the open state is a shape and a colour), `SPD-R37`, `IDN-R36` (sign out) |
| `shell-light.html` | The same shell in the light theme — the same markup with the theme changed, so the two captures differ in exactly the thing under review | `SPD-R35` |

Supporting files: `header.css` (the mock's own classes, every value a token of
`../phase-00-foundation/tokens.css`).

## Decisions to approve, all reversible

1. **Settings lives in the member's menu and nowhere else.** No sixth destination in the top bar; the
   drawer the rail's settings icon went into is the member's own menu. This is the user's own answer
   of 2026-12-08 to the one question this change asked, over three alternatives (a header destination,
   a header icon, or both).
2. **The member's button is their display name in words**, with a disclosure caret, right-justified
   and to the right of the theme control. It is not an avatar or an icon alone, because `SPD-R37` names
   a control by its words and the name is the one the member already answers to.
3. **The menu holds exactly two entries** — Settings (keeping the rail's settings glyph, so no member
   learns a second icon) and Sign out (`IDN-R36`) — with a rule between them. It carries no figure and
   no notification of its own.
4. **The one new standard glyph is the disclosure caret** (a chevron). It joins `icons.tsx` as a shared
   mark rather than new art direction. The settings glyph is the rail's own, reused unchanged.
5. **`--rail-width` is left in `tokens.css`** rather than removed, so a later change that wants a rail
   still has the token and this change reserves no decision about it.
6. **On a phone the header wraps to two rows** — the brand mark and the two controls on the first, the
   five destinations on the second — and the "Spendle" wordmark is dropped, the mark alone carrying the
   brand at that width. The rail used to be the only navigation below the `md` breakpoint, where the
   header nav was hidden (`AppShell.tsx`, `hidden … md:flex`), so withdrawing it **must** give the
   destinations somewhere to live on a phone (`SPD-R34`). Wrapping shows all five rather than hiding
   them behind a second menu or requiring a scroll; the alternative — an icon-only theme control to buy
   the width back — was rejected because `SPD-R37` prefers a control that keeps its words.
