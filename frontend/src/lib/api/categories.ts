/**
 * The categories area's calls, one function per route of `004-categories.md`.
 *
 * Every screen of this phase reaches the API through this module and never through `fetch`, so the
 * shape of an answer is named once and a screen cannot invent a path. Reads carry nothing; every write
 * repeats the session's token in the header of `IDN-R41`.
 *
 * Five of these are decisions the backend half of slice 4.7 took, and each is a shape a screen must
 * not be free to choose. A month is a query word the *screen* states, because the caller that means
 * "this month" is the one that read the clock (`CAT-R34`). A delete's target is a query word, and a
 * delete that names no target sends no query word at all, because saying nothing is a refusal the
 * domain makes rather than a value it guesses (`CAT-R08`, `CAT-R09`). The report and the application
 * are one route with two answers, told apart by `confirm` (`CAT-R20`), and an application's undo is
 * addressed by the rule and the application together (`CAT-R21`). Setting a category from the queue
 * is the transactions area's own edit (`CAT-R25` with `ACC-R22`), which lives in `lib/api/accounts.ts`
 * as `setTransactionCategory`.
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";

export type CategoryKind = "INCOME" | "EXPENSE";
/** `CAT-R05`: the palette's own names, so a screen draws a colour with the token of the same name. */
export type CategoryColor =
  | "chart-1"
  | "chart-2"
  | "chart-3"
  | "chart-4"
  | "chart-5"
  | "chart-6"
  | "chart-7"
  | "chart-8";
export type RuleState = "ACTIVE" | "PAUSED";
export type RuleTest = "CONTAINS" | "EQUALS" | "STARTS_WITH";
/** `CAT-R22`, `TAG-R19`: the three reasons an application may not change a row it matched. */
export type SkipReason =
  | "A_MEMBER_SET_IT"
  | "IT_CARRIES_A_SPLIT"
  | "IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY";

export type CategoryFacts = {
  id: string;
  name: string;
  kind: CategoryKind;
  color: CategoryColor;
  created_at: string;
};

/** `CAT-R08`: what names a category, which is what a delete would move. */
export type CategoryUsageFacts = {
  transactions: number;
  split_parts: number;
  rules: number;
  bills: number;
};

/** One category and what it would take to delete it, which is one answer (`CAT-R08`). */
export type OneCategoryFacts = { category: CategoryFacts; usage: CategoryUsageFacts };

export type CategoryFigureFacts = {
  category_id: string;
  name: string;
  kind: CategoryKind;
  amount_minor: number;
};

/** `CAT-R29` to `CAT-R35`: one month's figures, and everything they are made of. */
export type MonthlyTotalsFacts = {
  month: string;
  time_zone: string;
  currency: string;
  counted: number;
  income_minor: number;
  spending_minor: number;
  categories: CategoryFigureFacts[];
  /** `CAT-R33`: money out and money in with no category, never netted, and every such row counted. */
  uncategorized: { amount_minor: number; income_minor: number; counted: number };
  accounts_without_rows: string[];
};

/** `CAT-R12`, `CAT-R13`: one rule, its four alternatives crossing flat, each one optional. */
export type RuleFacts = {
  id: string;
  category_id: string;
  priority: number;
  state: RuleState;
  created_at: string;
  description_test: RuleTest | null;
  description_value: string | null;
  payee_test: RuleTest | null;
  payee_value: string | null;
  amount_min_minor: number | null;
  amount_max_minor: number | null;
  account_id: string | null;
};

/** A rule as a member writes one: its category, its priority, its conditions — and never its state. */
export type RuleSubmission = {
  category_id: string;
  priority: number;
  description_test: RuleTest | null;
  description_value: string | null;
  payee_test: RuleTest | null;
  payee_value: string | null;
  amount_min_minor: number | null;
  amount_max_minor: number | null;
  account_id: string | null;
};

/** `CAT-R22`: one row an application matched and may not change, and the reason it may not. */
export type SkippedFacts = {
  transaction_id: string;
  reason: SkipReason;
  category_id: string | null;
};

/**
 * `CAT-R20` to `CAT-R23`: the report, which changes nothing, or the application it reported.
 *
 * `application_id` is the one fact that says which of the two an answer is, and it is what the undo
 * is addressed by (`CAT-R21`).
 */
export type RuleApplicationFacts = {
  rule_id: string;
  category_id: string;
  accounts_looked_at: number;
  changed: number;
  skipped: SkippedFacts[];
  skipped_a_member_set: number;
  skipped_a_split: number;
  /** `TAG-R19`: how many were left alone because they carry a tag tied to another category. */
  skipped_a_tag_of_another_category: number;
  already_carried: string[];
  application_id: string | null;
};

/** `CAT-R21`: the undo's answer — the application, and the rows that came back. */
export type UndoneApplicationFacts = {
  application_id: string;
  restored: number;
  transactions: string[];
};

/** `CAT-R24`: one transaction waiting for a category, as the queue draws it. */
export type WaitingTransactionFacts = {
  id: string;
  posted_date: string;
  description: string;
  account_id: string;
  account_name: string;
  amount_minor: number;
  origin: string;
};

/**
 * `CAT-R38`: where a page of the queue sits, and how many pages the narrowing takes.
 *
 * The same four numbers the transaction list and the suggestions answer with, stated here rather than
 * imported from the accounts module: two areas do not reach into one another's modules, and the API
 * states the same shape twice for the same reason (`QueuePageFacts` in `categories/api/facts.py`).
 */
export type QueuePageFacts = { number: number; per_page: number; rows: number; pages: number };

/**
 * `CAT-R24`, `CAT-R26`, `CAT-R38`: one page of the queue, two counts, and the page's own shape.
 *
 * `count` is `CAT-R26`'s and it is over the *whole* scope, so a screen's nav item and its first figure
 * read it; `total_count` is what the narrowing holds, which is what the pager counts in pages. The two
 * are different questions and a narrowing that matches nothing keeps its `count`.
 */
export type ReviewQueueFacts = {
  transactions: WaitingTransactionFacts[];
  page: QueuePageFacts;
  total_count: number;
  count: number;
};

/**
 * `CAT-R39`: the five narrowings the queue reads, and the page it is read in.
 *
 * No month and no category: the list has both for its own reasons (`ACC-R38`'s total, `ACC-R36`'s
 * category filter), and every row of the queue carries none. Every word is optional and spells out
 * that it may be absent, which is the shape `exactOptionalPropertyTypes` asks for — a read that names
 * no narrowing sends no query word at all rather than an empty one.
 */
export type QueueFilters = {
  page?: number | undefined;
  per_page?: number | undefined;
  text?: string | undefined;
  account_id?: string | undefined;
  origin?: string | undefined;
  date_from?: string | undefined;
  date_to?: string | undefined;
  amount_from?: string | undefined;
  amount_to?: string | undefined;
};

/** `CAT-R40`: the two acts one press may make, as the request's own words. */
export type QueueAction = "SET_CATEGORY" | "LEAVE_UNCATEGORIZED";

/** `CAT-R40`: one chosen row a press refused, with the refusal's own code and its sentence. */
export type RefusedRowFacts = { transaction_id: string; code: string; message: string };

/** `CAT-R40`: what one press came to, row by row. */
export type BulkQueueAnswerFacts = {
  action: QueueAction;
  answered: string[];
  refused: RefusedRowFacts[];
};

/**
 * `CAT-R38` with D40: the sizes the queue is read at, and the size a read that names none gets.
 *
 * The five are the transaction list's own (`ACC-R35`), and the default is twenty everywhere since D40,
 * so a screen states a size only when a member chose one and the API's `PER_PAGE = 20` answers the rest.
 */
export const REVIEW_QUEUE_SIZES = [10, 20, 50, 100, 500] as const;
export const REVIEW_QUEUE_PER_PAGE = 20;

function write(method: string, body?: unknown): RequestInit {
  const headers = new Headers(csrfHeaders());
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return { method, headers, ...(body === undefined ? {} : { body: JSON.stringify(body) }) };
}

/**
 * Only the words that were asked for: the accounts module's own rule, stated here because a queue read
 * that sent `text=` with nothing after it would be asking for a text of nothing (`SPD-R27`).
 */
function query(asked: Record<string, string | number | undefined>): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(asked)) {
    if (value !== undefined && value !== "") {
      params.set(name, String(value));
    }
  }
  return params.size === 0 ? "" : `?${params.toString()}`;
}

/* The set and the acts on a category (`CAT-R01` to `CAT-R11`). A Viewer reads all of it and is
   refused every write by the API, which is where the role is decided (`CAT-R06`). */
export const readCategories = (): Promise<{ categories: CategoryFacts[] }> =>
  apiRequest("categories");

/** `CAT-R08`: the counts a delete panel says before the delete is pressed, with the category. */
export const readOneCategory = (categoryId: string): Promise<OneCategoryFacts> =>
  apiRequest(`categories/${categoryId}`);

export const createCategory = (submission: {
  name: string;
  kind: CategoryKind;
  color: CategoryColor;
}): Promise<{ category: CategoryFacts }> => apiRequest("categories", write("POST", submission));

export const renameCategory = (
  categoryId: string,
  name: string,
): Promise<{ category: CategoryFacts }> =>
  apiRequest(`categories/${categoryId}/rename`, write("POST", { name }));

export const recolorCategory = (
  categoryId: string,
  color: CategoryColor,
): Promise<{ category: CategoryFacts }> =>
  apiRequest(`categories/${categoryId}/recolor`, write("POST", { color }));

/**
 * `CAT-R08`, `CAT-R09`: the rows move to the target named, or to nowhere at all.
 *
 * `uncategorized` is the word the API reads for nowhere, and `null` is a request that states no
 * target — which is `CAT-R09`'s refusal rather than a value the screen may guess at. So the query
 * word is written by hand here: `target=` with nothing after it would be an empty target, which is a
 * different request from one that names none.
 */
export const deleteCategory = (categoryId: string, target: string | null): Promise<void> =>
  apiRequest(
    `categories/${categoryId}${target === null ? "" : `?target=${encodeURIComponent(target)}`}`,
    write("DELETE"),
  );

/** `CAT-R34`: the month's category figures, which three readers share one computation of. */
export const readMonthlyTotals = (month: string): Promise<MonthlyTotalsFacts> =>
  apiRequest(`categories/totals?month=${encodeURIComponent(month)}`);

/* The rules and the acts on one (`CAT-R12` to `CAT-R19`). */
export const readRules = (): Promise<{ rules: RuleFacts[] }> => apiRequest("category-rules");

export const readOneRule = (ruleId: string): Promise<{ rule: RuleFacts }> =>
  apiRequest(`category-rules/${ruleId}`);

export const createRule = (submission: RuleSubmission): Promise<{ rule: RuleFacts }> =>
  apiRequest("category-rules", write("POST", submission));

/** `CAT-R19`'s "change": the rule as it is to stand, under the id it always had. */
export const editRule = (ruleId: string, submission: RuleSubmission): Promise<{ rule: RuleFacts }> =>
  apiRequest(`category-rules/${ruleId}`, write("PATCH", submission));

export const setRuleState = (ruleId: string, state: RuleState): Promise<{ rule: RuleFacts }> =>
  apiRequest(`category-rules/${ruleId}/state`, write("POST", { state }));

export const deleteRule = (ruleId: string): Promise<void> =>
  apiRequest(`category-rules/${ruleId}`, write("DELETE"));

/** `CAT-R18`: a rule from a transaction, whose description, payee and account fill it in. */
export const createRuleFromTransaction = (
  transactionId: string,
  categoryId: string,
  priority: number,
): Promise<{ rule: RuleFacts }> =>
  apiRequest(
    "category-rules/from-transaction",
    write("POST", { transaction_id: transactionId, category_id: categoryId, priority }),
  );

/* Applying a rule to what already exists (`CAT-R20` to `CAT-R23`). The same route twice: the report
   is `confirm: false` and the act is `confirm: true`, and nothing else tells the two apart. */
export const applyRule = (
  ruleId: string,
  confirm: boolean,
): Promise<{ application: RuleApplicationFacts }> =>
  apiRequest(`category-rules/${ruleId}/applications`, write("POST", { confirm }));

/** `CAT-R21`: the whole application undone as one act, answered with the rows it restored. */
export const undoApplication = (
  ruleId: string,
  applicationId: string,
): Promise<UndoneApplicationFacts> =>
  apiRequest(`category-rules/${ruleId}/applications/${applicationId}`, write("DELETE"));

/* The review queue (`CAT-R24` to `CAT-R28`, and since D39 `CAT-R38` to `CAT-R40`). The read takes no
   role, and the acts do: everything a Viewer may not do is refused by the API (`CAT-R28`). */
/**
 * `CAT-R39`: the queue's narrowings as the words the API reads them under.
 *
 * The date window is named `date_from` and `date_to` where the screen builds it from the address, and
 * the API reads those two as `from` and `to` (`spendle.categories.api.queue`: `Query(None,
 * alias="from")` and `alias="to"`). Until D52 the keys crossed as they were, so the API was handed a
 * word it does not read and answered the whole queue — a window a member chose narrowed nothing.
 */
function theWords(filters: QueueFilters): Record<string, string | number | undefined> {
  const { date_from, date_to, ...rest } = filters;
  return { ...rest, from: date_from, to: date_to };
}

export const readReviewQueue = (filters: QueueFilters): Promise<ReviewQueueFacts> =>
  apiRequest(`review-queue${query(theWords(filters))}`);

/**
 * `CAT-R40`: one press, answering several chosen rows — or the one row a row's own Save is.
 *
 * One request says what to do and to which rows, and the answer names the rows answered and the rows
 * refused with their own refusals, so a screen can mark the refused row and leave the rest standing.
 * A press that sets a category names it; a press that leaves rows uncategorized has nothing to name,
 * which is why the field is absent rather than null — the same shape `CAT-R27`'s single-row act has.
 */
export const answerQueueRows = (
  action: QueueAction,
  transactionIds: string[],
  categoryId?: string,
  tagIds?: string[],
): Promise<BulkQueueAnswerFacts> =>
  apiRequest(
    "review-queue/bulk",
    write("POST", {
      action,
      transaction_ids: transactionIds,
      ...(categoryId === undefined ? {} : { category_id: categoryId }),
      // `TAG-R23`: the tags the bar held when the press was made. A press that carries none sends no
      // field at all, so the request a screen makes for a category is the request it always was.
      ...(tagIds === undefined || tagIds.length === 0 ? {} : { tag_ids: tagIds }),
    }),
  );

/** `CAT-R27`: the row is left uncategorized on purpose, and no rule fills it in (`CAT-R36`). */
export const leaveUncategorized = (transactionId: string): Promise<void> =>
  apiRequest(`review-queue/${transactionId}/leave-uncategorized`, write("POST"));
