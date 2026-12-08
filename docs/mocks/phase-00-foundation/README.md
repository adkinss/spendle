# Phase 0 mocks — the design system, the logo and the app shell

Phase 0 implements **no** spec of its own; it builds what every later phase stands on. So these
sheets are the design system itself, drawn from the tokens of `docs/research/discovery.md` section 4
(which took them from `docs/mocks/mock.jpg`), the logo redrawn from `docs/mocks/logo.jpg`, and the
shell the later phases' screens will be built inside. **Approval of this folder is the gate before
any frontend code is written** (`.clinerules` section 7, `PLAN.md` section 5 step 2).

## How they are rendered

```
scripts/render-mocks.sh          # every phase folder; each page three ways
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`). Headless Firefox does the
rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`).

## The pages

| Page | What it shows | Requirements it answers to |
|---|---|---|
| `tokens-colour.html` | Every colour token in both themes, with its value, its role and its measured contrast | `SPD-R34` (WCAG AA, never colour alone), `SPD-R35` (dark first, with a light theme from the same tokens) |
| `tokens-type.html` | The type scale and the two weights, money as it is rendered, the spacing step, the radii, the shadows and the motion | `SPD-R08` (symbol, separators, two decimals, explicit sign, tabular figures), `SPD-R34` |
| `logo.html` | The mark at 64, 32, 24 and 16px, the header lockup and the sign-in lockup, on both grounds | `SPD-R35`; the redraw itself is `docs/research/discovery.md` section 4 |
| `shell-dark.html` | The shell in the theme Spendle ships first: the icon rail, the header navigation with the five destinations and settings, the page frame, and the state a route is in before its screen exists | `SPD-R21` (no invented figure), `SPD-R25`, `SPD-R34`, `SPD-R35` |
| `shell-light.html` | The same shell in the light theme — the same markup with the theme changed, so the two captures differ in exactly the thing under review | `SPD-R35` |
| `states.html` | The three states the shell itself owns: loading, the API unreachable, and a route whose screen does not exist yet, plus the focus ring and two state pills | `SPD-R25` (what is missing is said), `SPD-R27` (an external failure is contained and named), `SPD-R34` (`BIL-R31`: a state is never colour alone) |

Supporting files: `tokens.css` (the tokens themselves, with every measured ratio beside its value),
`sheet.css` (the mock's own classes and the self-hosted font), `logo.svg` (the mark).

## Decisions to approve, all reversible

1. **The type family is Figtree**, self-hosted, one variable file covering weights 300–900, built by
   `scripts/build-font.sh` from a pinned release and committed under `frontend/public/fonts/`. It is
   a geometric humanist sans that matches the supplied wordmark's geometry, and its tabular-figure
   feature survives subsetting, which `SPD-R08` needs. The alternatives considered were Outfit (more
   geometric, less legible at small sizes) and Inter (the sibling project's choice, less like the
   wordmark). Changing the family is one token: `--font-sans`.
2. **The light theme's values**, which the supplied mock does not contain: the same hues one step
   darker. Every pair is measured in `tokens.css` beside its value.
3. **`--primary-strong` for filled buttons.** The mock's primary `#0284C7` is kept for brand, icons
   and the active marker, but white text on it measures 4.10 and a button's label is normal text, so
   a filled button uses `#0369A1` (5.93). This is the one place a token is added to the mock's
   palette, and it is added for `SPD-R34`.
4. **The navigation**: Dashboard, Transactions, Bills, Forecast, Insights in the header, the same
   five plus Settings in the icon rail (`docs/research/discovery.md` section 4). Settings is a rail
   entry only, because it is not a money screen. **Corrected on 2026-12-08:** the icon rail is
   withdrawn and Settings moved into the member's own menu beside the theme control
   (`docs/amendments/000-vision-shell-header-and-user-menu.md`, drawn in
   `docs/mocks/phase-11-shell-header/`). This sheet is left exactly as the phase 0 drawing that was
   approved, and the correction is recorded here rather than redrawn into it.
5. **The logo redraw**: the arm proportions, the eye's size and position, the round stroke ends, the
   gradient's direction and the tagline's letterspacing. The wordmark and the tagline are live text
   in the UI font, not outlines, so they stay readable and selectable.
6. **The shell's three states** and their wording, in particular that the error state says a read
   failed, that nothing was changed and that no figure is guessed.

## What is deliberately not here

The dashboard's panels, its empty state and its over-budget state belong to the screen that owns the
data (phase 8), and are mocked with that screen: version 1 has no budgets, so the mock's *Monthly
Progress* and *Progress to Plan* are not built (`PLAN.md` decision D9). No figure appears anywhere in
this folder except the money panel of `tokens-type.html`, which is labelled as a formatting sample,
because no figure may be shown that is not derived from stored data (`SPD-R21`).

## One correction after phase 1

`sheet.css` line 59 was `grid-template-columns: var(--rail-width) 1fr`. A bare `1fr` track cannot be
narrower than its smallest content, so the first phase 1 screen carrying a wide table widened the main
column past a phone's screen and clipped the panel and the header pill with it. It is now
`minmax(0, 1fr)`, and `.main` carries `min-width: 0` for the same reason one level down. Nothing in
this folder changed: re-rendering all six pages produced eighteen PNGs byte-identical to the approved
ones (`cmp` on each), because no phase 0 page is wide enough for the track to matter. The phase 1
phone captures are where the difference shows.

## What the renderer needed

```
scripts/render-mocks.sh docs/mocks/phase-00-foundation    # a folder, relative or absolute
```

`scripts/render-mocks.sh` renders through the Playwright build of Firefox, pinned **by digest**, not
by tag (`ghcr.io/browserless/firefox@sha256:6ce63246…c8c7f5`, browserless 2.64.4, Firefox build
1572). A tag moves; a digest cannot, so a later release cannot change what an approved mock shows
without the change appearing in the script. That image puts no `firefox` on the `PATH`, keeps its
browser under a build-numbered directory, runs as its own unprivileged user, and gives that user no
home directory; the script resolves the binary at run time, runs as the invoking user so the PNGs
belong to them, and makes the profile directory. A folder argument is resolved to an absolute path
before rendering, because the seam's contract is `--input ABS --output ABS`. The `MOCK_RENDERER` seam
is untouched, so the script's own tests still drive it without a browser.
