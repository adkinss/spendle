/**
 * The Accounts area: Accounts and To review, with the sub-navigation both are read through.
 *
 * `NAV-R04`: the destination carries exactly two items — the list of `ACC-R01` to `R17`, and the review
 * of the pairs `ACC-R30` and `ACC-R76` propose. `NAV-R06` puts the figure the read answers with on the
 * second item, **both kinds of pair counted together**, the count over the whole scope rather than the
 * rows on one page (`ACC-R57`, `ACC-R77`), and `NAV-R11` makes the item honest about those two reads: a
 * figure only when both have answered, the words that say it is on its way while either is, and the
 * refusal's own sentence beside the item when one failed. A figure of one table alone would be a count
 * of half the work (decision 4 of `docs/mocks/phase-22-paid-through/README.md`).
 *
 * **Each read is shared with its own table.** The key is the one that table reads under, built from the
 * same two words of the address, so the item's figure and the page's own count are one read and cannot
 * disagree (decision 7 of `docs/mocks/phase-13-accounts-destination/README.md`).
 *
 * `docs/mocks/phase-13-accounts-destination/accounts.html` and its `accounts-review-states.html` are the
 * approved look, the second of them drawing the item's three states.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Outlet, useSearchParams } from "react-router";

import { SectionNav, type NavSection } from "../../components/ui/primitives";
import { readPaidThroughSuggestions, readTransferSuggestions } from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { paidThroughPageOf } from "./PaidThroughSuggestions";
import { ACCOUNTS_PATH, TRANSFERS_REVIEW_PATH } from "./routes";
import { suggestionsPageOf } from "./TransferSuggestions";

/** The refusal in the API's own words when it is the API that refused (`SPD-R25`). */
function refusalWords(error: unknown): string {
  return error instanceof ApiError ? error.message : "The transfers could not be read.";
}

/**
 * The second item, with whatever there is to say about its figure (`NAV-R06`, `NAV-R11`).
 *
 * The figure is the two totals added, and it is drawn only when **both** reads have answered: a count
 * of the transfers alone is not the count of the page. While either read is on its way the item says
 * so, and a read that failed is named where the figure would be read.
 */
function theReviewItem(
  counts: [number | undefined, number | undefined],
  inFlight: boolean,
  error: unknown,
): NavSection {
  const [transfers, purchases] = counts;
  const item: NavSection = { path: TRANSFERS_REVIEW_PATH, label: "To review" };
  if (transfers !== undefined && purchases !== undefined) {
    item.count = transfers + purchases;
  } else if (error != null) {
    // `SPD-R25`: what is not known is not invented — the failure is named where the figure would be
    // read rather than drawn as a nought the read never answered with.
    item.note = "Unavailable";
    item.failure = refusalWords(error);
  } else if (inFlight) {
    item.note = "Loading…";
  }
  return item;
}

export function AccountsLayout(): JSX.Element {
  const [params] = useSearchParams();
  const { page, perPage, onThisPage } = suggestionsPageOf(params);
  const purchases = paidThroughPageOf(params);
  // The count is read by the layout because the item is the layout's: a screen cannot put a figure
  // beside a navigation item it does not draw. Each read is its own table's, under the table's key.
  const pairs = useQuery({
    queryKey: ["transfer-suggestions", onThisPage],
    queryFn: () => readTransferSuggestions(page, perPage),
  });
  const bought = useQuery({
    queryKey: ["paid-through-suggestions", purchases.onThisPage],
    queryFn: () => readPaidThroughSuggestions(purchases.page, purchases.perPage),
  });
  const sections: NavSection[] = [
    { path: ACCOUNTS_PATH, label: "Accounts", exact: true },
    theReviewItem(
      [pairs.data?.total_count, bought.data?.total_count],
      pairs.isPending || bought.isPending,
      pairs.error ?? bought.error,
    ),
  ];
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <SectionNav label="Accounts" sections={sections} />
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
