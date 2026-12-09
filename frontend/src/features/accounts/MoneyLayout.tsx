/**
 * The money area: Transactions and To review, with the sub-navigation both are read through.
 *
 * Decision 1 of `docs/mocks/phase-02-accounts/README.md`: the Transactions destination of the approved
 * shell opens more than one screen and one spec owns both of them, so the money area carries a
 * sub-navigation — exactly what Settings gained in phase 1. Decision 2 of the phase 4 mock sheet adds
 * the queue's item, and decision 3 draws `CAT-R26`'s count on it as a figure rather than a badge dot,
 * because `SPD-R34` forbids carrying anything by colour alone.
 *
 * **`NAV` took the third item away** (`NAV-R04`, `NAV-R18`): Accounts is a destination of the header
 * now, with an area of its own (`AccountsLayout`), so this area is the list and the queue — two items
 * rather than three. Nothing about the queue moved with it: the address, the read and the count are
 * what they were.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Outlet } from "react-router";

import { readReviewQueue } from "../../lib/api/categories";
import { SectionNav, type NavSection } from "../../components/ui/primitives";

/** Where the queue's own item is, which is the one the count is drawn beside (`CAT-R26`). */
export const REVIEW_PATH = "/transactions/review";

export const MONEY_SECTIONS: NavSection[] = [
  { path: "/transactions", label: "Transactions", exact: true },
  { path: REVIEW_PATH, label: "To review" },
];

export function MoneyLayout(): JSX.Element {
  // The count is read by the layout because the item is the layout's: a screen cannot put a figure
  // beside a navigation item it does not draw. And it is read with no narrowing, because `CAT-R26`'s
  // count is the whole scope's — the item says how much is waiting, not how much a filter found.
  const queue = useQuery({ queryKey: ["review-queue"], queryFn: () => readReviewQueue({}) });
  const sections = MONEY_SECTIONS.map((section) =>
    section.path === REVIEW_PATH && queue.data !== undefined
      ? { ...section, count: queue.data.count }
      : section,
  );
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <SectionNav label="Money" sections={sections} />
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
