/**
 * The bills area's calls, one function per route of `005-bills.md`.
 *
 * Every bills screen reaches the API through this module and never through `fetch`, so the shape of
 * an answer is named once and a screen cannot invent a path. Reads carry nothing; every write
 * repeats the session's token in the header of `IDN-R41`.
 *
 * Three things are worth naming. The amount and the date a request carries cross as the **text** a
 * member typed, because the API parses them once, at the boundary (`SPD-R01`, `SPD-R04`), and a value
 * that is not one is the API's own refusal with a code a form branches on. A **change names the
 * fields it moves and nothing else** (`BIL-R19`): a field left out of a `PATCH` is a field the bill
 * keeps, so the two callers here — the form and the confirm sheet — build the body from what the
 * member actually touched. And a **reason a row did not pay a date** crosses as the name of the
 * condition, never as a sentence: the screen writes the four sentences once each (`wording.ts`).
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";

export type BillKind = "BILL" | "SUBSCRIPTION";
/** `BIL-R10`: the three states a bill may hold. A confirmed bill is neither paused nor dismissed. */
export type BillState = "CONFIRMED" | "PAUSED" | "DISMISSED";
/** `BIL-R15`: what a date is shown as, derived where it is read (`BIL-R29`, `BIL-R32`). */
export type OccurrenceState = "UPCOMING" | "DUE_SOON" | "PAID" | "OVERDUE" | "SKIPPED" | "PAUSED";
/** `BIL-R03`: how often a group repeats. A one-off bill carries no cadence at all. */
export type Cadence = "WEEKLY" | "FORTNIGHTLY" | "MONTHLY" | "QUARTERLY" | "ANNUAL";
/** `BIL-R22`: the six conditions a payment must meet to pay a date on its own. */
export type Condition =
  | "SAME_ACCOUNT"
  | "WITHIN_TOLERANCE"
  | "MATCH_TEXT"
  | "IN_WINDOW"
  | "NOT_SETTLED"
  | "COUNTED_IN_REPORTS";

export type BillFacts = {
  id: string;
  description: string;
  kind: BillKind;
  expected_amount_minor: number;
  cadence: Cadence | null;
  next_due_date: string;
  account_id: string | null;
  category_id: string | null;
  match_text: string;
  amount_tolerance_percent: number;
  state: BillState;
  candidate_id: string | null;
  created_at: string;
};

export type OccurrenceFacts = {
  id: string;
  bill_id: string;
  due_date: string;
  expected_amount_minor: number;
  paid_transaction_id: string | null;
  skipped_at: string | null;
  skipped_by_member_id: string | null;
  created_at: string;
};

/** `BIL-R29`, `BIL-R31`: a date with the state it is in and the words a screen shows for it. */
export type ShownOccurrenceFacts = OccurrenceFacts & { state: OccurrenceState; text: string };

/** `BIL-R29`: one bill with the state of the date it falls due on next, or nothing if it has none. */
export type BillWithItsNextDateFacts = { bill: BillFacts; next: ShownOccurrenceFacts | null };

export type BillsFacts = { bills: BillWithItsNextDateFacts[] };
export type MadeBillFacts = { bill: BillFacts };
export type OccurrencesFacts = { occurrences: ShownOccurrenceFacts[] };
export type MadeOccurrenceFacts = { occurrence: OccurrenceFacts };
export type UpcomingEntryFacts = { bill: BillFacts; occurrence: ShownOccurrenceFacts };
export type UpcomingFacts = { entries: UpcomingEntryFacts[] };

/** `BIL-R07`, `BIL-R14`: one group detection found, and the four facts a bill is prefilled with. */
export type CandidateFacts = {
  id: string;
  merchant: string;
  account_id: string;
  cadence: Cadence;
  day: number | null;
  expected_amount_minor: number;
  occurrences: number;
  last_posted_date: string;
  first_seen_at: string;
  last_seen_at: string;
};

export type CandidatesFacts = { candidates: CandidateFacts[] };

/** `BIL-R12`: one group a member said no to, and the window it holds. */
export type DismissalFacts = {
  id: string;
  merchant: string;
  account_id: string;
  cadence: Cadence;
  dismissed_by_member_id: string;
  dismissed_at: string;
  keeps_it_away_until: string;
  in_force: boolean;
  restored_by_member_id: string | null;
  restored_at: string | null;
};

export type DismissalsFacts = { dismissals: DismissalFacts[] };
export type MadeDismissalFacts = { dismissal: DismissalFacts };

/** `BIL-R34`, `BIL-R35`: one price a bill moved to, and whether a member has accepted it. */
export type PriceChangeFacts = {
  id: string;
  bill_id: string;
  previous_amount_minor: number;
  new_amount_minor: number;
  changed_on: string;
  transaction_id: string;
  recorded_at: string;
  accepted_at: string | null;
  accepted_by_member_id: string | null;
};

export type PricesFacts = { prices: PriceChangeFacts[] };

/** `BIL-R22`, `BIL-R34`: one payment near a date that did not pay it, and what it failed. */
export type LinkCandidateFacts = {
  transaction_id: string;
  account_id: string;
  posted_date: string;
  amount_minor: number;
  description: string;
  left_out_of_reports: boolean;
  failed: Condition[];
};

export type LinkCandidatesFacts = { candidates: LinkCandidateFacts[] };

/**
 * `BIL-R13`: what a member fills in to add a bill by hand.
 *
 * The amount and the date are the text a member typed; `cadence` is `null` for a one-off, which is
 * the cadence a bill with a single date carries (`BIL-R13`).
 */
export type BillSubmission = {
  description: string;
  expected_amount: string;
  cadence: Cadence | null;
  next_due_date: string;
  kind?: BillKind;
  account_id?: string | null;
  category_id?: string | null;
  match_text?: string | null;
  amount_tolerance_percent?: number;
};

/**
 * `BIL-R19`: a change, carrying only the fields the member moved.
 *
 * Every field is optional so the body can be built from what the form touched; a field left out is a
 * field the bill keeps. `account_id` and `category_id` sent as `null` are a member clearing them.
 */
export type BillEdit = Partial<{
  description: string;
  kind: BillKind;
  expected_amount: string;
  cadence: Cadence | null;
  next_due_date: string;
  account_id: string | null;
  category_id: string | null;
  match_text: string | null;
  amount_tolerance_percent: number;
}>;

/** `BIL-R14`: the four prefills a member may correct while confirming a finding. */
export type CandidateConfirmation = Partial<{
  description: string;
  expected_amount: string;
  cadence: Cadence;
  account_id: string | null;
}>;

function write(method: string, body?: unknown): RequestInit {
  const headers = new Headers(csrfHeaders());
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return { method, headers, ...(body === undefined ? {} : { body: JSON.stringify(body) }) };
}

/* The bills, one bill, adding and changing, and the two state moves (`BIL-R10`, `R13`, `R19`, `R21`). */
export const readBills = (): Promise<BillsFacts> => apiRequest("bills");

export const readOneBill = (billId: string): Promise<MadeBillFacts> => apiRequest(`bills/${billId}`);

export const createBill = (submission: BillSubmission): Promise<MadeBillFacts> =>
  apiRequest("bills", write("POST", submission));

/** `BIL-R19`: the fields the request names and no others, so a bill keeps everything else. */
export const changeBill = (billId: string, changes: BillEdit): Promise<MadeBillFacts> =>
  apiRequest(`bills/${billId}`, write("PATCH", changes));

export const pauseBill = (billId: string): Promise<MadeBillFacts> =>
  apiRequest(`bills/${billId}/pause`, write("POST"));

export const resumeBill = (billId: string): Promise<MadeBillFacts> =>
  apiRequest(`bills/${billId}/resume`, write("POST"));

export const readBillOccurrences = (billId: string): Promise<OccurrencesFacts> =>
  apiRequest(`bills/${billId}/occurrences`);

/** `BIL-R34`: the prices a bill has moved to, oldest first. */
export const readBillPrices = (billId: string): Promise<PricesFacts> =>
  apiRequest(`bills/${billId}/prices`);

/* The next thirty days (`BIL-R33`). */
export const readUpcoming = (): Promise<UpcomingFacts> => apiRequest("bills/upcoming");

/* The findings and the two answers a member can give one (`BIL-R11`, `R14`). */
export const readCandidates = (): Promise<CandidatesFacts> => apiRequest("bill-candidates");

export const confirmCandidate = (
  candidateId: string,
  confirmation: CandidateConfirmation = {},
): Promise<MadeBillFacts> =>
  apiRequest(`bill-candidates/${candidateId}/confirm`, write("POST", confirmation));

export const dismissCandidate = (candidateId: string): Promise<MadeDismissalFacts> =>
  apiRequest(`bill-candidates/${candidateId}/dismiss`, write("POST"));

/* The groups answered "no", and the restore (`BIL-R12`). */
export const readDismissals = (): Promise<DismissalsFacts> => apiRequest("bill-dismissals");

export const restoreDismissal = (dismissalId: string): Promise<MadeDismissalFacts> =>
  apiRequest(`bill-dismissals/${dismissalId}/restore`, write("POST"));

/* One date: the rows near it that did not pay it, and the acts a member has on it (`BIL-R22`, `R26`, `R30`). */
export const readLinkCandidates = (occurrenceId: string): Promise<LinkCandidatesFacts> =>
  apiRequest(`bill-occurrences/${occurrenceId}/link-candidates`);

export const linkTransaction = (
  occurrenceId: string,
  transactionId: string,
): Promise<MadeOccurrenceFacts> =>
  apiRequest(
    `bill-occurrences/${occurrenceId}/link`,
    write("POST", { transaction_id: transactionId }),
  );

/** `BIL-R26`, `BIL-R27`: the payment taken off the date, and the pair the rule then leaves alone. */
export const unlinkTransaction = (occurrenceId: string): Promise<MadeOccurrenceFacts> =>
  apiRequest(`bill-occurrences/${occurrenceId}/link`, write("DELETE"));

export const skipOccurrence = (occurrenceId: string): Promise<MadeOccurrenceFacts> =>
  apiRequest(`bill-occurrences/${occurrenceId}/skip`, write("POST"));

/* Accepting a price (`BIL-R35`). */
export const acceptPriceChange = (priceChangeId: string): Promise<MadeBillFacts> =>
  apiRequest(`bill-price-changes/${priceChangeId}/accept`, write("POST"));
