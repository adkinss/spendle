/**
 * The two money areas' addresses: the Accounts destination's own area, and the transaction list's.
 *
 * Until `NAV` there was one area: everything hung under `/transactions`, and Accounts was an item
 * under it. `NAV-R01` and `NAV-R04` lift Accounts to a destination of the header with an area of two
 * items, and `NAV-R14` to `R18` give the two areas their addresses: the list at `/accounts` and one
 * account at `/accounts/{id}`, the review of the suggested transfers at `/accounts/review`, the
 * transaction list at `/transactions`, and the queue `CAT-R24` owns at `/transactions/review` where
 * it has always been. **The retired addresses — `/transactions/accounts` and
 * `/transactions/accounts/{id}` — are answered by the application's not-found state rather than
 * redirected** (`NAV-R16`): no route here matches them, and every link inside the application was
 * corrected in the same change (`NAV-R17`).
 *
 * The import report is a page of its own because the mock draws one, and it is the answer to the
 * import that was just made: no route reads a report back (`ACC-R47` is what a write answers with),
 * so a page opened without one says so.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { reviewQueueRoute } from "../categories/routes";
import { AccountScreen } from "./AccountScreen";
import { AccountsLayout } from "./AccountsLayout";
import { AccountsReviewScreen } from "./AccountsReviewScreen";
import { AccountsScreen } from "./AccountsScreen";
import { ImportReportScreen } from "./ImportReportScreen";
import { ImportScreen } from "./ImportScreen";
import { MoneyLayout } from "./MoneyLayout";
import { PaidThroughPairScreen } from "./PaidThroughPairScreen";
import { SplitScreen } from "./SplitScreen";
import { TransactionScreen } from "./TransactionScreen";
import { TransactionsScreen } from "./TransactionsScreen";

/** Where the list lives, and what the rest of the Accounts area hangs off (`NAV-R14`). */
export const ACCOUNTS_PATH = "/accounts";

/** Where the review of the suggested transfers lives (`NAV-R15`). */
export const TRANSFERS_REVIEW_PATH = "/accounts/review";

/** Where the transaction list lives, unchanged by this specification (`NAV-R18`). */
export const MONEY_PATH = "/transactions";

/** The Accounts destination's own area: the list, one account, and the review of suggested transfers. */
export const accountsRoutes: RouteObject = {
  path: "accounts",
  element: <AccountsLayout />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <AccountsScreen /> },
    // `review` is a static segment, so it is matched before `:accountId` whatever their order here.
    screenRoute("review", <AccountsReviewScreen />),
    screenRoute(":accountId", <AccountScreen />),
  ],
};

/** The transaction list's area: the list, the two editors, the import and `CAT-R24`'s queue. */
export const moneyRoutes: RouteObject = {
  path: "transactions",
  element: <MoneyLayout />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <TransactionsScreen /> },
    // `ACC-R78`, `ACC-R79`: a row's *Open pair* opens the pair itself, under the list's own area,
    // because a pair is read from a row of that list.
    screenRoute("pair/:linkId", <PaidThroughPairScreen />),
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
