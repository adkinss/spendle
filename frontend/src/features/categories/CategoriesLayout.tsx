/**
 * Categories, and the two screens inside it: the list, and the rules that fill it.
 *
 * Decision 1 of `docs/mocks/phase-04-categories/README.md`: the list lives in Settings as a new item
 * and the rules hang under it as a second level, the same arrangement phase 3 used for a connection's
 * two screens. A category is household configuration every member reads (`CAT-R11`), and a rule
 * exists only to give a transaction a category, so they are one destination rather than two.
 *
 * The second level carries how many rules there are, beside the item (`CAT-R15`, decision 3): the
 * count is a figure rather than a badge dot, because a state is never carried by colour alone
 * (`SPD-R34`).
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Outlet } from "react-router";

import { readRules } from "../../lib/api/categories";
import { SectionNav, type NavSection } from "../../components/ui/primitives";

/** Where the set lives, and what the rules hang off. */
export const CATEGORIES_PATH = "/settings/categories";

export function CategoriesLayout(): JSX.Element {
  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules });
  const sections: NavSection[] = [
    { path: CATEGORIES_PATH, label: "Categories", exact: true },
    {
      path: `${CATEGORIES_PATH}/rules`,
      label: "Rules",
      // The count is drawn only once the answer is in: a figure nobody has read yet is not a figure.
      ...(rules.data === undefined ? {} : { count: rules.data.rules.length }),
    },
  ];
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <SectionNav label="Categories" sections={sections} />
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
