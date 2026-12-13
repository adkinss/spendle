/**
 * The nine steps of the guide (`GST-R01` to `GST-R05`, `GST-R20`).
 *
 * They are held here, once, so the page, the Dashboard's card and the hints on the three screens the
 * steps open all draw the same list rather than three copies of it. Each step carries its title, the
 * words on the control that opens it, the address it opens, the one fact that decides whether it is
 * done, and the sentence that says in a household's words why it matters — with the figure that is
 * waiting where there is one (`GST-R03`).
 *
 * **A step is done because the household's data says so** (`GST-R02`): every verdict below reads what
 * the application already holds, and none of them is a press, a checkbox or a note a member makes. A
 * guide that could be ticked by hand would say a household had done work it had not done.
 *
 * **The order is the specification's** (`GST-R04`), because each step is cheaper after the one above
 * it: a linked transfer stops counting as spending, which stops it being read as a bill, and a rule
 * written after a category is chosen sweeps the rest.
 *
 * **Two situations make a step optional** (`GST-R20`). Step 4 — bringing in older history — is the
 * optional step the drawings name; and steps 2 and 3 are optional too when the connections read has
 * answered that the household has no connection at all, because they are about what a connection
 * reported and what it synced, and a household that brings its own files in has neither to do. An
 * optional step is never counted in the progress, so the household's total is eight steps, or six.
 *
 * **A read that has not answered is never read as done or as to do** (`GST-R05`, `GST-R19`): while it
 * is on its way the step says **Checking…**, and a read that failed says **Couldn't check**, which is
 * counted neither way. A failed read never says a household is finished, and never says it has work it
 * may not have.
 */
import type { AccountFacts, TransactionsPageFacts } from "../../lib/api/accounts";
import type { BillsFacts, CandidatesFacts } from "../../lib/api/bills";
import type { ReviewQueueFacts, RuleFacts } from "../../lib/api/categories";
import type { ConnectionFacts, ReportedAccountsFacts } from "../../lib/api/connections";
import { connectionEditPath, CONNECTIONS_PATH } from "../connections/routes";

/** `GST-R10`: the four states a step is drawn in, and the fifth it wears while a read is on its way. */
export type StepState = "CHECKING" | "DONE" | "TODO" | "OPTIONAL" | "UNCHECKED";

export const STATE_WORDS: Record<StepState, string> = {
  CHECKING: "Checking…",
  DONE: "Done",
  TODO: "To do",
  OPTIONAL: "Optional",
  UNCHECKED: "Couldn't check",
};

/** `GST-R08`: what a step the member reading cannot do says, and what it asks of them. */
export const OWNER_ONLY = "Owner only";
export const ASK_THE_OWNER = "Ask your household's Owner to do this";

/** One read the steps are decided from: what it answered, or that it is on its way or failed. */
export type Read<T> = { data: T | undefined; pending: boolean; failed: boolean };

/** Everything the nine steps are decided from — the reads the application already makes (`GST-R17`). */
export type GuideReads = {
  /** The household window's first day (`SPD-R06`), which steps 6 and 7 are about. */
  windowStart: string;
  /** Whether the member reading may read the connections (`SYN-R01`): only an Owner may. */
  isOwner: boolean;
  accounts: Read<{ accounts: AccountFacts[] }>;
  connections: Read<{ connections: ConnectionFacts[] }>;
  reported: {
    reads: Read<ReportedAccountsFacts>[];
    pending: boolean;
    failed: boolean;
  };
  pairs: Read<{ total_count: number }>;
  /**
   * `ACC-R76`, `ACC-R77`: the other kind of pair, counted with them.
   *
   * Step 5 is done when no suggested pair **of either kind** is left (`GST-R01` as restated), so the
   * guide asks the review page's second read as well. It is no route of the guide's own: it is the read
   * that page's second table makes, which `ACC-R77` gives `ACC-R57`'s own shape.
   */
  purchases: Read<{ total_count: number }>;
  queue: Read<Pick<ReviewQueueFacts, "count" | "total_count">>;
  older: Read<Pick<TransactionsPageFacts, "total_count">>;
  bills: Read<BillsFacts>;
  candidates: Read<CandidatesFacts>;
  rules: Read<{ rules: RuleFacts[] }>;
};

/** One step, as a screen draws it. */
export type Step = {
  number: number;
  title: string;
  /** The words on the control that opens it, and the address it opens. */
  go: string;
  path: string;
  state: StepState;
  /** `GST-R03`: why it matters, in a household's words, with the figure that is waiting. */
  sentence: string;
  /** `GST-R08`: the step is the household's Owner's, so this member is told rather than sent. */
  theirsNotMine: boolean;
  /** `GST-R20`: whether it is counted in the progress at all. */
  counted: boolean;
};

/** One of the nine, in the order `GST-R01` gives them, as the one fact that decides it. */
type Shape = {
  number: number;
  title: string;
  go: string;
  path: (reads: GuideReads) => string;
  verdict: (reads: GuideReads) => StepState;
  sentence: (reads: GuideReads) => string;
  /** The words a step whose read failed says (`GST-R05`), in place of its own sentence. */
  whenUnchecked: string;
};

/** The state of a step one read decides, and the read's own state when it has answered nothing. */
function fromRead<T>(read: Read<T>, decide: (data: T) => boolean): StepState {
  if (read.data !== undefined) {
    return decide(read.data) ? "DONE" : "TODO";
  }
  return read.failed ? "UNCHECKED" : "CHECKING";
}

/** `GST-R20`: the connections read answered that the household has no connection at all. */
function noConnection(reads: GuideReads): boolean {
  return reads.connections.data !== undefined && reads.connections.data.connections.length === 0;
}


const THE_NINE: readonly Shape[] = [
  {
    number: 1,
    title: "Add your accounts",
    go: "Connect a bank",
    path: () => CONNECTIONS_PATH,
    // `GST-R01`: a connection, or at least one account. An account is the household's own fact, so
    // the accounts read alone can finish this step — which is what a Member is judged by too, since
    // the connections read is the Owner's (`SYN-R01`).
    verdict: (reads) => {
      if ((reads.accounts.data?.accounts.length ?? 0) > 0) {
        return "DONE";
      }
      if (reads.isOwner && reads.connections.data !== undefined) {
        return reads.connections.data.connections.length > 0 ? "DONE" : "TODO";
      }
      if (reads.accounts.data !== undefined) {
        return "TODO";
      }
      return reads.accounts.failed ? "UNCHECKED" : "CHECKING";
    },
    sentence: () => "Connect your bank, import a file, or add an account by hand.",
    whenUnchecked: "We couldn't read your accounts just now.",
  },
  {
    number: 2,
    title: "Choose accounts to track",
    go: "Choose accounts",
    // The one connection whose accounts are chosen; with several, the first is as good a way in as
    // any, and the connections screen lists them all. `GST-R01` step 2 as restated on 2026-12-12 opens
    // the connection's **Edit** page, where the choice of accounts is one panel (`SYN-R57`); the
    // address that held the choice on its own (`map-accounts`) leads there too.
    path: (reads) => {
      const first = reads.connections.data?.connections[0];
      return first === undefined ? CONNECTIONS_PATH : connectionEditPath(first.id);
    },
    // `GST-R01`: every reported account decided — mapped or ignored (`SYN-R15`, `SYN-R16`) — and at
    // least one mapped. With no connection at all there is nothing to choose (`GST-R20`).
    verdict: (reads) => {
      if (!reads.isOwner) {
        // A Member may not read what the bank reported, so their step is judged from the accounts
        // the household has linked: a weaker fact than an Owner's, and the one this member can be
        // told. It is said out loud here because it is the one verdict that differs by role.
        return fromRead(reads.accounts, (data) => data.accounts.some((one) => one.linked));
      }
      if (reads.connections.data === undefined) {
        return reads.connections.failed ? "UNCHECKED" : "CHECKING";
      }
      if (noConnection(reads)) {
        return "OPTIONAL";
      }
      if (reads.reported.pending) {
        return "CHECKING";
      }
      if (reads.reported.failed || reads.reported.reads.some((one) => one.data === undefined)) {
        return "UNCHECKED";
      }
      const decided = reads.reported.reads.every(
        (one) => (one.data?.counts.not_tracked ?? 0) === 0,
      );
      const mapped = reads.reported.reads.some((one) => (one.data?.counts.mapped ?? 0) > 0);
      return decided && mapped ? "DONE" : "TODO";
    },
    sentence: () => "Pick the bank accounts you want Spendle to follow.",
    whenUnchecked: "We couldn't read what your bank reported just now.",
  },
  {
    number: 3,
    title: "Run your first sync",
    go: "Go to Connections",
    path: () => CONNECTIONS_PATH,
    // `GST-R01`: the connection has synced successfully once (`SYN-R21`). With no connection there is
    // nothing to sync (`GST-R20`).
    verdict: (reads) => {
      if (!reads.isOwner) {
        // The last sync is written on an account's own balance too (`ACC-R16`), which is what a
        // Member may read.
        return fromRead(reads.accounts, (data) =>
          data.accounts.some((one) => one.linked && one.balance?.last_synced_at != null),
        );
      }
      if (reads.connections.data === undefined) {
        return reads.connections.failed ? "UNCHECKED" : "CHECKING";
      }
      if (noConnection(reads)) {
        return "OPTIONAL";
      }
      return reads.connections.data.connections.some(
        (one) => one.last_successful_sync_at !== null,
      )
        ? "DONE"
        : "TODO";
    },
    sentence: () => "Bring in your transactions. After that, Spendle syncs every morning.",
    whenUnchecked: "We couldn't read your connections just now.",
  },
  {
    number: 4,
    title: "Import older history",
    go: "Import a file",
    path: () => "/transactions/import",
    // `GST-R01`: the household's oldest transaction is older than the window's first day, or a file
    // that reached back before it was imported. Nothing older is not a failure — it is the optional
    // step, which is what the drawing names it (`GST-R20`).
    verdict: (reads) => {
      if (reads.older.data === undefined) {
        return reads.older.failed ? "UNCHECKED" : "CHECKING";
      }
      return reads.older.data.total_count > 0 ? "DONE" : "OPTIONAL";
    },
    // The drawing's own sentence, naming the bank only where there is one to have sent them.
    sentence: (reads) =>
      (reads.connections.data?.connections.length ?? 0) > 0
        ? "Your bank sent the last 90 days. Import a file if you want the Forecast to look further back."
        : "Import a file if you want the Forecast to look further back.",
    whenUnchecked: "We couldn't read your transactions just now.",
  },
  {
    number: 5,
    title: "Link the pairs between your accounts",
    go: "Review transfers",
    path: () => "/accounts/review",
    // `GST-R01` as restated on 2026-12-12 (`docs/amendments/002-...`): no suggested pair of **either**
    // kind is left to answer (`ACC-R30`, `ACC-R76`). Both reads are the review page's own, so a
    // household that has just read that page finds these answers in hand rather than asking twice.
    verdict: (reads) => {
      if (reads.pairs.data === undefined || reads.purchases.data === undefined) {
        return reads.pairs.failed || reads.purchases.failed ? "UNCHECKED" : "CHECKING";
      }
      const waiting = reads.pairs.data.total_count + reads.purchases.data.total_count;
      return waiting === 0 ? "DONE" : "TODO";
    },
    // The figure the sentence names is both kinds added, because it is the work step 5 is about.
    sentence: (reads) => {
      const waiting =
        (reads.pairs.data?.total_count ?? 0) + (reads.purchases.data?.total_count ?? 0);
      const why = "Paying a card or moving money to savings isn't spending.";
      return waiting === 0 ? why : `${why} ${waiting.toLocaleString("en-US")} pairs to review.`;
    },
    whenUnchecked: "We couldn't see your transfers just now.",
  },
  {
    number: 6,
    title: "Categorize the last 3 months",
    go: "Start categorizing",
    path: (reads) => `/transactions/review?from=${reads.windowStart}`,
    // `GST-R01`, `CAT-R24`: nothing inside the household window is waiting for a category. The
    // window's own count is `CAT-R39`'s, over the narrowing the address carries.
    verdict: (reads) => fromRead(reads.queue, (data) => data.total_count === 0),
    sentence: (reads) => {
      const waiting = reads.queue.data?.total_count ?? 0;
      const why = "Start here. The Forecast and Insights use these months.";
      return waiting === 0 ? why : `${why} ${waiting.toLocaleString("en-US")} to go.`;
    },
    whenUnchecked: "We couldn't read your transactions just now.",
  },
  {
    number: 7,
    title: "Categorize the rest",
    go: "Open the list",
    path: () => "/transactions/review",
    // `GST-R01`, `CAT-R26`: nothing anywhere is waiting. The whole scope's count is the queue's own,
    // which a narrowing never changes.
    verdict: (reads) => fromRead(reads.queue, (data) => data.count === 0),
    sentence: (reads) => {
      const waiting = reads.queue.data?.count ?? 0;
      const why = "Select many at once, or filter to find similar ones.";
      return waiting === 0 ? why : `${waiting.toLocaleString("en-US")} left. ${why}`;
    },
    whenUnchecked: "We couldn't read your transactions just now.",
  },
  {
    number: 8,
    title: "Confirm your bills",
    go: "Review bills",
    path: () => "/bills/candidates",
    // `GST-R01`, `BIL-R11`: at least one bill exists, and no candidate is waiting to be confirmed or
    // dismissed. Both halves are read, so either read not answering leaves the step unchecked.
    verdict: (reads) => {
      const bills = reads.bills.data;
      const candidates = reads.candidates.data;
      if (bills === undefined || candidates === undefined) {
        return reads.bills.failed || reads.candidates.failed ? "UNCHECKED" : "CHECKING";
      }
      return bills.bills.length > 0 && candidates.candidates.length === 0 ? "DONE" : "TODO";
    },
    sentence: () =>
      "Spendle found payments that repeat. Confirm the real ones so the Forecast can plan for them.",
    whenUnchecked: "We couldn't read your bills just now.",
  },
  {
    number: 9,
    title: "Add rules",
    go: "Add a rule",
    path: () => "/settings/categories/rules",
    // `GST-R01`, `CAT-R15`: at least one rule is `ACTIVE`.
    verdict: (reads) =>
      fromRead(reads.rules, (data) => data.rules.some((one) => one.state === "ACTIVE")),
    sentence: () => 'Tell Spendle how to sort new transactions, like "Whole Foods → Groceries".',
    whenUnchecked: "We couldn't read your rules just now.",
  },
];



/** `GST-R06`: the three steps only an Owner may do. */
const THE_OWNERS_STEPS = new Set([1, 2, 3]);

/** The nine steps, decided from the reads (`GST-R02`). */
export function theGuideSteps(reads: GuideReads): Step[] {
  return THE_NINE.map((shape) => {
    const state = shape.verdict(reads);
    return {
      number: shape.number,
      title: shape.title,
      go: shape.go,
      path: shape.path(reads),
      state,
      sentence: state === "UNCHECKED" ? shape.whenUnchecked : shape.sentence(reads),
      // `GST-R06`, `GST-R08`: a step that is the household's Owner's is said to be so — to a Member
      // reading the guide, who is told rather than sent. An Owner reading it sees them as their own.
      theirsNotMine: THE_OWNERS_STEPS.has(shape.number) && !reads.isOwner,
      // `GST-R20`: an optional step is not counted, and neither is a step whose read has not
      // answered — `theProgress` leaves those out of the figure and the total together.
      counted: state !== "OPTIONAL" && shape.number !== 4,
    };
  });
}

/** `GST-R09`, `GST-R10`: the progress the card and the page show, and the step that is next. */
export type Progress = {
  done: number;
  total: number;
  /** How many steps could not be checked, which the progress counts neither way (`GST-R05`). */
  unchecked: number;
  /** Whether any step is still being read. */
  checking: boolean;
  /** The first step that is not done, which is the one the card opens (`GST-R09`). */
  next: Step | null;
  /** Whether every step that can be done is done (`GST-R09`). */
  allDone: boolean;
};

export function theProgress(steps: readonly Step[]): Progress {
  // `GST-R20`: only the steps that are the household's to finish are counted, and a step whose read
  // has not answered is in neither the figure nor the total (`GST-S03`).
  const answered = steps.filter(
    (one) => one.counted && one.state !== "CHECKING" && one.state !== "UNCHECKED",
  );
  const done = answered.filter((one) => one.state === "DONE").length;
  const unchecked = steps.filter((one) => one.state === "UNCHECKED").length;
  return {
    done,
    total: answered.length,
    unchecked,
    checking: steps.some((one) => one.state === "CHECKING"),
    next: steps.find((one) => one.state === "TODO") ?? null,
    allDone: answered.length > 0 && done === answered.length && unchecked === 0,
  };
}

/** `GST-R09`: the progress as words — the figure, or that the guide is still being read. */
export function progressWords(progress: Progress): string {
  if (progress.total === 0) {
    return STATE_WORDS.CHECKING;
  }
  return `${String(progress.done)} of ${String(progress.total)} done`;
}

/** `GST-R05`: what the card and the page say about the steps that could not be checked. */
export function uncheckedWords(progress: Progress): string | null {
  if (progress.unchecked === 0) {
    return null;
  }
  const step = progress.unchecked === 1 ? "step" : "steps";
  return `We couldn't check ${String(progress.unchecked)} ${step}. It isn't counted either way.`;
}
