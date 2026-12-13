/**
 * The transaction list: the filters, the month's figures, one row per state, and the acts on a row.
 *
 * `ACC-R35` to `ACC-R38` are the list itself: the order is the API's and the screen does not sort, the
 * count below the table is the count over every page rather than of the rows in hand, and the month's
 * income, spending and net are the API's own figures with the words that say what is in them.
 *
 * **The *Description* column takes the table's spare width** (the user's request of 2026-12-12, drawn
 * in `docs/mocks/phase-18-review-rows-and-list-columns/`): the acts on a row are as wide as their own
 * controls and the last of them sits at the table's right edge, and every other column holds its words
 * on one line, so the spare width comes from the table rather than from a neighbour left below its own
 * words. The *Recently deleted* panel below the list is drawn the same way.
 *
 * Three things the approved mock decides and this screen keeps. Every row state is drawn in place
 * (decision 4): a hand-entered row, a row a file gave, a row left out of reports and a row linked as a
 * transfer are one table with four shapes of row. The delete is offered from the row and undone from a
 * panel beside it (decision 7), rather than behind a question on the way in. And the export is a
 * control on the list which carries the filters the member is looking at (`ACC-R54`).
 *
 * **The transfer suggestions are not on this screen any more** (`NAV-R08`): the pairs are read and
 * answered at `/accounts/review`, under the Accounts destination, because a suggested pair is about two
 * accounts and a movement between them rather than a kind of transaction. Their table is unchanged —
 * `TransferSuggestions.tsx`, `ACC-R57` and `ACC-R58` — and only the page it is mounted on moved. What
 * this screen keeps is the list itself, and its own pager, which offers First and Last as well as the
 * size the member wants a page to hold (`ACC-R35`).
 *
 * **Both ends of a paid-through pair are marked (`ACC-R78`, `ACC-R75`).** Each wears the *Paid through*
 * pill, and each names the account at the other end in a sub line — the purchase *Paid with* the
 * funding's account, the funding *Paid through* the wallet — which is the one thing a row's own answer
 * does not carry: `ACC-R18` gives a row its own facts, so the other end's account, amount and date come
 * from the pair's own read (`ACC-R79`), made once for each marked row and bounded by the page size, the
 * same shape the list already uses for a split row's count. Each end offers *Open pair*, which opens
 * `/transactions/pair/{link_id}`, and *Unlink*; **neither offers its delete while the link stands**,
 * because `ACC-R75` refuses it and a control that cannot work is not drawn.
 *
 * **The alert icon's *Unlink* asks first (`ACC-R71`, `ACC-R27`, `ACC-R75`).** The press sends nothing: it
 * opens the confirmation the drawings draw — the transfer's of
 * `docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html` and the purchase's of
 * `docs/mocks/phase-22-paid-through/confirm-and-wallet.html` — which names the act and says what happens
 * to the two transactions, and the act is that dialog's own press. Its skin is the alert one, because the
 * control that opened it wears the alert one, and its refusal is drawn inside the dialog where the act
 * was asked. Which of the two acts it is is held with the link, because the two are two acts of two
 * routes.
 *
 * Two limits are stated here rather than discovered later. A row's own facts do not say it is split
 * (`ACC-R18`), so the parts of the rows on this page *with no category of their own* are read to draw
 * the mock's "Split · 2": that is one read per such row, bounded by the page size, and the alternative
 * is the amendment to `ACC-R18` that slice 2.7 named. And the panel of deleted rows holds what *this
 * screen* has deleted since it was opened, because no route lists deleted rows and `002` asks for none
 * (`ACC-R20` is the mark and the restoration): a reloaded page holds no such list.
 *
 * Three more, of this slice. A marked row whose pair read has not answered — or has failed, which is
 * what happens when the pair was unlinked in another tab — draws its pill and no sub line, because the
 * account at the other end is the pair's to answer and this screen will not invent one. A transfer's row
 * keeps the *Open pair* the drawing gives it drawn and unbuilt, and keeps its *Delete*: `ACC-R78` is
 * about a paid-through link, and the press would need a read of a transfer link and a page of an
 * opposite-amount pair, which no requirement names (`ACC-R29` gives only the removal). And the wallet's
 * account carries the drawn wallet in front of its name with the word *Wallet* beside it, because the
 * drawing marks the type and `SPD-R34` will not let a fact be carried by a drawing alone.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, useSearchParams } from "react-router";

import {
  type AccountFacts,
  type Origin,
  type TransactionFacts,
  type TransactionFilters,
  TRANSACTION_PAGE_SIZES,
  TRANSACTIONS_PER_PAGE,
  deleteTransaction,
  editTransaction,
  exportCsvHref,
  readAccounts,
  readPaidThroughLink,
  readSplits,
  readTransactions,
  removePaidThroughLink,
  removeTransferLink,
  restoreTransaction,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { readTags } from "../../lib/api/tags";
import {
  Banner,
  Button,
  Field,
  IconButton,
  IconLink,
  Note,
  Pager,
  Placeholder,
  Pill,
  Section,
  Totals,
  TotalsItem,
  inputClass,
} from "../../components/ui/primitives";
import {
  IncludeGlyph,
  OpenPairGlyph,
  PencilGlyph,
  SplitGlyph,
  TrashGlyph,
  UnlinkGlyph,
} from "../../app/icons";
import { useViewer } from "../identity/useViewer";
import { tagAfterCategoryChange } from "../tags/inScope";
import { AccountName } from "./AccountName";
import { useCategoryList } from "./categories";
import { ConfirmDialog } from "./ConfirmDialog";
import { UNLINK_WORDS, type UnlinkKind } from "./linkWording";
import { TagFilter } from "./TagFilter";
import { money, monthWords, originWords, postedWords } from "./wording";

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
  "tag_id",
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
  tag_id: "",
  text: "",
  amount_from: "",
  amount_to: "",
  origin: "",
  range: false,
};

function filtersOf(params: URLSearchParams): TransactionFilters {
  const page = params.get("page");
  const perPage = params.get("per_page");
  return {
    // The page and its size are asked for only when the address carries them, so a fresh list is one
    // request with neither word in it at all, and the API answers it twenty rows at a time.
    page: page === null ? undefined : Number(page),
    per_page: perPage === null ? undefined : Number(perPage),
    month: params.get("month") ?? undefined,
    date_from: params.get("from") ?? undefined,
    date_to: params.get("to") ?? undefined,
    account_id: params.get("account_id") ?? undefined,
    category_id: params.get("category_id") ?? undefined,
    tag_id: params.get("tag_id") ?? undefined,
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

/**
 * One row's *Description* cell: the description, and under it the facts the row carries of its own.
 *
 * `ACC-R35` for the list and `ACC-R20` for the *Recently deleted* panel below it, which is drawn as the
 * list is: one component, so the same row reads the same way in both, and what a deleted row shows is
 * what the undo brings back. The sub-lines are the row's own — its payee, its note, and whether it is
 * left out of reports (`ACC-R23`).
 */
function DescriptionCell({
  row,
  names,
  currency,
}: {
  row: TransactionFacts;
  names: Map<string, AccountFacts>;
  currency: string;
}): JSX.Element {
  return (
    <td className="border-b border-line p-2 whitespace-normal">
      <span className="font-semibold">{row.description}</span>
      <PaidThroughLine row={row} names={names} currency={currency} />
      {row.payee === null ? null : (
        <span className="block text-xs text-text-muted">{`payee: ${row.payee}`}</span>
      )}
      {row.note === null ? null : (
        <span className="block text-xs text-text-muted">{`note: ${row.note}`}</span>
      )}
      {row.excluded_from_reports ? (
        <span className="block text-xs text-text-muted">left out of reports</span>
      ) : null}
    </td>
  );
}

/**
 * `ACC-R78`: the account at the other end of a paid-through link, in the words the drawing uses.
 *
 * The row's own answer names the link and the end and nothing of the other row (`ACC-R18` gives a row
 * its own facts), so the other end's account — and, for the purchase, the other row's amount and date —
 * come from the pair's own read (`ACC-R79`). It is one read for each marked row, and the two ends of one
 * pair share it, because both name the same link. Until it answers, and if it fails, the row keeps its
 * pill and draws no sub line: the other end is the pair's to answer and this screen does not invent one.
 */
function PaidThroughLine({
  row,
  names,
  currency,
}: {
  row: TransactionFacts;
  names: Map<string, AccountFacts>;
  currency: string;
}): JSX.Element | null {
  const end = row.paid_through ?? null;
  const pair = useQuery({
    queryKey: ["paid-through", end?.link_id ?? ""],
    queryFn: () => readPaidThroughLink(end?.link_id ?? ""),
    enabled: end !== null,
  });
  const other =
    end === null || pair.data === undefined
      ? null
      : end.is_funding
        ? pair.data.purchase
        : pair.data.funding;
  if (end === null || other === null) {
    return null;
  }
  const name = names.get(other.account_id)?.name ?? other.account_id;
  return (
    <span className="block text-xs text-text-muted">
      {end.is_funding
        ? `Paid through ${name} · not counted as spending`
        : `Paid with ${name} · ${money(other.amount_minor, currency)} on ${postedWords(other.posted_date)}`}
    </span>
  );
}

/** One row's category, or the count of its parts: a split row has no category of its own (`ACC-R33`). */
function CategoryCell({ row }: { row: TransactionFacts }): JSX.Element {
  const categories = useCategoryList();
  const splits = useQuery({
    queryKey: ["splits", row.id],
    queryFn: () => readSplits(row.id),
    enabled: row.category_id === null,
  });
  if (row.category_id !== null) {
    return <>{categories.nameOf(row.category_id)}</>;
  }
  const parts = splits.data?.parts.length ?? 0;
  return parts === 0 ? <>—</> : <Pill>{`Split · ${parts}`}</Pill>;
}

/** The row states one list holds, as the pills that say which is which (`ACC-R23`, `ACC-R28`). */
function SourceCell({ row }: { row: TransactionFacts }): JSX.Element {
  const end = row.paid_through ?? null;
  return (
    <span className="flex flex-wrap gap-1">
      <Pill>{originWords(row.origin)}</Pill>
      {row.excluded_from_reports ? <Pill>Out of reports</Pill> : null}
      {row.transfer_link_id !== null ? <Pill>Transfer</Pill> : null}
      {/* `ACC-R78`: the mark of an end of a paid-through pair, which is a word rather than a colour
          (`SPD-R34`) and says which kind of link the row is in. */}
      {end === null ? null : <Pill>Paid through</Pill>}
      {row.deleted_at !== null ? <Pill>Deleted</Pill> : null}
    </span>
  );
}

/**
 * The acts a row offers: edit, split, the pair it is an end of, the unlink of either kind, include and
 * delete (`SPD-R37`, `ACC-R27`, `ACC-R75`, `ACC-R78`).
 *
 * It is its own component because `ACC-R78` adds two acts to the row and the rule about them is a rule
 * about the row as a whole: an end of a paid-through pair offers *Open pair* and *Unlink* and **no**
 * delete, because `ACC-R75` refuses the delete while the link stands and a control that cannot work is
 * not drawn. A transfer's row keeps the *Open pair* the drawing gives it drawn and unbuilt — no
 * requirement names a read of a transfer link — and keeps its delete, which the API refuses
 * (`ACC-R28` is the figures and `ACC-R29` the removal).
 */
function RowActs({
  row,
  mayWrite,
  onDelete,
  onUnlink,
  onInclude,
}: {
  row: TransactionFacts;
  mayWrite: boolean;
  onDelete: (row: TransactionFacts) => void;
  onUnlink: (ask: { kind: UnlinkKind; linkId: string }) => void;
  onInclude: (row: TransactionFacts) => void;
}): JSX.Element | null {
  if (!mayWrite) {
    return null;
  }
  const paidThrough = row.paid_through ?? null;
  return (
    // `SPD-R37`: every act in a row is an icon, and each carries its words as its accessible name and
    // its tooltip. *Edit* reads the same for a row entered by hand and a row a bank sent (`ACC-R21`,
    // `ACC-R22`): the screen shows the three values a locked row does not offer rather than naming
    // itself after a subset.
    <span className="flex flex-nowrap gap-2">
      <IconLink label="Edit" to={`/transactions/${row.id}/edit`}>
        <PencilGlyph />
      </IconLink>
      <IconLink label="Split" to={`/transactions/${row.id}/split`}>
        <SplitGlyph />
      </IconLink>
      {paidThrough === null ? null : (
        <IconLink label="Open pair" to={`/transactions/pair/${paidThrough.link_id}`}>
          <OpenPairGlyph />
        </IconLink>
      )}
      {row.transfer_link_id === null && paidThrough === null ? null : (
        <IconButton
          label="Unlink"
          skin="danger"
          onClick={() =>
            onUnlink(
              paidThrough === null
                ? { kind: "transfer", linkId: row.transfer_link_id as string }
                : { kind: "paid_through", linkId: paidThrough.link_id },
            )
          }
        >
          <UnlinkGlyph />
        </IconButton>
      )}
      {row.excluded_from_reports ? (
        <IconButton label="Include" onClick={() => onInclude(row)}>
          <IncludeGlyph />
        </IconButton>
      ) : null}
      {paidThrough === null ? (
        <IconButton label="Delete" skin="danger" onClick={() => onDelete(row)}>
          <TrashGlyph />
        </IconButton>
      ) : null}
    </span>
  );
}

export function TransactionsScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const [params, setParams] = useSearchParams();
  const [draft, setDraft] = useState<Draft>(() => draftOf(params));
  const [deleted, setDeleted] = useState<TransactionFacts[]>([]);
  // `ACC-R61`: the row a delete would remove, held while the confirmation is open.
  const [deleting, setDeleting] = useState<TransactionFacts | null>(null);
  // `ACC-R71`: the link an alert icon's *Unlink* would take away, and which kind of link it is — the
  // two kinds are two acts of two routes, and each has its own words — held while the confirmation is
  // open, with the refusal it met, which is the dialog's own because that is where the act was asked.
  const [unlinking, setUnlinking] = useState<{ kind: UnlinkKind; linkId: string } | null>(null);
  const [unlinkRefusal, setUnlinkRefusal] = useState<string | null>(null);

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
  // The filter offers the household's own categories and nothing else (`ACC-R36`): the list the queue's
  // own picker offers, because a category a member can set in one place must be a category they can
  // search for in the other.
  const categories = useCategoryList();
  // `TAG-R06`: the tag set every member reads the same, and the one read behind the filter's Tag
  // dropdown. It is read here rather than inside the dropdown so that the bar itself can drop a tag
  // the category just chosen has put out of scope (`TAG-R22`).
  const tags = useQuery({ queryKey: ["tags"], queryFn: readTags });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const drop = useMutation({
    mutationFn: (row: TransactionFacts) => deleteTransaction(row.id).then(() => row),
    onSuccess: (row) => {
      setDeleted((held) => [...held, row]);
      setDeleting(null);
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
    mutationFn: (ask: { kind: UnlinkKind; linkId: string }) =>
      ask.kind === "transfer" ? removeTransferLink(ask.linkId) : removePaidThroughLink(ask.linkId),
    onSuccess: () => {
      // The link is gone, so the confirmation has nothing left to ask about.
      setUnlinking(null);
      setUnlinkRefusal(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      // `ACC-R71`: the refusal is drawn inside the confirmation that asked for the act.
      setUnlinkRefusal(error instanceof ApiError ? error.message : null);
    },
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
    setParams(keepTheSize(next));
  }

  /**
   * `TAG-R22`: the Tag dropdown follows the chosen category, so a tag the new category does not tie is
   * dropped rather than left in a control that cannot draw it — the bar would otherwise read *Any tag*
   * while sending a tag, and the two narrowings would disagree.
   */
  function changeCategory(chosen: string): void {
    setDraft((held) => ({
      ...held,
      category_id: chosen,
      tag_id: tagAfterCategoryChange(tags.data?.tags ?? [], chosen, held.tag_id),
    }));
  }

  function clear(): void {
    setDraft({ ...NO_FILTERS });
    setParams(keepTheSize(new URLSearchParams()));
  }

  function keepTheSize(into: URLSearchParams): URLSearchParams {
    // A size is not a filter: a member who chose a hundred rows a page keeps them while they narrow
    // the list and while they clear the filters again (`ACC-R35`).
    const size = params.get("per_page");
    if (size !== null) {
      into.set("per_page", size);
    }
    return into;
  }

  function walkTo(page: number): void {
    const next = new URLSearchParams(params);
    next.set("page", String(page));
    setParams(next);
  }

  function readAtSize(size: number): void {
    const next = new URLSearchParams(params);
    next.set("per_page", String(size));
    // A size of its own is a list of its own: page 47 of twenty-row pages is not page 47 of
    // five-hundred-row pages, so a new size starts at the first page.
    next.delete("page");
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
          <p className="mt-1 text-sm text-text-muted">All your transactions, newest first.</p>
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
          {/* The request of 2026-12-12 names the bar's three rows: Month, Account and the description
              search; Source, Category and Tag; the amount range and the two presses. The two dates of
              an explicit range are the Month control's own replacement — the member chose *An
              explicit date range…* in it — so they stand beside it rather than at the far end of the
              bar, and they are drawn only while that choice is held, so the rows are exactly the rows
              the request names whenever the bar is in its ordinary state. */}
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
          <Field label="Find in the description, payee or note" htmlFor="f-text">
            <input
              className={inputClass()}
              id="f-text"
              value={draft.text}
              onChange={(event) => setDraft({ ...draft, text: event.target.value })}
            />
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
          <Field label="Category" htmlFor="f-category">
            <select
              className={inputClass()}
              id="f-category"
              value={draft.category_id}
              onChange={(event) => changeCategory(event.target.value)}
            >
              <option value="">All categories</option>
              {categories.choices.map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
              {/* `ACC-R33`: a split row carries no category of its own, so it is asked for by name. */}
              <option value="none">No category</option>
            </select>
          </Field>
          {/* `TAG-R22`: one tag, and the options follow the category chosen beside them. */}
          <TagFilter
            id="f-tag"
            chosenCategory={draft.category_id}
            tags={tags.data?.tags ?? []}
            value={draft.tag_id}
            onChange={(tagId) => setDraft({ ...draft, tag_id: tagId })}
          />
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
          <table className="w-full min-w-[48rem] whitespace-nowrap border-collapse text-sm">
            <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
              Transactions, newest posted first
            </caption>
            <thead>
              <tr className="text-left text-text-muted">
                {[
                  { heading: "Date", extra: "" },
                  // `ACC-R35`: the description is the column that takes the width the other columns
                  // leave, so the acts column is as wide as its own controls and no wider.
                  { heading: "Description", extra: " w-full" },
                  { heading: "Account", extra: "" },
                  { heading: "Category", extra: "" },
                  { heading: "Source", extra: "" },
                  { heading: "Amount", extra: " text-right" },
                  // The acts column holds no space after its last press, so the table's right edge is
                  // the last control's own.
                  { heading: "Actions", extra: " pr-0" },
                ].map((column) => (
                  <th
                    scope="col"
                    className={`border-b border-line p-2${column.extra}`}
                    key={column.heading}
                  >
                    {column.heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {held.transactions.map((row) => (
                <tr key={row.id}>
                  <td className="border-b border-line p-2">{postedWords(row.posted_date)}</td>
                  <DescriptionCell row={row} names={names} currency={currency} />
                  <td className="border-b border-line p-2">
                    <AccountName account={names.get(row.account_id)} id={row.account_id} />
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
                  <td className="border-b border-line p-2 pr-0">
                    <RowActs
                      row={row}
                      mayWrite={mayWrite}
                      onDelete={setDeleting}
                      onUnlink={(ask) => {
                        setUnlinkRefusal(null);
                        setUnlinking(ask);
                      }}
                      onInclude={(one) => flag.mutate(one)}
                    />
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
            label="The transactions, page by page"
            edges
            perPage={filters.per_page ?? TRANSACTIONS_PER_PAGE}
            sizes={TRANSACTION_PAGE_SIZES}
            onSize={readAtSize}
          />
        </Section>
      )}

      {deleted.length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Recently deleted</h2>
          <table className="w-full min-w-[32rem] whitespace-nowrap border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {[
                  { heading: "Date", extra: "" },
                  // The same treatment the list's own table takes: the description takes the width
                  // the other columns leave, and the acts column holds no space after its last press.
                  { heading: "Description", extra: " w-full" },
                  { heading: "Amount", extra: " text-right" },
                  { heading: "Actions", extra: " pr-0" },
                ].map((column) => (
                  <th
                    scope="col"
                    className={`border-b border-line p-2${column.extra}`}
                    key={column.heading}
                  >
                    {column.heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {deleted.map((row) => (
                <tr key={row.id}>
                  <td className="border-b border-line p-2">{postedWords(row.posted_date)}</td>
                  <DescriptionCell row={row} names={names} currency={currency} />
                  <td className="border-b border-line p-2 text-right">
                    <span className="money">{money(row.amount_minor, currency)}</span>
                  </td>
                  <td className="border-b border-line p-2 pr-0">
                    <Button variant="quiet" onClick={() => bringBack.mutate(row)}>
                      Undo the delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Note>
            A delete is reversible: the row leaves the list and the balance, and undoing it brings
            every value back as it was. This panel holds the rows deleted since you opened the page;
            reload it and the list starts again.
          </Note>
        </Section>
      )}
      {/* `ACC-R61`: the row's own Delete opens this, and the act is the dialog's own press. The row is
          named field by field rather than described, so a member who has read the wrong row of a
          crowded day can see that before they press; there is nothing to type, because a delete is
          reversible (`ACC-R20`) and the undo is the panel below. */}
      {deleting === null ? null : (
        <ConfirmDialog
          title="Delete this transaction?"
          body="This is the row the press would remove. Nothing has been deleted yet."
          summary={
            <dl className="my-4 grid grid-cols-[9rem_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-text-muted">Date</dt>
              <dd className="m-0">{postedWords(deleting.posted_date)}</dd>
              <dt className="text-text-muted">Description</dt>
              <dd className="m-0">{deleting.description}</dd>
              {deleting.payee === null ? null : (
                <>
                  <dt className="text-text-muted">Payee</dt>
                  <dd className="m-0">{deleting.payee}</dd>
                </>
              )}
              <dt className="text-text-muted">Account</dt>
              <dd className="m-0">
                {names.get(deleting.account_id)?.name ?? deleting.account_id}
              </dd>
              <dt className="text-text-muted">Category</dt>
              <dd className="m-0">
                <CategoryCell row={deleting} />
              </dd>
              <dt className="text-text-muted">Amount</dt>
              <dd className="money m-0">{money(deleting.amount_minor, currency)}</dd>
            </dl>
          }
          confirmLabel="Delete"
          confirmSkin="danger"
          pending={drop.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => drop.mutate(deleting)}
        />
      )}

      {/* `ACC-R71`, `ACC-R27` and `ACC-R75`: the row's own alert icon sends nothing, and this dialog's
          own press is the act. The words are the drawings' own — the transfer's of
          `docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html` and the purchase's
          of `docs/mocks/phase-22-paid-through/confirm-and-wallet.html` — and the skin is the alert one,
          because the control that opened it wears the alert one (decision 3 of the amendment's section
          5). */}
      {unlinking === null ? null : (
        <ConfirmDialog
          title={UNLINK_WORDS[unlinking.kind].title}
          body={UNLINK_WORDS[unlinking.kind].body}
          confirmLabel={UNLINK_WORDS[unlinking.kind].confirm}
          confirmSkin="danger"
          refusal={unlinkRefusal}
          pending={unlink.isPending}
          onCancel={() => {
            setUnlinking(null);
            setUnlinkRefusal(null);
          }}
          onConfirm={() => unlink.mutate(unlinking)}
        />
      )}
    </div>
  );
}
