/**
 * How a bill's account and category are named on a screen.
 *
 * A bill carries an account id and a category id (`BIL-R10`), and a screen draws the names as the
 * approved `bills.html` does — the account and the category under the bill's own name. The accounts
 * and categories areas own those names (`ACC-R01`, `CAT-R01`), so this reads both lists through
 * their own clients rather than guessing.
 *
 * Two fallbacks are deliberate. A bill with no account says "No account", which is what the mock
 * draws and what `BIL-R10`'s optional account means. An id this instance does not hold is shown as
 * itself rather than hidden, the same rule `accounts`' own `categoryName` follows: a row holding an
 * id a screen does not know must still be readable.
 */
import { useQuery } from "@tanstack/react-query";

import { readAccounts } from "../../lib/api/accounts";
import { readCategories } from "../../lib/api/categories";

/** The account and category names a bill screen draws, resolved from their own areas. */
export type Labels = {
  accountName: (accountId: string | null) => string;
  categoryName: (categoryId: string | null) => string;
};

export function useLabels(): Labels {
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const accountById = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one.name]));
  const categoryById = new Map((categories.data?.categories ?? []).map((one) => [one.id, one.name]));
  return {
    accountName: (accountId) =>
      accountId === null ? "No account" : (accountById.get(accountId) ?? accountId),
    categoryName: (categoryId) =>
      categoryId === null ? "—" : (categoryById.get(categoryId) ?? categoryId),
  };
}
