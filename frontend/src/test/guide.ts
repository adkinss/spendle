/**
 * The guide's answers, arranged the way the API really answers them (`GST-R17`).
 *
 * The household is the approved folder's own (`docs/mocks/phase-14-getting-started/`): a connection,
 * two accounts the bank reported, 214 pairs waiting to be linked, 1,240 transactions waiting inside
 * the household window and 6,012 in all. Read at a clock of 8 December 2026 in
 * `America/New_York`, the window's first day is 1 September 2026, so steps 1 to 3 are done, step 4
 * is Optional, and steps 5 to 9 are to do — which is the drawing's own *3 of 8 done*.
 *
 * Nothing here is invented to make a screen look right: every field is one a route really answers
 * with, so a fixture that lost a field would fail to compile rather than quietly draw a blank.
 */
import type { AccountFacts, TransactionsPageFacts } from "../lib/api/accounts";
import type { BillsFacts, CandidatesFacts } from "../lib/api/bills";
import type { RuleFacts } from "../lib/api/categories";
import type { ConnectionFacts, ReportedAccountsFacts } from "../lib/api/connections";
import type { ViewerFacts } from "../lib/api/identity";
import type { Reply } from "./apiFake";

/** The clock the guide is read at, and the window's first day that clock gives (`SPD-R06`). */
export const READ_AT = "2026-12-08T14:00:00-05:00";
export const THE_WINDOW_START = "2026-09-01";

const HOUSEHOLD = {
  id: "h-1",
  name: "The Riveras",
  currency: "USD",
  time_zone: "America/New_York",
  sync_hour: 3,
  backup_hour: 2,
  detailed_logging: false,
  created_at: "2026-01-01T00:00:00+00:00",
};

function aViewer(role: ViewerFacts["member"]["role"]): ViewerFacts {
  return {
    household: HOUSEHOLD,
    member: {
      id: "sam",
      login_name: "sam",
      display_name: "Sam Rivera",
      role,
      status: "ACTIVE",
      created_at: "2026-01-01T00:00:00+00:00",
    },
    time_zone: "America/New_York",
  };
}

export const THE_OWNER = aViewer("OWNER");
export const A_MEMBER = aViewer("MEMBER");
export const A_VIEWER = aViewer("VIEWER");

/** `ACC-R01`, `ACC-R16`: the two accounts the connection reported, both tracked. */
const THE_ACCOUNT_LIST = [
  {
    id: "checking",
    name: "Everyday Checking",
    reported_name: null,
    type: "CHECKING",
    institution_name: "SimpleFIN",
    owner_member_id: "sam",
    visibility: "SHARED",
    status: "ACTIVE",
    linked: true,
    opening_balance_minor: 0,
    created_at: "2026-06-01T00:00:00+00:00",
    balance: {
      minor_units: 421_560,
      currency: "USD",
      taken_at: "2026-12-08T11:00:00+00:00",
      as_of: null,
      last_synced_at: "2026-12-08T11:00:00+00:00",
    },
  },
  {
    id: "card",
    name: "Rewards Card",
    reported_name: null,
    type: "CREDIT_CARD",
    institution_name: "SimpleFIN",
    owner_member_id: "sam",
    visibility: "SHARED",
    status: "ACTIVE",
    linked: true,
    opening_balance_minor: 0,
    created_at: "2026-06-01T00:00:00+00:00",
    balance: {
      minor_units: -125_000,
      currency: "USD",
      taken_at: "2026-12-08T11:00:00+00:00",
      as_of: null,
      last_synced_at: "2026-12-08T11:00:00+00:00",
    },
  },
] satisfies AccountFacts[];

export const THE_ACCOUNTS = { accounts: THE_ACCOUNT_LIST };

/** `SYN-R07`, `SYN-R21`, `SYN-R53`, `SYN-R58`: one active connection, synced the morning the guide is read. */
export const THE_CONNECTIONS = {
  connections: [
    {
      id: "conn-1",
      name: "SimpleFIN Bridge",
      service: "SIMPLEFIN",
      // `SYN-R58`: every SimpleFIN connection reads by sync, and so does every connection the household
      // held before the way was recorded.
      way: "SYNC",
      state: "ACTIVE",
      state_text: "Syncing every morning.",
      created_by_member_id: "sam",
      created_at: "2026-06-01T00:00:00+00:00",
      last_successful_sync_at: "2026-12-08T11:00:00+00:00",
      last_attempt_at: "2026-12-08T11:00:00+00:00",
      last_attempt_outcome: "SUCCEEDED",
    },
  ] satisfies ConnectionFacts[],
};

/**
 * `PPL-R23`, `GST-R01`: a household whose only connection reads PayPal files, and has imported one.
 *
 * A connection by file has no sync, so a successful import *is* its last successful sync — which is
 * what `GST-R01`'s step 3 is done by for it (the amendment of 2026-12-13,
 * `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`). It keeps the id `conn-1`, so
 * the reads this file already answers for that connection are the ones its own page reads.
 */
export const THE_FILE_CONNECTION = {
  connections: [
    {
      id: "conn-1",
      name: "Alex's PayPal",
      service: "PAYPAL",
      // `SYN-R58`: this one reads the activity file the member downloads.
      way: "FILE",
      state: "ACTIVE",
      // What the server writes for a PayPal connection in this state (`PPL-R19`).
      state_text: "Everything is working. Spendle checks PayPal once a day.",
      created_by_member_id: "sam",
      created_at: "2026-11-03T12:00:00+00:00",
      last_successful_sync_at: "2026-11-27T21:40:00+00:00",
      last_attempt_at: "2026-11-27T21:40:00+00:00",
      last_attempt_outcome: "SUCCEEDED",
    },
  ],
} satisfies { connections: ConnectionFacts[] };

/** `SYN-R14`, `SYN-R15`: both reported accounts have been decided, and both are tracked. */
export const THE_REPORTED: ReportedAccountsFacts = {
  connection_id: "conn-1",
  reported_by: "SimpleFIN Bridge",
  last_reported_at: "2026-12-08T11:00:00+00:00",
  counts: { reported: 2, mapped: 2, ignored: 0, not_tracked: 0, duplicates: 0 },
  accounts: THE_ACCOUNT_LIST.map((one) => ({
    id: `reported-${one.id}`,
    source_account_id: `source-${one.id}`,
    conn_id: "conn-1",
    name: one.name,
    currency: "USD",
    state: "MAPPED",
    spendle_account_id: one.id,
    reported_at: "2026-12-08T11:00:00+00:00",
    no_longer_reported: false,
    duplicate_of_connection_id: null,
    // `PLD-R12`, `SYN-R19`, `SYN-R62`: a SimpleFIN account carries none of Plaid's facts, no twin
    // and no switch-over date.
    institution: null,
    mask: null,
    kind: null,
    subtype: null,
    not_mappable_because: null,
    twin: null,
    switch_over_date: null,
    switched_from_connection_id: null,
  })),
  existing_accounts: [],
};

function aPage(rows: number, pages: number) {
  return { number: 1, per_page: 20, rows, pages };
}

/** `ACC-R57`: 214 pairs waiting, which is the drawing's own figure. */
export const THE_PAIRS = {
  suggestions: [],
  page: aPage(0, 0),
  total_count: 214,
};

/** `ACC-R57`: no suggested transfer left, which is one half of `GST-S14`'s household. */
export const NO_PAIRS = { suggestions: [], page: aPage(0, 0), total_count: 0 };

/**
 * `ACC-R76`, `ACC-R77`: 3 purchases paid through a wallet waiting, which is the other half.
 *
 * Only the total is read here: the guide asks how many pairs are left to answer (`GST-R01` step 5),
 * and no table of them is drawn on its page. The rows are the review page's own read.
 */
export const THREE_PURCHASES = { suggestions: [], page: aPage(0, 0), total_count: 3 };

/** `ACC-R77`: no purchase left to answer, which is `GST-S14` once the three have been answered. */
export const NO_PURCHASES = { suggestions: [], page: aPage(0, 0), total_count: 0 };

/** `CAT-R26`, `CAT-R39`: 1,240 waiting inside the window, 6,012 in all. */
export const THE_QUEUE = {
  transactions: [],
  page: aPage(0, 0),
  total_count: 1_240,
  count: 6_012,
};

/** `ACC-R35`: no transaction older than the window, so step 4 has nothing to bring in. */
export const NOTHING_OLDER: TransactionsPageFacts = {
  transactions: [],
  page: aPage(0, 0),
  total_count: 0,
  month: null,
};

export const NO_BILLS: BillsFacts = { bills: [] };
export const NO_CANDIDATES: CandidatesFacts = { candidates: [] };
export const NO_RULES: { rules: RuleFacts[] } = { rules: [] };

/** `BIL-R10`: one confirmed bill, which is what step 8 needs beside no waiting candidate. */
export const ONE_BILL: BillsFacts = {
  bills: [
    {
      bill: {
        id: "b-1",
        description: "Netflix",
        kind: "SUBSCRIPTION",
        expected_amount_minor: -1_549,
        cadence: "MONTHLY",
        next_due_date: "2026-12-22",
        account_id: "card",
        category_id: null,
        match_text: "NETFLIX",
        amount_tolerance_percent: 5,
        state: "CONFIRMED",
        candidate_id: null,
        created_at: "2026-11-01T00:00:00+00:00",
      },
      next: null,
    },
  ],
};

/** `CAT-R12`: one rule, in the state step 9 asks for. */
export const AN_ACTIVE_RULE: { rules: RuleFacts[] } = {
  rules: [
    {
      id: "r-1",
      category_id: "groceries",
      priority: 10,
      state: "ACTIVE",
      created_at: "2026-12-01T00:00:00+00:00",
      description_test: "CONTAINS",
      description_value: "WHOLE FOODS",
      payee_test: null,
      payee_value: null,
      amount_min_minor: null,
      amount_max_minor: null,
      account_id: null,
    },
  ],
};

/**
 * Every route the guide reads, with whatever a test wants to change about one of them.
 *
 * The paths are the application's own (`GST-R17`): the guide adds no route, so a route a test did not
 * name here is a route the guide should not have called at all — `stubApi` refuses it with the API's
 * own not-found, which is what `GST-S12` reads.
 */
export function theGuideApi(
  viewer: ViewerFacts = THE_OWNER,
  overrides: Record<string, Reply> = {},
): Record<string, Reply> {
  return {
    "GET /me": { body: viewer },
    "GET /accounts": { body: THE_ACCOUNTS },
    "GET /connections": { body: THE_CONNECTIONS },
    "GET /connections/conn-1/reported-accounts": { body: THE_REPORTED },
    "GET /transfers/suggestions": { body: THE_PAIRS },
    // `ACC-R77`: the other kind of pair, which step 5 counts too (`GST-R01` as restated).
    "GET /paid-through/suggestions": { body: NO_PURCHASES },
    "GET /review-queue": { body: THE_QUEUE },
    "GET /transactions": { body: NOTHING_OLDER },
    "GET /bills": { body: NO_BILLS },
    "GET /bill-candidates": { body: NO_CANDIDATES },
    "GET /category-rules": { body: NO_RULES },
    ...overrides,
  };
}

/** The same household once every step is done, which is `GST-S07`'s situation. */
export function theFinishedHousehold(): Record<string, Reply> {
  return {
    "GET /transfers/suggestions": { body: { suggestions: [], page: aPage(0, 0), total_count: 0 } },
    // Both kinds of pair are answered, which is what step 5 asks for (`GST-R01` as restated).
    "GET /paid-through/suggestions": { body: NO_PURCHASES },
    "GET /review-queue": { body: { transactions: [], page: aPage(0, 0), total_count: 0, count: 0 } },
    // One row older than the window, which is what makes step 4 done rather than Optional.
    "GET /transactions": {
      body: {
        transactions: [],
        page: aPage(1, 1),
        total_count: 1,
        month: null,
      } satisfies TransactionsPageFacts,
    },
    "GET /bills": { body: ONE_BILL },
    "GET /category-rules": { body: AN_ACTIVE_RULE },
  };
}

