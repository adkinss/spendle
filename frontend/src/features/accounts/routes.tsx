/**
 * The money area's addresses: the list, the accounts, one account, the form, the split editor and the
 * two import screens.
 *
 * Everything is under `/transactions`, which is the destination the approved shell already has, so the
 * money area has one owner and one place to add the next screen. The import report is a page of its
 * own because the mock draws one, and it is the answer to the import that was just made: no route
 * reads a report back (`ACC-R47` is what a write answers with), so a page opened without one says so.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { reviewQueueRoute } from "../categories/routes";
import { AccountScreen } from "./AccountScreen";
import { AccountsScreen } from "./AccountsScreen";
import { ImportReportScreen } from "./ImportReportScreen";
import { ImportScreen } from "./ImportScreen";
import { MoneyLayout } from "./MoneyLayout";
import { SplitScreen } from "./SplitScreen";
import { TransactionScreen } from "./TransactionScreen";
import { TransactionsScreen } from "./TransactionsScreen";

/** Where the list lives, and what the other screens hang off. */
export const MONEY_PATH = "/transactions";

export const moneyRoutes: RouteObject = {
  path: "transactions",
  element: <MoneyLayout />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <TransactionsScreen /> },
    screenRoute("accounts", <AccountsScreen />),
    screenRoute("accounts/:accountId", <AccountScreen />),
    screenRoute("new", <TransactionScreen />),
    screenRoute(":transactionId/edit", <TransactionScreen />),
    screenRoute(":transactionId/split", <SplitScreen />),
    screenRoute("import", <ImportScreen />),
    screenRoute("import/report", <ImportReportScreen />),
    // `CAT-R24`'s queue is the categories area's screen drawn where transactions are (decision 2 of
    // the phase 4 mock sheet), so the route is nested here and the screen comes from there.
    reviewQueueRoute,
  ],
};
