/**
 * The review of the suggested pairs, at its own address under Accounts (`NAV-R07`, `NAV-R15`).
 *
 * **The page holds two tables** (`NAV-R08` as restated): the transfers first, whose rules are all
 * `ACC-R57`'s and `ACC-R58`'s and are unchanged, and the purchases paid through a wallet under them,
 * which `ACC-R76` and `ACC-R77` give the same shape. Each is titled with its own count and each is
 * paged and answered on its own, so what this page adds is the address both are reached at, the title
 * that says **which** queue a member is reading — the other one is *Transactions to review* — the
 * subtitle that says the page holds both kinds, and what an answer asks to be read again.
 *
 * **What an answer asks to be read again** (`NAV-R10`): the item's count lives in the layout above and
 * the transaction list is another screen, so both are invalidated when a pair of either kind is
 * answered. The item's figure is then one smaller without a reload, and the list no longer draws either
 * row as unlinked, because it is read again when the member returns to it.
 *
 * `docs/mocks/phase-13-accounts-destination/accounts-review.html` is the approved look of the transfers'
 * table and the page's review bar; `docs/mocks/phase-22-paid-through/review.html` is the approved look of
 * the second table and the subtitle, and its `review-states.html` the second table's five states.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";

import {
  PAID_THROUGH_SUGGESTIONS_PER_PAGE,
  TRANSFER_SUGGESTIONS_PER_PAGE,
  readAccounts,
  readPaidThroughSuggestions,
  readTransferSuggestions,
} from "../../lib/api/accounts";
import { useViewer } from "../identity/useViewer";
import { PaidThroughSuggestions } from "./PaidThroughSuggestions";
import { TransferSuggestions } from "./TransferSuggestions";

export function AccountsReviewScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  // The accounts a pair's two halves are named from, and the currency every amount is drawn in.
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  // `GST-R14`: the guide's line belongs here while step 5 is not done — that is, while a pair of
  // either kind is still waiting. Each of the two reads is the table's own, under the table's own key,
  // so the hint costs no second question and can never disagree with the figure the table shows.
  const pairs = useQuery({
    queryKey: ["transfer-suggestions", `1/${String(TRANSFER_SUGGESTIONS_PER_PAGE)}`],
    queryFn: () => readTransferSuggestions(1, TRANSFER_SUGGESTIONS_PER_PAGE),
  });
  const purchases = useQuery({
    queryKey: ["paid-through-suggestions", `1/${String(PAID_THROUGH_SUGGESTIONS_PER_PAGE)}`],
    queryFn: () => readPaidThroughSuggestions(1, PAID_THROUGH_SUGGESTIONS_PER_PAGE),
  });
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";
  const names = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one]));
  const aPairIsWaiting =
    (pairs.data?.total_count ?? 0) + (purchases.data?.total_count ?? 0) > 0;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        {/* `NAV-R07`, `NAV-R12`: the title says which of the two queues this page is. It is drawn here
            rather than inside either table, so it is still there when a read fails. */}
        <h1 className="m-0 text-2xl font-semibold">Transfers to review</h1>
        {/* Decision 3 of `docs/mocks/phase-22-paid-through/README.md`: the title stays the transfers'
            own (`NAV-R07`), and the subtitle is what says the page holds both kinds. */}
        <p className="mt-1 mb-0 text-sm text-text-muted">
          Money that moves between your own accounts, and purchases that you paid through a wallet.
          Link each pair, so that Spendle counts the money one time.
        </p>
      </div>

      {/* Each table is drawn whether or not the accounts' read has answered: a pair's halves fall back
          to the id they carry, and a table's own failure is that table's own (`SPD-R27`). */}
      <TransferSuggestions
        names={names}
        currency={currency}
        mayWrite={mayWrite}
        hint={aPairIsWaiting}
        onAnswered={() => {
          void client.invalidateQueries();
        }}
      />

      <PaidThroughSuggestions
        names={names}
        currency={currency}
        mayWrite={mayWrite}
        onAnswered={() => {
          void client.invalidateQueries();
        }}
      />
    </div>
  );
}
