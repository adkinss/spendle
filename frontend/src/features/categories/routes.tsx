/**
 * The categories area's addresses: the set, the rules, one rule, the apply sheet — the tags, and the
 * queue.
 *
 * The five settings screens hang under `/settings/categories`, which is where the approved shell's
 * Settings destination gains an item (decision 1 of the phase 4 mock sheet). The sixth is the one
 * that is *not* a settings screen: `CAT-R24`'s queue belongs to the money area, because it is a
 * queue of transactions, so it is a route of the transactions subtree that this area's screen fills
 * (decision 2) — and it is exported here for the money area's own route table to nest, the same way
 * the sync area's screens are nested under Settings.
 *
 * `TAG-R07`'s screen is the fifth of the settings ones, and it hangs under this layout rather than
 * under a section of its own because the approved `settings-tags.html` draws it as the third item of
 * this level: Settings → Categories → Categories | Rules | Tags. The screen itself is the tags
 * area's (`frontend/src/features/tags`), and only the address is stated here, which is how this
 * file's own `categoriesRoutes` is nested under Settings by the identity area's route table.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { TagsScreen } from "../tags/TagsScreen";
import { ApplyScreen } from "./ApplyScreen";
import { CategoriesLayout } from "./CategoriesLayout";
import { CategoriesScreen } from "./CategoriesScreen";
import { ReviewQueueScreen } from "./ReviewQueueScreen";
import { RuleEditorScreen } from "./RuleEditorScreen";
import { RulesScreen } from "./RulesScreen";

/** The list, the rules, the two screens a rule opens, and the tags. */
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
    screenRoute("tags", <TagsScreen />),
  ],
};

/** `CAT-R24`: the queue, which the money area draws as its third sub-navigation item. */
export const reviewQueueRoute: RouteObject = screenRoute("review", <ReviewQueueScreen />);
