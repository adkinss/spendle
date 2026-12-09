/**
 * The guide's address: one page, outside the six money destinations (`GST-R10`).
 *
 * It is not one of `NAV`'s destinations because it is not a kind of transaction: it is the guide a
 * household follows while its data is still thin, reached from the member's own menu at the header's
 * end (`GST-R11`) and from the Dashboard's card. An area with one screen still brings its own route
 * table, as every other area does, so `app/routes.tsx` names an area rather than a screen.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { GettingStartedScreen } from "./GettingStartedScreen";

export const GETTING_STARTED_PATH = "/getting-started";

export const gettingStartedRoutes: RouteObject = screenRoute(
  "getting-started",
  <GettingStartedScreen />,
);
