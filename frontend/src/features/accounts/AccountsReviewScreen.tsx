/**
 * The review of the suggested transfers, at its own address under Accounts (`NAV-R07`, `NAV-R15`).
 *
 * The table itself is `TransferSuggestions.tsx` and every rule it draws is `ACC-R57`'s and `ACC-R58`'s,
 * unchanged: what this page adds is the address it is reached at, the title that says **which** queue a
 * member is reading — the other one is *Transactions to review* — and what an answer asks to be read
 * again.
 *
 * **What an answer asks to be read again** (`NAV-R10`): the item's count lives in the layout above and
 * the transaction list is another screen, so both are invalidated when a pair is answered. The item's
 * figure is then one smaller without a reload, and the list no longer draws either row as unlinked,
 * because it is read again when the member returns to it.
 *
 * `docs/mocks/phase-13-accounts-destination/accounts-review.html` is the approved look, and its
 * `accounts-review-states.html` the approved states.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";

import { readAccounts, readTransferSuggestions, TRANSFER_SUGGESTIONS_PER_PAGE } from "../../lib/api/accounts";
import { useViewer } from "../identity/useViewer";
import { TransferSuggestions } from "./TransferSuggestions";

export function AccountsReviewScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  // The accounts a pair's two halves are named from, and the currency every amount is drawn in.
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  // `GST-R14`: the guide's line belongs here while step 5 is not done — that is, while a pair is still
  // waiting. It is the table's own read, under the table's own key, so the hint costs no second
  // question and can never disagree with the figure the table shows.
  const pairs = useQuery({
    queryKey: ["transfer-suggestions", `1/${String(TRANSFER_SUGGESTIONS_PER_PAGE)}`],
    queryFn: () => readTransferSuggestions(1, TRANSFER_SUGGESTIONS_PER_PAGE),
  });
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";
  const names = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one]));

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        {/* `NAV-R07`, `NAV-R12`: the title says which of the two queues this page is. It is drawn here
            rather than inside the table, so it is still there when the pairs' own read fails. */}
        <h1 className="m-0 text-2xl font-semibold">Transfers to review</h1>
      </div>

      {/* The table is drawn whether or not the accounts' read has answered: a pair's halves fall back
          to the id they carry, and the pairs' own failure is the pairs' own (`SPD-R27`). */}
      <TransferSuggestions
        names={names}
        currency={currency}
        mayWrite={mayWrite}
        hint={(pairs.data?.total_count ?? 0) > 0}
        onAnswered={() => {
          void client.invalidateQueries();
        }}
      />
    </div>
  );
}
