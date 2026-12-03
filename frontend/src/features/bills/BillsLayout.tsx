/**
 * Bills, and the four screens inside it: the list, the findings waiting, the dismissals and the next
 * thirty days.
 *
 * Decision 1 of `docs/mocks/phase-05-bills/README.md`: the Bills destination carries a sub-navigation
 * of its own — exactly what Settings gained in phase 1 and the money area in phase 2 — because one
 * spec owns four screens and the approved shell's five destinations do not move. "Next 30 days" is
 * an item of its own rather than a filter, because `BIL-R33`'s list holds dates rather than bills,
 * stops at thirty days and leaves out what a member has answered.
 *
 * No count is drawn beside any item: decision 2 records that `005` names no such figure and phase 4's
 * review removed exactly that kind of number, so nothing here invents one (`SPD-R34`'s rule that a
 * state is never carried by a figure with no requirement behind it).
 */
import type { JSX } from "react";
import { Outlet } from "react-router";

import { SectionNav, type NavSection } from "../../components/ui/primitives";

/** Where the list lives, and what the other three screens hang off. */
export const BILLS_PATH = "/bills";

export const BILLS_SECTIONS: NavSection[] = [
  { path: BILLS_PATH, label: "Bills", exact: true },
  { path: `${BILLS_PATH}/candidates`, label: "To confirm" },
  { path: `${BILLS_PATH}/dismissed`, label: "Dismissed" },
  { path: `${BILLS_PATH}/upcoming`, label: "Next 30 days" },
];

export function BillsLayout(): JSX.Element {
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <SectionNav label="Bills" sections={BILLS_SECTIONS} />
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
