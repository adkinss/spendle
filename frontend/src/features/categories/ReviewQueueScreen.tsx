/**
 * Transactions → To review: a page of the transactions no rule categorized, narrowed and answered in bulk.
 *
 * `docs/mocks/phase-04-categories/review.html` and its `review-states.html` are the reference, and
 * D39's decisions are the whole of this screen's shape (`CAT-R25` re-worded, `CAT-R38` to `CAT-R40`;
 * `docs/amendments/004-categories-the-review-queue-at-scale.md`). The queue is a table read a page at a
 * time and it opens at twenty (`CAT-R38`, D40); it is narrowed by the transaction list's own five
 * controls (`CAT-R39`) — no month and no category, because the queue is the month's own answer to
 * "what has no category"; its rows are ticked and one press answers the ticked ones, row by row
 * (`CAT-R40`); and the row's own action is a picker whose Save is disabled until a choice is made,
 * with *Leave uncategorized* as its second entry (`CAT-R25` with `CAT-R27`) — the instant button this
 * replaced took a row out of the queue on one stray click, with no undo of its own.
 *
 * Two figures sit above the table and they are not the same figure (`CAT-R26`, `CAT-R38`). The first is
 * the count over the whole scope, which is the sub-navigation's own number and does not move when a
 * member narrows the queue or turns a page; the second is what the narrowing holds, which is what the
 * pager counts in pages. A narrowing that holds nothing keeps the first figure and says no *row*
 * matches, rather than calling a queue that still holds work empty (`SPD-R25`).
 *
 * Setting a category is not this screen's act: `CAT-R25` says the action in a row is a transaction's
 * own edit (`ACC-R22`), so it is `setTransactionCategory`, which sends the one field and leaves the
 * payee, the note and the report flag as the row has them. Making a rule (`CAT-R18`) and `CAT-R27`'s
 * explicit leaving are what this area adds, and since `CAT-R40` the leaving has a plural.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { useSearchParams } from "react-router";

import { readAccounts, setTransactionCategory } from "../../lib/api/accounts";
import {
  type BulkQueueAnswerFacts,
  type QueueAction,
  type QueueFilters,
  type WaitingTransactionFacts,
  REVIEW_QUEUE_PER_PAGE,
  REVIEW_QUEUE_SIZES,
  answerQueueRows,
  createRuleFromTransaction,
  leaveUncategorized,
  readCategories,
  readReviewQueue,
  readRules,
} from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  IconButton,
  IconLink,
  Pager,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
  inputClass,
} from "../../components/ui/primitives";
import { BulbGlyph, PencilGlyph, TickGlyph, WandGlyph } from "../../app/icons";
import { money, originWords, postedWords } from "../accounts/wording";
import { SHOW_THE_WINDOW, theQueueHint } from "../getting-started/hints";
import { theWindowStart } from "../getting-started/theWindow";
import { useTheWindowQueue } from "../getting-started/useGuide";
import { useViewer } from "../identity/useViewer";

/**
 * The words the address carries, so a narrowed page of the queue can be linked to and a reload lands
 * where the member was. The page and the size are the list's own words (`ACC-R35`), and the five
 * narrowings are the list's own names for them (`CAT-R39`).
 */
const PAGE_WORD = "page";
const SIZE_WORD = "per_page";
const FILTER_WORDS = ["text", "account_id", "origin", "from", "to", "amount_from", "amount_to"] as const;
type FilterWord = (typeof FILTER_WORDS)[number];
type Draft = Record<FilterWord, string>;

const NO_FILTERS: Draft = {
  text: "",
  account_id: "",
  origin: "",
  from: "",
  to: "",
  amount_from: "",
  amount_to: "",
};

/**
 * `CAT-R25`: the picker's second entry, and the word the row's Save reads to leave a row alone.
 *
 * It is the API's own action word (`CAT-R40`), and it can never be mistaken for a category: those are
 * identifiers, and this is the one word the picker holds that names no category at all.
 */
const LEAVE_CHOICE = "LEAVE_UNCATEGORIZED";

function filtersOf(params: URLSearchParams): QueueFilters {
  const page = params.get(PAGE_WORD);
  const perPage = params.get(SIZE_WORD);
  return {
    // The page and the size are asked for only when the address carries them, so a queue nobody has
    // sized or turned is one request with neither word in it — read twenty rows at a time (D40).
    page: page === null ? undefined : Number(page),
    per_page: perPage === null ? undefined : Number(perPage),
    text: params.get("text") ?? undefined,
    account_id: params.get("account_id") ?? undefined,
    origin: params.get("origin") ?? undefined,
    date_from: params.get("from") ?? undefined,
    date_to: params.get("to") ?? undefined,
    amount_from: params.get("amount_from") ?? undefined,
    amount_to: params.get("amount_to") ?? undefined,
  };
}

function draftOf(params: URLSearchParams): Draft {
  const draft: Draft = { ...NO_FILTERS };
  for (const word of FILTER_WORDS) {
    draft[word] = params.get(word) ?? "";
  }
  return draft;
}

function refusalOf(error: unknown): ApiError | null {
  return error instanceof ApiError ? error : null;
}

/** `CAT-R40`: what a press came to, in words — what it did, and what it could not do. */
function answerWords(answer: BulkQueueAnswerFacts): string {
  const done = answer.answered.length;
  const head =
    done === 0 ? "Nothing was answered" : `Answered ${String(done)} ${done === 1 ? "row" : "rows"}`;
  return answer.refused.length === 0 ? head : `${head} · ${String(answer.refused.length)} refused`;
}

/** `CAT-R24`: where a row came from, which the queue shows so a synced row reads as one. */
function sourceWords(row: WaitingTransactionFacts): string {
  return `${originWords(row.origin).toLowerCase()} · ${row.account_name}`;
}

/**
 * `CAT-R18`: the rule a transaction hands its own facts to.
 *
 * The description, the payee and the account are the *transaction's*, which is why the act starts
 * here rather than on a blank editor; what a member states is the category and the priority, and the
 * rule is not created until they confirm it (`CAT-R18`, `CAT-S16`).
 */
function RuleFromRow({
  row,
  currency,
  onDone,
}: {
  row: WaitingTransactionFacts;
  currency: string;
  onDone: () => void;
}): JSX.Element {
  const [categoryId, setCategoryId] = useState("");
  const [priority, setPriority] = useState("");
  const [refused, setRefused] = useState<ApiError | null>(null);
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const make = useMutation({
    mutationFn: () =>
      createRuleFromTransaction(row.id, categoryId, Number(priority === "" ? "0" : priority)),
    onSuccess: onDone,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  const held = categories.data?.categories ?? [];
  return (
    <div
      className="flex flex-col gap-3 rounded-md border border-line p-4"
      role="group"
      aria-label={`A rule from ${row.description}`}
    >
      <p className="m-0 text-sm">
        {`From ${row.description}, ${postedWords(row.posted_date)}, ${money(row.amount_minor, currency)}, in ${row.account_name}. `}
        The rule below is what Spendle prefilled from it, and it is editable before it is created
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Category the rule assigns" htmlFor={`rule-category-${row.id}`}>
          <select
            className={inputClass()}
            id={`rule-category-${row.id}`}
            value={categoryId}
            onChange={(event) => setCategoryId(event.target.value)}
          >
            <option value="">Choose a category…</option>
            {held.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </Field>
        <Field
          label="Priority"
          htmlFor={`rule-priority-${row.id}`}
          hint="Lowest is tried first, and one priority belongs to one rule."
          error={refused?.field === "priority" ? refused.message : null}
        >
          <input
            className={inputClass(refused?.field === "priority")}
            id={`rule-priority-${row.id}`}
            inputMode="numeric"
            value={priority}
            onChange={(event) => setPriority(event.target.value)}
          />
        </Field>
        <Button
          onClick={() => make.mutate()}
          disabled={make.isPending || categoryId === ""}
        >
          Create the rule
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </div>
      {refused === null || refused.field !== null ? null : (
        <Banner title={refused.message} tone="alert" />
      )}
    </div>
  );
}

export function ReviewQueueScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const [params, setParams] = useSearchParams();
  const [draft, setDraft] = useState<Draft>(() => draftOf(params));
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  // The page and the size are the address's, so a narrowed page of the queue can be linked to; the
  // tick set belongs to one page of it, because a tick on a row nobody can see is a tick nobody can
  // unmake (`CAT-R40`).
  const perPage = Number(params.get(SIZE_WORD) ?? REVIEW_QUEUE_PER_PAGE);
  const onThisPage = `${params.get(PAGE_WORD) ?? "1"}/${String(perPage)}`;
  const [ticks, setTicks] = useState<{ on: string; rows: string[] }>({ on: "", rows: [] });
  const ticked = ticks.on === onThisPage ? ticks.rows : [];
  // Each row's own picker, and the bar's own. A choice is a choice; the press is what records it.
  const [choices, setChoices] = useState<Record<string, string>>({});
  const [setting, setSetting] = useState("");
  const [makingRule, setMakingRule] = useState<string | null>(null);
  const [refused, setRefused] = useState<ApiError | null>(null);
  // `CAT-R42`: the queue's own address, on the page it is reading, which a row's Edit carries so the
  // editor's Save comes back to exactly here (`transactions-review.html`).
  const theQueueAddress = `/transactions/review${params.size === 0 ? "" : `?${params.toString()}`}`;

  const queue = useQuery({
    queryKey: ["review-queue", params.toString()],
    queryFn: () => readReviewQueue(filtersOf(params)),
    // The page a member is already reading stays while the next one is on its way.
    placeholderData: keepPreviousData,
  });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules });
  // The account narrowing needs the accounts a member may see, which is the list's own read.
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  // `GST-R14`: the guide's line and its press, decided from the window's own read — the same read the
  // guide's step 6 is decided by, so the hint is gone the moment nothing inside the window waits.
  const zone = viewer.data?.household.time_zone;
  const windowStart = zone === undefined ? "" : theWindowStart(zone, new Date());
  const theWindow = useTheWindowQueue(windowStart, mayWrite);
  const inside = theWindow.data?.total_count ?? 0;
  const outside = Math.max((queue.data?.count ?? 0) - inside, 0);

  const afterWriting = (rowId: string): void => {
    setMakingRule(null);
    setRefused(null);
    // The row's picker goes back to what it says by not being set: a choice belongs to one press.
    setChoices((given) => {
      const next = { ...given };
      delete next[rowId];
      return next;
    });
    void client.invalidateQueries();
  };

  /** `CAT-R25`: the row's own Save, recording a category — or `CAT-R27`'s deliberate leaving. */
  const setCategory = useMutation({
    mutationFn: (pressed: { row: WaitingTransactionFacts; choice: string }) =>
      pressed.choice === LEAVE_CHOICE
        ? leaveUncategorized(pressed.row.id)
        : setTransactionCategory(pressed.row.id, pressed.choice),
    onSuccess: (_answer: unknown, pressed: { row: WaitingTransactionFacts; choice: string }) => {
      // A set and a leaving are one act each (`CAT-R25`), and the row leaves the queue either way: the
      // read that follows is what says so.
      afterWriting(pressed.row.id);
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  /** `CAT-R40`: one request for the rows a member ticked, answered and refused row by row. */
  const pressRows = useMutation({
    mutationFn: (pressed: { action: QueueAction; ids: string[]; categoryId?: string }) =>
      answerQueueRows(pressed.action, pressed.ids, pressed.categoryId),
    onSuccess: (done, pressed) => {
      // An answered row is gone from the next read, so its tick goes with it; a refused row keeps its
      // own, because its answer is still the member's to make.
      const gone = new Set(done.answered);
      setTicks({ on: onThisPage, rows: ticked.filter((id) => !gone.has(id)) });
      afterWriting(pressed.ids[0] ?? "");
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  function walkTo(number: number): void {
    const next = new URLSearchParams(params);
    next.set(PAGE_WORD, String(number));
    setParams(next);
  }

  function readAtSize(size: number): void {
    const next = new URLSearchParams(params);
    next.set(SIZE_WORD, String(size));
    // A size of its own is a list of its own, so a new size starts at the first page.
    next.delete(PAGE_WORD);
    setParams(next);
  }

  /** `CAT-R39`: the narrowings the member asked for, in the address, from its first page. */
  function applyFilters(): void {
    const next = new URLSearchParams(params);
    for (const word of FILTER_WORDS) {
      if (draft[word] === "") {
        next.delete(word);
      } else {
        next.set(word, draft[word]);
      }
    }
    next.delete(PAGE_WORD);
    setParams(next);
  }

  /**
   * `GST-R14`: **Show last 3 months** is the queue's own narrowing, set in the address (`CAT-R39`),
   * so it opens the same queue with the window on it and changes nothing else about the screen.
   */
  function showTheWindow(): void {
    const next = new URLSearchParams(params);
    next.set("from", windowStart);
    next.delete("to");
    next.delete(PAGE_WORD);
    setDraft({ ...draft, from: windowStart, to: "" });
    setParams(next);
  }

  function clearFilters(): void {
    const next = new URLSearchParams(params);
    for (const word of FILTER_WORDS) {
      next.delete(word);
    }
    next.delete(PAGE_WORD);
    setDraft({ ...NO_FILTERS });
    setParams(next);
  }

  // One tick change at a time: a row's own tick, the heading's whole-page tick, and what a press
  // leaves behind.
  function tickOn(ids: string[]): void {
    setTicks({ on: onThisPage, rows: ids });
  }

  if (queue.isPending || viewer.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the queue</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const unreadable = queue.error instanceof ApiError ? queue.error.message : null;
  if (unreadable !== null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Transactions to review</h1>
        <Banner title="The queue could not be read" tone="alert">
          {unreadable}
        </Banner>
        <div>
          <Button onClick={() => void queue.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = queue.data;
  if (held === undefined) {
    return (
      <Section>
        <span className="sr-only">Loading the queue</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }
  const rows = held.transactions;
  const offered = categories.data?.categories ?? [];
  const activeRules = (rules.data?.rules ?? []).filter((one) => one.state === "ACTIVE").length;
  // The rows arrive newest first (`CAT-R24`), so the last of the page's rows is the oldest it holds.
  // The queue's own oldest is not on this page, so this figure says which page it is of.
  const oldest = rows.at(-1) ?? null;

  // What the last press could not do, row by row (`CAT-R40`): a refusal is a fact about that row.
  const refusedRows = new Map(
    (pressRows.data?.refused ?? []).map((one) => [one.transaction_id, one.message]),
  );
  // The rows a press is about are the ticked ones, in the order the page draws them.
  const chosenIds = (): string[] => rows.filter((row) => ticked.includes(row.id)).map((row) => row.id);

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        {/* `NAV-R07`, `NAV-R12`: the title says which of the two queues this page is — the other is
            *Transfers to review*, under Accounts — while the item that leads here keeps the words
            `CAT-R24` gives it. */}
        <h1 className="m-0 text-2xl font-semibold">Transactions to review</h1>
      </div>

      {/* `GST-R14`, `GST-R15`: one line while step 6 is not done, naming both sides of the household
          window, and one press that is the queue's own narrowing. It sits above the screen's own
          controls and changes none of them. */}
      {mayWrite && inside > 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-l-4 border-guide bg-guide-soft px-4 py-3">
          <span className="flex items-center gap-2 text-sm text-text">
            <BulbGlyph />
            {theQueueHint(inside, outside)}
          </span>
          <Button onClick={showTheWindow}>{SHOW_THE_WINDOW}</Button>
        </div>
      ) : null}

      <Section>
        <Totals>
          {/* `CAT-R26` is the scope's figure; `CAT-R38`'s is the one the narrowing holds. The two
              labels are the member's words of 2026-12-08 (`NAV`): **Need a category** and **Match your
              filters**. */}
          <TotalsItem label="Need a category" value={String(held.count)} />
          <TotalsItem label="Match your filters" value={String(held.total_count)} />
          <TotalsItem
            label="Oldest on this page"
            value={oldest === null ? "—" : postedWords(oldest.posted_date)}
          />
          <TotalsItem label="Rules that could answer them" value={String(activeRules)} />
        </Totals>
      </Section>

      <Section>
        {/* `CAT-R39`: the list's own five controls, and the two the list has and this queue does not
            — a month, which exists there for the list's own total, and a category, because every row
            here carries none. */}
        <div className="grid grid-cols-1 items-end gap-3 md:grid-cols-4">
          <Field label="Find in the description, payee or note" htmlFor="queue-text">
            <input
              className={inputClass()}
              id="queue-text"
              value={draft.text}
              onChange={(event) => setDraft({ ...draft, text: event.target.value })}
            />
          </Field>
          <Field label="Account" htmlFor="queue-account">
            <select
              className={inputClass()}
              id="queue-account"
              value={draft.account_id}
              onChange={(event) => setDraft({ ...draft, account_id: event.target.value })}
            >
              <option value="">All accounts you may see</option>
              {(accounts.data?.accounts ?? []).map((account) => (
                <option key={account.id} value={account.id}>
                  {account.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Source" htmlFor="queue-origin">
            <select
              className={inputClass()}
              id="queue-origin"
              value={draft.origin}
              onChange={(event) => setDraft({ ...draft, origin: event.target.value })}
            >
              <option value="">Any source</option>
              <option value="MANUAL">Entered by hand</option>
              <option value="IMPORT">Imported from a file</option>
              <option value="SYNC">Synced from a bank</option>
            </select>
          </Field>
          <Field label="Posted from" htmlFor="queue-from">
            <input
              className={inputClass()}
              id="queue-from"
              type="date"
              value={draft.from}
              onChange={(event) => setDraft({ ...draft, from: event.target.value })}
            />
          </Field>
          <Field label="Posted to" htmlFor="queue-to">
            <input
              className={inputClass()}
              id="queue-to"
              type="date"
              value={draft.to}
              onChange={(event) => setDraft({ ...draft, to: event.target.value })}
            />
          </Field>
          <Field label="Amount from" htmlFor="queue-amount-from">
            <input
              className={inputClass()}
              id="queue-amount-from"
              value={draft.amount_from}
              onChange={(event) => setDraft({ ...draft, amount_from: event.target.value })}
            />
          </Field>
          <Field label="Amount to" htmlFor="queue-amount-to">
            <input
              className={inputClass()}
              id="queue-amount-to"
              value={draft.amount_to}
              onChange={(event) => setDraft({ ...draft, amount_to: event.target.value })}
            />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button onClick={applyFilters}>Apply filters</Button>
            <Button variant="quiet" onClick={clearFilters}>
              Clear
            </Button>
          </div>
        </div>
      </Section>

      {refused === null ? null : <Banner title={refused.message} tone="alert" />}

      {pressRows.data === undefined ? null : (
        <Banner title={answerWords(pressRows.data)}>
          Each row was answered on its own, and every row that was refused is named with its refusal,
          so an act you did not get is never left unsaid.
        </Banner>
      )}

      {rows.length === 0 && held.count > 0 ? (
        <Section>
          {/* `SPD-R25` with `CAT-R39`: a narrowing that matches nothing is a list of no rows, and it
              is not an empty queue — the queue still holds what it held. */}
          <Placeholder title="No rows match what you asked for">
            <p>
              {`The queue still holds ${String(held.count)} transactions waiting for a category; this narrowing holds none of them. Clear the filters to see them, or ask for something else.`}
            </p>
          </Placeholder>
          <div className="mt-4">
            <Button onClick={clearFilters}>Clear the filters</Button>
          </div>
        </Section>
      ) : rows.length === 0 ? (
        <Section>
          <Placeholder title="Nothing to review">
            <p>
              Every transaction you may see carries a category, or has been left uncategorized on
              purpose. The next sync may bring more; a rule can answer those before they arrive.
            </p>
          </Placeholder>
        </Section>
      ) : (
        <Section>
          {/* The `Waiting — N` heading is gone with the wording pass of 2026-12-08 (`NAV`): the figure
              is already above, in the tile that says *Need a category*. */}
          {/* `CAT-R40`: what the presses act on is the rows ticked on the page shown, said in words
              beside them rather than left for a member to count for themselves. */}
          {mayWrite ? (
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-surface-high px-4 py-3">
              <span className="text-sm text-text-muted">{`${String(ticked.length)} selected`}</span>
              <span className="flex flex-wrap items-center gap-2">
                <select
                  className={inputClass()}
                  aria-label="The category the press sets"
                  value={setting}
                  onChange={(event) => setSetting(event.target.value)}
                >
                  <option value="">Choose a category…</option>
                  {offered.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name}
                    </option>
                  ))}
                </select>
                {/* The bar's leaving is its own press, so this picker names categories only: a
                    sentinel here would be a category id the API would have to refuse. */}
                <Button
                  disabled={ticked.length === 0 || setting === "" || pressRows.isPending}
                  onClick={() =>
                    pressRows.mutate({
                      action: "SET_CATEGORY",
                      ids: chosenIds(),
                      categoryId: setting,
                    })
                  }
                >
                  {`Set for ${String(ticked.length)} rows`}
                </Button>
                <Button
                  variant="quiet"
                  disabled={ticked.length === 0 || pressRows.isPending}
                  onClick={() =>
                    pressRows.mutate({ action: "LEAVE_UNCATEGORIZED", ids: chosenIds() })
                  }
                >
                  {`Leave ${String(ticked.length)} uncategorized`}
                </Button>
              </span>
            </div>
          ) : null}

          <div className="overflow-x-auto">
            {/* The columns are fixed so a shorter description on one page does not move them on the
                next: `table-fixed` reads the widths from this heading row, the description column takes
                what the fixed columns leave, and the last column is only as wide as the picker and its
                two presses need, right-justified so it sits over the pager's buttons below. */}
            <table className="w-full min-w-[64rem] table-fixed border-collapse text-sm">
              <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
                {`All ${String(rows.length)} on this page · the queue holds ${String(held.count)}`}
              </caption>
              <thead>
                <tr className="text-left text-text-muted">
                  {mayWrite ? (
                    <th scope="col" className="w-10 border-b border-line p-2 text-center">
                      {/* `CAT-R40`: the heading's tick is this page's own select-all, and it says so
                          — a press answers the page shown, never a row nobody has looked at. */}
                      <input
                        type="checkbox"
                        aria-label={`Tick all ${String(rows.length)} on this page`}
                        checked={ticked.length === rows.length}
                        onChange={() => {
                          tickOn(ticked.length === rows.length ? [] : rows.map((row) => row.id));
                        }}
                      />
                    </th>
                  ) : null}
                  {[
                    { heading: "Date", amount: false, width: "w-28" },
                    // No width: the description is the column that grows and shrinks with the page.
                    { heading: "What it is", amount: false, width: "" },
                    { heading: "Account", amount: false, width: "w-60" },
                    { heading: "Amount", amount: true, width: "w-28" },
                  ].map((column) => (
                    <th
                      scope="col"
                      className={`border-b border-line p-2 ${column.width} ${column.amount ? "text-right" : ""}`}
                      key={column.heading}
                    >
                      {column.heading}
                    </th>
                  ))}
                  {mayWrite ? (
                    <th scope="col" className="w-80 border-b border-line p-2 text-right">
                      What you can do
                    </th>
                  ) : null}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const reason = refusedRows.get(row.id);
                  const choice = choices[row.id] ?? "";
                  return (
                    // `CAT-R40`: a refused row is marked in its own row, because the refusal is a
                    // fact about that row rather than about the press.
                    <tr key={row.id} className={reason === undefined ? "" : "bg-alert-soft"}>
                      {mayWrite ? (
                        <td className="border-b border-line p-2 text-center">
                          <input
                            type="checkbox"
                            aria-label={`Tick ${row.description}`}
                            checked={ticked.includes(row.id)}
                            onChange={() =>
                              tickOn(
                                ticked.includes(row.id)
                                  ? ticked.filter((each) => each !== row.id)
                                  : [...ticked, row.id],
                              )
                            }
                          />
                        </td>
                      ) : null}
                      <td className="border-b border-line p-2">{postedWords(row.posted_date)}</td>
                      <td className="border-b border-line p-2">
                        <span className="block font-semibold">{row.description}</span>
                        <span className="block text-xs text-text-muted">{sourceWords(row)}</span>
                      </td>
                      <td className="border-b border-line p-2">{row.account_name}</td>
                      <td className="border-b border-line p-2 text-right">
                        <span className="money">{money(row.amount_minor, currency)}</span>
                      </td>
                      {mayWrite ? (
                        <td className="border-b border-line p-2">
                          {reason === undefined ? null : (
                            <span className="mb-2 block text-xs text-alert">{`Refused: ${reason}`}</span>
                          )}
                          <span className="flex flex-wrap items-center justify-end gap-2">
                            {/* `CAT-R25`: *Choose a category…* first and *Leave uncategorized*
                                second, then the set. The Save waits for a change, so neither a
                                category nor a deliberate leaving is recorded by a stray click. */}
                            <select
                              className={inputClass()}
                              aria-label={`Category for ${row.description}`}
                              value={choice}
                              onChange={(event) =>
                                setChoices({ ...choices, [row.id]: event.target.value })
                              }
                            >
                              <option value="">Choose a category…</option>
                              <option value={LEAVE_CHOICE}>Leave uncategorized</option>
                              {offered.map((category) => (
                                <option key={category.id} value={category.id}>
                                  {category.name}
                                </option>
                              ))}
                            </select>
                            {/* `SPD-R37`: the row's two presses are icons that carry their words, and
                                `CAT-R25` still holds — the tick's Save is disabled until the picker
                                leaves *Choose a category…*. The bar's own presses, the picker and the
                                counts keep their words, because a sentence and a count are not a name. */}
                            <IconButton
                              label="Save"
                              skin="primary"
                              disabled={choice === "" || setCategory.isPending}
                              onClick={() => setCategory.mutate({ row, choice })}
                            >
                              <TickGlyph />
                            </IconButton>
                            {/* `CAT-R42`: the row's third press opens the transaction's own editor,
                                which is where a member adds and removes its tags for now. It carries
                                this queue, on this page, so the editor's Save comes back here. */}
                            <IconLink
                              label="Edit"
                              to={`/transactions/${row.id}/edit?from=${encodeURIComponent(theQueueAddress)}`}
                            >
                              <PencilGlyph />
                            </IconLink>
                            <IconButton
                              label="Make a rule"
                              onClick={() =>
                                setMakingRule((open) => (open === row.id ? null : row.id))
                              }
                            >
                              <WandGlyph />
                            </IconButton>
                          </span>
                        </td>
                      ) : null}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {makingRule === null ? null : (
            <div className="mt-4">
              {rows
                .filter((row) => row.id === makingRule)
                .map((row) => (
                  <RuleFromRow
                    key={row.id}
                    row={row}
                    currency={currency}
                    onDone={() => {
                      afterWriting(row.id);
                    }}
                  />
                ))}
            </div>
          )}

          {/* `CAT-R38`: the page, the size, and First / Previous / Next / Last — the one pager all
              three paged tables share, counted in the narrowing's pages rather than the scope's. */}
          <Pager
            number={held.page.number}
            pages={held.page.pages}
            rows={held.page.rows}
            totalCount={held.total_count}
            onPage={walkTo}
            label="The queue, page by page"
            edges
            perPage={perPage}
            sizes={REVIEW_QUEUE_SIZES}
            onSize={readAtSize}
          />
        </Section>
      )}

      {mayWrite ? null : (
        <Section>
          <Banner title="You can read the queue, but not answer it">
            Your role lets you see which transactions are still waiting for a category. Setting one,
            leaving a row uncategorized and making a rule are all refused for you.
          </Banner>
        </Section>
      )}
    </div>
  );
}
