/**
 * The dashboard's own route table: one screen, at the address the shell already had for it.
 *
 * The destination and its address arrived in phase 0 (`app/routes.tsx`, `DESTINATIONS.dashboard`);
 * this replaces the "not built yet" entry that stood there with the screen itself, at the index of the
 * shell, which is `/` (`DSH-R01` is about the month the screen opens on, not about an address).
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { DashboardScreen } from "./DashboardScreen";

export const dashboardRoutes: RouteObject = screenRoute("", <DashboardScreen />, true);
