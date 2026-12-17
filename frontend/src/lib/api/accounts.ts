/**
 * The accounts area's calls, one function per route of `002-accounts-transactions.md`.
 *
 * Every accounts screen reaches the API through this module and never through `fetch`, so the shape
 * of an answer is named once and a screen cannot invent a path. Reads carry nothing; every write
 * repeats the session's token in the header of `IDN-R41`, which `csrfHeaders` takes from the cookie
 * the API hands out. A file — an import — is sent as `FormData`, because that is what a browser sends
 * and the API reads the file and the mapping from the parts of one body.
 *
 * Two things are worth naming here. The export is a *link* rather than a call
 * (`exportCsvHref`), because a download is the browser's to make and `ACC-R55` answers it with
 * `Content-Disposition: attachment`; and a transaction's amount crosses the wire as text
 * (`SPD-R01`: money is never a floating-point number), so a screen sends what the member typed and
 * the API parses it once, at the boundary.
 */
import type { ServiceCode } from "./connections";
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";

export type AccountType =
  | "CHECKING"
  | "SAVINGS"
  | "CREDIT_CARD"
  | "CASH"
  | "LOAN"
  | "WALLET"
  | "OTHER";
export type Visibility = "SHARED" | "PRIVATE";
export type AccountStatus = "ACTIVE" | "ARCHIVED";
export type Origin = "MANUAL" | "IMPORT" | "SYNC";
export type AccountField = "name" | "type" | "opening_balance" | "visibility";

export type BalanceFacts = {
  minor_units: number;
  currency: string;
  taken_at: string;
  as_of: string | null;
  last_synced_at: string | null;
};

export type AccountFacts = {
  id: string;
  name: string;
  /**
   * `ACC-R64`: the name the connection last reported for a linked account, and nothing for a manual
   * one — a fact beside `name` rather than a second name to act on.
   */
  reported_name: string | null;
  type: AccountType;
  institution_name: string | null;
  owner_member_id: string;
  visibility: Visibility;
  status: AccountStatus;
  linked: boolean;
  opening_balance_minor: number;
  created_at: string;
  balance: BalanceFacts | null;
};

export type TransactionFacts = {
  id: string;
  account_id: string;
  posted_date: string;
  amount_minor: number;
  description: string;
  payee: string | null;
  note: string | null;
  category_id: string | null;
  origin: Origin;
  source_id: string | null;
  fingerprint: string | null;
  excluded_from_reports: boolean;
  created_at: string;
  deleted_at: string | null;
  transfer_link_id: string | null;
  /**
   * `ACC-R78`: the paid-through link this row is an end of, and which end it is.
   *
   * The two facts travel together because neither alone is enough: `ACC-R74` leaves only the funding
   * out of every figure, so a screen that knew the link's id alone could not say which row it holds.
   * The name is the row's, beside `transfer_link_id`, and it is nothing on a row in no pair.
   */
  paid_through: PaidThroughEndFacts | null;
  import_file_name: string | null;
  imported_by_member_id: string | null;
};

/** `ACC-R78`: the link a row is an end of, and which of its two ends the row is. */
export type PaidThroughEndFacts = { link_id: string; is_funding: boolean };

export type PageFacts = { number: number; per_page: number; rows: number; pages: number };

export type MonthFiguresFacts = {
  month: string;
  time_zone: string;
  currency: string;
  counted: number;
  income_minor: number;
  spending_minor: number;
  net_minor: number;
};

export type TransactionsPageFacts = {
  transactions: TransactionFacts[];
  page: PageFacts;
  total_count: number;
  month: MonthFiguresFacts | null;
};

export type TransferFacts = {
  id: string;
  transaction_a_id: string;
  transaction_b_id: string;
  created_at: string;
};

export type TransferSuggestionFacts = {
  transaction_a: TransactionFacts;
  transaction_b: TransactionFacts;
};

/**
 * `ACC-R72`, `ACC-R79`: one paid-through link, and the read of it on its own.
 *
 * The link names its two ends for what they are rather than as a pair, because that is what the schema
 * holds and what a screen says: *Paid with Everyday Checking* of one and *Paid through PayPal* of the
 * other. `PaidThroughPairFacts` is the read of one link — the instant it was made and its two ends,
 * each with the facts a row's own read gives a transaction (`ACC-R18`).
 */
export type PaidThroughFacts = {
  id: string;
  purchase_transaction_id: string;
  funding_transaction_id: string;
  created_at: string;
};

export type PaidThroughPairFacts = {
  paid_through: PaidThroughFacts;
  purchase: TransactionFacts;
  funding: TransactionFacts;
};

/**
 * `ACC-R57`: one page of the suggestions, in `ACC-R35`'s shape — the pairs, the page and the total.
 *
 * `total_count` is every pair the viewer may be offered rather than the rows in hand, so the heading
 * and the pager can say how many there are without reading the rest of the pages.
 */
export type TransferSuggestionsPageFacts = {
  suggestions: TransferSuggestionFacts[];
  page: PageFacts;
  total_count: number;
};

/**
 * `ACC-R76`: one suggested pair of the second kind — the purchase in a wallet, and the row that paid.
 *
 * Both ends are sent whole, as a transfer suggestion's are, because the table that offers a suggestion
 * shows each end's account, amount and date, and a second read for each would be three requests to say
 * one thing. The two ends carry the same amount, sign included (`ACC-R72`), which is what tells this
 * pair from a transfer's two opposite amounts.
 */
export type PaidThroughSuggestionFacts = {
  purchase: TransactionFacts;
  funding: TransactionFacts;
};

/**
 * `ACC-R77`: one page of the purchases paid through a wallet, which is `TransferSuggestionsPageFacts`
 * said of the other kind of pair — the same three facts, read the same way.
 */
export type PaidThroughSuggestionsPageFacts = {
  suggestions: PaidThroughSuggestionFacts[];
  page: PageFacts;
  total_count: number;
};

/**
 * `ACC-R57` with `ACC-S58` (D38), and D40's default: the sizes the suggestions may be read at — the
 * transaction list's own five, twenty among them since the member asked for it here too — and the size
 * a read that names none gets, which is twenty since D40, when twenty became the default every paged
 * table opens at.
 *
 * `ACC-R77` gives the purchases paid through a wallet the same five, and the same default: one page of
 * either kind of pair is read and answered as `ACC-R57` says of the transfers.
 */
export const TRANSFER_SUGGESTION_SIZES = [10, 20, 50, 100, 500] as const;
export const TRANSFER_SUGGESTIONS_PER_PAGE = 20;
export const PAID_THROUGH_SUGGESTION_SIZES = TRANSFER_SUGGESTION_SIZES;
export const PAID_THROUGH_SUGGESTIONS_PER_PAGE = TRANSFER_SUGGESTIONS_PER_PAGE;

/** `ACC-R58`: the two words a press speaks, and the two names the schema gives a pair. */
export type BulkAction = "LINK" | "DISMISS";
export type TransferPairFacts = { transaction_a_id: string; transaction_b_id: string };

/** A pair a press refused, with the refusal's own code and its sentence (`ACC-R58`). */
export type RefusedPairFacts = TransferPairFacts & { code: string; message: string };

/** `ACC-R58`: what one press came to, pair by pair. */
export type BulkAnswerFacts = {
  action: BulkAction;
  answered: TransferPairFacts[];
  refused: RefusedPairFacts[];
};

export type SplitPartFacts = {
  id: string;
  transaction_id: string;
  category_id: string;
  amount_minor: number;
};

export type SplitsFacts = { transaction_id: string; parts: SplitPartFacts[] };
export type GrantFacts = { account_id: string; member_id: string };
export type GrantField = "member_id";

export type AccountSubmission = {
  name: string;
  type: AccountType;
  opening_balance: string;
  visibility: Visibility;
  institution_name?: string;
};

export type TransactionSubmission = {
  posted_date: string;
  amount: string;
  description: string;
  payee: string | null;
  note: string | null;
  category_id: string | null;
  excluded_from_reports: boolean;
};

/** What an edit sends: only the member's own fields, because `ACC-R21` refuses the source's. */
export type TransactionEdit = {
  payee: string | null;
  note: string | null;
  category_id: string | null;
  excluded_from_reports: boolean;
};

export type SplitPartSubmission = { category_id: string | null; amount: string };

export type ImportPreviewRowFacts = {
  line: number;
  as_the_file_reads: string;
  posted_date: string | null;
  amount_minor: number | null;
  description: string | null;
  payee: string | null;
  note: string | null;
  refused: string | null;
};

export type ImportPreviewFacts = {
  file_name: string;
  account_id: string;
  rows_in_the_file: number;
  shown: number;
  rows: ImportPreviewRowFacts[];
  accepted: number;
  duplicates: number;
  restored: number;
  rejected: number;
  will_be_stored: number;
  file_account_id: string | null;
  file_currency: string | null;
};

export type RejectedRowFacts = { line: number; as_the_file_reads: string; reason: string };
export type DuplicateRowFacts = {
  line: number;
  as_the_file_reads: string;
  already_stored: TransactionFacts | null;
};
/** `ACC-R56`: a row a file brought back, and the row it is (`ACC-R47`). */
export type RestoredRowFacts = {
  line: number;
  as_the_file_reads: string;
  restored: TransactionFacts;
};

export type ImportReportFacts = {
  file_name: string;
  account_id: string;
  imported_at: string;
  imported_by_member_id: string;
  rows_in_the_file: number;
  imported: number;
  restored: number;
  duplicates: number;
  rejected: number;
  rejected_rows: RejectedRowFacts[];
  restored_rows: RestoredRowFacts[];
  duplicate_rows: DuplicateRowFacts[];
  file_account_id: string | null;
  file_currency: string | null;
};

/** The list's own filters, which are the same words `GET /api/transactions` and its file take. */
export type TransactionFilters = {
  month?: string | undefined;
  date_from?: string | undefined;
  date_to?: string | undefined;
  account_id?: string | undefined;
  category_id?: string | undefined;
  /** `TAG-R22`: one tag's id, which narrows the list as the filters beside it do. */
  tag_id?: string | undefined;
  text?: string | undefined;
  amount_from?: string | undefined;
  amount_to?: string | undefined;
  origin?: Origin | undefined;
  page?: number | undefined;
  per_page?: number | undefined;
};

/** `ACC-R35`: the sizes the list is read at, and the size a read that names none gets. */
export const TRANSACTION_PAGE_SIZES = [10, 20, 50, 100, 500] as const;
export const TRANSACTIONS_PER_PAGE = 20;

function write(method: string, body?: unknown): RequestInit {
  const headers = new Headers(csrfHeaders());
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return { method, headers, ...(body === undefined ? {} : { body: JSON.stringify(body) }) };
}

function upload(form: FormData): RequestInit {
  // No content-type: the browser sets it with the multipart boundary, and a header of our own would
  // be a boundary the API cannot read.
  return { method: "POST", headers: new Headers(csrfHeaders()), body: form };
}

function query(asked: Record<string, string | number | undefined>): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(asked)) {
    if (value !== undefined && value !== "") {
      params.set(name, String(value));
    }
  }
  return params.size === 0 ? "" : `?${params.toString()}`;
}

/* The accounts themselves (`ACC-R01` to `ACC-R08`). The list's status is the one filter it has, and
   asking for nothing is asking for the active ones (`ACC-R06`). */
export const readAccounts = (status?: AccountStatus): Promise<{ accounts: AccountFacts[] }> =>
  apiRequest(`accounts${query({ status })}`);

export const readAccount = (accountId: string): Promise<{ account: AccountFacts }> =>
  apiRequest(`accounts/${accountId}`);

/** `SYN-R63`: a connection as the account's page names it, by the name it had when it fed or read it. */
export type FeedConnectionFacts = {
  connection_id: string;
  connection_name: string;
  service: ServiceCode;
};

/** `SYN-R63`: what feeds one account, which holds no credential and no account number. */
export type FeedFacts = FeedConnectionFacts & {
  switch_over_date: string | null;
  switched_from: FeedConnectionFacts | null;
  skipped_before_the_switch: number;
};

/** `SYN-R63`: the feed of an account a member may read, or `null` when nothing feeds it. */
export const readAccountFeed = (accountId: string): Promise<{ feed: FeedFacts | null }> =>
  apiRequest(`accounts/${accountId}/feed`);

export const readAccountTransactions = (
  accountId: string,
): Promise<{ transactions: TransactionFacts[] }> =>
  apiRequest(`accounts/${accountId}/transactions`);

export const readNetWorth = (): Promise<{
  net_worth: {
    minor_units: number;
    currency: string;
    account_count: number;
    without_a_balance: number;
  };
}> => apiRequest("net-worth");

export const createAccount = (submission: AccountSubmission): Promise<{ account: AccountFacts }> =>
  apiRequest("accounts", write("POST", submission));

export const archiveAccount = (accountId: string): Promise<{ account: AccountFacts }> =>
  apiRequest(`accounts/${accountId}/archive`, write("POST"));

export const deleteAccount = (accountId: string): Promise<void> =>
  apiRequest(`accounts/${accountId}`, write("DELETE"));

/* Who may see an account (`ACC-R04`, `ACC-R09` to `ACC-R11`): the visibility, and the grants. */
export const changeVisibility = (
  accountId: string,
  visibility: Visibility,
): Promise<{ account: AccountFacts }> =>
  apiRequest(`accounts/${accountId}/visibility`, write("POST", { visibility }));

/**
 * `ACC-R63`: the name an account is to be given.
 *
 * One field and nothing else, because a rename changes what an account is called and no other fact.
 * The act goes to the member who owns the account or to an Owner of the household, and the API
 * refuses everybody else; the screen draws no control for them at all.
 */
export const renameAccount = (
  accountId: string,
  name: string,
): Promise<{ account: AccountFacts }> =>
  apiRequest(`accounts/${accountId}/rename`, write("POST", { name }));

export const readGrants = (accountId: string): Promise<{ grants: GrantFacts[] }> =>
  apiRequest(`accounts/${accountId}/grants`);

export const grantAccess = (accountId: string, memberId: string): Promise<{ grant: GrantFacts }> =>
  apiRequest(`accounts/${accountId}/grants`, write("POST", { member_id: memberId }));

export const revokeAccess = (accountId: string, memberId: string): Promise<void> =>
  apiRequest(`accounts/${accountId}/grants/${memberId}`, write("DELETE"));

/* The transactions themselves (`ACC-R19` to `ACC-R22`), and the list (`ACC-R35`, `ACC-R36`). */
/**
 * `ACC-R36`, `ACC-R54`: a screen's filters as the words the API reads them under.
 *
 * The filters are named `date_from` and `date_to` where a screen builds them from the address, and the
 * API reads those two as `from` and `to` (`spendle.accounts.api.listings`: `Query(None, alias="from")`
 * and `alias="to"`). Until D52 the keys crossed as they were, so the API was handed a word it does not
 * read, ignored it, and answered the *unnarrowed* list — a date range a member chose silently did
 * nothing. The mapping lives here and only here, because this module is the one place a screen's
 * filters become a request.
 */
function theWords(filters: TransactionFilters): Record<string, string | number | undefined> {
  const { date_from, date_to, ...rest } = filters;
  return { ...rest, from: date_from, to: date_to };
}

export const readTransactions = (filters: TransactionFilters): Promise<TransactionsPageFacts> =>
  apiRequest(`transactions${query(theWords(filters))}`);

export const readMonth = (month: string): Promise<{ month: MonthFiguresFacts }> =>
  apiRequest(`months/${month}`);

/**
 * `ACC-R54`: the list's own rows, as the file a browser saves.
 *
 * A link rather than a call, and the filters are the list's own — with no page and no page size,
 * because a file holds every match rather than one page of them (the decision slice 2.10 records).
 */
export function exportCsvHref(filters: TransactionFilters): string {
  const { page: _page, per_page: _perPage, ...theFilters } = filters;
  return `/api/transactions.csv${query(theWords(theFilters))}`;
}

export const readTransaction = (
  transactionId: string,
): Promise<{ transaction: TransactionFacts }> => apiRequest(`transactions/${transactionId}`);

export const createTransaction = (
  accountId: string,
  submission: TransactionSubmission,
): Promise<{ transaction: TransactionFacts }> =>
  apiRequest(`accounts/${accountId}/transactions`, write("POST", submission));

export const editTransaction = (
  transactionId: string,
  changes: TransactionEdit,
): Promise<{ transaction: TransactionFacts }> =>
  apiRequest(`transactions/${transactionId}`, write("PATCH", changes));

/**
 * `ACC-R22` with `CAT-R25`: the one field the review queue's row sets.
 *
 * The queue has no act of its own — `CAT-R25` says the action in a row *is* a transaction's edit, and
 * a transaction's edit sends only what the member changed (`ACC-R22`: what a request omits is what
 * the row keeps). Sending the whole `TransactionEdit` from the queue would mean the queue claiming to
 * know a row's payee, its note and its report flag, which it was never shown.
 */
export const setTransactionCategory = (
  transactionId: string,
  categoryId: string | null,
): Promise<{ transaction: TransactionFacts }> =>
  apiRequest(`transactions/${transactionId}`, write("PATCH", { category_id: categoryId }));

export const deleteTransaction = (transactionId: string): Promise<void> =>
  apiRequest(`transactions/${transactionId}`, write("DELETE"));

export const restoreTransaction = (
  transactionId: string,
): Promise<{ transaction: TransactionFacts }> =>
  apiRequest(`transactions/${transactionId}/restore`, write("POST"));

/* The splits of one transaction (`ACC-R31` to `ACC-R34`), and the transfers (`ACC-R27` to `R30`). */
export const readSplits = (transactionId: string): Promise<SplitsFacts> =>
  apiRequest(`transactions/${transactionId}/splits`);

export const setSplits = (
  transactionId: string,
  parts: SplitPartSubmission[],
): Promise<{ transaction: TransactionFacts; splits: SplitsFacts }> =>
  apiRequest(`transactions/${transactionId}/splits`, write("PUT", { parts }));

export const removeSplits = (transactionId: string): Promise<void> =>
  apiRequest(`transactions/${transactionId}/splits`, write("DELETE"));

/*
 * The tags on one transaction (`TAG-R09` to `TAG-R17`, `ACC-R67` to `ACC-R70`). Three calls of this
 * module rather than of the tags area's own, because the row they are about is this area's: the routes
 * are `/api/transactions/{id}/tags` and the shape they answer is `accounts/api/facts.py`'s — the
 * arrangement `setTransactionCategory` already has, which is the queue's own act of `CAT-R25` living
 * in the module of the area that serves it.
 */

/** `TAG-R04`, `TAG-R09`: one tag on one transaction, which is a name and a colour and no scope. */
export type TagOnATransactionFacts = {
  id: string;
  name: string;
  color: string;
};

/**
 * `TAG-R09`, `TAG-R13`, `TAG-R15`: the pills, the picker and the confirmation of one transaction.
 *
 * Three lists and each is one question: what the row carries, in the order the tags were added; what a
 * member may add, by name; and what the category the request named would take off. The third is empty
 * unless the request named another category — so "nothing has changed yet" is a fact about the answer
 * (`TAG-S19`), and the screen asks before the act rather than predicting it.
 */
export type TransactionTagsFacts = {
  transaction_id: string;
  tags: TagOnATransactionFacts[];
  addable: TagOnATransactionFacts[];
  coming_off: TagOnATransactionFacts[];
};

/**
 * `ACC-R36`, read here as the form's own *No category*.
 *
 * A read names the category it is answered about, and a row with no category at all is one of the
 * things a read can be about: the list's filter already says it with this word, so the tags row says
 * it the same way rather than inventing a second one. No tag is tied to a category that names nothing,
 * so a read that names it is answered with the global tags — which is `TAG-R11`'s rule, not a special
 * case.
 */
export const NO_CATEGORY = "none";

/**
 * `TAG-R09`, `TAG-R13`, `TAG-R15`, `TAG-R17`: one transaction's tags, and nothing written by asking.
 *
 * `categoryId` is the category the answer is read against: nothing at all for the row as it stands,
 * which is what the picker is read by (`TAG-S14`), and a category — or `NO_CATEGORY` — for the read a
 * category change is confirmed from (`TAG-S19`).
 */
export const readTransactionTags = (
  transactionId: string,
  categoryId?: string,
): Promise<TransactionTagsFacts> =>
  apiRequest(`transactions/${transactionId}/tags${query({ category_id: categoryId })}`);

/** `TAG-R09` to `TAG-R12`: one tag on the row, and the Tags as they then stand. */
export const addTagToTransaction = (
  transactionId: string,
  tagId: string,
): Promise<TransactionTagsFacts> =>
  apiRequest(`transactions/${transactionId}/tags`, write("POST", { tag_id: tagId }));

/** `TAG-R10`, `TAG-R11`, `TAG-R14`: one tag off the row, which has nothing to say when it lands. */
export const removeTagFromTransaction = (transactionId: string, tagId: string): Promise<void> =>
  apiRequest(`transactions/${transactionId}/tags/${tagId}`, write("DELETE"));

export const readTransferSuggestions = (
  page: number | undefined,
  perPage: number,
): Promise<TransferSuggestionsPageFacts> =>
  apiRequest(`transfers/suggestions${query({ page, per_page: perPage })}`);

export const linkTransfer = (
  transactionAId: string,
  transactionBId: string,
): Promise<{ transfer: TransferFacts }> =>
  apiRequest(
    "transfers",
    write("POST", { transaction_a_id: transactionAId, transaction_b_id: transactionBId }),
  );

export const dismissTransferSuggestion = (
  transactionAId: string,
  transactionBId: string,
): Promise<{ dismissal: { id: string } }> =>
  apiRequest(
    "transfers/suggestions/dismiss",
    write("POST", { transaction_a_id: transactionAId, transaction_b_id: transactionBId }),
  );

/**
 * `ACC-R58`: one press, answering the pairs a member ticked — or the one pair a row's own press is.
 *
 * The action is a word of the request (`LINK` or `DISMISS`) rather than a route per verb, because one
 * press is one act over a set of pairs: it says what to do and to which pairs, and the answer names
 * what was answered, what was refused and why. A row's own press is the same act over a set of one, so
 * a screen has one way of answering a suggestion rather than two.
 */
export const answerTransfers = (
  action: BulkAction,
  pairs: TransferPairFacts[],
): Promise<BulkAnswerFacts> => apiRequest("transfers/bulk", write("POST", { action, pairs }));

/**
 * `ACC-R77`: the same press over the other kind of pair — one page's ticked purchases, answered at once.
 *
 * The request's shape is the transfers' own, because `ACC-R77` says these pairs are read and answered
 * as `ACC-R57` and `ACC-R58` say of the transfers: a pair is two transaction ids in an order, and
 * which of the two is the purchase is a fact about the two accounts (`ACC-R72`) rather than something a
 * request may decide. So one screen has one way of answering a suggestion, whichever kind it is.
 */
export const answerPaidThrough = (
  action: BulkAction,
  pairs: TransferPairFacts[],
): Promise<BulkAnswerFacts> => apiRequest("paid-through/bulk", write("POST", { action, pairs }));

export const removeTransferLink = (linkId: string): Promise<void> =>
  apiRequest(`transfers/${linkId}`, write("DELETE"));

/**
 * `ACC-R79`: one paid-through link read on its own — the link, the instant it was made, both ends.
 *
 * `ACC-R78` has a row's own answer name the link and the end and nothing of the other row, so this is
 * where the account at the other end comes from: the list reads it once for each row it has marked, and
 * the pair's own page reads it for the two rows it draws.
 */
export const readPaidThroughLink = (linkId: string): Promise<PaidThroughPairFacts> =>
  apiRequest(`paid-through/${linkId}`);

/** `ACC-R75`: removing the link, which returns the funding to ordinary income or spending. */
export const removePaidThroughLink = (linkId: string): Promise<void> =>
  apiRequest(`paid-through/${linkId}`, write("DELETE"));

/**
 * `ACC-R77`: one page of the purchases paid through a wallet, read as `ACC-R57` reads the transfers'.
 *
 * Its own page and its own size, and the same default of twenty: the two tables of the review page are
 * paged apart, so a member walking one of them does not move the other.
 */
export const readPaidThroughSuggestions = (
  page: number | undefined,
  perPage: number,
): Promise<PaidThroughSuggestionsPageFacts> =>
  apiRequest(`paid-through/suggestions${query({ page, per_page: perPage })}`);

/* A file of transactions (`ACC-R39` to `ACC-R53`). A CSV is mapped; a statement is not. */
export const previewImport = (form: FormData): Promise<ImportPreviewFacts> =>
  apiRequest("imports/preview", upload(form));

export const importCsv = (form: FormData): Promise<{ report: ImportReportFacts }> =>
  apiRequest("imports", upload(form));

export const previewOfx = (form: FormData): Promise<ImportPreviewFacts> =>
  apiRequest("imports/ofx/preview", upload(form));

export const importOfx = (form: FormData): Promise<{ report: ImportReportFacts }> =>
  apiRequest("imports/ofx", upload(form));
