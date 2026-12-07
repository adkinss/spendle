/**
 * The money area: Transactions, Accounts and To review, with the sub-navigation all three are read
 * through.
 *
 * Decision 1 of `docs/mocks/phase-02-accounts/README.md`: the Transactions destination of the approved
 * shell now opens more than one screen and one spec owns both of them, so the money area carries a
 * sub-navigation — exactly what Settings gained in phase 1. The rail and the header are untouched,
 * because a sixth destination would change the shell the user approved.
 *
 * Decision 2 of the phase 4 mock sheet adds the third item, and it is **a change to a page this
 * project already approved** (phase 2's sheet drew two items): `CAT-R24`'s queue is about
 * transactions, so it belongs where transactions are. Decision 3 draws `CAT-R26`'s count on the item
 * as a figure rather than a badge dot, because `SPD-R34` forbids carrying anything by colour alone.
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
  { path: "/transactions/accounts", label: "Accounts" },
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
