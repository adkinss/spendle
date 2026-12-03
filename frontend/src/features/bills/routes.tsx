/**
 * The bills area's addresses: the list, the findings and their answers, the dismissals, the next
 * thirty days, one bill with its dates and its prices, and the form a bill is added or changed in.
 *
 * Everything is under `/bills`, which is the destination the approved shell already has, so the area
 * has one owner and one place for the next screen (`PLAN.md` section 1: a screen is built inside its
 * own phase's UI slice). The three static segments — `new`, `upcoming`, `candidates` and `dismissed`
 * — are matched before `:billId` whatever their order here, and `upcoming` names `BIL-R33`'s list,
 * which is a route of the bills router rather than a filter of the list.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { RouteError } from "../../app/states";
import { BillFormScreen } from "./BillFormScreen";
import { BillsLayout } from "./BillsLayout";
import { BillsScreen } from "./BillsScreen";
import { BillScreen } from "./BillScreen";
import { CandidatesScreen } from "./CandidatesScreen";
import { ConfirmScreen } from "./ConfirmScreen";
import { DismissedScreen } from "./DismissedScreen";
import { PricesScreen } from "./PricesScreen";
import { UpcomingScreen } from "./UpcomingScreen";

export const billsRoutes: RouteObject = {
  path: "bills",
  element: <BillsLayout />,
  errorElement: <RouteError />,
  children: [
    { index: true, element: <BillsScreen /> },
    screenRoute("new", <BillFormScreen />),
    screenRoute("upcoming", <UpcomingScreen />),
    screenRoute("candidates", <CandidatesScreen />),
    screenRoute("candidates/:candidateId", <ConfirmScreen />),
    screenRoute("dismissed", <DismissedScreen />),
    screenRoute(":billId", <BillScreen />),
    screenRoute(":billId/edit", <BillFormScreen />),
    screenRoute(":billId/prices", <PricesScreen />),
  ],
};
