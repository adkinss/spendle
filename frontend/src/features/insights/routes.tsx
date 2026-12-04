/**
 * The insights area's addresses: the list, one finding and the evidence behind it, and the rules.
 *
 * Decision 1 of `docs/mocks/phase-07-insights/README.md` is the shape of this subtree: `/insights` is
 * **one list with a four-way state filter and no sub-navigation**, because the four states are one list
 * seen four ways (`INS-R28`). The three screens beside it are the elaborations of a finding — the
 * finding taken apart with its two acts, the rows it rests on, and the page about the rules themselves
 * — and each is reached from the thing it explains: a card's own acts and its "Why?" link, and the
 * counts line under the list (`INS-R25`, `INS-R28`, `R02`).
 */
import type { RouteObject } from "react-router";
import { Outlet } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { EvidenceScreen } from "./EvidenceScreen";
import { InsightsScreen } from "./InsightsScreen";
import { InsightScreen } from "./InsightScreen";
import { RulesScreen } from "./RulesScreen";

/** Where the list lives, and what the three screens hang off. */
export const INSIGHTS_PATH = "/insights";

/** `INS-R06`, `INS-R28`: every rule, and what each raised for this member. */
export const THE_RULES_PATH = `${INSIGHTS_PATH}/rules`;

/** `INS-R22`, `INS-R30`: one finding as this member sees it. */
export const oneInsightPath = (insightId: string): string => `${INSIGHTS_PATH}/${insightId}`;

/** `INS-R02` to `INS-R04`: the rows one finding rests on. */
export const theEvidencePath = (insightId: string): string =>
  `${INSIGHTS_PATH}/${insightId}/evidence`;

export const insightsRoutes: RouteObject = {
  path: "insights",
  element: <Outlet />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <InsightsScreen /> },
    // The rules path is a literal and sits **before** the finding's own path, which reads an id from the
    // address: `rules` is a word rather than an id, so the more specific route is matched first.
    screenRoute("rules", <RulesScreen />),
    screenRoute(":insight_id", <InsightScreen />),
    screenRoute(":insight_id/evidence", <EvidenceScreen />),
  ],
};

export type InsightsRoutes = RouteObject[];
