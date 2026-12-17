/**
 * One account: its balance, its recent rows, who may see it, and the two acts that end it.
 *
 * `ACC-R16` is the balance and its times. `ACC-R04`, `R09` and `R10` are the visibility panel: only
 * the owning member changes what an account's visibility is, and while it is private the members it
 * has been opened to are listed and can be taken off it — `ACC-R10` gives that to the owner or to an
 * Owner of the household. `ACC-R06`, `R08` and `R59` are the archive and the delete, and a refusal is
 * the API's own sentence because only the API knows which rule stopped it (a row behind it, or a
 * transfer link).
 *
 * Three things this screen keeps from the amendment of 2026-12-07
 * (`docs/amendments/002-accounts-transactions-confirmed-acts-a-paged-account-and-edit.md`).
 *
 * **`ACC-R60`: the rows are the list's own read, scoped to this account.** The panel reads
 * `GET /api/transactions` with `account_id`, so it has `ACC-R35`'s page and page size and `ACC-R36`'s
 * narrowings without a second paging read existing, and it opens at twenty because that is the size a
 * read that names none gets. It is read-only: no tick, no act on a row, no select-all and no bulk
 * press, because the acts on a row live in the list, where the row is read whole. The account route
 * that `ACC-S12`/`ACC-S13` prove is still there and is no longer what this panel calls.
 *
 * **`ACC-R59`: neither ending act is sent by one press.** Each opens `ConfirmDialog`, which names the
 * account and keeps the act's own control unavailable until the act's own label has been typed — the
 * two routes are untouched, one request each, and a client that never draws this screen is as free of
 * the typed words as the amendment says.
 *
 * **`ACC-R71` adds the third act that removes something on this screen**: taking a member's access away.
 * The grants row's *Remove* sends nothing and opens a confirmation that names the member, and the act is
 * that dialog's own press. The two ending acts are drawn by `AccountEndingDialog`, which the accounts
 * list's own *Archive* also opens, because `ACC-R71` makes the list's press the same act with the same
 * words (`docs/amendments/000-vision-an-act-that-removes-asks-first.md`).
 *
 * **And the visibility's Save sits on the select's own line.** The field's hint is outside the row
 * rather than inside the field, which is what puts the two on one line instead of the button at the
 * foot of the field.
 *
 * The panel of balance snapshots that `account.html` draws is **not** here: no route reads an
 * account's snapshots, and `ACC-R14` is a rule about which one counts rather than a requirement for a
 * list of them. Decision 3 of the mock sheet names exactly this as the alternative, so the screen
 * shows the balance in use with when it was taken and stops there. The slice's note has both this and
 * the missing unarchive.
 *
 * `ACC-R63` and `ACC-R64` are the amendment of 2026-12-09
 * (`docs/amendments/002-accounts-transactions-rename-an-account.md`). **The name is the member's own:**
 * one field and one Save, drawn for the member who owns the account or for an Owner of the household —
 * `ACC-R10`'s rule for a grant, not `ACC-R04`'s owner-only visibility — and for nobody else, and not at
 * all while the account is archived, which keeps the name it was archived with (`ACC-R06`). **And a
 * linked account's page says what its bank calls it:** `ACC-R64`'s reported name, drawn under the
 * member's own name as a fact and never as a second name to act on, with no line at all for a manual
 * account.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import {
  type FeedConnectionFacts,
  type GrantFacts,
  type Origin,
  type TransactionFilters,
  type Visibility,
  TRANSACTION_PAGE_SIZES,
  TRANSACTIONS_PER_PAGE,
  archiveAccount,
  changeVisibility,
  deleteAccount,
  grantAccess,
  readAccount,
  readAccountFeed,
  readGrants,
  readTransactions,
  renameAccount,
  revokeAccess,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { serviceWords } from "../connections/services";
import { readMembers } from "../../lib/api/identity";
import { readTags } from "../../lib/api/tags";
import {
  Banner,
  Button,
  Field,
  Note,
  Pager,
  Pill,
  Section,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { tagAfterCategoryChange } from "../tags/inScope";
import { useCategoryList } from "./categories";
import { AccountEndingDialog } from "./AccountEndingDialog";
import { ConfirmDialog } from "./ConfirmDialog";
import { TagFilter } from "./TagFilter";
import {
  money,
  moment,
  originWords,
  ownerWords,
  postedWords,
  typeWords,
  visibilityWords,
} from "./wording";

const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/**
 * The panel's own narrowings, as the address carries them: `ACC-R36`'s five, and no month — the month
 * is the list's own figure and its own default (`ACC-R38`), and this panel is one account.
 */
const FILTER_WORDS = [
  "text",
  "category_id",
  "tag_id",
  "origin",
  "from",
  "to",
  "amount_from",
  "amount_to",
] as const;
type FilterWord = (typeof FILTER_WORDS)[number];
type Draft = Record<FilterWord, string>;

const NO_FILTERS: Draft = {
  text: "",
  category_id: "",
  tag_id: "",
  origin: "",
  from: "",
  to: "",
  amount_from: "",
  amount_to: "",
};

function filtersOf(params: URLSearchParams, accountId: string): TransactionFilters {
  const page = params.get("page");
  const perPage = params.get("per_page");
  return {
    account_id: accountId,
    // The page and the size are asked for only when the address carries them, so a fresh panel is one
    // request with neither word in it — read twenty rows at a time (`ACC-R60`).
    page: page === null ? undefined : Number(page),
    per_page: perPage === null ? undefined : Number(perPage),
    text: params.get("text") ?? undefined,
    category_id: params.get("category_id") ?? undefined,
    tag_id: params.get("tag_id") ?? undefined,
    origin: (params.get("origin") as Origin | null) ?? undefined,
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

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/** Which of the two acts that end an account is being confirmed, or neither (`ACC-R59`). */
type Ending = "ARCHIVE" | "DELETE";

export function AccountScreen(): JSX.Element {
  const client = useQueryClient();
  const navigate = useNavigate();
  const viewer = useViewer();
  const { accountId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const [draft, setDraft] = useState<Draft>(() => draftOf(params));
  const [chosen, setChosen] = useState<Visibility | null>(null);
  const [memberId, setMemberId] = useState("");
  // Which of the two acts that end the account is being confirmed, and the refusal it met (`ACC-R59`).
  const [ending, setEnding] = useState<Ending | null>(null);
  const [endingRefusal, setEndingRefusal] = useState<string | null>(null);
  // `ACC-R71`: the member whose access a grants row's *Remove* would take away, held while the
  // confirmation is open, and the refusal it met — the dialog's own, because that is where the act was
  // asked, and a member reads why without losing the row they were looking at.
  const [removing, setRemoving] = useState<string | null>(null);
  const [removalRefusal, setRemovalRefusal] = useState<string | null>(null);
  // `ACC-R63`: the name being typed, and the refusal it met — a name another active account already
  // holds is drawn where the field is, so the words already typed are kept.
  const [name, setName] = useState<string | null>(null);
  const [renameRefusal, setRenameRefusal] = useState<string | null>(null);

  const zone = zoneOf(viewer.data);
  const viewerMemberId = viewer.data?.member.id ?? null;
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const account = useQuery({
    queryKey: ["account", accountId],
    queryFn: () => readAccount(accountId),
  });
  // `ACC-R60`: the list's own read, scoped to this account — the page, the size and the five
  // narrowings `ACC-R35`/`ACC-R36` already prove, and nothing of the list's own month.
  const filters = filtersOf(params, accountId);
  const rows = useQuery({
    queryKey: ["account-transactions", accountId, params.toString()],
    queryFn: () => readTransactions(filters),
    // The page a member is already reading stays while the next one is on its way.
    placeholderData: keepPreviousData,
  });
  // `SYN-R62`, `SYN-R63`: which connection feeds a linked account. A manual account has none to
  // name, so it is not asked; and a read that fails draws no line, because the line is a help to
  // the page and not a fact the page stands on.
  const feed = useQuery({
    queryKey: ["account-feed", accountId],
    queryFn: () => readAccountFeed(accountId),
    enabled: account.data?.account.linked === true,
    retry: false,
  });
  const categories = useCategoryList();
  // `TAG-R06`: the tag set every member reads the same, and the one read behind the panel's Tag
  // dropdown. It is read here rather than inside the dropdown so that the bar itself can drop a tag
  // the category just chosen has put out of scope (`TAG-R22`).
  const tags = useQuery({ queryKey: ["tags"], queryFn: readTags });
  const grants = useQuery({
    queryKey: ["account-grants", accountId],
    queryFn: () => readGrants(accountId),
  });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const setVisibility = useMutation({
    mutationFn: (wanted: Visibility) => changeVisibility(accountId, wanted),
    onSuccess: () => {
      setChosen(null);
      afterWriting();
    },
  });
  const open = useMutation({
    mutationFn: (member: string) => grantAccess(accountId, member),
    onSuccess: () => {
      setMemberId("");
      afterWriting();
    },
  });
  const close = useMutation({
    mutationFn: (member: string) => revokeAccess(accountId, member),
    onSuccess: () => {
      // The grant is gone, so the confirmation has nothing left to ask about.
      setRemoving(null);
      setRemovalRefusal(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      // `ACC-R71`: the refusal is drawn inside the confirmation that asked for the act.
      setRemovalRefusal(refusalOf(error));
    },
  });
  // `ACC-R59`: the confirmation is the screen's step, and the act behind it is the same one request
  // the route always was. A refusal is drawn in the dialog, so the words already typed are kept.
  const archive = useMutation({
    mutationFn: () => archiveAccount(accountId),
    onSuccess: () => {
      setEnding(null);
      afterWriting();
      void navigate("/accounts");
    },
    onError: (error: unknown) => {
      setEndingRefusal(refusalOf(error));
    },
  });
  const remove = useMutation({
    mutationFn: () => deleteAccount(accountId),
    onSuccess: () => {
      setEnding(null);
      afterWriting();
      void navigate("/accounts");
    },
    onError: (error: unknown) => {
      setEndingRefusal(refusalOf(error));
    },
  });
  // `ACC-R63`: one field, one Save, one request — the shape the visibility's own Save has. The draft
  // is not cleared on success: it already holds what was stored, and the refetch that follows brings
  // the same name back, so clearing it would only flicker the old one.
  const rename = useMutation({
    mutationFn: (wanted: string) => renameAccount(accountId, wanted),
    onSuccess: () => {
      setRenameRefusal(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      setRenameRefusal(refusalOf(error));
    },
  });

  /** The form's own press: the filters a member stated are the address, which is what the read reads. */
  function applyFilters(event: FormEvent<HTMLFormElement>): void {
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
   * `TAG-R22`: the panel's Tag dropdown follows the chosen category, so a tag the new category does
   * not tie is dropped rather than left in a control that cannot draw it — the bar would otherwise
   * read *Any tag* while sending a tag, and the two narrowings would disagree.
   */
  function changeCategory(chosen: string): void {
    setDraft((held) => ({
      ...held,
      category_id: chosen,
      tag_id: tagAfterCategoryChange(tags.data?.tags ?? [], chosen, held.tag_id),
    }));
  }

  function clearFilters(): void {
    setDraft({ ...NO_FILTERS });
    setParams(keepTheSize(new URLSearchParams()));
  }

  function keepTheSize(into: URLSearchParams): URLSearchParams {
    // A size is not a filter: a member who chose a hundred rows a page keeps them while they narrow
    // the panel and while they clear the filters again (`ACC-R35`).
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
    // A size of its own is a read of its own: page seven of twenty-row pages is not page seven of
    // five-hundred-row pages, so a new size starts at the first page.
    next.delete("page");
    setParams(next);
  }

  if (account.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the account</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const unreadable = refusalOf(account.error);
  if (unreadable !== null) {
    return (
      <div className="flex flex-col gap-6">
        <Banner title="This account could not be read" tone="alert">
          {unreadable}
        </Banner>
      </div>
    );
  }

  const held = account.data?.account;
  if (held === undefined) {
    return (
      <Banner title="This account could not be read" tone="alert">
        Try loading it again in a moment.
      </Banner>
    );
  }

  const mine = held.owner_member_id === viewerMemberId;
  const membersHeld = members.data?.members ?? [];
  const granted = grants.data?.grants ?? [];
  const refused =
    refusalOf(setVisibility.error) ?? refusalOf(open.error);
  const subtitle = [
    typeWords(held.type),
    held.institution_name,
    `owned by ${ownerWords(held.owner_member_id, viewerMemberId)}`,
    visibilityWords(held.visibility),
    held.linked ? "linked" : "manual",
  ]
    .filter((each): each is string => each !== null && each !== "")
    .join(" · ");
  // `ACC-R63`: the field holds what the member is typing, and the account's own name until they type.
  const nameDraft = name ?? held.name;
  // `ACC-R64`: the bank's own name for this account, where the connection has reported one.
  const reportedName = held.reported_name ?? null;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="m-0 text-2xl font-semibold">{held.name}</h1>
          <p className="mt-1 text-sm text-text-muted">{subtitle}</p>
          {/* `ACC-R64`: the name the connection reported, beside the member's own and never acted on.
              A manual account has no connection, so it draws no such line. */}
          {reportedName === null ? null : (
            <p className="mt-1 text-sm text-text-muted">Your bank calls it: {reportedName}</p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Link className={LINK_BUTTON} to="/transactions/import">
            Import a file
          </Link>
          {mayWrite && held.status === "ACTIVE" ? (
            <Link
              className="rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary"
              to={`/transactions/new?account_id=${held.id}`}
            >
              Add a transaction
            </Link>
          ) : null}
        </div>
      </div>

      {refused === null ? null : <Banner title={refused} tone="alert" />}

      {feed.data?.feed == null ? null : (
        <section
          aria-labelledby="account-feed-title"
          className="rounded-lg border border-line bg-surface p-6"
        >
          <h2 id="account-feed-title" className="mt-0 mb-4 text-lg font-semibold">
            Where this account reads from
          </h2>
          <p className="m-0 text-base font-semibold">{feedConnectionWords(feed.data.feed)}</p>
          {feed.data.feed.switched_from === null ? null : (
            <Note>{`${feedConnectionWords(feed.data.feed.switched_from)} read it before.`}</Note>
          )}
          {feed.data.feed.switch_over_date === null ? null : (
            <Note>{`Spendle stores no transaction dated on or before ${postedWords(
              feed.data.feed.switch_over_date,
            )} from ${serviceWords(feed.data.feed.service)}, because the account held those when it moved.`}</Note>
          )}
          {feed.data.feed.skipped_before_the_switch === 0 ? null : (
            <Note>{`${feed.data.feed.skipped_before_the_switch} ${
              feed.data.feed.skipped_before_the_switch === 1 ? "transaction" : "transactions"
            } skipped by this connection`}</Note>
          )}
        </section>
      )}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Balance</h2>
        <p className="m-0">
          <span className="money text-3xl font-semibold">
            {held.balance === null ? "—" : money(held.balance.minor_units, held.balance.currency)}
          </span>
        </p>
        <Note>
          {held.balance === null
            ? "No balance is known for this account yet."
            : `as of ${
                held.balance.as_of === null
                  ? moment(held.balance.taken_at, zone)
                  : postedWords(held.balance.as_of)
              }${
                held.balance.last_synced_at === null
                  ? ""
                  : ` · last synced ${moment(held.balance.last_synced_at, zone)}`
              }`}
        </Note>
        <Note>
          A manual account&apos;s balance is its opening balance plus everything recorded since. A
          linked account&apos;s balance is the latest figure from your bank. Money owed on a credit
          card or a loan shows as a negative balance.
        </Note>
      </Section>

      {/* `ACC-R63`: the name is the member's own. The act goes to the member who owns the account or to
          an Owner of the household — `ACC-R10`'s rule for a grant, not `ACC-R04`'s owner-only
          visibility — so nobody else is drawn a control at all; and an archived account keeps the name
          it was archived with (`ACC-R06`), so no control is drawn for one either. */}
      {mayWrite && held.status === "ACTIVE" && (mine || viewer.data?.member.role === "OWNER") ? (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Rename this account</h2>
          <div className="flex flex-wrap items-end gap-4">
            {/* The field takes the room and the Save sits at its right, which is what the drawing shows:
                a bare `Field` would be as wide as its control, and a name deserves more than that. */}
            <div className="min-w-[12rem] flex-1">
              <Field label="Name" htmlFor="rename-name">
                <input
                  className={`${inputClass()} w-full`}
                  id="rename-name"
                  value={nameDraft}
                  onChange={(event) => setName(event.target.value)}
                />
              </Field>
            </div>
            <Button
              disabled={rename.isPending || nameDraft.trim() === "" || nameDraft === held.name}
              onClick={() => rename.mutate(nameDraft)}
            >
              Save the name
            </Button>
          </div>
          {/* The hint is below the row rather than inside the field, which is what stands the Save level
              with the input: a button is exactly as tall as an `inputClass()` control, so `items-end`
              lines the two up only while the field holds nothing under the input. The visibility panel
              above has the same arrangement, for the same reason. */}
          <Note>
            {reportedName === null
              ? "One to 64 characters, and not a name another active account of the household already holds."
              : `Your bank calls this account ${reportedName}. Renaming it changes only what Spendle calls it: the bank's own name is kept beside it, and the next sync leaves your name alone.`}
          </Note>
          {/* A name another active account already holds is the API's own sentence, drawn where the
              field is so the words already typed are kept. */}
          {renameRefusal === null ? null : <Banner title={renameRefusal} tone="alert" />}
        </Section>
      ) : null}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Recent transactions</h2>
        {/* `ACC-R60`: the list's own narrowings — the description search, Category, Tag, Source, the
            two dates and the amount range — and no month, because the month is the list's own figure
            and this panel is one account. Read-only, so this is the whole of its toolbar. */}
        <form className="grid grid-cols-1 gap-4 md:grid-cols-3" onSubmit={applyFilters}>
          <Field label="Find in the description, payee or note" htmlFor="a-text">
            <input
              className={inputClass()}
              id="a-text"
              value={draft.text}
              onChange={(event) => setDraft({ ...draft, text: event.target.value })}
            />
          </Field>
          <Field label="Category" htmlFor="a-category">
            <select
              className={inputClass()}
              id="a-category"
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
          {/* `TAG-R22`: one tag, and the options follow the category chosen beside them. The panel's
              three rows are the request's own of 2026-12-12: the description search, Category and Tag;
              Source, From and To; the amount range and the two presses. */}
          <TagFilter
            id="a-tag"
            chosenCategory={draft.category_id}
            tags={tags.data?.tags ?? []}
            value={draft.tag_id}
            onChange={(tagId) => setDraft({ ...draft, tag_id: tagId })}
          />
          <Field label="Source" htmlFor="a-origin">
            <select
              className={inputClass()}
              id="a-origin"
              value={draft.origin}
              onChange={(event) => setDraft({ ...draft, origin: event.target.value })}
            >
              <option value="">Any source</option>
              <option value="MANUAL">Entered by hand</option>
              <option value="IMPORT">Imported from a file</option>
              <option value="SYNC">Synced from a bank</option>
            </select>
          </Field>
          <Field label="From" htmlFor="a-from">
            <input
              className={inputClass()}
              id="a-from"
              type="date"
              value={draft.from}
              onChange={(event) => setDraft({ ...draft, from: event.target.value })}
            />
          </Field>
          <Field label="To" htmlFor="a-to">
            <input
              className={inputClass()}
              id="a-to"
              type="date"
              value={draft.to}
              onChange={(event) => setDraft({ ...draft, to: event.target.value })}
            />
          </Field>
          <Field label="Amount from" htmlFor="a-amount-from">
            <input
              className={inputClass()}
              id="a-amount-from"
              value={draft.amount_from}
              onChange={(event) => setDraft({ ...draft, amount_from: event.target.value })}
            />
          </Field>
          <Field label="Amount to" htmlFor="a-amount-to">
            <input
              className={inputClass()}
              id="a-amount-to"
              value={draft.amount_to}
              onChange={(event) => setDraft({ ...draft, amount_to: event.target.value })}
            />
          </Field>
          <div className="flex items-end gap-2">
            <Button type="submit">Apply filters</Button>
            <Button variant="quiet" onClick={clearFilters}>
              Clear
            </Button>
          </div>
        </form>

        <table className="mt-4 w-full min-w-[32rem] border-collapse text-sm">
          <thead>
            <tr className="text-left text-text-muted">
              {["Date", "Description", "Source", "Amount"].map((heading) => (
                <th
                  scope="col"
                  className={`border-b border-line p-2${heading === "Amount" ? " text-right" : ""}`}
                  key={heading}
                >
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(rows.data?.transactions ?? []).map((row) => (
              <tr key={row.id}>
                <td className="border-b border-line p-2">{postedWords(row.posted_date)}</td>
                <td className="border-b border-line p-2">{row.description}</td>
                <td className="border-b border-line p-2">
                  <Pill>{originWords(row.origin)}</Pill>
                  {row.excluded_from_reports ? (
                    <span className="ml-2 text-xs text-text-muted">out of reports</span>
                  ) : null}
                </td>
                <td className="border-b border-line p-2 text-right">
                  <span className="money">{money(row.amount_minor, currency)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {(rows.data?.transactions ?? []).length === 0 ? (
          <Note>This account holds no transaction you may read with these filters.</Note>
        ) : null}
        {/* The pager is the list's own: the page and the size a member chose, and how many rows the
            whole narrowing holds — `ACC-R35`'s count rather than the rows in hand. */}
        {rows.data === undefined ? null : (
          <Pager
            number={rows.data.page.number}
            pages={rows.data.page.pages}
            rows={rows.data.page.rows}
            totalCount={rows.data.total_count}
            onPage={walkTo}
            label="This account's rows, page by page"
            edges
            perPage={filters.per_page ?? TRANSACTIONS_PER_PAGE}
            sizes={TRANSACTION_PAGE_SIZES}
            onSize={readAtSize}
          />
        )}
        <div className="mt-4">
          {/* Read-only on purpose: the acts on a row live in the list, where a row is read whole. */}
          <Note>
            These rows are read-only: no ticks, no select-all and no act on a row. The acts belong to
            the list, where a row is read whole.
          </Note>
          <p className="m-0">
            <Link className="text-accent-text underline" to={`/transactions?account_id=${held.id}`}>
              See all of this account&apos;s rows in the list
            </Link>
          </p>
        </div>
      </Section>

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Who may see it</h2>
        {/* The Save sits on the select's own line rather than at the foot of the field: the field's
            hint is below this row, which is what puts the two on one line (the 2026-12-07 report). */}
        <div className="flex flex-wrap items-end gap-4">
          <Field label="Visibility" htmlFor="visibility">
            <select
              className={inputClass()}
              id="visibility"
              disabled={!mine}
              value={chosen ?? held.visibility}
              onChange={(event) => setChosen(event.target.value as Visibility)}
            >
              <option value="SHARED">Shared — every member of the household may see it</option>
              <option value="PRIVATE">Private — only the owner, and the members granted</option>
            </select>
          </Field>
          {mayWrite && mine ? (
            <Button
              disabled={chosen === null || chosen === held.visibility}
              onClick={() => {
                if (chosen !== null) {
                  setVisibility.mutate(chosen);
                }
              }}
            >
              Save the visibility
            </Button>
          ) : null}
        </div>
        <Note>Only the owning member changes this.</Note>
        <Note>
          A Shared account appears in every member&apos;s list, balance and net worth, and every member
          can read its transactions. A Private account is yours alone until you grant somebody
          access — not even an Owner sees it.
        </Note>

        {held.visibility !== "PRIVATE" ? null : (
          <div className="mt-6">
            <table className="w-full min-w-[32rem] border-collapse text-sm">
              <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
                Granted to
              </caption>
              <thead>
                <tr className="text-left text-text-muted">
                  <th scope="col" className="border-b border-line p-2">
                    Member
                  </th>
                  <th scope="col" className="border-b border-line p-2">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                {granted.map((grant: GrantFacts) => (
                  <tr key={grant.member_id}>
                    <td className="border-b border-line p-2">
                      {memberWords(membersHeld, grant.member_id)}
                    </td>
                    <td className="border-b border-line p-2">
                      {mayWrite && mine ? (
                        <Button
                          variant="quiet"
                          onClick={() => {
                            setRemovalRefusal(null);
                            setRemoving(grant.member_id);
                          }}
                        >
                          Remove
                        </Button>
                      ) : null}
                    </td>
                  </tr>
                ))}
                {granted.length === 0 ? (
                  <tr>
                    <td className="border-b border-line p-2 text-text-muted" colSpan={2}>
                      Nobody else may see this account.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>

            {mayWrite && (mine || viewer.data?.member.role === "OWNER") ? (
              <div className="mt-4 flex flex-wrap items-end gap-4">
                <Field
                  label="Grant access to a member"
                  htmlFor="grant-member"
                  hint={
                    members.error === undefined
                      ? "The owning member or an Owner of the household may add and remove a grant."
                      : "Type the member's id: only an Owner can see the member list."
                  }
                >
                  {members.error === undefined ? (
                    <select
                      className={inputClass()}
                      id="grant-member"
                      value={memberId}
                      onChange={(event) => setMemberId(event.target.value)}
                    >
                      <option value="">Choose a member…</option>
                      {membersHeld
                        .filter((member) => member.id !== held.owner_member_id)
                        .map((member) => (
                          <option key={member.id} value={member.id}>
                            {`${member.display_name} (${member.login_name})`}
                          </option>
                        ))}
                    </select>
                  ) : (
                    <input
                      className={inputClass()}
                      id="grant-member"
                      value={memberId}
                      onChange={(event) => setMemberId(event.target.value)}
                    />
                  )}
                </Field>
                <Button disabled={memberId === ""} onClick={() => open.mutate(memberId)}>
                  Grant access
                </Button>
              </div>
            ) : null}
          </div>
        )}
      </Section>

      {mayWrite ? (
        <Section>
          <h2 className="mt-0 mb-3 text-lg font-semibold">Archive or delete</h2>
          {/* `ACC-R59`: neither press sends anything. Each opens the confirmation below, which keeps
              the act's own control unavailable until the act's own words are typed. */}
          <div className="flex flex-wrap gap-2">
            <Button
              variant="quiet"
              onClick={() => {
                setEndingRefusal(null);
                setEnding("ARCHIVE");
              }}
            >
              Archive this account
            </Button>
            <Button
              variant="quiet"
              onClick={() => {
                setEndingRefusal(null);
                setEnding("DELETE");
              }}
            >
              Delete this account
            </Button>
          </div>
          <Note>
            An account that has transactions can be archived, never deleted, so its history stays
            whole. A manual account with no transactions is deleted for good. If an account is part of
            a transfer, neither act goes through until that link is removed. Neither button sends
            anything on its own: each asks for the act&apos;s own words first.
          </Note>
        </Section>
      ) : null}

      {ending === null ? null : (
        <AccountEndingDialog
          account={held}
          ending={ending}
          refusal={endingRefusal}
          pending={archive.isPending || remove.isPending}
          onCancel={() => {
            setEnding(null);
            setEndingRefusal(null);
          }}
          onConfirm={() => {
            if (ending === "ARCHIVE") {
              archive.mutate();
            } else {
              remove.mutate();
            }
          }}
        />
      )}

      {/* `ACC-R71`: the row's own *Remove* sends nothing, and this dialog's own press is the act. The
          member is named in the heading and in the sentence, so a member who has read the wrong row of
          the grants table sees who the press would cut off before they make it. The words are the
          drawing's own (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-settings.html`). */}
      {removing === null ? null : (
        <ConfirmDialog
          title={`Remove ${memberName(membersHeld, removing)}'s access?`}
          body={`${memberName(membersHeld, removing)} can no longer read this account or its transactions. Nothing in the account changes, and you can grant the access again.`}
          confirmLabel="Remove the access"
          refusal={removalRefusal}
          pending={close.isPending}
          onCancel={() => {
            setRemoving(null);
            setRemovalRefusal(null);
          }}
          onConfirm={() => close.mutate(removing)}
        />
      )}
    </div>
  );
}

/** A granted member's name, where the member list is readable, and their id where it is not. */
/** `SYN-R63`: a connection as a member names it: its own name, and the service in brackets. */
function feedConnectionWords(one: FeedConnectionFacts): string {
  return `${one.connection_name} (${serviceWords(one.service)})`;
}

function memberWords(
  members: readonly { id: string; display_name: string; login_name: string }[],
  memberId: string,
): string {
  const held = members.find((each) => each.id === memberId);
  return held === undefined ? memberId.slice(0, 8) : `${held.display_name} (${held.login_name})`;
}

/**
 * `ACC-R71`: the name a confirmation says, which is the member's own display name — *Remove Alex Chen's
 * access?* — rather than the row's own `display_name (login_name)` pair. The row names a member so that
 * two members who share a first name are told apart; the dialog speaks to one act about one member, and
 * the drawing (`confirmations-settings.html`) speaks a plain name there. A member the list cannot name
 * is drawn as their id, the same way the row draws one.
 */
function memberName(
  members: readonly { id: string; display_name: string; login_name: string }[],
  memberId: string,
): string {
  const held = members.find((each) => each.id === memberId);
  return held === undefined ? memberId.slice(0, 8) : held.display_name;
}
