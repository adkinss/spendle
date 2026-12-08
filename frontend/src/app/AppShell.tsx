/**
 * The app shell: the header, and the region every screen is drawn in. Approved in
 * `docs/mocks/phase-11-shell-header/`, which withdrew the icon rail of
 * `docs/mocks/phase-00-foundation/` (`docs/amendments/000-vision-shell-header-and-user-menu.md`).
 *
 * Three things it is responsible for. It marks the destination you are on by a shape as well as a
 * colour (`SPD-R34`). It draws the theme the member chose, or the device's own, and lets them
 * overrule it (`SPD-R35`). And it holds the boundary that shows the loading state while a screen is
 * on its way, so a screen that is still loading never blanks the navigation.
 *
 * **The header is the whole navigation.** The five money destinations of `NAV` are drawn here and
 * nowhere else, and Settings is deliberately not among them: it lives in the member's own menu at the
 * header's end (`./UserMenu`), beside the theme control.
 *
 * A fourth is a rule the phase 1 mocks established: the grid's track is `minmax(0, 1fr)` and the main
 * region carries `min-w-0`. A bare `1fr` is wide enough to hold a table's own minimum width, so a
 * member table on a phone would set the width of the whole column and push the page sideways. jsdom
 * cannot measure layout, so it is the phone captures of `docs/mocks/phase-01-identity/` — and
 * `AppShell.test.tsx`, which reads both classes as text — that hold this.
 *
 * A fifth is the phone (`SPD-R34`). With no rail to carry navigation below the `lg` breakpoint, the
 * header wraps to two rows there: the brand and the two controls on the first, the five destinations
 * on the second, wrapping onto a further line if they must — so nothing is clipped and nothing hides
 * behind a second menu. The "Spendle" wordmark is dropped at a phone width, where the mark alone is
 * the brand and the room belongs to the controls (`docs/mocks/phase-11-shell-header/README.md`,
 * decision 6; the drawing wraps below `md` and the implementation below `lg`, because the one row stops
 * fitting sooner than the drawing's breakpoint).
 */
import { Suspense, useEffect, useState, type JSX } from "react";
import { NavLink, Outlet } from "react-router";

import { MoonGlyph, SunGlyph } from "./icons";
import { Logo } from "./Logo";
import { NAV } from "./routes";
import { RouteLoading } from "./states";
import { chooseTheme, readStoredTheme, resolveTheme, startTheme, type Theme } from "./theme";
import { UserMenu } from "./UserMenu";

const NAV_ITEM = "relative flex items-center gap-2 whitespace-nowrap rounded-md px-3 py-2 text-sm";
const NAV_RESTING = "text-text-muted hover:text-text";
const NAV_ACTIVE = "nav-active text-accent-text";

/** The member's own choice, or the device's, resolved once when the shell mounts. */
function initialTheme(): Theme {
  return resolveTheme(
    readStoredTheme(window.localStorage),
    window.matchMedia("(prefers-color-scheme: light)").matches,
  );
}

export function AppShell(): JSX.Element {
  const [theme, setTheme] = useState<Theme>(initialTheme);

  // The pre-paint script has already applied the theme; this keeps following the device while no
  // choice is stored, and stops when the page goes away.
  useEffect(() => startTheme(), []);

  function toggleTheme(): void {
    const next: Theme = theme === "dark" ? "light" : "dark";
    // `chooseTheme` remembers the choice and applies it, so this control is the whole rule.
    chooseTheme(next);
    setTheme(next);
  }

  return (
    <div className="grid min-h-screen grid-cols-[minmax(0,1fr)] grid-rows-[auto_1fr]">
      <header className="flex min-h-[var(--header-height)] flex-wrap items-center gap-3 border-b border-line bg-surface px-4 py-3 lg:flex-nowrap lg:gap-6 lg:px-6 lg:py-0">
        <span className="flex items-center gap-3">
          <Logo size={28} />
          {/* The wordmark is dropped at a phone width: the mark alone is the brand there, and the room
              belongs to the two controls (`docs/mocks/phase-11-shell-header/`). */}
          <span className="hidden text-lg font-semibold sm:inline">Spendle</span>
        </span>

        {/* The only navigation now the rail is gone (`SPD-R34`). Below `lg` it takes a row of its own
            under the brand and the two controls, and wraps onto a further line if it must. */}
        <nav
          aria-label="Sections"
          className="order-3 flex w-full flex-wrap items-center gap-1 lg:order-none lg:w-auto"
        >
          {NAV.map((destination) => (
            <NavLink
              key={destination.path}
              to={destination.path}
              end={destination.path === "/"}
              className={({ isActive }) => `${NAV_ITEM} ${isActive ? NAV_ACTIVE : NAV_RESTING}`}
            >
              {destination.label}
            </NavLink>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-3">
          {/* The control names the theme it switches to, and the current one is what the tokens
              already applied, so nothing about it is carried by an icon alone (`SPD-R34`). */}
          <button
            type="button"
            onClick={toggleTheme}
            className="flex items-center gap-2 rounded-md border border-line-strong px-4 py-2 text-sm text-text"
          >
            {theme === "dark" ? <SunGlyph /> : <MoonGlyph />}
            {theme === "dark" ? "Light theme" : "Dark theme"}
          </button>
          {/* Settings and Sign out live here, in the member's own menu (`./UserMenu`). */}
          <UserMenu />
        </div>
      </header>

      <main className="flex min-w-0 flex-col gap-6 p-6 md:max-w-[var(--width-content)]">
        <Suspense fallback={<RouteLoading />}>
          <Outlet />
        </Suspense>
      </main>
    </div>
  );
}
