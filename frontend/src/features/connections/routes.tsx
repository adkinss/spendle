/**
 * The connection area's addresses: the list, one service's own page, and the pages of one connection.
 *
 * Everything is under `/settings/connections`, which is where the approved mock sheet puts it
 * (decision 1): a connection is household configuration, and Settings is where configuration lives,
 * so the rail and the header are exactly as phase 0 approved them. **A connection's own address is its
 * View page** (`SYN-R56`), and the second level — Choose accounts and Sync history — is gone (decision
 * 6): the sync history is View's lower panel, and the choice of accounts is one panel of Edit. Both
 * addresses the second level held still work and lead to the page that now holds what they pointed at
 * — `runs` to View, `map-accounts` to Edit — so a bookmark, or a link written before the change,
 * arrives at the screen it meant (the amendment's section 5).
 *
 * `new/simplefin` is `SYN-R55`'s page: the address the SimpleFIN tile opens, which is two segments so
 * the connection route below it cannot swallow it. Its path is written here as the tile writes it, and
 * `SimpleFINPage.test.tsx` mounts this table at the tile's own address, so the two cannot drift apart.
 * `new/paypal` is the same thing for PayPal's tile (`PPL-R01`, slice 23.7).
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
import { ImportFileScreen } from "./ImportFileScreen";
import { PayPalPage } from "./PayPalPage";
import { PlaidPage } from "./PlaidPage";
import { SimpleFINPage } from "./SimpleFINPage";
import { VenmoPage } from "./VenmoPage";

/** Where a connection's own screens live, which is also what the Settings sub-navigation links to. */
export const CONNECTIONS_PATH = "/settings/connections";

export function connectionPath(connectionId: string): string {
  return `${CONNECTIONS_PATH}/${connectionId}`;
}

/**
 * The address that opens a connection's Edit page, which is where `GST-R01`'s step 2 opens.
 *
 * `SYN-R57`: the choice of accounts is one panel of Edit, and step 2 opens
 * `/settings/connections/{id}/edit` (the amendment's section 5, and `GST-R01` as restated on
 * 2026-12-12). The guide builds its step's address from here, and `Guide.test.tsx` pins the address
 * itself, so the step and the page cannot drift apart.
 */
export function connectionEditPath(connectionId: string): string {
  return `${connectionPath(connectionId)}/edit`;
}

export const connectionsRoutes: RouteObject = {
  path: "connections",
  children: [
    screenRoute("", <ConnectionsScreen />, true),
    // `SYN-R55`: one service's own page, where its connection is claimed. Its address is two segments
    // and the connection route's is one, so the connection route can never swallow it and the order of
    // the two does not matter.
    screenRoute("new/simplefin", <SimpleFINPage />),
    // `SYN-R55`, `PPL-R01`: PayPal's own page, where either way of making a PayPal connection is
    // chosen. Two segments for the same reason `new/simplefin` is.
    screenRoute("new/paypal", <PayPalPage />),
    // `SYN-R55`, `PLD-R01`: Plaid's own page, where the household's keys are entered and a bank is
    // connected. Two segments for the same reason the pages above have two.
    screenRoute("new/plaid", <PlaidPage />),
    // `SYN-R55`, `VNM-R01`: Venmo's own page, where its one way of making a connection is chosen. Two
    // segments for the same reason the two above have two.
    screenRoute("new/venmo", <VenmoPage />),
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
        // `PPL-R20`, `SYN-R54`: the file page of one connection, which is what a connection by file's
        // third act opens and what View offers a PayPal connection whichever way it reads.
        screenRoute("import", <ImportFileScreen />),
        // `SYN-R57`: the choice of accounts is one panel of Edit, so the address that held it on its own
        // leads there — up one route level and into its sibling, which is `edit`. A bookmark, and a link
        // written before the change, therefore arrive at the choice of accounts (the amendment's
        // section 5).
        { path: "map-accounts", element: <Navigate to="../edit" replace /> },
        // `SYN-R56`: the runs are View's own lower panel now, so the address that held them leads to the
        // connection's page — up one route level, which is `:connectionId`.
        { path: "runs", element: <Navigate to=".." replace /> },
      ],
    },
  ],
};
