/**
 * The app shell: the rail, the header and the region every screen is drawn in. Approved in
 * `docs/mocks/phase-00-foundation/shell-dark.html` and `shell-light.html`.
 *
 * Three things it is responsible for. It marks the destination you are on by a shape as well as a
 * colour (`SPD-R34`). It draws the theme the member chose, or the device's own, and lets them
 * overrule it (`SPD-R35`). And it holds the boundary that shows the loading state while a screen is
 * on its way, so a screen that is still loading never blanks the navigation.
 *
 * A fourth is a rule the phase 1 mocks established: the grid's second track is `minmax(0, 1fr)` and
 * the main region carries `min-w-0`. A bare `1fr` is wide enough to hold a table's own minimum width,
 * so a member table on a phone would set the width of the whole column and push the page sideways.
 * jsdom cannot measure layout, so it is the phone captures of `docs/mocks/phase-01-identity/` — and
 * `AppShell.test.tsx`, which reads both classes as text — that hold this.
 */
import { Suspense, useEffect, useState, type JSX } from "react";
import { NavLink, Outlet } from "react-router";

import {
  BillsGlyph,
  DashboardGlyph,
  ForecastGlyph,
  InsightsGlyph,
  MoonGlyph,
  SettingsGlyph,
  SunGlyph,
  TransactionsGlyph,
} from "./icons";
import { Logo } from "./Logo";
import { DESTINATIONS, NAV } from "./routes";
import { RouteLoading } from "./states";
import { chooseTheme, readStoredTheme, resolveTheme, startTheme, type Theme } from "./theme";

const GLYPHS: Record<string, JSX.Element> = {
  Dashboard: <DashboardGlyph />,
  Transactions: <TransactionsGlyph />,
  Bills: <BillsGlyph />,
  Forecast: <ForecastGlyph />,
  Insights: <InsightsGlyph />,
  Settings: <SettingsGlyph />,
};

const RAIL_ITEM = "relative grid size-10 place-items-center rounded-md";
const RAIL_RESTING = "text-text-muted hover:text-text";
const RAIL_ACTIVE = "rail-active bg-primary/20 text-accent-text";

const NAV_ITEM = "relative flex items-center gap-2 rounded-md px-3 py-2 text-sm";
const NAV_RESTING = "text-text-muted hover:text-text";
const NAV_ACTIVE = "nav-active text-accent-text";

function RailItem({ destination }: { destination: { path: string; label: string } }): JSX.Element {
  return (
    <NavLink
      to={destination.path}
      end={destination.path === "/"}
      className={({ isActive }) => `${RAIL_ITEM} ${isActive ? RAIL_ACTIVE : RAIL_RESTING}`}
    >
      {GLYPHS[destination.label]}
      <span className="sr-only">{destination.label}</span>
    </NavLink>
  );
}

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
    <div className="grid min-h-screen grid-cols-[var(--rail-width)_minmax(0,1fr)] grid-rows-[var(--header-height)_1fr]">
      <nav
        aria-label="Main sections"
        className="row-span-2 flex flex-col items-center gap-2 border-r border-line bg-surface py-3"
      >
        {NAV.map((destination) => (
          <RailItem key={destination.path} destination={destination} />
        ))}
        <span className="flex-1" />
        <RailItem destination={DESTINATIONS.settings} />
      </nav>

      <header className="flex items-center gap-6 border-b border-line bg-surface px-6">
        <span className="flex items-center gap-3">
          <Logo size={28} />
          <span className="text-lg font-semibold">Spendle</span>
        </span>

        <nav aria-label="Sections" className="hidden items-center gap-1 md:flex">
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
