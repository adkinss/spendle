/**
 * The connection area's addresses: the list, one service's own page, and the two screens of one
 * connection.
 *
 * Everything is under `/settings/connections`, which is where the approved mock sheet puts it
 * (decision 1): a connection is household configuration, and Settings is where configuration lives,
 * so the rail and the header are exactly as phase 0 approved them. The second level — Choose accounts
 * and Sync history — hangs off one connection, because choosing what to track and reading what
 * happened are two different jobs (decision 3).
 *
 * `new/simplefin` is `SYN-R55`'s page: the address the SimpleFIN tile opens, which is two segments so
 * the connection route below it cannot swallow it. Its path is written here as the tile writes it, and
 * `SimpleFINPage.test.tsx` mounts this table at the tile's own address, so the two cannot drift apart.
 *
 * The subtree is mounted by `features/identity/routes.tsx`, under the `settings` route, because
 * `SettingsLayout` is what draws the sub-navigation these screens sit under. That import is the one
 * place the two areas' routes meet, exactly as `app/routes.tsx` is for the money area's.
 */
import type { RouteObject } from "react-router";
import { Navigate } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { ConnectionLayout } from "./ConnectionLayout";
import { ConnectionsScreen } from "./ConnectionsScreen";
import { ReportedAccountsScreen } from "./ReportedAccountsScreen";
import { RunHistoryScreen } from "./RunHistoryScreen";
import { SimpleFINPage } from "./SimpleFINPage";

/** Where a connection's own screens live, which is also what the Settings sub-navigation links to. */
export const CONNECTIONS_PATH = "/settings/connections";

export function connectionPath(connectionId: string): string {
  return `${CONNECTIONS_PATH}/${connectionId}`;
}

export function connectionMapAccountsPath(connectionId: string): string {
  return `${connectionPath(connectionId)}/map-accounts`;
}

export function connectionRunsPath(connectionId: string): string {
  return `${connectionPath(connectionId)}/runs`;
}

export const connectionsRoutes: RouteObject = {
  path: "connections",
  children: [
    screenRoute("", <ConnectionsScreen />, true),
    // `SYN-R55`: one service's own page, where its connection is claimed. Its address is two segments
    // and the connection route's is one, so the connection route can never swallow it and the order of
    // the two does not matter.
    screenRoute("new/simplefin", <SimpleFINPage />),
    {
      path: ":connectionId",
      element: <ConnectionLayout />,
      errorElement: <RouteError />,
      children: [
        // A connection's own address is the first of its two screens, rather than a third page that
        // said nothing the two beside it do not.
        { index: true, element: <Navigate to="map-accounts" replace /> },
        screenRoute("map-accounts", <ReportedAccountsScreen />),
        screenRoute("runs", <RunHistoryScreen />),
      ],
    },
  ],
};
