/**
 * The operations area's addresses: the household's own settings, and the export.
 *
 * Both are Settings sections rather than destinations of their own (`docs/mocks/phase-09-operations/
 * README.md`, question 2 of its review): a household's settings are where configuration lives, and the
 * export sits beside them because it is the one settings page a Viewer uses. The subtree is mounted by
 * `features/identity/routes.tsx` under the `settings` route, because `SettingsLayout` is what draws the
 * sub-navigation these two screens sit under — the same arrangement the connections and categories
 * areas have.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { ExportScreen } from "./ExportScreen";
import { HouseholdScreen } from "./HouseholdScreen";

/** Where the export lives, which is also what the Settings sub-navigation links to. */
export const EXPORT_PATH = "/settings/export";

export const operationsRoutes: RouteObject[] = [
  screenRoute("household", <HouseholdScreen />),
  screenRoute("export", <ExportScreen />),
];
