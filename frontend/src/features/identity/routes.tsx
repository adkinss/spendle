/**
 * The identity area's addresses.
 *
 * Two groups, and the difference between them is the whole point. The eight screens before and around
 * sign-in — setup, sign-in, the two link pages and the page a dead link gets — are drawn **outside**
 * the shell: a member who cannot sign in has no household to navigate, and the approved mocks draw
 * them in the bare auth frame. The settings screens are inside the shell, behind the rail and the
 * header, under the sub-navigation of `SettingsLayout`.
 *
 * Everything a signed-in member reaches is under `/settings`, so the four sections have one owner and
 * one place to add the next one.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { categoriesRoutes } from "../categories/routes";
import { connectionsRoutes } from "../connections/routes";
import { narrationRoutes } from "../narration/routes";
import { operationsRoutes } from "../operations/routes";
import { AuditScreen } from "./AuditScreen";
import { JoinScreen, NewPasswordScreen } from "./LinkScreens";
import { MembersScreen } from "./MembersScreen";
import { ProfileScreen } from "./ProfileScreen";
import { SettingsLayout } from "./SettingsLayout";
import { SetupScreen } from "./SetupScreen";
import { SignInScreen } from "./SignInScreen";

/** Where a member lands once they are signed in, which in this phase is the household's own screen. */
export const SETUP_LANDING = "/settings/members";

/** The screens with no shell around them, each with its own boundary so one failure is contained. */
export const authRoutes: RouteObject[] = [
  { path: "/setup", element: <SetupScreen />, errorElement: <RouteError /> },
  { path: "/sign-in", element: <SignInScreen />, errorElement: <RouteError /> },
  { path: "/invite/:inviteToken", element: <JoinScreen />, errorElement: <RouteError /> },
  { path: "/reset/:resetToken", element: <NewPasswordScreen />, errorElement: <RouteError /> },
];

/** The settings sections, drawn inside the shell under their own sub-navigation. */
export const settingsRoutes: RouteObject = {
  path: "settings",
  element: <SettingsLayout />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <MembersScreen /> },
    screenRoute("members", <MembersScreen />),
    screenRoute("profile", <ProfileScreen />),
    screenRoute("audit", <AuditScreen />),
    // Phase 9 draws the household's own settings and the export (`OPS-R27` to `OPS-R35`); the two
    // sections were named here from the first screen so the sub-navigation was complete.
    ...operationsRoutes,
    // The connection area's screens are the sync area's (`003`), and they hang here because Settings
    // is where the approved phase 3 mock puts them: they are drawn under this layout's own
    // sub-navigation, and `SettingsLayout` is what draws it.
    connectionsRoutes,
    // The same arrangement for `004`'s two screens, whose sub-navigation is their own layout
    // (decision 1 of the phase 4 mock sheet): Settings → Categories → Categories | Rules.
    categoriesRoutes,
    // And for `010`'s one screen, which is the last section the sub-navigation was waiting for:
    // Settings → Narration, the four settings and the record each call leaves (`LLM-R03`, `LLM-R24`).
    ...narrationRoutes,
  ],
};
