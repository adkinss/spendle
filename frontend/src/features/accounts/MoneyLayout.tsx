/**
 * The money area: Transactions and Accounts, with the sub-navigation both are read through.
 *
 * Decision 1 of `docs/mocks/phase-02-accounts/README.md`: the Transactions destination of the approved
 * shell now opens more than one screen and one spec owns both of them, so the money area carries a
 * sub-navigation — exactly what Settings gained in phase 1. The rail and the header are untouched,
 * because a sixth destination would change the shell the user approved.
 */
import type { JSX } from "react";
import { Outlet } from "react-router";

import { SectionNav } from "../../components/ui/primitives";

export const MONEY_SECTIONS = [
  { path: "/transactions", label: "Transactions", exact: true },
  { path: "/transactions/accounts", label: "Accounts" },
] as const;

export function MoneyLayout(): JSX.Element {
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <SectionNav label="Money" sections={MONEY_SECTIONS} />
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
