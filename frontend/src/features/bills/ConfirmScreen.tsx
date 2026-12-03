/**
 * Bills → To confirm → one finding: the sheet a member confirms a finding in.
 *
 * `docs/mocks/phase-05-bills/confirm.html` is the reference, and its ninth decision is the point:
 * `BIL-R14` names four facts the finding decides — the description from the merchant, the amount from
 * the group's most recent row, the cadence from the finding and the account from the group — so each
 * of those four is drawn as an ordinary editable field with a line saying where the prefill came
 * from. Confirming makes a bill of the finding and works out its dates (`BIL-R16`); dismissing
 * records that the household does not want it proposed again (`BIL-R11`).
 *
 * **Two things the mock draws that this screen does not send, and why.** The confirm route accepts
 * exactly the four prefills (`spendle.bills.api.candidates.CandidateConfirmation`) and refuses
 * anything else, so kind, category, match text and tolerance are changed afterwards on the bill's own
 * form (`BIL-R19`). The first due date is worked out by the server from the finding's last payment
 * (`BIL-R16`) and is not a request field, so it is shown as a derived line rather than an input that
 * would go nowhere.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { useNavigate, useParams } from "react-router";

import { readAccounts } from "../../lib/api/accounts";
import { type Cadence, confirmCandidate, dismissCandidate, readCandidates } from "../../lib/api/bills";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Field, Section, inputClass } from "../../components/ui/primitives";
import { postedWords } from "../accounts/wording";
import { CADENCES } from "./cadences";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/** The four prefills `BIL-R14` makes editable, as the strings a member typed. */
type Confirmation = {
  description: string;
  expected_amount: string;
  cadence: Cadence;
  account_id: string;
};

function amountText(minorUnits: number): string {
  return (minorUnits / 100).toFixed(2);
}

export function ConfirmScreen(): JSX.Element {
  const { candidateId = "" } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const candidates = useQuery({ queryKey: ["bill-candidates"], queryFn: readCandidates });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const [held, setHeld] = useState<Confirmation | null>(null);

  const candidate = (candidates.data?.candidates ?? []).find((one) => one.id === candidateId);
  // The form starts from the finding's four prefills; a member correcting one keeps it in `held`.
  const form: Confirmation | null =
    held ??
    (candidate === undefined
      ? null
      : {
          description: candidate.merchant,
          expected_amount: amountText(candidate.expected_amount_minor),
          cadence: candidate.cadence,
          account_id: candidate.account_id,
        });

  const confirm = useMutation({
    mutationFn: (submission: Confirmation) => confirmCandidate(candidateId, submission),
    onSuccess: (made) => {
      void client.invalidateQueries();
      navigate(`/bills/${made.bill.id}`);
    },
  });
  const dismiss = useMutation({
    mutationFn: () => dismissCandidate(candidateId),
    onSuccess: () => {
      void client.invalidateQueries();
      navigate("/bills/candidates");
    },
  });

  if (candidates.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the finding</span>
        <div className="skeleton h-64" aria-hidden="true" />
      </Section>
    );
  }

  if (candidate === undefined || form === null) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Confirm a finding</h1>
        <Banner title="This finding has already been answered" tone="alert">
          No finding with this id is waiting on a decision. A bill came from it, or a member dismissed
          it, so there is nothing to confirm here (`BIL-R11`).
        </Banner>
        <div>
          <Button variant="quiet" onClick={() => navigate("/bills/candidates")}>
            Back to the findings
          </Button>
        </div>
      </div>
    );
  }

  const account = (accounts.data?.accounts ?? []).find((one) => one.id === form.account_id);
  const cadenceLabel =
    CADENCES.find((each) => each.value === candidate.cadence)?.label ?? candidate.cadence;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">{`Confirm ${form.description}`}</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`${String(candidate.occurrences)} payments on ${account?.name ?? form.account_id}, ${cadenceLabel}.
          Confirming makes a bill of this and works out its dates; dismissing instead records that
          this household does not want it proposed again (BIL-R11).`}
        </p>
      </div>

      {confirm.error === null || confirm.error === undefined ? null : (
        <Banner title={refusalOf(confirm.error) ?? "The confirmation was refused"} tone="alert" />
      )}
      {dismiss.error === null || dismiss.error === undefined ? null : (
        <Banner title={refusalOf(dismiss.error) ?? "The dismissal was refused"} tone="alert" />
      )}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">The bill this makes</h2>
        <form
          className="flex flex-col gap-4"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            confirm.mutate(form);
          }}
        >
          <Field
            label="Description"
            htmlFor="confirm-description"
            hint="prefilled from the finding's merchant"
          >
            <input
              id="confirm-description"
              className={inputClass()}
              value={form.description}
              onChange={(event) => setHeld({ ...form, description: event.target.value })}
            />
          </Field>
          <Field
            label="Expected amount"
            htmlFor="confirm-amount"
            hint="prefilled from the group's most recent payment"
          >
            <input
              id="confirm-amount"
              className={`money ${inputClass()}`}
              value={form.expected_amount}
              onChange={(event) => setHeld({ ...form, expected_amount: event.target.value })}
            />
          </Field>
          <Field label="Cadence" htmlFor="confirm-cadence" hint="prefilled from the finding">
            <select
              id="confirm-cadence"
              className={inputClass()}
              value={form.cadence}
              onChange={(event) => setHeld({ ...form, cadence: event.target.value as Cadence })}
            >
              {CADENCES.map((each) => (
                <option key={each.value} value={each.value}>
                  {each.label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Account" htmlFor="confirm-account" hint="prefilled from the group">
            <select
              id="confirm-account"
              className={inputClass()}
              value={form.account_id}
              onChange={(event) => setHeld({ ...form, account_id: event.target.value })}
            >
              {(accounts.data?.accounts ?? []).map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
            </select>
          </Field>
          <Field
            label="First due date"
            htmlFor="confirm-first-date"
            hint={`worked out by the server from the finding's last payment on ${postedWords(
              candidate.last_posted_date,
            )}; twelve dates follow it (BIL-R16)`}
          >
            <input
              id="confirm-first-date"
              className={inputClass()}
              value="Worked out when confirmed"
              readOnly
            />
          </Field>
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={confirm.isPending}>
              Confirm and work out its dates
            </Button>
            <Button variant="quiet" onClick={() => dismiss.mutate()} disabled={dismiss.isPending}>
              Dismiss this finding
            </Button>
          </div>
        </form>
      </Section>
    </div>
  );
}
