/**
 * The category set the split editor and the list's filter offer, until `004` seeds the real one.
 *
 * Decision 11 of `docs/mocks/phase-02-accounts/README.md`: `ACC-R31` gives every part of a split a
 * category and the set of categories is phase 4's, so this offers the default set — otherwise a
 * member could not divide a transaction until the categories screen exists, which `002` does not ask
 * for. Phase 4 replaces these ids with the ones its own seed writes.
 *
 * Two facts about this list, both learned the hard way. The ids are **UUIDs**, because
 * `transactions.category_id` and `transaction_splits.category_id` are `uuid` columns (migration
 * `0004`): a category id that is not one is refused by the schema rather than by a rule, which is
 * what slice 2.11's first RED run reported. And an id a screen does not know is shown as the id
 * itself rather than hidden, because a category id is not checked to exist (slices 2.6 and 2.7) and a
 * row holding one must still be readable.
 */
export type Category = { id: string; name: string };

export const DEFAULT_CATEGORIES: Category[] = [
  { id: "6f7d1f10-0001-4000-8000-000000000001", name: "Groceries" },
  { id: "6f7d1f10-0001-4000-8000-000000000002", name: "Household" },
  { id: "6f7d1f10-0001-4000-8000-000000000003", name: "Shopping" },
  { id: "6f7d1f10-0001-4000-8000-000000000004", name: "Transport" },
  { id: "6f7d1f10-0001-4000-8000-000000000005", name: "Utilities" },
  { id: "6f7d1f10-0001-4000-8000-000000000006", name: "Eating out" },
  { id: "6f7d1f10-0001-4000-8000-000000000007", name: "Health" },
  { id: "6f7d1f10-0001-4000-8000-000000000008", name: "Home and garden" },
  { id: "6f7d1f10-0001-4000-8000-000000000009", name: "Gifts and giving" },
  { id: "6f7d1f10-0001-4000-8000-00000000000a", name: "Income" },
  { id: "6f7d1f10-0001-4000-8000-00000000000b", name: "Transfers" },
  { id: "6f7d1f10-0001-4000-8000-00000000000c", name: "Other" },
];

/** The name of a category id, or the id itself when this set does not hold it. */
export function categoryName(categoryId: string): string {
  return DEFAULT_CATEGORIES.find((each) => each.id === categoryId)?.name ?? categoryId;
}
