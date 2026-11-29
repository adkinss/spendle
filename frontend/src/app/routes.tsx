/**
 * The route skeleton: the destinations of `docs/research/discovery.md` section 4, approved in
 * `docs/mocks/phase-00-foundation/shell-dark.html`.
 *
 * Phase 0 builds the skeleton and not the screens, so every destination answers with the one state
 * that is true today (`NotBuiltYet`), and an unknown path answers with the not-found state instead of
 * blanking the shell. Each screen replaces its own entry as its phase lands (`PLAN.md` section 1).
 */
import type { ReactNode } from "react";
import type { RouteObject } from "react-router";

import { AppShell } from "./AppShell";
import { NotBuiltYet, NotFound, RouteError } from "./states";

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
 * The boundary belongs to the screen and not to the shell, so a screen that fails shows the failure
 * where the screen was and the navigation keeps working (`SPD-R27`). A boundary on the shell itself
 * would replace the whole shell, which is the opposite of what the requirement asks for.
 */
export function screenRoute(path: string, element: ReactNode, index = false): RouteObject {
  const screen = { element, errorElement: <RouteError /> };
  return index ? { index: true, ...screen } : { path, ...screen };
}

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
      screen(DESTINATIONS.transactions),
      screen(DESTINATIONS.bills),
      screen(DESTINATIONS.forecast),
      screen(DESTINATIONS.insights),
      screen(DESTINATIONS.settings),
      screenRoute("*", <NotFound />),
    ],
  },
];

export type ShellRoutes = typeof shellRoutes;
