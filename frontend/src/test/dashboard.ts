/**
 * The dashboard's answers, arranged the way the API really answers them.
 *
 * The household is the approved folder's own (`docs/mocks/phase-08-dashboard/`): read at a clock of
 * Sunday 15 November 2026, 15:00 in `America/New_York`, with a successful sync twenty hours earlier, a
 * checking account and a salary that falls on the 25th — so the month's income is nothing yet, its
 * spending is actual plus committed plus projected, and the pay period in progress dips under nought
 * before the pay lands (`DSH-S14`, `DSH-S15`, `DSH-S16`).
 *
 * Nothing here is invented to make a screen look right: every field is one a panel's route really
 * answers with (`spendle/dashboard/api/facts.py`), and a fixture that lost a field would fail to
 * compile rather than quietly draw a blank.
 */
import type { AccountFacts } from "../lib/api/accounts";
import type { MonthControlFacts, PanelFacts, PanelName } from "../lib/api/dashboard";
import type { ViewerFacts } from "../lib/api/identity";

export const NOVEMBER = "2026-11";
export const READ_AT = "2026-11-15T20:00:00+00:00";

/** `DSH-R02`: the current month and the twelve before it, oldest first. */
export const THE_CONTROL: MonthControlFacts = {
  selected: NOVEMBER,
  current: NOVEMBER,
  offered: [
    "2025-11",
    "2025-12",
    "2026-01",
    "2026-02",
    "2026-03",
    "2026-04",
    "2026-05",
    "2026-06",
    "2026-07",
    "2026-08",
    "2026-09",
    "2026-10",
    NOVEMBER,
  ],
};

export const THE_ACCOUNTS = {
  accounts: [
    {
      id: "checking",
      name: "Everyday Checking",
      reported_name: null,
      type: "CHECKING",
      institution_name: null,
      owner_member_id: "sam",
      visibility: "SHARED",
      status: "ACTIVE",
      linked: true,
      opening_balance_minor: 0,
      created_at: "2026-01-01T00:00:00+00:00",
      balance: null,
    },
  ] satisfies AccountFacts[],
};

export const THE_VIEWER: ViewerFacts = {
  household: {
    id: "household",
    name: "The Riveras",
    currency: "USD",
    time_zone: "America/New_York",
    sync_hour: 3,
    // `OPS-R32`: a household has two hours and the logging switch, so a fixture that answers `/me`
    // or `/household` carries all three (`tests/support/api.py` names the same five).
    backup_hour: 2,
    detailed_logging: false,
    created_at: "2026-01-01T00:00:00+00:00",
  },
  member: {
    id: "sam",
    login_name: "sam",
    display_name: "Sam Rivera",
    role: "OWNER",
    status: "ACTIVE",
    created_at: "2026-01-01T00:00:00+00:00",
  },
  time_zone: "America/New_York",
};

/** `DSH-R03`: the sync the screens name, twenty hours before the read. */
const FRESHNESS = {
  last_successful_sync_at: "2026-11-14T19:00:00-05:00",
  read_at: READ_AT,
  age_seconds: 72_000,
  has_never_succeeded: false,
  states_that_cannot_refresh: [],
};

/** The parts every panel's wrapper carries, so a panel below names only what its own row is about. */
function aWrapper(name: PanelName, figures: PanelFacts["figures"], rest: Partial<PanelFacts> = {}) {
  return {
    panel: name,
    month: null,
    kind: null,
    sources: [],
    figures,
    freshness: FRESHNESS,
    stale: null,
    partial: [],
    comparison: null,
    stopped_reporting: [],
    over_usual: [],
    ...rest,
  } satisfies PanelFacts;
}

/** `DSH-R16`: the six months of actual spending the approved chart draws behind November. */
const THE_HISTORY = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"];
const THE_HISTORY_SPENDING = [-284_000, -261_500, -298_000, -324_000, -276_000, -318_000];

/** `DSH-R20`: the month taken apart, largest first, with uncategorized keeping its own row. */
const THE_CATEGORY_ROWS = [
  { category_id: "groceries", name: "Groceries", amount_minor: -28_614 },
  { category_id: "dining", name: "Dining", amount_minor: -14_890 },
  { category_id: "shopping", name: "Shopping", amount_minor: -11_243 },
  { category_id: "transport", name: "Transport", amount_minor: -9_600 },
  { category_id: "utilities", name: "Utilities", amount_minor: -7_400 },
  { category_id: "fees", name: "Fees & charges", amount_minor: -1_500 },
];

/** `BIL-R33`, `DSH-R19`: five dates inside the next thirty days, one of them due soon. */
const THE_BILLS = [
  ["broadband", "Broadband", -6_450, "2026-11-19", "DUE_SOON", "Due soon"],
  ["netflix", "Netflix", -1_800, "2026-11-22", "UPCOMING", "Upcoming"],
  ["car", "Car insurance", -14_200, "2026-11-28", "UPCOMING", "Upcoming"],
  ["rent", "Rent", -165_000, "2026-12-01", "UPCOMING", "Upcoming"],
  ["gym", "Gym", -4_500, "2026-12-05", "UPCOMING", "Upcoming"],
].map(([id, description, amount, due, state, text]) => ({
  bill_id: String(id),
  description: String(description),
  occurrence_id: `${String(id)}-${String(due)}`,
  due_date: String(due),
  amount_minor: Number(amount),
  state: String(state),
  state_text: String(text),
  account_id: "checking",
}));

/** `FCT-R34`: a fortnight of days that dip under nought before the pay lands on the 25th. */
const THE_DAYS = [
  ["2026-11-15", 40_230],
  ["2026-11-18", 38_900],
  ["2026-11-20", 34_000],
  ["2026-11-22", 32_000],
  ["2026-11-24", -6_420],
  ["2026-11-25", 273_580],
  ["2026-11-27", 268_000],
].map(([on, balance]) => ({ on: String(on), balance_minor: Number(balance) }));

/** The household of the approved folder, as its seven panel routes answer for it. */
export function theSevenPanels(): Record<PanelName, PanelFacts> {
  const months = ["2026-11", "2026-12", "2027-01", "2027-02"];
  const spending = [-393_296, -409_049, -422_449, -415_049];
  return {
    income: aWrapper(
      "income",
      {
        month: NOVEMBER,
        counted: 12,
        spending_minor: -81_247,
        income_minor: 0,
        net_minor: -81_247,
        // `CAT-R33`, `DSH-R13`: the approved folder's +$310.00 that came in with no category.
        uncategorized_income_minor: 31_000,
      },
      {
        month: NOVEMBER,
        kind: "ACTUAL",
        sources: ["/api/categories/totals"],
        comparison: {
          month: "2026-10",
          income_minor: 420_000,
          change_minor: -420_000,
          in_tenths_of_a_percent: -1_000,
        },
      },
    ),
    spend: aWrapper(
      "spend",
      {
        month: NOVEMBER,
        income_actual_minor: null,
        income_projected_minor: 280_000,
        spending_actual_minor: -81_247,
        spending_committed_minor: -196_849,
        spending_projected_minor: -115_200,
        has_enough_history_to_project_from: true,
      },
      { month: NOVEMBER, kind: "ACTUAL_COMMITTED_PROJECTED", sources: ["/api/forecast"] },
    ),
    cashflow: aWrapper(
      "cashflow",
      {
        has_a_pay_schedule: true,
        period_first_day: "2026-10-25",
        period_last_day: "2026-11-24",
        next_pay_day: "2026-11-25",
        low_point_on: "2026-11-24",
        low_point_minor: -6_420,
        is_shortfall: true,
        account_id: "checking",
        account_name: "Everyday Checking",
        balance_it_starts_from_minor: 40_230,
        has_enough_history_to_project_from: true,
        bills_without_an_account: 0,
      },
      { kind: "PROJECTION", sources: ["/api/forecast"] },
    ),
    balance: aWrapper(
      "balance",
      {
        account_id: "checking",
        account_name: "Everyday Checking",
        starts_on: "2026-11-15",
        ends_on: "2026-11-27",
        days: THE_DAYS,
        has_no_balance: false,
        has_a_pay_schedule: true,
        has_enough_history_to_project_from: true,
      },
      { sources: ["/api/forecast"] },
    ),
    chart: aWrapper(
      "chart",
      {
        month: NOVEMBER,
        history: THE_HISTORY.map((month, index) => ({
          month,
          counted: 30,
          spending_minor: THE_HISTORY_SPENDING[index] ?? 0,
          income_minor: 420_000,
          net_minor: 420_000 + (THE_HISTORY_SPENDING[index] ?? 0),
          uncategorized_income_minor: 0,
        })),
        forecast: months.map((month, index) => ({
          month,
          income_actual_minor: index === 0 ? null : 280_000,
          income_projected_minor: 280_000,
          spending_actual_minor: index === 0 ? -81_247 : null,
          spending_committed_minor: -196_849,
          spending_projected_minor: (spending[index] ?? 0) + 278_096,
          has_enough_history_to_project_from: true,
        })),
      },
      { month: NOVEMBER, sources: ["/api/categories/totals", "/api/forecast"] },
    ),
    bills: aWrapper(
      "bills",
      { bills: THE_BILLS },
      { sources: ["/api/bills/upcoming"] },
    ),
    categories: aWrapper(
      "categories",
      {
        month: NOVEMBER,
        counted: 7,
        spending: THE_CATEGORY_ROWS,
        income: [],
        uncategorized_minor: -8_000,
      },
      {
        month: NOVEMBER,
        sources: ["/api/categories/totals", "/api/insights"],
        over_usual: [
          {
            category_id: "shopping",
            usual_minor: -30_000,
            excess_minor: 10_000,
            in_whole_percent: 33,
          },
        ],
      },
    ),
  };
}

/** `DSH-R03`, `DSH-S04`: a household nothing has ever sync succeeded for. */
const NEVER_SYNCED = {
  last_successful_sync_at: null,
  read_at: READ_AT,
  age_seconds: null,
  has_never_succeeded: true,
  states_that_cannot_refresh: [],
};

/** `DSH-S22`: a household with no account and no transaction, and the seven answers it gets. */
export function theEmptyHousehold(): Record<PanelName, PanelFacts> {
  const months = ["2026-11", "2026-12", "2027-01", "2027-02"];
  const nothing = {
    income_actual_minor: null,
    income_projected_minor: 0,
    spending_actual_minor: 0,
    spending_committed_minor: 0,
    spending_projected_minor: 0,
    has_enough_history_to_project_from: false,
  };
  return {
    income: aWrapper(
      "income",
      {
        month: NOVEMBER,
        counted: 0,
        spending_minor: 0,
        income_minor: 0,
        net_minor: 0,
        uncategorized_income_minor: 0,
      },
      { month: NOVEMBER, kind: "ACTUAL", stale: "NEVER_SYNCED", freshness: NEVER_SYNCED },
    ),
    spend: aWrapper(
      "spend",
      { month: NOVEMBER, ...nothing },
      {
        month: NOVEMBER,
        kind: "ACTUAL_COMMITTED_PROJECTED",
        stale: "NEVER_SYNCED",
        partial: ["TOO_LITTLE_HISTORY"],
        freshness: NEVER_SYNCED,
      },
    ),
    cashflow: aWrapper(
      "cashflow",
      {
        has_a_pay_schedule: false,
        period_first_day: null,
        period_last_day: null,
        next_pay_day: null,
        low_point_on: null,
        low_point_minor: null,
        is_shortfall: false,
        account_id: null,
        account_name: null,
        balance_it_starts_from_minor: null,
        has_enough_history_to_project_from: false,
        bills_without_an_account: 0,
      },
      {
        kind: "PROJECTION",
        stale: "NEVER_SYNCED",
        partial: ["TOO_LITTLE_HISTORY"],
        freshness: NEVER_SYNCED,
      },
    ),
    balance: aWrapper(
      "balance",
      {
        account_id: null,
        account_name: null,
        starts_on: null,
        ends_on: null,
        days: [],
        has_no_balance: true,
        has_a_pay_schedule: false,
        has_enough_history_to_project_from: false,
      },
      { stale: "NEVER_SYNCED", freshness: NEVER_SYNCED },
    ),
    chart: aWrapper(
      "chart",
      {
        month: NOVEMBER,
        history: THE_HISTORY.map((month) => ({
          month,
          counted: 0,
          spending_minor: 0,
          income_minor: 0,
          net_minor: 0,
          uncategorized_income_minor: 0,
        })),
        forecast: months.map((month) => ({ month, ...nothing })),
      },
      {
        month: NOVEMBER,
        stale: "NEVER_SYNCED",
        partial: ["TOO_LITTLE_HISTORY"],
        freshness: NEVER_SYNCED,
      },
    ),
    bills: aWrapper("bills", { bills: [] }, {}),
    categories: aWrapper(
      "categories",
      { month: NOVEMBER, counted: 0, spending: [], income: [], uncategorized_minor: 0 },
      { month: NOVEMBER, stale: "NEVER_SYNCED", freshness: NEVER_SYNCED },
    ),
  };
}
