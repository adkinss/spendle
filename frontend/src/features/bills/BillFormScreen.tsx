/**
 * Bills → add a bill by hand, or change one.
 *
 * `docs/mocks/phase-05-bills/bill-form.html` is the reference, and its twelfth decision is the point:
 * a bill made by hand and a bill changed are the same form, because `BIL-R10`'s facts are the same
 * either way and `BIL-R19` lists six of them as changeable. The two facts a member has to be told
 * about are drawn rather than left to a help page — changing the next due date keeps the dates
 * already paid and recomputes only the open ones (`BIL-R20`), and a pause keeps the history and the
 * dates while stopping the forecast counting the bill as committed (`BIL-R21`).
 *
 * **A change names only the fields that moved.** `BIL-R19`'s record names what a request carried, and
 * `PATCH` reads `model_fields_set` for exactly that (`spendle.bills.api.bills`), so this form diffs
 * its fields against the bill it started from and sends only the ones a member actually changed. The
 * amount and the date cross as the text the member typed, which is what the API parses once
 * (`SPD-R01`, `SPD-R04`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { useNavigate, useParams } from "react-router";

import { readAccounts } from "../../lib/api/accounts";
import {
  type BillEdit,
  type BillFacts,
  type BillKind,
  type Cadence,
  createBill,
  changeBill,
  readOneBill,
} from "../../lib/api/bills";
import { readCategories } from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Field, Note, Section, inputClass } from "../../components/ui/primitives";
import { CADENCES } from "./cadences";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/** What the form holds, as the strings a member typed and the ids a select chose. */
type Form = {
  description: string;
  kind: BillKind;
  expected_amount: string;
  cadence: Cadence | null;
  next_due_date: string;
  account_id: string;
  category_id: string;
  match_text: string;
  amount_tolerance_percent: number;
};

const A_NEW_BILL: Form = {
  description: "",
  kind: "BILL",
  expected_amount: "",
  cadence: "MONTHLY",
  next_due_date: "",
  account_id: "",
  category_id: "",
  match_text: "",
  amount_tolerance_percent: 10,
};

function formOf(bill: BillFacts): Form {
  return {
    description: bill.description,
    kind: bill.kind,
    expected_amount: (bill.expected_amount_minor / 100).toFixed(2),
    cadence: bill.cadence,
    next_due_date: bill.next_due_date,
    account_id: bill.account_id ?? "",
    category_id: bill.category_id ?? "",
    match_text: bill.match_text,
    amount_tolerance_percent: bill.amount_tolerance_percent,
  };
}

/** `BIL-R19`: the fields a member moved, and no others. */
function theChanges(form: Form, bill: BillFacts): BillEdit {
  const changes: BillEdit = {};
  if (form.description !== bill.description) {
    changes.description = form.description;
  }
  if (form.kind !== bill.kind) {
    changes.kind = form.kind;
  }
  if (form.expected_amount !== (bill.expected_amount_minor / 100).toFixed(2)) {
    changes.expected_amount = form.expected_amount;
  }
  if (form.cadence !== bill.cadence) {
    changes.cadence = form.cadence;
  }
  if (form.next_due_date !== bill.next_due_date) {
    changes.next_due_date = form.next_due_date;
  }
  if (form.account_id !== (bill.account_id ?? "")) {
    changes.account_id = form.account_id === "" ? null : form.account_id;
  }
  if (form.category_id !== (bill.category_id ?? "")) {
    changes.category_id = form.category_id === "" ? null : form.category_id;
  }
  if (form.match_text !== bill.match_text) {
    changes.match_text = form.match_text;
  }
  if (form.amount_tolerance_percent !== bill.amount_tolerance_percent) {
    changes.amount_tolerance_percent = form.amount_tolerance_percent;
  }
  return changes;
}

export function BillFormScreen(): JSX.Element {
  const { billId } = useParams();
  const editing = billId !== undefined;
  const navigate = useNavigate();
  const client = useQueryClient();
  const [held, setHeld] = useState<Form | null>(null);

  const bill = useQuery({
    queryKey: ["bill", billId],
    queryFn: () => readOneBill(billId ?? ""),
    enabled: editing,
  });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });

  const original: BillFacts | undefined = bill.data?.bill;
  // The form starts empty for an addition and from the bill's own facts for a change.
  const form: Form = held ?? (original === undefined ? A_NEW_BILL : formOf(original));

  const save = useMutation({
    mutationFn: (submission: Form) =>
      editing && original !== undefined
        ? changeBill(original.id, theChanges(submission, original))
        : createBill({
            description: submission.description,
            expected_amount: submission.expected_amount,
            cadence: submission.cadence,
            next_due_date: submission.next_due_date,
            kind: submission.kind,
            account_id: submission.account_id === "" ? null : submission.account_id,
            category_id: submission.category_id === "" ? null : submission.category_id,
            match_text: submission.match_text === "" ? null : submission.match_text,
            amount_tolerance_percent: submission.amount_tolerance_percent,
          }),
    onSuccess: (made) => {
      void client.invalidateQueries();
      navigate(`/bills/${made.bill.id}`);
    },
  });

  if (editing && bill.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the bill</span>
        <div className="skeleton h-64" aria-hidden="true" />
      </Section>
    );
  }

  if (editing && original === undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Change a bill</h1>
        <Banner title="This bill could not be read" tone="alert">
          {refusalOf(bill.error) ?? "No bill is held under this id."}
        </Banner>
      </div>
    );
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {editing ? `Change ${original?.description ?? "a bill"}` : "Add a bill by hand"}
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          A bill can come from a finding detection made, or from a member&apos;s own hand; and every
          fact of it stays changeable afterwards (`BIL-R13`, `BIL-R19`).
        </p>
      </div>

      {save.error === null || save.error === undefined ? null : (
        <Banner title={refusalOf(save.error) ?? "The bill was refused"} tone="alert" />
      )}

      <Section>
        <form
          className="flex flex-col gap-4"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            save.mutate(form);
          }}
        >
          <Field label="Description" htmlFor="bill-description" hint="what the household calls it">
            <input
              id="bill-description"
              className={inputClass()}
              value={form.description}
              onChange={(event) => setHeld({ ...form, description: event.target.value })}
            />
          </Field>
          <Field label="Kind" htmlFor="bill-kind">
            <select
              id="bill-kind"
              className={inputClass()}
              value={form.kind}
              onChange={(event) => setHeld({ ...form, kind: event.target.value as BillKind })}
            >
              <option value="BILL">Bill</option>
              <option value="SUBSCRIPTION">Subscription</option>
            </select>
          </Field>
          <Field label="Expected amount" htmlFor="bill-amount" hint="as a member would write it">
            <input
              id="bill-amount"
              className={`money ${inputClass()}`}
              value={form.expected_amount}
              onChange={(event) => setHeld({ ...form, expected_amount: event.target.value })}
            />
          </Field>
          <Field
            label="Cadence"
            htmlFor="bill-cadence"
            hint="a one-off carries no cadence and exactly one date"
          >
            <select
              id="bill-cadence"
              className={inputClass()}
              value={form.cadence ?? ""}
              onChange={(event) =>
                setHeld({
                  ...form,
                  cadence: event.target.value === "" ? null : (event.target.value as Cadence),
                })
              }
            >
              {CADENCES.map((each) => (
                <option key={each.value} value={each.value}>
                  {each.label}
                </option>
              ))}
              <option value="">One-off — no cadence</option>
            </select>
          </Field>
          <Field
            label={editing ? "Next due date" : "First due date"}
            htmlFor="bill-date"
            hint={
              editing
                ? "the dates already paid stay as they are; the open ones are worked out again from here (BIL-R20)"
                : "twelve months of dates are worked out forward from here (BIL-R16)"
            }
          >
            <input
              id="bill-date"
              type="date"
              className={inputClass()}
              value={form.next_due_date}
              onChange={(event) => setHeld({ ...form, next_due_date: event.target.value })}
            />
          </Field>
          <Field
            label="Account"
            htmlFor="bill-account"
            hint="optional; a bill with no account is the household's"
          >
            <select
              id="bill-account"
              className={inputClass()}
              value={form.account_id}
              onChange={(event) => setHeld({ ...form, account_id: event.target.value })}
            >
              <option value="">No account</option>
              {(accounts.data?.accounts ?? []).map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Category" htmlFor="bill-category" hint="optional">
            <select
              id="bill-category"
              className={inputClass()}
              value={form.category_id}
              onChange={(event) => setHeld({ ...form, category_id: event.target.value })}
            >
              <option value="">No category</option>
              {(categories.data?.categories ?? []).map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
            </select>
          </Field>
          <Field
            label="Match text"
            htmlFor="bill-match"
            hint="compared against a transaction's merchant and its description"
          >
            <input
              id="bill-match"
              className={inputClass()}
              value={form.match_text}
              onChange={(event) => setHeld({ ...form, match_text: event.target.value })}
            />
          </Field>
          <Field
            label="Amount tolerance"
            htmlFor="bill-tolerance"
            hint="the room a payment has around a date's amount (BIL-R23)"
          >
            <select
              id="bill-tolerance"
              className={inputClass()}
              value={String(form.amount_tolerance_percent)}
              onChange={(event) =>
                setHeld({ ...form, amount_tolerance_percent: Number(event.target.value) })
              }
            >
              <option value="10">10 per cent</option>
              <option value="0">Exact match</option>
            </select>
          </Field>
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={save.isPending}>
              {editing ? "Save the change" : "Add the bill"}
            </Button>
            <Button variant="quiet" onClick={() => navigate("/bills")}>
              Cancel
            </Button>
          </div>
        </form>
      </Section>

      {editing ? (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">What a pause does, and does not</h2>
          <Note>
            A paused bill keeps its dates, its history and its price history; it stops being counted
            as committed money by the forecast, its dates read as paused rather than overdue, and
            resuming it counts it again (`BIL-R21`, `BIL-R32`). Nothing is deleted, and a resume is
            one press, not a re-entry — it is on the bill&apos;s own screen.
          </Note>
        </Section>
      ) : null}
    </div>
  );
}

