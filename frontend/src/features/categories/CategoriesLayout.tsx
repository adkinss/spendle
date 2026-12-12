/**
 * Categories, and the three screens inside it: the list, the rules that fill it, and the tags.
 *
 * Decision 1 of `docs/mocks/phase-04-categories/README.md`: the list lives in Settings as a new item
 * and the rules hang under it as a second level, the same arrangement phase 3 used for a connection's
 * two screens. A category is household configuration every member reads (`CAT-R11`), and a rule
 * exists only to give a transaction a category, so they are one destination rather than two. The
 * tags hang here for the reason the approved `docs/mocks/phase-16-tags/settings-tags.html` draws them
 * here: a tag is household configuration every member reads (`TAG-R06`), and the settings section that
 * holds the words a member puts on a transaction is the one that already holds the categories. **They
 * stand before the rules** — decision 5 of `docs/mocks/phase-17-filters-and-tables/README.md`, the
 * request of 2026-12-12 — because a rule gives a transaction a category rather than a tag.
 *
 * The second level carries how many rules and how many tags there are, beside the item (`CAT-R15`,
 * decision 3): each count is a figure rather than a badge dot, because a state is never carried by
 * colour alone (`SPD-R34`).
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Outlet } from "react-router";

import { readRules } from "../../lib/api/categories";
import { readTags } from "../../lib/api/tags";
import { SectionNav, type NavSection } from "../../components/ui/primitives";

/** Where the set lives, and what the rules and the tags hang off. */
export const CATEGORIES_PATH = "/settings/categories";

export function CategoriesLayout(): JSX.Element {
  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules });
  const tags = useQuery({ queryKey: ["tags"], queryFn: readTags });
  const sections: NavSection[] = [
    { path: CATEGORIES_PATH, label: "Categories", exact: true },
    {
      path: `${CATEGORIES_PATH}/tags`,
      label: "Tags",
      ...(tags.data === undefined ? {} : { count: tags.data.tags.length }),
    },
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
