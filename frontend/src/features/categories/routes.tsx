/**
 * The categories area's addresses: the set, the rules, one rule, the apply sheet — and the queue.
 *
 * The four settings screens hang under `/settings/categories`, which is where the approved shell's
 * Settings destination gains an item (decision 1 of the phase 4 mock sheet). The fifth is the one
 * that is *not* a settings screen: `CAT-R24`'s queue belongs to the money area, because it is a
 * queue of transactions, so it is a route of the transactions subtree that this area's screen fills
 * (decision 2) — and it is exported here for the money area's own route table to nest, the same way
 * the sync area's screens are nested under Settings.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { ApplyScreen } from "./ApplyScreen";
import { CategoriesLayout } from "./CategoriesLayout";
import { CategoriesScreen } from "./CategoriesScreen";
import { ReviewQueueScreen } from "./ReviewQueueScreen";
import { RuleEditorScreen } from "./RuleEditorScreen";
import { RulesScreen } from "./RulesScreen";

/** The list, the rules, and the two screens a rule opens. */
export const categoriesRoutes: RouteObject = {
  path: "categories",
  element: <CategoriesLayout />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <CategoriesScreen /> },
    screenRoute("rules", <RulesScreen />),
    // `new` is a static segment, so it is matched before `:ruleId` whatever their order here.
    screenRoute("rules/new", <RuleEditorScreen />),
    screenRoute("rules/:ruleId", <RuleEditorScreen />),
    screenRoute("rules/:ruleId/apply", <ApplyScreen />),
  ],
};

/** `CAT-R24`: the queue, which the money area draws as its third sub-navigation item. */
export const reviewQueueRoute: RouteObject = screenRoute("review", <ReviewQueueScreen />);
