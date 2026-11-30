/**
 * The transaction list: the filters, the month's figures, one row per state, and the acts on a row.
 *
 * `ACC-R35` to `ACC-R38` are the list itself: the order is the API's and the screen does not sort, the
 * count below the table is the count over every page rather than of the rows in hand, and the month's
 * income, spending and net are the API's own figures with the words that say what is in them.
 *
 * Three things the approved mock decides and this screen keeps. Every row state is drawn in place
 * (decision 4): a hand-entered row, a row a file gave, a row left out of reports and a row linked as a
 * transfer are one table with four shapes of row. The delete is offered from the row and undone from a
 * panel beside it (decision 7), rather than behind a question on the way in. And the export is a
 * control on the list which carries the filters the member is looking at (`ACC-R54`).
 *
 * Two limits are stated here rather than discovered later. A row's own facts do not say it is split
 * (`ACC-R18`), so the parts of the rows on this page *with no category of their own* are read to draw
 * the mock's "Split · 2": that is one read per such row, bounded by the page size, and the alternative
 * is the amendment to `ACC-R18` that slice 2.7 named. And the panel of deleted rows holds what *this
 * screen* has deleted since it was opened, because no route lists deleted rows and `002` asks for none
 * (`ACC-R20` is the mark and the restoration): a reloaded page holds no such list.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, useSearchParams } from "react-router";

import {
  type Origin,
  type TransactionFacts,
  type TransactionFilters,
  deleteTransaction,
  dismissTransferSuggestion,
  editTransaction,
  exportCsvHref,
  linkTransfer,
  readAccounts,
  readSplits,
  readTransferSuggestions,
  readTransactions,
  removeTransferLink,
  restoreTransaction,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  Note,
  Pager,
  Placeholder,
  Pill,
  Section,
  Totals,
  TotalsItem,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { DEFAULT_CATEGORIES } from "./categories";
import { categoryWords, money, monthWords, originWords, postedWords } from "./wording";

/** The class a control that navigates wears, so a link and a button look like the same thing. */
const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** The list's filters as the query string carries them, which is how a link can pre-filter the list. */
const FILTER_WORDS = [
  "month",
  "from",
  "to",
  "account_id",
  "category_id",
  "text",
  "amount_from",
  "amount_to",
  "origin",
] as const;
type FilterWord = (typeof FILTER_WORDS)[number];
type Draft = Record<FilterWord, string> & { range: boolean };

const NO_FILTERS: Draft = {
  month: "",
  from: "",
  to: "",
  account_id: "",
  category_id: "",
  text: "",
  amount_from: "",
  amount_to: "",
  origin: "",
  range: false,
};

function filtersOf(params: URLSearchParams): TransactionFilters {
  const page = params.get("page");
  return {
    // The page is asked for only when the address carries one, so a fresh list is one request with
    // no page word in it at all.
    page: page === null ? undefined : Number(page),
    month: params.get("month") ?? undefined,
    date_from: params.get("from") ?? undefined,
    date_to: params.get("to") ?? undefined,
    account_id: params.get("account_id") ?? undefined,
    category_id: params.get("category_id") ?? undefined,
    text: params.get("text") ?? undefined,
    amount_from: params.get("amount_from") ?? undefined,
    amount_to: params.get("amount_to") ?? undefined,
    origin: (params.get("origin") as Origin | null) ?? undefined,
  };
}

function draftOf(params: URLSearchParams): Draft {
  const draft: Draft = { ...NO_FILTERS };
  for (const word of FILTER_WORDS) {
    draft[word] = params.get(word) ?? "";
  }
  draft.range = params.has("from") || params.has("to");
  return draft;
}

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/** One row's category, or the count of its parts: a split row has no category of its own (`ACC-R33`). */
function CategoryCell({ row }: { row: TransactionFacts }): JSX.Element {
  const splits = useQuery({
    queryKey: ["splits", row.id],
    queryFn: () => readSplits(row.id),
    enabled: row.category_id === null,
  });
  if (row.category_id !== null) {
    return <>{categoryWords(row.category_id)}</>;
  }
  const parts = splits.data?.parts.length ?? 0;
  return parts === 0 ? <>—</> : <Pill>{`Split · ${parts}`}</Pill>;
}

/** The row states one list holds, as the pills that say which is which (`ACC-R23`, `ACC-R28`). */
function SourceCell({ row }: { row: TransactionFacts }): JSX.Element {
  return (
    <span className="flex flex-wrap gap-1">
      <Pill>{originWords(row.origin)}</Pill>
      {row.excluded_from_reports ? <Pill>Out of reports</Pill> : null}
      {row.transfer_link_id !== null ? <Pill>Transfer</Pill> : null}
      {row.deleted_at !== null ? <Pill>Deleted</Pill> : null}
    </span>
  );
}

export function TransactionsScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const [params, setParams] = useSearchParams();
  const [draft, setDraft] = useState<Draft>(() => draftOf(params));
  const [deleted, setDeleted] = useState<TransactionFacts[]>([]);

  const filters = filtersOf(params);
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const list = useQuery({
    queryKey: ["transactions", params.toString()],
    queryFn: () => readTransactions(filters),
    // A filter or a page change is a new query, and the rows the member is already reading stay on
    // screen while the next page is on its way: blanking the table on every keystroke of a filter
    // would take the filter bar with it.
    placeholderData: keepPreviousData,
  });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const suggestions = useQuery({
    queryKey: ["transfer-suggestions"],
    queryFn: readTransferSuggestions,
  });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const drop = useMutation({
    mutationFn: (row: TransactionFacts) => deleteTransaction(row.id).then(() => row),
    onSuccess: (row) => {
      setDeleted((held) => [...held, row]);
      afterWriting();
    },
  });
  const bringBack = useMutation({
    mutationFn: (row: TransactionFacts) => restoreTransaction(row.id).then(() => row),
    onSuccess: (row) => {
      setDeleted((held) => held.filter((each) => each.id !== row.id));
      afterWriting();
    },
  });
  const unlink = useMutation({
    mutationFn: (linkId: string) => removeTransferLink(linkId),
    onSuccess: afterWriting,
  });
  const link = useMutation({
    mutationFn: (pair: { a: TransactionFacts; b: TransactionFacts }) =>
      linkTransfer(pair.a.id, pair.b.id),
    onSuccess: afterWriting,
  });
  const dismiss = useMutation({
    mutationFn: (pair: { a: TransactionFacts; b: TransactionFacts }) =>
      dismissTransferSuggestion(pair.a.id, pair.b.id),
    onSuccess: afterWriting,
  });
  const flag = useMutation({
    mutationFn: (row: TransactionFacts) =>
      editTransaction(row.id, {
        payee: row.payee,
        note: row.note,
        category_id: row.category_id,
        excluded_from_reports: !row.excluded_from_reports,
      }),
    onSuccess: afterWriting,
  });

  function apply(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    const next = new URLSearchParams();
    for (const word of FILTER_WORDS) {
      if (draft[word] !== "") {
        next.set(word, draft[word]);
      }
    }
    setParams(next);
  }

  function clear(): void {
    setDraft({ ...NO_FILTERS });
    setParams(new URLSearchParams());
  }

  function walkTo(page: number): void {
    const next = new URLSearchParams(params);
    next.set("page", String(page));
    setParams(next);
  }

  if (list.data === undefined && list.error == null) {
    return (
      <Section>
        <span className="sr-only">Loading the transactions</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const refused = refusalOf(list.error);
  if (refused !== null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Transactions</h1>
        <Banner title="The transactions could not be read" tone="alert">
          {refused}
        </Banner>
        <div>
          <Button onClick={() => void list.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = list.data;
  const names = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one]));
  const month = held?.month ?? null;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="m-0 text-2xl font-semibold">Transactions</h1>
          <p className="mt-1 text-sm text-text-muted">
            Every transaction you may see, newest first, with the month they add up to.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            className="rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text"
            href={exportCsvHref(filters)}
          >
            Export as CSV
          </a>
          <Link
            className="rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text"
            to="/transactions/import"
          >
            Import a file
          </Link>
          {mayWrite ? (
            <Link
              className="rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary"
              to="/transactions/new"
            >
              Add a transaction
            </Link>
          ) : null}
        </div>
      </div>

      <Section>
        <form className="grid grid-cols-1 gap-4 md:grid-cols-3" onSubmit={apply}>
          <Field label="Month" htmlFor="f-month">
            <select
              className={inputClass()}
              id="f-month"
              value={draft.range ? "range" : draft.month}
              onChange={(event) =>
                setDraft({ ...draft, range: event.target.value === "range", month: event.target.value === "range" ? "" : event.target.value })
              }
            >
              <option value="">Any month</option>
              {month === null ? null : (
                <option value={month.month}>{monthWords(month.month)}</option>
              )}
              <option value="range">An explicit date range…</option>
            </select>
          </Field>
          <Field label="Account" htmlFor="f-account">
            <select
              className={inputClass()}
              id="f-account"
              value={draft.account_id}
              onChange={(event) => setDraft({ ...draft, account_id: event.target.value })}
            >
              <option value="">All accounts you may see</option>
              {(accounts.data?.accounts ?? []).map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Category" htmlFor="f-category">
            <select
              className={inputClass()}
              id="f-category"
              value={draft.category_id}
              onChange={(event) => setDraft({ ...draft, category_id: event.target.value })}
            >
              <option value="">All categories</option>
              {DEFAULT_CATEGORIES.map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
              {/* `ACC-R33`: a split row carries no category of its own, so it is asked for by name. */}
              <option value="none">No category</option>
            </select>
          </Field>
          <Field label="Source" htmlFor="f-origin">
            <select
              className={inputClass()}
              id="f-origin"
              value={draft.origin}
              onChange={(event) => setDraft({ ...draft, origin: event.target.value })}
            >
              <option value="">Any source</option>
              <option value="MANUAL">Entered by hand</option>
              <option value="IMPORT">Imported from a file</option>
              <option value="SYNC">Synced from a bank</option>
            </select>
          </Field>
          {draft.range ? (
            <>
              <Field label="From" htmlFor="f-from">
                <input
                  className={inputClass()}
                  id="f-from"
                  type="date"
                  value={draft.from}
                  onChange={(event) => setDraft({ ...draft, from: event.target.value })}
                />
              </Field>
              <Field label="To" htmlFor="f-to">
                <input
                  className={inputClass()}
                  id="f-to"
                  type="date"
                  value={draft.to}
                  onChange={(event) => setDraft({ ...draft, to: event.target.value })}
                />
              </Field>
            </>
          ) : null}
          <Field label="Find in the description, payee or note" htmlFor="f-text">
            <input
              className={inputClass()}
              id="f-text"
              value={draft.text}
              onChange={(event) => setDraft({ ...draft, text: event.target.value })}
            />
          </Field>
          <Field label="Amount from" htmlFor="f-amount-from">
            <input
              className={inputClass()}
              id="f-amount-from"
              value={draft.amount_from}
              onChange={(event) => setDraft({ ...draft, amount_from: event.target.value })}
            />
          </Field>
          <Field label="Amount to" htmlFor="f-amount-to">
            <input
              className={inputClass()}
              id="f-amount-to"
              value={draft.amount_to}
              onChange={(event) => setDraft({ ...draft, amount_to: event.target.value })}
            />
          </Field>
          <div className="flex items-end gap-2">
            <Button type="submit">Apply filters</Button>
            <Button variant="quiet" onClick={clear}>
              Clear
            </Button>
          </div>
        </form>
        <Note>
          Filters combine: every one of them narrows the same list (`ACC-R36`). The count below the
          table is the count of matches over every page, not of the rows on this one, and the export
          writes exactly this selection (`ACC-R54`).
        </Note>
      </Section>

      {month === null ? null : (
        <Section>
          <Totals>
            <TotalsItem
              label={`${monthWords(month.month)} · the month's own figure`}
              value={`${month.counted} rows`}
            />
            <TotalsItem
              label="Income"
              value={money(month.income_minor, month.currency)}
              tone="positive"
            />
            <TotalsItem
              label="Spending"
              value={money(month.spending_minor, month.currency)}
              tone="alert"
            />
            <TotalsItem label="Net" value={money(month.net_minor, month.currency)} />
          </Totals>
          <Note>
            Income and spending are summed from these transactions, in minor units, and the same month
            answers the dashboard with the same figure (`ACC-R38`). They are the month's own rather
            than this selection's, and `ACC-R37` keeps every one of them inside the accounts and rows
            you may read.
          </Note>
          <Note>
            <strong className="text-text">Not counted:</strong> a row marked out of reports, which is
            still in the list and in the balance (`ACC-R23`), and both halves of a transfer, which are
            still in each account&apos;s list and balance (`ACC-R28`).
          </Note>
        </Section>
      )}

      {held === undefined || held.total_count === 0 ? (
        <Section>
          <Placeholder title="No transactions match these filters">
            <p>Nothing was recorded in this account, month and amount range.</p>
            <div className="mt-4 flex justify-center gap-2">
              <Button variant="quiet" onClick={clear}>
                Clear the filters
              </Button>
              {mayWrite ? (
                <Link className={LINK_BUTTON} to="/transactions/new">
                  Add a transaction
                </Link>
              ) : null}
            </div>
          </Placeholder>
        </Section>
      ) : (
        <Section>
          <table className="w-full min-w-[48rem] border-collapse text-sm">
            <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
              Transactions, newest posted first
            </caption>
            <thead>
              <tr className="text-left text-text-muted">
                {["Date", "Description", "Account", "Category", "Source", "Amount", "Actions"].map(
                  (heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {held.transactions.map((row) => (
                <tr key={row.id}>
                  <td className="border-b border-line p-2">{postedWords(row.posted_date)}</td>
                  <td className="border-b border-line p-2">
                    <span className="font-semibold">{row.description}</span>
                    {row.payee === null ? null : (
                      <span className="block text-xs text-text-muted">{`payee: ${row.payee}`}</span>
                    )}
                    {row.note === null ? null : (
                      <span className="block text-xs text-text-muted">{`note: ${row.note}`}</span>
                    )}
                    {row.import_file_name === null ? null : (
                      <span className="block text-xs text-text-muted">
                        {`from ${row.import_file_name} · the date, amount and description are the file's`}
                      </span>
                    )}
                    {row.excluded_from_reports ? (
                      <span className="block text-xs text-text-muted">left out of reports</span>
                    ) : null}
                  </td>
                  <td className="border-b border-line p-2">
                    {names.get(row.account_id)?.name ?? row.account_id}
                  </td>
                  <td className="border-b border-line p-2">
                    <CategoryCell row={row} />
                  </td>
                  <td className="border-b border-line p-2">
                    <SourceCell row={row} />
                  </td>
                  <td className="border-b border-line p-2 text-right">
                    <span className="money">{money(row.amount_minor, currency)}</span>
                  </td>
                  <td className="border-b border-line p-2">
                    {mayWrite ? (
                      <span className="flex flex-wrap gap-2">
                        <Link className={LINK_BUTTON} to={`/transactions/${row.id}/edit`}>
                          {row.origin === "MANUAL" ? "Edit" : "Categorise"}
                        </Link>
                        <Link className={LINK_BUTTON} to={`/transactions/${row.id}/split`}>
                          Split
                        </Link>
                        {row.transfer_link_id === null ? null : (
                          <Button
                            variant="quiet"
                            onClick={() => unlink.mutate(row.transfer_link_id as string)}
                          >
                            Unlink
                          </Button>
                        )}
                        {row.excluded_from_reports ? (
                          <Button variant="quiet" onClick={() => flag.mutate(row)}>
                            Include
                          </Button>
                        ) : null}
                        <Button variant="quiet" onClick={() => drop.mutate(row)}>
                          Delete
                        </Button>
                      </span>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager
            number={held.page.number}
            pages={held.page.pages}
            rows={held.page.rows}
            totalCount={held.total_count}
            onPage={walkTo}
          />
        </Section>
      )}

      {(suggestions.data?.suggestions ?? []).length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">A transfer we found</h2>
          <div className="flex flex-col gap-4">
            {(suggestions.data?.suggestions ?? []).map((found) => {
              const pair = { a: found.transaction_a, b: found.transaction_b };
              return (
                <div
                  className="flex flex-col gap-3"
                  key={`${found.transaction_a.id}-${found.transaction_b.id}`}
                >
                  {[pair.a, pair.b].map((side) => (
                    <div className="flex items-center justify-between gap-4" key={side.id}>
                      <span>
                        <span className="block font-semibold">
                          {`${names.get(side.account_id)?.name ?? side.account_id} · ${postedWords(side.posted_date)}`}
                        </span>
                        <span className="block text-xs text-text-muted">{side.description}</span>
                      </span>
                      <span className="money">{money(side.amount_minor, currency)}</span>
                    </div>
                  ))}
                  <div className="flex gap-2">
                    <Button onClick={() => link.mutate(pair)}>Link as a transfer</Button>
                    <Button variant="quiet" onClick={() => dismiss.mutate(pair)}>
                      Dismiss
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
          <Note>
            The two amounts are exact opposites, the accounts differ and the dates are within three
            days. Spendle suggests, and never links on its own (`ACC-R30`). While they are linked both
            rows stay in their accounts&apos; lists and balances, and neither counts as income or
            spending (`ACC-R28`).
          </Note>
        </Section>
      )}

      {deleted.length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Recently deleted</h2>
          <table className="w-full min-w-[32rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Date", "Description", "Amount", "Actions"].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {deleted.map((row) => (
                <tr key={row.id}>
                  <td className="border-b border-line p-2">{postedWords(row.posted_date)}</td>
                  <td className="border-b border-line p-2">{row.description}</td>
                  <td className="border-b border-line p-2 text-right">
                    <span className="money">{money(row.amount_minor, currency)}</span>
                  </td>
                  <td className="border-b border-line p-2">
                    <Button variant="quiet" onClick={() => bringBack.mutate(row)}>
                      Undo the delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Note>
            A delete is reversible: the row is marked deleted, it leaves the list and the balance, and
            undoing it brings every value back as it was. The audit trail keeps both acts
            (`ACC-R20`). This panel holds the rows this page has deleted since it was opened, because
            nothing in `002` asks for a route that lists deleted rows.
          </Note>
        </Section>
      )}
    </div>
  );
}
