/**
 * The guide's own read of the household (`GST-R17`, `GST-R18`).
 *
 * It asks the application's own questions and adds none: the accounts and their last sync
 * (`ACC-R01`, `ACC-R16`), the connection's reported accounts and their decisions (`SYN-R14`,
 * `SYN-R15`), the pairs waiting — **both kinds** (`ACC-R57`, `ACC-R76`) — the queue's two counts for the
 * household window and for the whole scope (`CAT-R26`, `CAT-R39`), the bills and their candidates
 * (`BIL-R11`, `BIL-R12`) and the rules (`CAT-R12`). No route of the guide's own is called, and nothing
 * is written (`GST-S12`).
 *
 * **The keys are the screens' own**, so a household that has just been reading the queue or the
 * Accounts area finds the same answers already in hand rather than a second copy of them.
 *
 * **A Viewer is not read for at all** (`GST-R07`): every step of the guide is a change they cannot
 * make, so the reads are disabled and the guide is not drawn.
 *
 * **The window is the household's** (`SPD-R06`), computed from the zone `/api/me` answers with. The
 * queue is asked for it once, under the words the API reads (`D52`), and the same read answers both
 * step 6 — nothing inside the window — and step 7 — nothing anywhere — because `CAT-R26`'s count is
 * over the whole scope and `CAT-R39`'s is over the narrowing.
 */
import { useQueries, useQuery } from "@tanstack/react-query";

import {
  PAID_THROUGH_SUGGESTIONS_PER_PAGE,
  TRANSFER_SUGGESTIONS_PER_PAGE,
  readAccounts,
  readPaidThroughSuggestions,
  readTransactions,
  readTransferSuggestions,
} from "../../lib/api/accounts";
import { readBills, readCandidates } from "../../lib/api/bills";
import {
  readReviewQueue,
  readRules,
  REVIEW_QUEUE_SIZES,
  type ReviewQueueFacts,
} from "../../lib/api/categories";
import { readConnections, readReportedAccounts } from "../../lib/api/connections";
import { useViewer } from "../identity/useViewer";
import { theDayBefore, theWindowStart } from "./theWindow";
import {
  theGuideSteps,
  theProgress,
  type GuideReads,
  type Progress,
  type Read,
  type Step,
} from "./GuideSteps";

/** One read as the steps see it: what it answered, or that it is on its way or failed. */
function asRead<T>(query: {
  data: T | undefined;
  isPending: boolean;
  isError: boolean;
}): Read<T> {
  return { data: query.data, pending: query.isPending, failed: query.isError };
}

/** The size the guide reads the window at, and the read both it and this screen share (`CAT-R39`). */
export const THE_WINDOW_SIZE = REVIEW_QUEUE_SIZES[0];

/** The words the window is asked for under, which is also the key the answer is held under. */
export function theWindowWords(windowStart: string): string {
  return new URLSearchParams([
    ["from", windowStart],
    ["per_page", String(THE_WINDOW_SIZE)],
  ]).toString();
}

/**
 * `GST-R14`, `CAT-R39`: how many rows wait inside the household window.
 *
 * One read answers three questions that must agree: the queue's own hint, the guide's step 6 — nothing
 * inside the window is waiting — and the press the hint offers. It is the queue's own read, narrowed
 * by the address's own word, so a member who has already pressed **Show last 3 months** is looking at
 * this very answer rather than a second copy of it.
 */
export function useTheWindowQueue(
  windowStart: string,
  enabled: boolean,
): ReturnType<typeof useQuery<ReviewQueueFacts>> {
  return useQuery({
    queryKey: ["review-queue", theWindowWords(windowStart)],
    queryFn: () => readReviewQueue({ date_from: windowStart, per_page: THE_WINDOW_SIZE }),
    enabled: enabled && windowStart !== "",
  });
}

export type Guide = Progress & {
  steps: Step[];
  /** `GST-R07`: whether this member is shown the guide at all. */
  maySee: boolean;
  /** Whether `/api/me` has not answered yet, so nothing is known about who is reading. */
  stillAsking: boolean;
};

export function useGuide(enabled = true): Guide {
  const viewer = useViewer();
  const role = viewer.data?.member.role;
  // `GST-R07`: a Viewer is shown nothing, and nothing is read for them either.
  const maySee = role !== undefined && role !== "VIEWER";
  const isOwner = role === "OWNER";
  const zone = viewer.data?.household.time_zone;
  // `SPD-R06`: the window is the household's own, so it cannot be worked out before `/api/me` answers.
  const windowStart = zone === undefined ? "" : theWindowStart(zone, new Date());
  // `GST-R11`: the member's menu asks only while it is open, so a page load costs no read at all.
  const mayRead = maySee && enabled;
  const ready = mayRead && windowStart !== "";

  const accounts = useQuery({
    queryKey: ["accounts"],
    queryFn: () => readAccounts(),
    enabled: mayRead,
  });
  const connections = useQuery({
    queryKey: ["connections"],
    queryFn: readConnections,
    enabled: ready && isOwner,
  });
  const reported = useQueries({
    queries: (isOwner && connections.data !== undefined ? connections.data.connections : []).map(
      (one) => ({
        queryKey: ["reported-accounts", one.id],
        queryFn: () => readReportedAccounts(one.id),
        enabled: ready && isOwner,
      }),
    ),
  });
  const pairs = useQuery({
    queryKey: ["transfer-suggestions", `1/${String(TRANSFER_SUGGESTIONS_PER_PAGE)}`],
    queryFn: () => readTransferSuggestions(1, TRANSFER_SUGGESTIONS_PER_PAGE),
    enabled: mayRead,
  });
  // `ACC-R77`: the other kind of pair, under the review page's own key and words, because step 5 is
  // done when no pair of either kind is left (`GST-R01` as restated).
  const purchases = useQuery({
    queryKey: ["paid-through-suggestions", `1/${String(PAID_THROUGH_SUGGESTIONS_PER_PAGE)}`],
    queryFn: () => readPaidThroughSuggestions(1, PAID_THROUGH_SUGGESTIONS_PER_PAGE),
    enabled: mayRead,
  });
  // The queue is read once, narrowed to the household window (`GST-R14`, `GST-R17`): the same read
  // the queue's own hint uses, so steps 6 and 7 and that hint can never disagree.
  const queue = useTheWindowQueue(windowStart, ready);
  const older = useQuery({
    queryKey: ["guide-older-history", windowStart],
    queryFn: () => readTransactions({ date_to: theDayBefore(windowStart), per_page: THE_WINDOW_SIZE }),
    enabled: ready,
  });
  const bills = useQuery({ queryKey: ["bills"], queryFn: readBills, enabled: mayRead });
  const candidates = useQuery({
    queryKey: ["bill-candidates"],
    queryFn: readCandidates,
    enabled: mayRead,
  });
  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules, enabled: mayRead });

  const reads: GuideReads = {
    windowStart,
    isOwner,
    accounts: asRead(accounts),
    connections: asRead(connections),
    reported: {
      reads: reported.map(asRead),
      pending: reported.some((one) => one.isPending),
      failed: reported.some((one) => one.isError),
    },
    pairs: asRead(pairs),
    purchases: asRead(purchases),
    queue: asRead(queue),
    older: asRead(older),
    bills: asRead(bills),
    candidates: asRead(candidates),
    rules: asRead(rules),
  };

  const steps = maySee ? theGuideSteps(reads) : [];
  return { ...theProgress(steps), steps, maySee, stillAsking: viewer.isPending };
}
