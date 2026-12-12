/**
 * The split editor: one amount, divided into parts that add up to it exactly.
 *
 * `ACC-R31` is the shape — two parts at least, twenty at most, each with a category and an amount that
 * is not zero — `ACC-R32` is the sum, `ACC-R33` is the category and the parts being exclusive, and
 * `ACC-R34` is what makes the editor work on a row of any origin. The mock's tenth decision is why the
 * remainder is a figure on the screen and then the refusal: a member cannot check the sum in their
 * head, so the screen checks it and says what is missing.
 *
 * **`ACC-R70`'s tags are on this page** (`TAG-R16`, `split.html`): a split clears the row's own
 * category, so a tag tied to a category comes off in the same act, and the list above the parts is the
 * tags that stay. The read is the state the act leaves behind — one that names no category at all —
 * and what stays is what that read does not say is coming off: one rule, read from one place.
 *
 * The categories offered are the default set phase 4 seeds (decision 11 of the mock sheet), because
 * `ACC-R31` gives every part one and the categories screen is not built yet; the ids are UUIDs because
 * the schema's `category_id` columns are (`frontend/src/features/accounts/categories.ts`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useNavigate, useParams } from "react-router";

import {
  NO_CATEGORY,
  readAccounts,
  readSplits,
  readTransaction,
  setSplits,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Note, Section, inputClass } from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { AssignedTags, TagsReadFailed, useTransactionTags } from "../tags/TagRow";
import { useCategoryList } from "./categories";
import { money, originWords, postedWords } from "./wording";

/** One part as the form holds it: the category id and the amount as the member typed it. */
type Part = { category_id: string; amount: string };

const MOST_PARTS = 20;

/** A typed amount in minor units, by the one rule `SPD-R02` states: round half away from zero. */
export function minorUnitsOf(amount: string): number {
  const parsed = Number.parseFloat(amount);
  if (Number.isNaN(parsed)) {
    return 0;
  }
  return Math.sign(parsed) * Math.round(Math.abs(parsed) * 100);
}

export function SplitScreen(): JSX.Element {
  const client = useQueryClient();
  const navigate = useNavigate();
  const viewer = useViewer();
  const { transactionId = "" } = useParams();
  const [typed, setTyped] = useState<Part[] | null>(null);
  const [tooMany, setTooMany] = useState(false);
  const [refused, setRefused] = useState<ApiError | null>(null);

  const zone = zoneOf(viewer.data);
  const currency = viewer.data?.household.currency ?? "USD";
  // `TAG-R10`, `IDN-R12`: a Viewer reads the tags of a row and changes none of them.
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const row = useQuery({
    queryKey: ["transaction", transactionId],
    queryFn: () => readTransaction(transactionId),
  });
  const splits = useQuery({
    queryKey: ["splits", transactionId],
    queryFn: () => readSplits(transactionId),
  });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  // Every part is set to one of the household's own categories (`ACC-R31`): the same list the list's
  // filter, the transaction editor and the queue's picker offer.
  const categories = useCategoryList();
  // `TAG-R16`: the read the act leaves behind. The tags it says are coming off are the ones a split
  // takes off, so the pills above the parts are the ones that stay.
  const tags = useTransactionTags(transactionId, NO_CATEGORY);

  const save = useMutation({
    mutationFn: (parts: Part[]) =>
      setSplits(
        transactionId,
        parts.map((part) => ({ category_id: part.category_id, amount: part.amount })),
      ),
    onSuccess: () => {
      void client.invalidateQueries();
      void navigate("/transactions");
    },
    onError: (error: unknown) => setRefused(error instanceof ApiError ? error : null),
  });

  if (row.isPending || splits.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the split</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const held = row.data?.transaction;
  if (held === undefined) {
    return <Banner title="This transaction could not be read" tone="alert" />;
  }

  const held_parts = splits.data?.parts ?? [];
  const parts: Part[] =
    typed ??
    (held_parts.length === 0
      ? [
          { category_id: "", amount: "" },
          { category_id: "", amount: "" },
        ]
      : held_parts.map((part) => ({
          category_id: part.category_id,
          amount: (part.amount_minor / 100).toFixed(2),
        })));

  const allocated = parts.reduce((total, part) => total + minorUnitsOf(part.amount), 0);
  const remainder = held.amount_minor - allocated;
  const aPartIsZero = parts.some((part) => minorUnitsOf(part.amount) === 0);
  const aPartHasNoCategory = parts.some((part) => part.category_id === "");

  function changePart(at: number, part: Part): void {
    setTyped(parts.map((each, index) => (index === at ? part : each)));
  }

  function save_it(): void {
    if (remainder === 0 && !aPartIsZero && !aPartHasNoCategory && parts.length >= 2) {
      save.mutate(parts);
    }
  }

  const accountName =
    accounts.data?.accounts.find((one) => one.id === held.account_id)?.name ?? held.account_id;
  // `TAG-R16`: what the row carries, less what the act takes off it — the tags that stay.
  const comingOff = tags.data?.coming_off ?? [];
  const staying = (tags.data?.tags ?? []).filter(
    (one) => !comingOff.some((gone) => gone.id === one.id),
  );

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Split this transaction</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`${held.description}, ${postedWords(held.posted_date)}, on ${accountName} — one amount, divided into parts that add up to it exactly.`}
        </p>
      </div>

      {refused === null ? null : <Banner title={refused.message} tone="alert" />}

      <Section>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <span>
            <span className="block font-semibold">{held.description}</span>
            <span className="block text-xs text-text-muted">
              {`${accountName} · ${postedWords(held.posted_date)} · ${originWords(held.origin)}`}
            </span>
          </span>
          <span className="money text-xl font-semibold">
            {money(held.amount_minor, currency)}
          </span>
        </div>

        <div className="mt-4">
          {tags.error instanceof ApiError ? (
            <TagsReadFailed onRetry={() => void tags.refetch()} />
          ) : (
            <AssignedTags
              transactionId={transactionId}
              description={held.description}
              tags={tags.data === undefined ? null : staying}
              mayWrite={mayWrite}
            />
          )}
        </div>

        <div className="mt-6 flex flex-col gap-3">
          {parts.map((part, at) => (
            <div className="flex flex-wrap items-center gap-3" key={`part-${String(at + 1)}`}>
              <label className="sr-only" htmlFor={`part-category-${String(at + 1)}`}>
                {`Category of part ${String(at + 1)}`}
              </label>
              <select
                className={inputClass()}
                id={`part-category-${String(at + 1)}`}
                value={part.category_id}
                onChange={(event) =>
                  changePart(at, { ...part, category_id: event.target.value })
                }
              >
                <option value="">Choose a category…</option>
                {categories.choices.map((one) => (
                  <option key={one.id} value={one.id}>
                    {one.name}
                  </option>
                ))}
              </select>
              <label className="sr-only" htmlFor={`part-amount-${String(at + 1)}`}>
                {`Amount of part ${String(at + 1)}`}
              </label>
              <input
                className={inputClass(aPartIsZero)}
                id={`part-amount-${String(at + 1)}`}
                value={part.amount}
                onChange={(event) => changePart(at, { ...part, amount: event.target.value })}
              />
              <Button
                variant="quiet"
                onClick={() => setTyped(parts.filter((_each, index) => index !== at))}
              >
                {`Remove part ${String(at + 1)}`}
              </Button>
            </div>
          ))}
          <div>
            <Button
              variant="quiet"
              onClick={() => {
                if (parts.length >= MOST_PARTS) {
                  setTooMany(true);
                } else {
                  setTyped([...parts, { category_id: "", amount: "" }]);
                }
              }}
            >
              Add a part
            </Button>
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between gap-4 border-t border-line pt-4">
          <span className="text-sm font-semibold">Left to allocate</span>
          <span className={`money text-lg font-semibold ${remainder === 0 ? "" : "text-alert"}`}>
            {money(remainder, currency)}
          </span>
        </div>

        {aPartIsZero ? (
          <p className="m-0 mt-2 text-sm text-alert">Each part needs an amount that is not zero.</p>
        ) : null}
        {aPartHasNoCategory ? (
          <p className="m-0 mt-2 text-sm text-alert">Each part needs a category.</p>
        ) : null}
        {tooMany ? (
          <Banner title="A split holds at most 20 parts" tone="alert">
            Remove a part, or split the transaction into two.
          </Banner>
        ) : null}
        {remainder === 0 ? null : (
          <Banner title="The parts do not add up to the transaction" tone="alert">
            {`They add up to ${money(allocated, currency)} and the transaction is ${money(held.amount_minor, currency)}. Nothing is stored until they match.`}
          </Banner>
        )}

        <div className="mt-6 flex flex-wrap gap-2">
          <Button onClick={save_it} disabled={save.isPending}>
            Save the split
          </Button>
          <Link
            className="rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text"
            to="/transactions"
          >
            Cancel
          </Link>
        </div>
        <Note>
          Two parts at least and twenty at most, each with a category and an amount that is not zero.
          The parts must add up to the transaction exactly. Spendle refuses a split that is out by
          even the smallest amount. Saving parts clears the row&apos;s own category, so a transaction
          is counted once and in one way, and a row a file or a sync gave may be split like any other.
          The instant these parts were read was shown in your zone, {zone}, and a posted date never
          moves.
        </Note>
        <Note>
          A split clears the category of the transaction. Thus a tag of a category comes off with the
          category. The other tags stay. Spendle keeps the tag itself.
        </Note>
      </Section>
    </div>
  );
}
