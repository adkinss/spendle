/**
 * The insights of `docs/mocks/phase-07-insights/`, as the API answers them, for the four screen tests.
 *
 * The household is the approved folder's own at its own clock — 16 December 2026, 08:00 in
 * `America/New_York`, the last successful sync at 06:00 — and its six findings are the six that folder
 * draws, with the same figures: Shopping $400.00 against a $300.00 baseline, BROADBAND paid twice,
 * NETFLIX and DISNEY PLUS 22.3 per cent apart, CLEANPRO four times, NETFLIX up by $2.01, and $90.00 of
 * fees over 90 days. Sam's four open findings come to $146.00 a month, which is the folder's own sum.
 *
 * **The figures are internally consistent**, because a test reads them as an answer rather than as a
 * fixture: the sentence's `$400.00` is the sum of the three transaction rows it carries and its
 * `$300.00` is the average of the three month rows, so `INS-R03` holds here as it does in the engine.
 *
 * **`theApi()` is a small fake of this area's own routes, and it changes when an act lands.** A card is
 * redrawn from the answer an act gave and the list is read again (`INS-R22`), so a fixed answer would
 * let a test see a dismissal that then came back: the fake holds each row's own state, applies a
 * dismissal or a snooze to it, and answers every later read with what the row now is.
 */
import type { Answer, ApiCall, Reply } from "./apiFake";
import { RULES } from "../lib/api/insights";
import type {
  EstimateFacts,
  EvidenceFacts,
  InsightFacts,
  SeenInsightFacts,
  TheListFacts,
} from "../lib/api/insights";

/** `INS-R30`: the instant behind every row on the page, two hours before the folder's read. */
const SYNCED = "2026-12-16T06:00:00-05:00";
/** The zone the household reads times in, which a screen takes from `GET /api/me` (`SPD-R06`). */
export const THE_ZONE = "America/New_York";

/**
 * `SPD-R08`, `Money.format`: symbol, separators, two decimals, and a sign only when negative.
 *
 * An estimate is a positive amount, so its own label carries no `+`: the backend's `Estimate.in_words`
 * prints `Money.format()`'s default, and its tests pin `"$95.00 a month, an estimate"`
 * (`backend/tests/unit/insights/test_engine.py`).
 */
function amountInWords(minorUnits: number): string {
  const whole = Math.floor(Math.abs(minorUnits) / 100);
  const cents = Math.abs(minorUnits) % 100;
  const mark = minorUnits < 0 ? "-" : "";
  return `${mark}$${whole.toLocaleString("en-US")}.${String(cents).padStart(2, "0")}`;
}

/** `INS-R04`: an estimate, with the whole label a screen draws it by. */
export function anEstimate(
  amountMinor: number,
  period: EstimateFacts["period"] = "MONTH",
): EstimateFacts {
  const forWhat = period === "MONTH" ? "a month" : "one payment";
  return {
    amount_minor: amountMinor,
    period,
    in_words: `${amountInWords(amountMinor)} ${forWhat}, an estimate`,
  };
}

/** `INS-R02`: one transaction a finding cites, named by its id and its own day. */
function aTransaction(id: string, label: string, on: string, amountMinor: number): EvidenceFacts {
  return { kind: "TRANSACTION", reference: id, label, amount_minor: amountMinor, on };
}

/** `INS-R02`, `INS-R17`: one bill a finding cites. */
function aBill(id: string, label: string, amountMinor: number): EvidenceFacts {
  return { kind: "BILL", reference: id, label, amount_minor: amountMinor, on: null };
}

/** `INS-R02`, `INS-R17`: one complete month a baseline is averaged from. */
function aMonth(month: string, label: string, amountMinor: number): EvidenceFacts {
  return { kind: "MONTH", reference: month, label, amount_minor: amountMinor, on: null };
}

/** `INS-R17`: Shopping $400.00 against a $300.00 baseline — the folder's first card. */
const ABOVE_USUAL: InsightFacts = {
  id: "b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4",
  rule: "CATEGORY_ABOVE_USUAL",
  severity: "ALERT",
  severity_text: "Alert",
  confidence: "HIGH",
  confidence_measure: "three complete months averaged, and the excess is 33.3 per cent of the baseline",
  explanation:
    "Shopping is $400.00 in the first 16 days of December, $100.00 above its three-month baseline.",
  evidence: [
    aTransaction("tx_8f21c9", "TARGET", "2026-12-02", -18450),
    aTransaction("tx_5b7d04", "AMAZON MARKETPLACE", "2026-12-06", -12999),
    aTransaction("tx_a02e77", "WAYFAIR", "2026-12-13", -8551),
    aMonth("2026-09", "September 2026", -32000),
    aMonth("2026-10", "October 2026", -28000),
    aMonth("2026-11", "November 2026", -30000),
  ],
  estimate: anEstimate(10000),
  raised_at: "2026-12-16T06:05:00-05:00",
};

/** `INS-R18`: BROADBAND paid twice inside one window — the finding Sam has dismissed. */
const BROADBAND: InsightFacts = {
  id: "0c7a1f3b-2d64-4b19-8a55-6e1c9d0f7b21",
  rule: "BILL_EARLIER_OR_EXTRA",
  severity: "ALERT",
  severity_text: "Alert",
  confidence: "HIGH",
  confidence_measure: "one bill, one window, one amount",
  explanation:
    "BROADBAND was paid twice for one bill — $64.50 on 19 November, $64.50 again on 23 November.",
  evidence: [
    aTransaction("tx_1a2b3c", "BROADBAND", "2026-11-19", -6450),
    aTransaction("tx_4d5e6f", "BROADBAND", "2026-11-23", -6450),
  ],
  estimate: anEstimate(6450, "ONE_PAYMENT"),
  raised_at: "2026-11-24T06:05:00-05:00",
};

/** `INS-R16`: two subscriptions in one category, 22.3 per cent apart. */
const DUPLICATE: InsightFacts = {
  id: "5d2b8c40-9e13-4f7a-b6c2-0a8d3e5f1c77",
  rule: "DUPLICATE_SUBSCRIPTION",
  severity: "WARNING",
  severity_text: "Warning",
  confidence: "MEDIUM",
  confidence_measure: "22.3 per cent apart",
  explanation:
    "Two subscriptions in Subscriptions, 22.3 per cent apart: NETFLIX at $18.00 a month and DISNEY PLUS at $13.99.",
  evidence: [aBill("b-netflix", "NETFLIX", -1800), aBill("b-disney", "DISNEY PLUS", -1399)],
  estimate: anEstimate(1399),
  raised_at: "2026-11-29T18:00:00-05:00",
};

/** `INS-R19`: a repeating charge nobody has answered — the finding Sam has snoozed. */
const CLEANPRO: InsightFacts = {
  id: "9f6c2d18-4a7b-4e02-9c31-7b5a0d2e4f68",
  rule: "NEW_REPEATING_CHARGE",
  severity: "WARNING",
  severity_text: "Warning",
  confidence: "MEDIUM",
  confidence_measure: "four occurrences, all one amount",
  explanation:
    "CLEANPRO has charged $95.00 a month four times since July, and no member has answered it.",
  evidence: [
    aTransaction("tx_c1a001", "CLEANPRO", "2026-07-31", -9500),
    aTransaction("tx_c1a002", "CLEANPRO", "2026-08-31", -9500),
    aTransaction("tx_c1a003", "CLEANPRO", "2026-09-30", -9500),
    aTransaction("tx_c1a004", "CLEANPRO", "2026-10-31", -9500),
  ],
  estimate: anEstimate(9500),
  raised_at: "2026-11-29T12:00:00-05:00",
};

/** `INS-R15`: a price change the household accepted on 30 November. */
const NETFLIX_PRICE: InsightFacts = {
  id: "3a8e5b27-1c4f-4d69-8e02-2f9b6c3a1d54",
  rule: "PRICE_INCREASED",
  severity: "WARNING",
  severity_text: "Warning",
  confidence: "HIGH",
  confidence_measure: "11 occurrences at the old amount, moved 12.6 per cent",
  explanation:
    "NETFLIX rose from $15.99 to $18.00 a month, and the household accepted it on 30 November.",
  evidence: [aBill("b-netflix", "NETFLIX", -1800)],
  estimate: anEstimate(201),
  raised_at: "2026-11-05T06:05:00-05:00",
};

/** `INS-R20`: fees over 90 days, at the info severity the requirement names. */
const FEES: InsightFacts = {
  id: "7c4d9e05-3b21-4a8f-9d16-5e2c7b4a0f93",
  rule: "BANK_FEES",
  severity: "INFO",
  severity_text: "Info",
  confidence: "HIGH",
  confidence_measure: "three months of one fee, under $50.00 a month",
  explanation: "Fees & charges has cost $90.00 over 90 days — $30.00 a month in maintenance fees.",
  evidence: [
    aTransaction("tx_fee001", "MONTHLY MAINTENANCE FEE", "2026-09-19", -3000),
    aTransaction("tx_fee002", "MONTHLY MAINTENANCE FEE", "2026-10-19", -3000),
    aTransaction("tx_fee003", "MONTHLY MAINTENANCE FEE", "2026-11-18", -3000),
  ],
  estimate: anEstimate(3000),
  raised_at: "2026-12-16T06:05:00-05:00",
};

/** `INS-R13`: the finding only a member who may read the account behind it is told of. */
const THERAPY: InsightFacts = {
  id: "e2b7c940-6f31-4d58-a0c9-8b4e1f7d2a36",
  rule: "PRICE_INCREASED",
  severity: "WARNING",
  severity_text: "Warning",
  confidence: "HIGH",
  confidence_measure: "9 occurrences at the old amount, moved 5.9 per cent",
  explanation: "THERAPY rose from $170.00 to $180.00 a month, and the household accepted it on 30 November.",
  evidence: [aBill("b-therapy", "THERAPY", -18000)],
  estimate: anEstimate(1000),
  raised_at: "2026-12-16T06:05:00-05:00",
};

/** The six findings Sam is told of, in `INS-R27`'s order: alerts first, newest raised first within. */
const THE_SIX: InsightFacts[] = [
  ABOVE_USUAL,
  BROADBAND,
  DUPLICATE,
  CLEANPRO,
  NETFLIX_PRICE,
  FEES,
];

/** The same six plus `INS-R13`'s private-account finding, in the same order. */
const THE_SEVEN: InsightFacts[] = [
  ABOVE_USUAL,
  BROADBAND,
  THERAPY,
  DUPLICATE,
  CLEANPRO,
  NETFLIX_PRICE,
  FEES,
];

/** `INS-R22`: what a member's own act made of one finding, which is what a read hands back with it. */
type AnAct = Partial<Pick<SeenInsightFacts, "state" | "reason" | "set_at" | "snoozed_until">>;

/** One finding as this member sees it, with the sync behind its data (`INS-R30`). */
function seen(finding: InsightFacts, act: AnAct = {}): SeenInsightFacts {
  return {
    insight: finding,
    state: "OPEN",
    reason: null,
    set_at: null,
    snoozed_until: null,
    last_successful_sync_at: SYNCED,
    ...act,
  };
}

/** The rows a read answers with, each in the state this member's own acts left it in. */
function theRows(acts: Map<string, AnAct>, findings: InsightFacts[] = THE_SIX): SeenInsightFacts[] {
  return findings.map((one) => seen(one, acts.get(one.id) ?? {}));
}

/** `INS-R26` to `INS-R29`: one read of the list, over the rows a chip and a rule narrowed it to. */
export function anAnswerFrom(
  every: SeenInsightFacts[],
  rows: SeenInsightFacts[],
  over: Partial<TheListFacts> = {},
): TheListFacts {
  const countOf = (state: string): number => every.filter((one) => one.state === state).length;
  return {
    insights: rows,
    limit: 25,
    offset: 0,
    total: rows.length,
    has_more: false,
    open_total: countOf("OPEN"),
    hidden: [
      { state: "DISMISSED", count: countOf("DISMISSED") },
      { state: "SNOOZED", count: countOf("SNOOZED") },
    ],
    // `INS-R29`: only the monthly estimates are summed, which is why a one-off adds nothing here.
    savings: anEstimate(
      rows.reduce(
        (sum, one) =>
          one.insight.estimate !== null && one.insight.estimate.period === "MONTH"
            ? sum + one.insight.estimate.amount_minor
            : sum,
        0,
      ),
    ),
    per_rule: RULES.map((rule) => ({
      rule,
      raised: every.filter((one) => one.insight.rule === rule && one.state === "OPEN").length,
      withheld: every.filter((one) => one.insight.rule === rule && one.state !== "OPEN").length,
    })),
    ...over,
  };
}

/** Sam's own list with the `Open` chip on it: the four findings no act of his has hidden. */
export function aList(over: Partial<TheListFacts> = {}): TheListFacts {
  const every = theRows(new Map());
  return anAnswerFrom(
    every,
    every.filter((one) => one.state === "OPEN"),
    over,
  );
}

/** `dismissed.html`'s two views: the rows one member has hidden, drawn in full (decision 9). */
export function theHiddenList(state: "DISMISSED" | "SNOOZED"): TheListFacts {
  const acts = new Map<string, AnAct>([
    [BROADBAND.id, SAM_DISMISSED_BROADBAND],
    [CLEANPRO.id, SAM_SNOOZED_CLEANPRO],
  ]);
  const every = theRows(acts);
  return anAnswerFrom(
    every,
    every.filter((one) => one.state === state),
  );
}

/** `INS-R13`: the same household read by the member who may also read the private account. */
export function thePrivateList(): TheListFacts {
  const every = theRows(new Map(), THE_SEVEN);
  return anAnswerFrom(every, every);
}

/** The folder's first finding, which `insight.html` and `evidence.html` take apart. */
export const theShoppingFinding: SeenInsightFacts = seen(ABOVE_USUAL);

/** The second shape of evidence there is: two bills and no months, which those pages also hold. */
export const theDuplicateFinding: SeenInsightFacts = seen(DUPLICATE);

/** Sam's answer to BROADBAND, which is what the dismissed view reads back (`INS-R22`). */
const SAM_DISMISSED_BROADBAND: AnAct = {
  state: "DISMISSED",
  reason: "I have asked Fibre Net for the refund",
  set_at: "2026-12-05T09:12:00-05:00",
};

/** Sam's answer to CLEANPRO, which is the folder's snooze (`INS-R24`). */
const SAM_SNOOZED_CLEANPRO: AnAct = {
  state: "SNOOZED",
  reason: "I will look at this after the holidays",
  set_at: "2026-12-02T20:41:00-05:00",
  snoozed_until: "2027-01-01T20:41:00-05:00",
};

/** `IDN-R48`, `SPD-R06`: who the page is signed in as, and the zone its instants are read in. */
export function samSees(): Record<string, unknown> {
  return {
    household: {
      id: "h-1",
      name: "The Riveras",
      currency: "USD",
      time_zone: THE_ZONE,
      sync_hour: 6,
      created_at: "2026-11-03T12:00:00+00:00",
    },
    member: {
      id: "m-1",
      login_name: "sam",
      display_name: "Sam Rivera",
      role: "OWNER",
      status: "ACTIVE",
      created_at: "2026-11-03T12:00:00+00:00",
    },
    time_zone: THE_ZONE,
  };
}

/** The last day of a snooze that starts today, which is what a snooze's own window means (`INS-R24`). */
function snoozedUntil(days: number): string {
  const from = new Date("2026-12-16T08:00:00-05:00");
  from.setTime(from.getTime() + days * 86_400_000);
  return from.toISOString();
}

/**
 * This area's five routes, answered from the household above, with the acts applied as they land.
 *
 * `stubApi` answers by the exact path a screen asked for, so a route that carries one finding — the
 * read, and the two acts under it — is registered once per finding rather than as a pattern. The
 * lookups a chip and a rule make are answered by narrowing the rows, which is what the list does
 * (`INS-R27`, `INS-R28`), so a test that presses a chip reads what the server would answer.
 */
export function theApi(over: Record<string, Reply> = {}): Record<string, Reply> {
  const acts = new Map<string, AnAct>([
    [BROADBAND.id, SAM_DISMISSED_BROADBAND],
    [CLEANPRO.id, SAM_SNOOZED_CLEANPRO],
  ]);
  const every = (): SeenInsightFacts[] => theRows(acts);
  const narrowed = (call: ApiCall): SeenInsightFacts[] => {
    const state = call.query.get("state");
    const rule = call.query.get("rule");
    return every().filter(
      (one) => (state === null || one.state === state) && (rule === null || one.insight.rule === rule),
    );
  };
  const theListAnswer = (call: ApiCall): Answer => ({
    body: anAnswerFrom(every(), narrowed(call)),
  });
  const theRow = (id: string): Answer => {
    const held = every().find((one) => one.insight.id === id);
    return held === undefined
      ? { status: 404, body: { error: { code: "not_found", message: "no such insight" } } }
      : { body: held };
  };
  const reasonOf = (call: ApiCall): string | null => {
    const body = call.body as { reason?: unknown } | undefined;
    return typeof body?.reason === "string" && body.reason !== "" ? body.reason : null;
  };
  const daysOf = (call: ApiCall): number => {
    const body = call.body as { days?: unknown } | undefined;
    return typeof body?.days === "number" ? body.days : 30;
  };
  const routes: Record<string, Reply> = {
    "GET /me": { body: samSees() },
    "GET /insights": theListAnswer,
    "POST /insights/run": { status: 204 },
  };
  for (const finding of THE_SEVEN) {
    routes[`GET /insights/${finding.id}`] = () => theRow(finding.id);
    routes[`POST /insights/${finding.id}/dismiss`] = (call: ApiCall): Answer => {
      acts.set(finding.id, {
        state: "DISMISSED",
        reason: reasonOf(call),
        set_at: "2026-12-16T08:00:00-05:00",
        snoozed_until: null,
      });
      return theRow(finding.id);
    };
    routes[`POST /insights/${finding.id}/snooze`] = (call: ApiCall): Answer => {
      acts.set(finding.id, {
        state: "SNOOZED",
        reason: reasonOf(call),
        set_at: "2026-12-16T08:00:00-05:00",
        snoozed_until: snoozedUntil(daysOf(call)),
      });
      return theRow(finding.id);
    };
  }
  return { ...routes, ...over };
}
