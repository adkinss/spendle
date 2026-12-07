/**
 * Adding a transaction, and editing one: one form, because they are one decision.
 *
 * `ACC-R19` is the form's own rule — an account, a date, a non-zero amount and a description — and
 * `ACC-R26`'s zero is refused by the API with its reason under the field. `ACC-R21` is the difference
 * between the two openings: for a row whose origin is `IMPORT` or `SYNC`, the date, the amount and the
 * description are drawn as facts and not offered, and `ACC-R22` keeps the category, the payee, the
 * note and the flag the member's on a row of any origin — which is why the edit sends only those
 * four, and the API reads what was sent rather than what was left out.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";

import {
  type TransactionFacts,
  createTransaction,
  editTransaction,
  readAccounts,
  readTransaction,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Field, Note, Section, inputClass } from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { useCategoryList } from "./categories";
import { money, postedWords } from "./wording";

type Draft = {
  account_id: string;
  posted_date: string;
  amount: string;
  description: string;
  payee: string;
  note: string;
  category_id: string;
  excluded_from_reports: boolean;
};

const AN_EMPTY_DRAFT: Draft = {
  account_id: "",
  posted_date: "",
  amount: "",
  description: "",
  payee: "",
  note: "",
  category_id: "",
  excluded_from_reports: false,
};

/** The form's own state, seeded from the row an edit opened and from the address an add was reached. */
function draftOf(row: TransactionFacts | undefined, accountId: string | null): Draft {
  if (row === undefined) {
    return { ...AN_EMPTY_DRAFT, account_id: accountId ?? "" };
  }
  return {
    account_id: row.account_id,
    posted_date: row.posted_date,
    amount: (row.amount_minor / 100).toFixed(2),
    description: row.description,
    payee: row.payee ?? "",
    note: row.note ?? "",
    category_id: row.category_id ?? "",
    excluded_from_reports: row.excluded_from_reports,
  };
}

export function TransactionScreen(): JSX.Element {
  const client = useQueryClient();
  const navigate = useNavigate();
  const viewer = useViewer();
  const { transactionId } = useParams();
  const [params] = useSearchParams();
  const [typed, setTyped] = useState<Draft | null>(null);
  const [refused, setRefused] = useState<ApiError | null>(null);

  const zone = zoneOf(viewer.data);
  const currency = viewer.data?.household.currency ?? "USD";
  const editing = transactionId !== undefined;

  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  // The category picker offers the household's own list (`ACC-R36`): the filter of the list above and
  // the queue's own picker offer the same one, so a category set here can be searched for there.
  const categories = useCategoryList();
  const row = useQuery({
    queryKey: ["transaction", transactionId],
    queryFn: () => readTransaction(transactionId ?? ""),
    enabled: editing,
  });

  const afterWriting = (): void => {
    void client.invalidateQueries();
    void navigate("/transactions");
  };
  const add = useMutation({
    mutationFn: (submission: Draft) =>
      createTransaction(submission.account_id, {
        posted_date: submission.posted_date,
        amount: submission.amount,
        description: submission.description,
        payee: submission.payee === "" ? null : submission.payee,
        note: submission.note === "" ? null : submission.note,
        category_id: submission.category_id === "" ? null : submission.category_id,
        excluded_from_reports: submission.excluded_from_reports,
      }),
    onSuccess: afterWriting,
    onError: (error: unknown) => setRefused(error instanceof ApiError ? error : null),
  });
  const change = useMutation({
    mutationFn: (submission: Draft) =>
      editTransaction(transactionId ?? "", {
        payee: submission.payee === "" ? null : submission.payee,
        note: submission.note === "" ? null : submission.note,
        category_id: submission.category_id === "" ? null : submission.category_id,
        excluded_from_reports: submission.excluded_from_reports,
      }),
    onSuccess: afterWriting,
    onError: (error: unknown) => setRefused(error instanceof ApiError ? error : null),
  });

  if (editing && row.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the transaction</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const held = row.data?.transaction;
  const locked = held !== undefined && held.origin !== "MANUAL";
  const form = typed ?? draftOf(held, params.get("account_id"));

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (editing) {
      change.mutate(form);
    } else {
      add.mutate(form);
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {editing ? "Edit a transaction" : "Add a transaction"}
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          {editing
            ? "One transaction you may change, with the facts its source gave kept as facts."
            : "One transaction you enter yourself, on an account you may change."}
        </p>
      </div>

      {refused === null || refused.field !== null ? null : (
        <Banner title={refused.message} tone="alert" />
      )}

      <Section>
        <form className="grid grid-cols-1 gap-4 md:grid-cols-2" onSubmit={submit}>
          {editing ? null : (
            <Field label="Account" htmlFor="t-account">
              <select
                className={inputClass(refused?.field === "account_id")}
                id="t-account"
                value={form.account_id}
                onChange={(event) => setTyped({ ...form, account_id: event.target.value })}
              >
                <option value="">Choose an account…</option>
                {(accounts.data?.accounts ?? []).map((one) => (
                  <option key={one.id} value={one.id}>
                    {one.name}
                  </option>
                ))}
              </select>
            </Field>
          )}

          {held !== undefined && locked ? (
            <dl className="grid grid-cols-1 gap-4 md:col-span-2 md:grid-cols-3">
              <div>
                <dt className="text-sm font-semibold">Posted date</dt>
                <dd className="m-0">{postedWords(held.posted_date)}</dd>
              </div>
              <div>
                <dt className="text-sm font-semibold">Amount</dt>
                <dd className="m-0 money">{money(held.amount_minor, currency)}</dd>
              </div>
              <div>
                <dt className="text-sm font-semibold">Description</dt>
                <dd className="m-0">
                  {held.description}
                  <span className="block text-xs text-text-muted">
                    {held.import_file_name === null
                      ? "the source's own"
                      : `from ${held.import_file_name}`}
                  </span>
                </dd>
              </div>
            </dl>
          ) : (
            <>
              <Field
                label="Posted date"
                htmlFor="t-date"
                hint="A calendar date, stored as that date and never shifted by a zone."
                error={refused?.field === "posted_date" ? refused.message : null}
              >
                <input
                  className={inputClass(refused?.field === "posted_date")}
                  id="t-date"
                  type="date"
                  value={form.posted_date}
                  onChange={(event) => setTyped({ ...form, posted_date: event.target.value })}
                />
              </Field>
              <Field
                label="Amount"
                htmlFor="t-amount"
                hint="Money leaving the account is negative. An amount of zero is refused."
                error={refused?.field === "amount" ? refused.message : null}
              >
                <input
                  className={inputClass(refused?.field === "amount")}
                  id="t-amount"
                  value={form.amount}
                  onChange={(event) => setTyped({ ...form, amount: event.target.value })}
                />
              </Field>
              <Field
                label="Description"
                htmlFor="t-description"
                hint="1 to 200 characters."
                error={refused?.field === "description" ? refused.message : null}
              >
                <input
                  className={inputClass(refused?.field === "description")}
                  id="t-description"
                  value={form.description}
                  onChange={(event) => setTyped({ ...form, description: event.target.value })}
                />
              </Field>
            </>
          )}

          <Field label="Payee (optional)" htmlFor="t-payee">
            <input
              className={inputClass()}
              id="t-payee"
              value={form.payee}
              onChange={(event) => setTyped({ ...form, payee: event.target.value })}
            />
          </Field>
          <Field label="Note (optional)" htmlFor="t-note">
            <input
              className={inputClass()}
              id="t-note"
              value={form.note}
              onChange={(event) => setTyped({ ...form, note: event.target.value })}
            />
          </Field>
          <Field
            label="Category (optional)"
            htmlFor="t-category"
            hint="Setting a category clears any split, and splitting clears this, so a transaction is counted once and in one way."
            error={refused?.field === "category_id" ? refused.message : null}
          >
            <select
              className={inputClass(refused?.field === "category_id")}
              id="t-category"
              value={form.category_id}
              onChange={(event) => setTyped({ ...form, category_id: event.target.value })}
            >
              <option value="">No category</option>
              {categories.choices.map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
              {/* A row that already holds a category this list does not know keeps it. */}
              {held?.category_id != null &&
              !categories.choices.some((each) => each.id === held.category_id) ? (
                <option value={held.category_id}>{categories.nameOf(held.category_id)}</option>
              ) : null}
            </select>
          </Field>
          <label className="flex items-start gap-2 text-sm" htmlFor="t-exclude">
            <input
              id="t-exclude"
              type="checkbox"
              checked={form.excluded_from_reports}
              onChange={(event) =>
                setTyped({ ...form, excluded_from_reports: event.target.checked })
              }
            />
            <span>
              Leave out of reports
              <span className="block text-xs text-text-muted">
                It stays in the account&apos;s list and balance, and it is left out of every income,
                spending and forecast figure.
              </span>
            </span>
          </label>
          <div className="flex items-end gap-2 md:col-span-2">
            <Button type="submit" disabled={add.isPending || change.isPending}>
              {editing ? "Save" : "Add the transaction"}
            </Button>
          </div>
        </form>
        <Note>
          {locked
            ? "The date, the amount and the description come from your bank and cannot be changed here. The payee, the note, the category and the flag are yours, and a later import or sync will not overwrite them."
            : `A date is the household's own calendar day, and an instant you read anywhere is shown in your zone, ${zone}.`}
        </Note>
      </Section>
    </div>
  );
}
