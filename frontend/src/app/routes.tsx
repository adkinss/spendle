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

import { accountsRoutes, moneyRoutes } from "../features/accounts/routes";
import { billsRoutes } from "../features/bills/routes";
import { dashboardRoutes } from "../features/dashboard/routes";
import { forecastRoutes } from "../features/forecast/routes";
import { gettingStartedRoutes } from "../features/getting-started/routes";
import { settingsRoutes } from "../features/identity/routes";
import { insightsRoutes } from "../features/insights/routes";
import { AppShell } from "./AppShell";
import { screenRoute } from "./screenRoute";
import { SignedInGate } from "./SignedInGate";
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
 *
 * **Accounts is one of them** (`NAV-R01`): it is a place a member goes to often and not a kind of
 * transaction, so it is the second destination rather than an item under Transactions.
 */
export const DESTINATIONS = {
  dashboard: { path: "/", label: "Dashboard" },
  accounts: { path: "/accounts", label: "Accounts" },
  transactions: { path: "/transactions", label: "Transactions" },
  bills: { path: "/bills", label: "Bills" },
  forecast: { path: "/forecast", label: "Forecast" },
  insights: { path: "/insights", label: "Insights" },
  settings: { path: "/settings", label: "Settings" },
} as const satisfies Record<string, Destination>;

export const NAV: Destination[] = [
  DESTINATIONS.dashboard,
  DESTINATIONS.accounts,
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

/**
 * Every screen of the shell, as the children of the one route that draws it.
 *
 * It is named once because two route tables are built from it: the shell on its own, which is what
 * `AppShell.test.tsx` mounts, and the application's own routes, which put the gate in front of it.
 * Nothing else differs between them.
 */
const theScreens: RouteObject[] = [
  dashboardRoutes,
  accountsRoutes,
  moneyRoutes,
  billsRoutes,
  forecastRoutes,
  insightsRoutes,
  settingsRoutes,
  // The guide is not one of the six destinations: it is reached from the member's own menu
  // (`GST-R11`), so it sits beside them rather than among them.
  gettingStartedRoutes,
  screenRoute("*", <NotFound />),
];

/**
 * The shell with no gate in front of it, which is what the shell's own test mounts.
 *
 * It is used by `AppShell.test.tsx` alone. `App.tsx` uses `appRoutes`, because a member who is not
 * signed in must never be shown the navigation.
 */
export const shellRoutes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: theScreens,
  },
];

/**
 * The application's own routes: the shell behind the gate (`IDN-R54`).
 *
 * The gate asks once who is signed in, and answers with the shell, the sign-in page or the setup page.
 * Everything a signed-in member reaches is inside it; the screens before sign-in — setup, sign-in and
 * the two link pages — are `authRoutes`, which `App.tsx` puts beside these because none of them can be
 * behind a gate that would send a member to one of them.
 */
export const appRoutes: RouteObject[] = [
  {
    path: "/",
    element: (
      <SignedInGate>
        <AppShell />
      </SignedInGate>
    ),
    children: theScreens,
  },
];

export type ShellRoutes = typeof shellRoutes;

