/**
 * The route skeleton: the destinations of `docs/research/discovery.md` section 4, approved in
 * `docs/mocks/phase-00-foundation/shell-dark.html`.
 *
 * Phase 0 builds the skeleton and not the screens, so every destination answers with the one state
 * that is true today (`NotBuiltYet`), and an unknown path answers with the not-found state instead of
 * blanking the shell. Each screen replaces its own entry as its phase lands (`PLAN.md` section 1),
 * and an area that outgrows one entry — settings, which holds four screens — brings its own subtree
 * from `features/<area>/routes.tsx`.
 */
import type { RouteObject } from "react-router";

import { moneyRoutes } from "../features/accounts/routes";
import { billsRoutes } from "../features/bills/routes";
import { forecastRoutes } from "../features/forecast/routes";
import { settingsRoutes } from "../features/identity/routes";
import { insightsRoutes } from "../features/insights/routes";
import { AppShell } from "./AppShell";
import { screenRoute } from "./screenRoute";
import { NotBuiltYet, NotFound } from "./states";

export { screenRoute };

export type Destination = {
  path: string;
  label: string;
};

/**
 * The six destinations. `settings` is in the rail only: it is not a money screen, and the approved
 * mock puts it there. The order is the order both the header and the rail show.
 */
export const DESTINATIONS = {
  dashboard: { path: "/", label: "Dashboard" },
  transactions: { path: "/transactions", label: "Transactions" },
  bills: { path: "/bills", label: "Bills" },
  forecast: { path: "/forecast", label: "Forecast" },
  insights: { path: "/insights", label: "Insights" },
  settings: { path: "/settings", label: "Settings" },
} as const satisfies Record<string, Destination>;

export const NAV: Destination[] = [
  DESTINATIONS.dashboard,
  DESTINATIONS.transactions,
  DESTINATIONS.bills,
  DESTINATIONS.forecast,
  DESTINATIONS.insights,
];

/**
 * One screen inside the shell: its own element and its own error boundary.
 *
 * It is defined in `screenRoute.tsx` and re-exported here, because it was this file's and every route
 * table that already imports it should keep working.
 */

/** A destination whose screen is not built yet, said in one place so every route says it the same way. */
function screen(destination: Destination, index = false): RouteObject {
  const path = destination.path.replace(/^\//, "");
  return screenRoute(path, <NotBuiltYet label={destination.label} />, index);
}

export const shellRoutes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      screen(DESTINATIONS.dashboard, true),
      moneyRoutes,
      billsRoutes,
      forecastRoutes,
      insightsRoutes,
      settingsRoutes,
      screenRoute("*", <NotFound />),
    ],
  },
];

export type ShellRoutes = typeof shellRoutes;
