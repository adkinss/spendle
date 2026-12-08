/**
 * The route skeleton: the destinations of `docs/research/discovery.md` section 4, approved in
 * `docs/mocks/phase-00-foundation/shell-dark.html`.
 *
 * Phase 0 built the skeleton and not the screens. Every destination is a screen now — phase 9 was the
 * last — so an entry is replaced by its area's own subtree as its phase lands (`PLAN.md` section 1),
 * and an area with more than one screen brings its own route table: `features/<area>/routes.tsx`, as
 * settings, the money area and the connection area each do. An unknown path answers with the
 * not-found state rather than blanking the shell.
 */

import type { RouteObject } from "react-router";

import { moneyRoutes } from "../features/accounts/routes";
import { billsRoutes } from "../features/bills/routes";
import { dashboardRoutes } from "../features/dashboard/routes";
import { forecastRoutes } from "../features/forecast/routes";
import { settingsRoutes } from "../features/identity/routes";
import { insightsRoutes } from "../features/insights/routes";
import { AppShell } from "./AppShell";
import { screenRoute } from "./screenRoute";
import { NotFound } from "./states";

export { screenRoute };

export type Destination = {
  path: string;
  label: string;
};

/**
 * The six destinations. `settings` is not one of the money destinations in `NAV`: it is reached from
 * the member's own menu at the header's end, because it is not a money screen
 * (`docs/amendments/000-vision-shell-header-and-user-menu.md`). The order of `NAV` is the order the
 * header draws.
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

export const shellRoutes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      dashboardRoutes,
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
