/**
 * The forecast area's addresses: the page, and the four screens that take a figure of it apart.
 *
 * Decision 1 of `docs/mocks/phase-06-forecast/README.md` is the shape of this subtree: `/forecast` is
 * one page with three sections — the chart, the four periods and the statement — and there is **no
 * sub-navigation**, because a forecast is one answer rather than four panels like the bills. The four
 * screens beside it are the elaborations of that answer, reached from the figure they explain: a
 * committed cell, a projected cell, an income cell, and the note about what is left out. A member
 * therefore arrives at the arithmetic from the number they were looking at (`FCT-R13`, `FCT-R21`).
 *
 * Every screen reads the one answer (`FCT-R31`), and the month in an address only chooses which
 * period of it to draw — which is why a month outside the horizon is refused by the screen rather
 * than by a second request, and why four screens cannot show four different forecasts (`FCT-R05`).
 */
import type { RouteObject } from "react-router";
import { Outlet } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { CommittedScreen } from "./CommittedScreen";
import { ExcludedScreen } from "./ExcludedScreen";
import { ForecastScreen } from "./ForecastScreen";
import { IncomeScreen } from "./IncomeScreen";
import { ProjectedScreen } from "./ProjectedScreen";

/** Where the page lives, and what the four screens hang off. */
export const FORECAST_PATH = "/forecast";

/** The four screens inside it, said once so a link and a route cannot disagree. */
export const COMMITTED_PATH = `${FORECAST_PATH}/committed`;
export const PROJECTED_PATH = `${FORECAST_PATH}/projected`;
export const INCOME_PATH = `${FORECAST_PATH}/income`;
export const EXCLUDED_PATH = `${FORECAST_PATH}/excluded`;

export const forecastRoutes: RouteObject = {
  path: "forecast",
  element: <Outlet />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <ForecastScreen /> },
    screenRoute("committed/:month", <CommittedScreen />),
    screenRoute("projected/:month", <ProjectedScreen />),
    screenRoute("income/:month", <IncomeScreen />),
    screenRoute("excluded", <ExcludedScreen />),
  ],
};

export type ForecastRoutes = RouteObject[];
