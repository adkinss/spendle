/**
 * The connection area's addresses: the list, one service's own page, and the pages of one connection.
 *
 * Everything is under `/settings/connections`, which is where the approved mock sheet puts it
 * (decision 1): a connection is household configuration, and Settings is where configuration lives,
 * so the rail and the header are exactly as phase 0 approved them. **A connection's own address is its
 * View page** (`SYN-R56`), and the second level — Choose accounts and Sync history — is gone (decision
 * 6): the sync history is View's lower panel, and the choice of accounts is one panel of Edit.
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
import { ConnectionEditScreen } from "./ConnectionEditScreen";
import { ConnectionViewScreen } from "./ConnectionViewScreen";
import { ConnectionsScreen } from "./ConnectionsScreen";
import { ReportedAccountsScreen } from "./ReportedAccountsScreen";
import { SimpleFINPage } from "./SimpleFINPage";

/** Where a connection's own screens live, which is also what the Settings sub-navigation links to. */
export const CONNECTIONS_PATH = "/settings/connections";

export function connectionPath(connectionId: string): string {
  return `${CONNECTIONS_PATH}/${connectionId}`;
}

/**
 * The address the choice of accounts is read at today, which is where `GST-R01`'s step 2 opens.
 *
 * `SYN-R57`: the choice of accounts is one panel of Edit, and step 2 opens
 * `/settings/connections/{id}/edit` from 21.7 (the amendment's section 5, and `GST-R01` as restated).
 * Until then this address answers with the panel on a page of its own, so a bookmark — and step 2 —
 * still leads to a page rather than to nothing.
 */
export function connectionMapAccountsPath(connectionId: string): string {
  return `${connectionPath(connectionId)}/map-accounts`;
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
      errorElement: <RouteError />,
      children: [
        // `SYN-R56`: a connection's own address is its View page, which holds what a card held and the
        // sync history the second level used to hold.
        screenRoute("", <ConnectionViewScreen />, true),
        // `SYN-R57`: the page that holds every act that changes the connection — its rename, the choice
        // of its accounts, a new setup token, and the two acts that remove.
        screenRoute("edit", <ConnectionEditScreen />),
        // `SYN-R57`: the choice of accounts is one panel of Edit, and this address then leads there. It
        // keeps its own page until 21.7 points it at `edit`, so no address leads to nothing.
        screenRoute("map-accounts", <ReportedAccountsScreen />),
        // `SYN-R56`: the runs are View's own lower panel now, so the address that held them leads to the
        // connection's page — up one route level, which is `:connectionId`.
        { path: "runs", element: <Navigate to=".." replace /> },
      ],
    },
  ],
};
