/**
 * Adding a transaction, and editing one: one form, because they are one decision.
 *
 * `ACC-R19` is the form's own rule — an account, a date, a non-zero amount and a description — and
 * `ACC-R26`'s zero is refused by the API with its reason under the field. `ACC-R21` is the difference
 * between the two openings: for a row whose origin is `IMPORT` or `SYNC`, the date, the amount and the
 * description are drawn as facts and not offered, and `ACC-R22` keeps the category, the payee, the
 * note and the flag the member's on a row of any origin — which is why the edit sends only those
 * four, and the API reads what was sent rather than what was left out.
 *
 * **The Tags row is the edit's own** (`TAG-R09` to `TAG-R17`, `ACC-R67` to `ACC-R70`): a row that does
 * not exist yet carries no tag, so the row of `../tags/TagRow` is drawn only where a transaction is
 * being changed, in the right column of the editor `transaction-edit.html` draws — the picker under the
 * note and the pills under the picker (`docs/amendments/013-tags-a-name-may-hold-spaces.md` §4).
 *
 * **The page explains nothing about what a tag is.** The picker's own hint and the pills say what this
 * page needs, and what a tag is, that a transaction carries any number of them and that no figure is
 * made from one are the Tags screen's words, where a tag is made (D60.3 of `PLAN.md`).
 *
 * **The editor is two columns.** Its facts — read as facts for a row a file gave, or as the member's
 * own fields otherwise — stand on one full-width row above them (`ACC-R21`, `ACC-R22`), so that the
 * left column is the payee, the category and the flag and the right column is the note and the tags
 * whatever the row's origin. The add form keeps the single flow its own mock draws, because a
 * transaction that does not exist yet has no tags to place.
 *
 * **The row a file gave says so once.** Between the three facts and the member's own fields stands the
 * sentence that tells the two halves apart, and it is drawn only where a bank really gave them: on a
 * manual row those three are the member's own controls, so no sentence claims otherwise
 * (`docs/mocks/phase-16-tags/transaction-edit.html`, D60 of `PLAN.md`).
 *
 * **`ACC-R69`'s confirmation is this screen's**, because the category is: the row's own read names the
 * tags a change would take off (`TAG-R15`), and Save asks before the act when there are any. Save
 * returns to the queue when the editor was opened from it (`transactions-review.html`: *Save returns
 * you to this queue, on this page*), which is the address the queue's Edit control carries.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";

import {
  type TagOnATransactionFacts,
  type TransactionFacts,
  createTransaction,
  editTransaction,
  readAccounts,
  readTransaction,
  readTransactionTags,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Field, Note, Section, inputClass } from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { TagPill } from "../tags/TagPill";
import { TagRow, theCategoryWord, transactionTagsKey } from "../tags/TagRow";
import { ConfirmDialog } from "./ConfirmDialog";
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

/**
 * `ACC-R21`, `ACC-R22`: the sentence that tells the editor's two halves apart — the three facts a bank
 * gave, and everything below them, which is the member's own.
 *
 * It stands under the three facts and above both columns, so *below* in its own words is the half it
 * means (`docs/mocks/phase-16-tags/transaction-edit.html`). Its words are the active reading the user
 * chose for D60 over their own passive wording, because the mock sheet's rule asks for the active voice
 * (`PLAN.md`; the sheet's README).
 */
const THE_FACTS_SENTENCE =
  "Your bank gives the posted date, the amount and the description, and you cannot change them. " +
  "You give the information below, and a later import or sync will not overwrite it. " +
  "A transaction can carry several tags.";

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
  // `ACC-R69`: the tags an act on the category would take off, which the row's own read names and
  // which the confirmation is drawn from. The dialog is open while this is not empty.
  const [comingOff, setComingOff] = useState<TagOnATransactionFacts[]>([]);
  const [confirming, setConfirming] = useState(false);

  const zone = zoneOf(viewer.data);
  const currency = viewer.data?.household.currency ?? "USD";
  const editing = transactionId !== undefined;
  // `TAG-R10`, `IDN-R12`: a Viewer reads the tags of a row and changes none of them.
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  // The category picker offers the household's own list (`ACC-R36`): the filter of the list above and
  // the queue's own picker offer the same one, so a category set here can be searched for there.
  const categories = useCategoryList();
  const row = useQuery({
    queryKey: ["transaction", transactionId],
    queryFn: () => readTransaction(transactionId ?? ""),
    enabled: editing,
  });

  // Where a write lands: back where the member came from. The queue's Edit control carries its own
  // address, so Save returns to that queue on the page it was reading; every other way in returns to
  // the list, which is where the editor has always gone.
  const back = params.get("from");
  const afterWriting = (): void => {
    void client.invalidateQueries();
    void navigate(back !== null && back.startsWith("/") ? back : "/transactions");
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
  // `ACC-R69`: the word the category the form holds is said in, or nothing where it holds none.
  const theNewCategory = form.category_id === "" ? null : categories.nameOf(form.category_id);

  // The member's own fields, one value each so both arrangements of the form use the same ones: the
  // editor draws them as two columns and the add form as rows of one grid
  // (`docs/amendments/013-tags-a-name-may-hold-spaces.md` section 4).
  const payeeField = (
    <Field label="Payee (optional)" htmlFor="t-payee">
      <input
        className={inputClass()}
        id="t-payee"
        value={form.payee}
        onChange={(event) => setTyped({ ...form, payee: event.target.value })}
      />
    </Field>
  );
  const noteField = (
    <Field label="Note (optional)" htmlFor="t-note">
      <input
        className={inputClass()}
        id="t-note"
        value={form.note}
        onChange={(event) => setTyped({ ...form, note: event.target.value })}
      />
    </Field>
  );
  const categoryField = (
    <Field
      label="Category (optional)"
      htmlFor="t-category"
      hint={
        editing
          ? // `transaction-edit.html`: the edit's own hint, which names what a category change does
            // to the tags as well as to a split.
            "A category counts a transaction one time and in one way. Thus a category clears a split, and a split clears the category. A tag that belongs to another category comes off the transaction when the category changes."
          : "Setting a category clears any split, and splitting clears this, so a transaction is counted once and in one way."
      }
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
  );
  const excludeField = (
    <label className="flex items-start gap-2 text-sm" htmlFor="t-exclude">
      <input
        id="t-exclude"
        type="checkbox"
        checked={form.excluded_from_reports}
        onChange={(event) => setTyped({ ...form, excluded_from_reports: event.target.checked })}
      />
      <span>
        Leave out of reports
        <span className="block text-xs text-text-muted">
          It stays in the account&apos;s list and balance, and Spendle leaves it out of every income,
          spending and forecast figure.
        </span>
      </span>
    </label>
  );

  // `ACC-R21`: the three facts a row a file gave is read by, as facts and not as controls.
  const theFactsAsRead =
    held === undefined ? null : (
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
    );
  // `ACC-R22`: the same three facts as the member's own fields, on a manual row or a new transaction.
  const theThreeFacts = (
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
  );
  // The facts as each form draws them: the editor puts them on one full-width row of three, so the
  // two stacks below it are the two columns the amendment names, and the add form keeps the grid's
  // own flow, which is the arrangement its own mock draws.
  const theFacts = locked ? theFactsAsRead : theThreeFacts;
  const theFactsOnOneRow = locked ? (
    theFactsAsRead
  ) : (
    <div className="grid grid-cols-1 gap-4 md:col-span-2 md:grid-cols-3">{theThreeFacts}</div>
  );

  async function submit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (!editing) {
      add.mutate(form);
      return;
    }
    // `ACC-R69`, `TAG-R15`: the read that names the tags this act would take off is answered *before*
    // the member is asked. Waiting for it is what makes a Save pressed at once the same act as one
    // pressed after the read: it is the row's own read of the same question, so a Save never skips the
    // confirmation the row is about to draw, and the read is asked once for both.
    const asked = theCategoryWord(form.category_id);
    const answered = await client.ensureQueryData({
      queryKey: transactionTagsKey(transactionId, asked),
      queryFn: () => readTransactionTags(transactionId ?? "", asked),
    });
    if (answered.coming_off.length > 0) {
      setComingOff(answered.coming_off);
      setConfirming(true);
      return;
    }
    change.mutate(form);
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

          {editing ? (
            <>
              {/* `docs/amendments/013-tags-a-name-may-hold-spaces.md` section 4: the editor is two
                  stacks. The facts stand on one row above them; the left stack is Payee, Category and
                  the flag, so the flag is directly below the category whatever stands beside it; and
                  the right stack is Note, the picker and Assigned Tags. At a phone width the left
                  stack comes first. */}
              {theFactsOnOneRow}
              {/* `ACC-R21`, `ACC-R22`: the sentence that says which half of this form is the bank's,
                  under the facts it is about and above both columns, so *below* in its own words is
                  the half it means (`docs/mocks/phase-16-tags/transaction-edit.html`). */}
              {locked ? (
                <div className="md:col-span-2">
                  <Note>{THE_FACTS_SENTENCE}</Note>
                </div>
              ) : null}
              <div className="flex min-w-0 flex-col gap-4">
                {payeeField}
                {categoryField}
                {excludeField}
              </div>
              <div className="flex min-w-0 flex-col gap-4">
                {noteField}
                {/* `TAG-R09` to `TAG-R17`: the row's tags — the picker, then the pills. */}
                <TagRow
                  row={{
                    id: transactionId,
                    description: held?.description ?? "",
                    category_id: held?.category_id ?? null,
                    category_name:
                      held?.category_id == null ? null : categories.nameOf(held.category_id),
                  }}
                  categoryId={form.category_id}
                  mayWrite={mayWrite}
                  onComingOff={setComingOff}
                />
              </div>
            </>
          ) : (
            <>
              {theFacts}
              {payeeField}
              {noteField}
              {categoryField}
              {excludeField}
            </>
          )}

          <div className="flex items-end gap-2 md:col-span-2">
            <Button type="submit" disabled={add.isPending || change.isPending}>
              {editing ? "Save" : "Add the transaction"}
            </Button>
          </div>
        </form>
        {/* `ACC-R21`: the sentence about the bank's facts stands above the two columns with the facts
            themselves, so what is left here is the member's own calendar. `D60.3`: the explanation of
            what a tag is, drawn here until 2026-12-12, is withdrawn — the picker's own hint and the
            pills say what this page needs, and the Tags screen keeps the rest. */}
        {locked ? null : (
          <Note>
            {`A date is the household's own calendar day, and an instant you read anywhere is shown in your zone, ${zone}.`}
          </Note>
        )}
      </Section>

      {/* `ACC-R69`, `TAG-R15`: the tags this act would take off, named before it is made. The row is
          untouched — the read that named them wrote nothing (`TAG-S19`) — so the write waits for this
          dialog's own press. */}
      {confirming ? (
        <ConfirmDialog
          title={
            theNewCategory === null
              ? "Remove the category?"
              : `Change the category to ${theNewCategory}?`
          }
          body={
            theNewCategory === null
              ? "The transaction has no category from now on. It no longer has these tags, because they belong to another category. Spendle keeps the tags."
              : `Spendle counts the transaction in ${theNewCategory} from now on. The transaction no longer has these tags, because they belong to another category. Spendle keeps the tags.`
          }
          summary={
            <div className="mt-4 flex flex-col gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">
                Tags that will come off
              </span>
              <div className="flex flex-wrap items-center gap-2">
                {comingOff.map((one) => (
                  <TagPill key={one.id} color={one.color} name={one.name} />
                ))}
              </div>
            </div>
          }
          confirmLabel={`Change the category and remove ${String(comingOff.length)} ${
            comingOff.length === 1 ? "tag" : "tags"
          }`}
          pending={change.isPending}
          onCancel={() => setConfirming(false)}
          onConfirm={() => {
            setConfirming(false);
            change.mutate(form);
          }}
        />
      ) : null}
    </div>
  );
}
