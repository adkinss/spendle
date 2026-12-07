/**
 * The money area's category set: the household's own list, and how a row's category is named from it.
 *
 * Decision 11 of `docs/mocks/phase-02-accounts/README.md` gave the split editor and the list's filter
 * "the default set so a member could split a transaction before the categories screen exists", and
 * named what would finish it: "phase 4 replaces these ids with the ones its own seed writes". Phase 4
 * has seeded them, so this module holds no list of its own. The set is `CAT-R01`'s, read once through
 * the categories area's own client, and every screen of this area — the list, its filter, one
 * transaction's editor and the split editor — offers that one set and names rows from it. Two lists
 * were the bug: the set this module used to hold had ids no household ever had, so a row's stored
 * category was drawn as its uuid and the filter offered categories the household did not have.
 *
 * Three facts about naming, all kept. A `category_id` is a `uuid` column and the ids read here are
 * the stored ones, so a screen sends back a value the schema takes. An id the list does not hold is
 * shown as the id itself rather than hidden, because a row holding one must still be readable — which
 * is now the rare case of a category another household has, not the ordinary one. And no category at
 * all is a dash (`ACC-R33`).
 *
 * A category created while a member reads the list arrives on the next read of `["categories"]`, the
 * same read the bills area makes (`features/bills/names.ts`), so the two areas share one answer.
 */
import { useQuery } from "@tanstack/react-query";

import { readCategories } from "../../lib/api/categories";

/** One category as a picker needs it: what to send back, and what to show for it. */
export type CategoryChoice = { id: string; name: string };

/** The name of a category id among a list of them, the id itself when the list does not hold it. */
export function categoryNameIn(choices: CategoryChoice[], categoryId: string | null): string {
  if (categoryId === null) {
    return "—";
  }
  return choices.find((one) => one.id === categoryId)?.name ?? categoryId;
}

/** The household's categories, and the one place a screen asks for a name. */
export type CategoryList = {
  choices: CategoryChoice[];
  nameOf: (categoryId: string | null) => string;
};

export function useCategoryList(): CategoryList {
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const choices = (categories.data?.categories ?? []).map((one) => ({
    id: one.id,
    name: one.name,
  }));
  return { choices, nameOf: (categoryId) => categoryNameIn(choices, categoryId) };
}

