/**
 * The Accounts area: Accounts and To review, with the sub-navigation both are read through.
 *
 * `NAV-R04`: the destination carries exactly two items — the list of `ACC-R01` to `R17`, and the review
 * of the pairs `ACC-R30` proposes. `NAV-R06` puts the figure the read answers with on the second item,
 * the count over the whole scope rather than the rows on one page (`ACC-R57`), and `NAV-R11` makes the
 * item honest about that read: a figure only when one has answered, the words that say it is on its way
 * while it is, and the refusal's own sentence beside the item when it failed.
 *
 * **The read is shared with the table.** The key is the one `TransferSuggestions` reads under, built
 * from the same two words of the address, so the item's figure and the page's own count are one read
 * and cannot disagree (decision 7 of `docs/mocks/phase-13-accounts-destination/README.md`).
 *
 * `docs/mocks/phase-13-accounts-destination/accounts.html` and its `accounts-review-states.html` are
 * the approved look, the second of them drawing the item's three states.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Outlet, useSearchParams } from "react-router";

import { SectionNav, type NavSection } from "../../components/ui/primitives";
import { readTransferSuggestions } from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { ACCOUNTS_PATH, TRANSFERS_REVIEW_PATH } from "./routes";
import { suggestionsPageOf } from "./TransferSuggestions";

/** The refusal in the API's own words when it is the API that refused (`SPD-R25`). */
function refusalWords(error: unknown): string {
  return error instanceof ApiError ? error.message : "The transfers could not be read.";
}

/** The second item, with whatever there is to say about its figure (`NAV-R06`, `NAV-R11`). */
function theReviewItem(count: number | undefined, inFlight: boolean, error: unknown): NavSection {
  const item: NavSection = { path: TRANSFERS_REVIEW_PATH, label: "To review" };
  if (count !== undefined) {
    item.count = count;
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
  // The count is read by the layout because the item is the layout's: a screen cannot put a figure
  // beside a navigation item it does not draw.
  const pairs = useQuery({
    queryKey: ["transfer-suggestions", onThisPage],
    queryFn: () => readTransferSuggestions(page, perPage),
  });
  const sections: NavSection[] = [
    { path: ACCOUNTS_PATH, label: "Accounts", exact: true },
    theReviewItem(pairs.data?.total_count, pairs.isPending, pairs.error),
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
