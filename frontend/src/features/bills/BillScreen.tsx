/**
 * Bills → one bill: its whole record, its twelve dates with the state of each, and the acts a member
 * has on a date — link a payment, unlink one, skip a date.
 *
 * `docs/mocks/phase-05-bills/bill.html` and `link.html` are the reference. The record is drawn as the
 * facts `BIL-R10` names, including the match text and the tolerance, because a member chasing a
 * payment that did not match needs to see what it was compared against. Each date carries its state
 * as a word with its own shape (`BIL-R31`), and the amount drawn is the date's own rather than the
 * bill's current expectation — which is what `BIL-R35`'s accepted price moves while a settled date
 * keeps what was expected of it. Linking is drawn as suggestions with reasons rather than as a
 * search: each row near the date carries the condition of `BIL-R22` it failed, which is the one fact
 * the read can give (`spendle.bills.api.facts`), and the four reasons are the four sentences
 * `wording.ts` writes.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { readTransaction, type TransactionFacts } from "../../lib/api/accounts";
import {
  type BillFacts,
  type LinkCandidateFacts,
  type ShownOccurrenceFacts,
  pauseBill,
  readBillOccurrences,
  readLinkCandidates,
  readOneBill,
  resumeBill,
  linkTransaction,
  skipOccurrence,
  unlinkTransaction,
} from "../../lib/api/bills";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Note, Section } from "../../components/ui/primitives";
import { money, moment, ownerWords, postedWords } from "../accounts/wording";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { useViewer, zoneOf } from "../identity/useViewer";
import { BILLS_PATH } from "./BillsLayout";
import { useLabels, type Labels } from "./names";
import { StatePill } from "./StatePill";
import { billCadenceWords, billStateWords, conditionWords, dayWords, kindWords, toleranceWords } from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/**
 * What paid a date: the transaction the occurrence names, read from the transactions area.
 *
 * The occurrence carries the transaction's id and nothing else (`BIL-R16`), so the description, the
 * amount and the account come from `GET /api/transactions/{id}` — the read the accounts area owns.
 * The transaction itself is edited there, never here (`BIL-R10`'s note that the bill reads it and the
 * transactions area owns its category and its split).
 */
function PaidCell({
  transactionId,
  labels,
}: {
  transactionId: string;
  labels: Labels;
}): JSX.Element {
  const transaction = useQuery({
    queryKey: ["transaction", transactionId],
    queryFn: () => readTransaction(transactionId),
  });
  const held: TransactionFacts | undefined = transaction.data?.transaction;
  if (held === undefined) {
    return <span className="text-text-muted">{`transaction ${transactionId.slice(0, 8)}`}</span>;
  }
  return (
    <span>
      {`${held.description} ${money(held.amount_minor, "USD")}`}
      <span className="block text-xs text-text-muted">
        {`${postedWords(held.posted_date)} · ${labels.accountName(held.account_id)}`}
      </span>
    </span>
  );
}

/** One candidate the read suggests for a date: the row, the condition it failed, and the way in. */
function Suggestion({
  candidate,
  labels,
  matchText,
  onLink,
  busy,
}: {
  candidate: LinkCandidateFacts;
  labels: Labels;
  matchText: string;
  onLink: (transactionId: string) => void;
  busy: boolean;
}): JSX.Element {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line py-3">
      <span>
        <span className="font-semibold">
          {`${candidate.description} ${money(candidate.amount_minor, "USD")}`}
        </span>
        <span className="block text-xs text-text-muted">
          {`${postedWords(candidate.posted_date)} · ${labels.accountName(candidate.account_id)}`}
        </span>
      </span>
      <span className="text-sm text-alert">
        {candidate.failed.map((condition) => conditionWords(condition, matchText)).join("; ")}
      </span>
      <Button variant="quiet" onClick={() => onLink(candidate.transaction_id)} disabled={busy}>
        Link
      </Button>
    </div>
  );
}

export function BillScreen(): JSX.Element {
  const { billId = "" } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const viewer = useViewer();
  const labels = useLabels();
  const [linking, setLinking] = useState<string | null>(null);
  // `BIL-R39`: the date whose payment an *Unlink* would take away, held while the confirmation is open.
  const [unlinking, setUnlinking] = useState<string | null>(null);

  const bill = useQuery({ queryKey: ["bill", billId], queryFn: () => readOneBill(billId) });
  const dates = useQuery({
    queryKey: ["bill", billId, "occurrences"],
    queryFn: () => readBillOccurrences(billId),
  });
  const candidates = useQuery({
    queryKey: ["bill", "link-candidates", linking],
    queryFn: () => readLinkCandidates(linking ?? ""),
    enabled: linking !== null,
  });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const pause = useMutation({ mutationFn: () => pauseBill(billId), onSuccess: afterWriting });
  const resume = useMutation({ mutationFn: () => resumeBill(billId), onSuccess: afterWriting });
  const skip = useMutation({
    mutationFn: (occurrenceId: string) => skipOccurrence(occurrenceId),
    onSuccess: afterWriting,
  });
  const unlink = useMutation({
    mutationFn: (occurrenceId: string) => unlinkTransaction(occurrenceId),
    onSuccess: () => {
      // The link is gone, so the confirmation has nothing left to ask about.
      setUnlinking(null);
      afterWriting();
    },
  });
  const link = useMutation({
    mutationFn: (transactionId: string) => linkTransaction(linking ?? "", transactionId),
    onSuccess: () => {
      setLinking(null);
      afterWriting();
    },
  });

  const mayAct = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";
  const zone = zoneOf(viewer.data);
  const memberId = viewer.data?.member.id ?? null;
  const held: BillFacts | undefined = bill.data?.bill;
  const itsDates = dates.data?.occurrences ?? [];

  if (bill.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the bill</span>
        <div className="skeleton h-64" aria-hidden="true" />
      </Section>
    );
  }

  if (held === undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">A bill</h1>
        <Banner title="Couldn't load this bill." tone="alert" />
        <div>
          <Button variant="quiet" onClick={() => navigate(BILLS_PATH)}>
            Back to the bills
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="m-0 text-2xl font-semibold">{held.description}</h1>
          <span className="inline-block rounded-full border border-line-strong px-2 py-0.5 text-xs text-text-muted">
            {kindWords(held.kind)}
          </span>
          <span className="inline-block rounded-full border border-line-strong px-2 py-0.5 text-xs text-text-muted">
            {billStateWords(held.state)}
          </span>
        </div>
        <p className="mt-1 text-sm text-text-muted">
          {`${labels.accountName(held.account_id)} · ${labels.categoryName(
            held.category_id,
          )} · ${billCadenceWords(held)}`}
        </p>
      </div>

      {[pause, resume, link, skip]
        .map((mutation) => refusalOf(mutation.error))
        .filter((message): message is string => message !== null)
        .map((message) => (
          <Banner key={message} title={message} tone="alert" />
        ))}

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">Due dates</h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[52rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Date", "Amount", "Status", "Paid by"]
                  .concat(mayAct ? ["Actions"] : [])
                  .map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
              </tr>
            </thead>
            <tbody>
              {itsDates.map((occurrence: ShownOccurrenceFacts) => {
                const paid = occurrence.paid_transaction_id !== null;
                const skipped = occurrence.skipped_at !== null;
                return (
                  <tr key={occurrence.id}>
                    <td className="border-b border-line p-2">{postedWords(occurrence.due_date)}</td>
                    <td className="money border-b border-line p-2 text-right">
                      {money(occurrence.expected_amount_minor, "USD")}
                    </td>
                    <td className="border-b border-line p-2">
                      <StatePill state={occurrence.state} text={occurrence.text} />
                    </td>
                    <td className="border-b border-line p-2">
                      {paid && occurrence.paid_transaction_id !== null ? (
                        <PaidCell
                          transactionId={occurrence.paid_transaction_id}
                          labels={labels}
                        />
                      ) : skipped ? (
                        <span className="text-xs text-text-muted">
                          {`Skipped by ${ownerWords(
                            occurrence.skipped_by_member_id ?? "",
                            memberId,
                          )}, ${dayWords(occurrence.skipped_at ?? "", zone)}`}
                        </span>
                      ) : (
                        <span className="text-xs text-text-muted">&mdash;</span>
                      )}
                    </td>
                    {mayAct ? (
                      <td className="border-b border-line p-2">
                        {paid ? (
                          <Button
                            variant="quiet"
                            onClick={() => setUnlinking(occurrence.id)}
                            disabled={unlink.isPending}
                          >
                            Unlink
                          </Button>
                        ) : skipped ? (
                          <span className="text-xs text-text-muted">&mdash;</span>
                        ) : (
                          <span className="flex flex-wrap gap-2">
                            <Button variant="quiet" onClick={() => setLinking(occurrence.id)}>
                              Link a payment
                            </Button>
                            <Button
                              variant="quiet"
                              onClick={() => skip.mutate(occurrence.id)}
                              disabled={skip.isPending}
                            >
                              Skip
                            </Button>
                          </span>
                        )}
                      </td>
                    ) : null}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <Note>
          Twelve due dates, past ones kept. Unlinking a payment reopens the date and changes nothing
          else.
        </Note>
      </Section>

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Details</h2>
        <ul className="flex flex-col gap-2 text-sm">
          {(
            [
              ["Name", held.description],
              ["Type", kindWords(held.kind)],
              ["Amount", money(held.expected_amount_minor, "USD")],
              ["How often", billCadenceWords(held)],
              ["Next due", postedWords(held.next_due_date)],
              ["Account", labels.accountName(held.account_id)],
              ["Category", labels.categoryName(held.category_id)],
              ["Matches payments named", held.match_text],
              [
                "Allowed difference",
                toleranceWords(held.expected_amount_minor, held.amount_tolerance_percent),
              ],
              ["Status", billStateWords(held.state)],
              ["Came from", held.candidate_id === null ? "you added it" : "a suggestion"],
              ["Added", moment(held.created_at, zone)],
            ] as [string, string][]
          ).map(([label, value]) => (
            <li key={label} className="flex justify-between gap-4 border-b border-line pb-1">
              <span className="text-text-muted">{label}</span>
              <span>{value}</span>
            </li>
          ))}
        </ul>
        {mayAct ? (
          <div className="mt-4 flex flex-wrap gap-3">
            <Link
              className="inline-block rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text"
              to={`${BILLS_PATH}/${held.id}/edit`}
            >
              Edit
            </Link>
            {held.state === "PAUSED" ? (
              <Button onClick={() => resume.mutate()} disabled={resume.isPending}>
                Resume
              </Button>
            ) : (
              <Button onClick={() => pause.mutate()} disabled={pause.isPending}>
                Pause
              </Button>
            )}
            <Link
              className="inline-block rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text"
              to={`${BILLS_PATH}/${held.id}/prices`}
            >
              Price history
            </Link>
          </div>
        ) : null}
      </Section>

      {linking === null ? null : (
        <Section>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="m-0 text-lg font-semibold">
              {`Possible payments (${String(candidates.data?.candidates.length ?? 0)})`}
            </h2>
            <Button variant="quiet" onClick={() => setLinking(null)}>
              Close
            </Button>
          </div>
          {candidates.error === null || candidates.error === undefined ? null : (
            <p className="mt-3 text-sm text-alert">{refusalOf(candidates.error)}</p>
          )}
          {(candidates.data?.candidates ?? []).map((candidate) => (
            <Suggestion
              key={candidate.transaction_id}
              candidate={candidate}
              labels={labels}
              matchText={held.match_text}
              onLink={(transactionId) => link.mutate(transactionId)}
              busy={link.isPending}
            />
          ))}
          <Note>
            Linking a payment is your own act: a payment the allowed difference refuses never pays a
            date on its own.
          </Note>
        </Section>
      )}

      {/* `BIL-R39`: the date's own *Unlink* sends nothing, and this dialog's own press is the act. The
          words are the drawing's own
          (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html`), and a refusal is
          drawn here rather than at the top of the page, because this is where the act was asked. */}
      {unlinking === null ? null : (
        <ConfirmDialog
          title="Unlink this payment?"
          body="The transaction stops paying this bill. The bill stays with its own due date, the transaction stays in its account, and you can link the two again."
          confirmLabel="Unlink the payment"
          refusal={refusalOf(unlink.error)}
          pending={unlink.isPending}
          onCancel={() => setUnlinking(null)}
          onConfirm={() => unlink.mutate(unlinking)}
        />
      )}
    </div>
  );
}

