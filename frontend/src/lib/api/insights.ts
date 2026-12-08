/**
 * The insights area's calls, one function per route of `007-insights.md`.
 *
 * Every insights screen reads and writes through this module and never through `fetch`, so the shape
 * of an answer is named once and a screen cannot invent a path. Reads carry nothing; every write
 * repeats the session's token in the header of `IDN-R41`.
 *
 * Four things are worth naming. **The list is one route with a window and two filters** (`INS-R27`,
 * `INS-R28`), and `All` is no state asked for rather than a word of its own, so a filter that names
 * nothing sends nothing. **Every amount crosses in minor units** and every instant as the zone-stored
 * ISO string it was written in (`SPD-R01`, `SPD-R05`); nothing here formats either for a screen.
 * **A reason is optional on both acts** (`INS-R22`), so a request carries one only when the member gave
 * one — and still carries a body, because the route's own model expects one. And **the two acts answer
 * with the row itself** (`INS-R22`, `INS-R30`), which is what a card is redrawn from.
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";

/** `INS-R22`: the three states a finding can be in for one member. */
export type InsightState = "OPEN" | "DISMISSED" | "SNOOZED";
/** `INS-R01`: the three severities, as the spec names them. */
export type Severity = "INFO" | "WARNING" | "ALERT";
/** `INS-R06`, `INS-R15` to `R20`: the six rules of version 1, in the order the spec names them. */
export type RuleName =
  | "PRICE_INCREASED"
  | "DUPLICATE_SUBSCRIPTION"
  | "CATEGORY_ABOVE_USUAL"
  | "BILL_EARLIER_OR_EXTRA"
  | "NEW_REPEATING_CHARGE"
  | "BANK_FEES";

/** The six rules in one list, for a chooser that has to offer them all (`INS-R28`). */
export const RULES: readonly RuleName[] = [
  "PRICE_INCREASED",
  "DUPLICATE_SUBSCRIPTION",
  "CATEGORY_ABOVE_USUAL",
  "BILL_EARLIER_OR_EXTRA",
  "NEW_REPEATING_CHARGE",
  "BANK_FEES",
];

/** `INS-R02`: the three kinds of row a finding may rest on. */
export type EvidenceKind = "TRANSACTION" | "BILL" | "MONTH";

/** `INS-R02`: one row a finding rests on, resolvable to the thing it names. */
export type EvidenceFacts = {
  kind: EvidenceKind;
  reference: string;
  label: string;
  amount_minor: number;
  on: string | null;
};

/** `INS-R04`, `INS-R29`: what a finding is worth, with the whole label a screen draws it by. */
export type EstimateFacts = {
  amount_minor: number;
  period: "MONTH" | "ONE_PAYMENT";
  in_words: string;
};

/** `INS-R01`, `INS-R03`, `INS-R31`: the finding itself, as a row and a single read carry it. */
export type InsightFacts = {
  id: string;
  rule: RuleName;
  severity: Severity;
  severity_text: string;
  confidence: "LOW" | "MEDIUM" | "HIGH";
  confidence_measure: string;
  explanation: string;
  evidence: EvidenceFacts[];
  estimate: EstimateFacts | null;
  raised_at: string;
};

/** `INS-R22`, `INS-R30`: one finding as this member sees it — its state, and the data behind it. */
export type SeenInsightFacts = {
  insight: InsightFacts;
  state: InsightState;
  reason: string | null;
  set_at: string | null;
  snoozed_until: string | null;
  last_successful_sync_at: string | null;
};

/** `INS-R26`: how many findings are hidden under one state, and that state is why. */
export type HiddenCountFacts = { state: "DISMISSED" | "SNOOZED"; count: number };

/** `INS-R28`: one rule's own line — what it raised for this member, and what it withheld. */
export type RuleCountFacts = { rule: RuleName; raised: number; withheld: number };

/** `INS-R26` to `INS-R31`: one page of the findings a member may read, and what they come to. */
export type TheListFacts = {
  insights: SeenInsightFacts[];
  limit: number;
  offset: number;
  total: number;
  has_more: boolean;
  open_total: number;
  hidden: HiddenCountFacts[];
  savings: EstimateFacts;
  per_rule: RuleCountFacts[];
  /** `INS-R30`: the sync the whole list rests on, named once rather than on every card. */
  last_successful_sync_at: string | null;
};

/** `INS-R27`, `INS-R28`: the window and the two filters a read of the list carries. */
export type InsightFilters = {
  limit: number;
  offset: number;
  state?: InsightState | null;
  rule?: RuleName | null;
};

/** A write's own request: the session's token, and the body the route's model reads (`IDN-R41`). */
function write(method: string, body: unknown): RequestInit {
  const headers = new Headers(csrfHeaders());
  headers.set("content-type", "application/json");
  return { method, headers, body: JSON.stringify(body) };
}

/** `INS-R26` to `INS-R31`: one page of the list, narrowed by the state and the rule asked for. */
export const readInsights = (filters: InsightFilters): Promise<TheListFacts> => {
  const held = new URLSearchParams({
    limit: String(filters.limit),
    offset: String(filters.offset),
  });
  if (filters.state !== undefined && filters.state !== null) {
    held.set("state", filters.state);
  }
  if (filters.rule !== undefined && filters.rule !== null) {
    held.set("rule", filters.rule);
  }
  return apiRequest(`insights?${held.toString()}`);
};

/** `INS-R22`, `INS-R30`: one finding as this member sees it. */
export const readOneInsight = (insightId: string): Promise<SeenInsightFacts> =>
  apiRequest(`insights/${insightId}`);

/**
 * `INS-R22`, `INS-R25`: hide one finding from this member while its evidence is unchanged.
 *
 * The reason is optional, so it is sent only where the member gave one — and a body is sent either
 * way, because the route's own model reads one.
 */
export const dismissInsight = (
  insightId: string,
  reason: string | null = null,
): Promise<SeenInsightFacts> =>
  apiRequest(
    `insights/${insightId}/dismiss`,
    write("POST", reason === null || reason === "" ? {} : { reason }),
  );

/** `INS-R22`, `INS-R24`: hide one finding from this member until the window ends, at most 90 days. */
export const snoozeInsight = (
  insightId: string,
  days: number,
  reason: string | null = null,
): Promise<SeenInsightFacts> =>
  apiRequest(
    `insights/${insightId}/snooze`,
    write("POST", reason === null || reason === "" ? { days } : { days, reason }),
  );

/**
 * `INS-R09`, `IDN-R41`: ask for the rules to be run again, which answers with nothing.
 *
 * No approved page of phase 7 draws a control for this, so no screen of this area calls it yet; it is
 * here because this module is one function per route, and the route exists.
 */
export const runTheInsights = (): Promise<void> => apiRequest("insights/run", write("POST", {}));
