/**
 * Bills → To confirm: the groups detection found, drawn as their evidence, with the two answers a
 * member has about one.
 *
 * `docs/mocks/phase-05-bills/candidates.html` is the reference, and its ninth decision is the point:
 * a finding is drawn as its evidence rather than as a suggestion with a button — the merchant, the
 * account, the cadence and the day it keeps, how many of the group's rows the run saw, the amount of
 * the most recent one and when the run last saw it. `BIL-R14` names the four facts confirming a
 * finding prefills, and every one of them is editable on the next screen; `BIL-R09` is why nothing
 * here is a bill yet, and `BIL-R11` gives the two answers, Confirm and Dismiss.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link } from "react-router";

import { type CandidateFacts, dismissCandidate, readBills, readCandidates } from "../../lib/api/bills";
import { ApiError } from "../../lib/api/client";
import { THE_BILLS_HINT } from "../getting-started/hints";
import { Banner, Button, Note, Placeholder, Section } from "../../components/ui/primitives";
import { BulbGlyph } from "../../app/icons";
import { money, moment, postedWords } from "../accounts/wording";
import { useViewer, zoneOf } from "../identity/useViewer";
import { BILLS_PATH } from "./BillsLayout";
import { useLabels, type Labels } from "./names";
import { cadenceWords } from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

function Finding({
  candidate,
  labels,
  zone,
  mayAct,
  onDismiss,
  busy,
}: {
  candidate: CandidateFacts;
  labels: Labels;
  zone: string;
  mayAct: boolean;
  onDismiss: (candidate: CandidateFacts) => void;
  busy: boolean;
}): JSX.Element {
  return (
    <div className="grid grid-cols-1 gap-3 border-b border-line py-4 md:grid-cols-4 md:items-center">
      <span>
        <span className="font-semibold">{candidate.merchant}</span>
        <span className="block text-xs text-text-muted">
          {`${labels.accountName(candidate.account_id)} · kept from the group's rows`}
        </span>
      </span>
      <span>
        {cadenceWords(candidate.cadence, candidate.day)}
        <span className="block text-xs text-text-muted">kept from the group&apos;s rows</span>
      </span>
      <span className="flex flex-col text-sm text-text-muted">
        <span>{`${String(candidate.occurrences)} rows`}</span>
        <span>{`${money(candidate.expected_amount_minor, "USD")} latest`}</span>
        <span>{`last posted ${postedWords(candidate.last_posted_date)}`}</span>
        <span>{`seen ${moment(candidate.last_seen_at, zone)}`}</span>
      </span>
      {mayAct ? (
        <span className="flex flex-wrap gap-2">
          <Link
            className="rounded-md border border-primary-strong bg-primary-strong px-3 py-1.5 text-sm font-semibold text-on-primary"
            to={`${BILLS_PATH}/candidates/${candidate.id}`}
          >
            Confirm
          </Link>
          <Button variant="quiet" onClick={() => onDismiss(candidate)} disabled={busy}>
            Dismiss
          </Button>
        </span>
      ) : null}
    </div>
  );
}

export function CandidatesScreen(): JSX.Element {
  const viewer = useViewer();
  const labels = useLabels();
  const client = useQueryClient();
  const mayAct = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";
  const candidates = useQuery({ queryKey: ["bill-candidates"], queryFn: readCandidates });
  // `GST-R14`: the guide's line belongs here while step 8 is not done — no bill yet, or a finding
  // still waiting to be answered. Both halves are the step's own facts, so the line is gone exactly
  // when the guide's step 8 reads Done.
  const bills = useQuery({ queryKey: ["bills"], queryFn: readBills, enabled: mayAct });
  const stepIsDone =
    (bills.data?.bills.length ?? 0) > 0 && (candidates.data?.candidates.length ?? 1) === 0;
  const dismiss = useMutation({
    mutationFn: (candidate: CandidateFacts) => dismissCandidate(candidate.id),
    onSuccess: () => {
      void client.invalidateQueries();
    },
  });
  const zone = zoneOf(viewer.data);

  if (candidates.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">To confirm</h1>
        <Section>
          <span className="sr-only">Loading the findings</span>
          <div className="skeleton h-48" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (candidates.error !== null && candidates.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">To confirm</h1>
        <Banner title="The findings could not be read" tone="alert">
          {refusalOf(candidates.error)}
        </Banner>
        <div>
          <Button onClick={() => void candidates.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = candidates.data?.candidates ?? [];
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">To confirm</h1>
        <p className="mt-1 text-sm text-text-muted">
          Payments that repeat, found among the household&apos;s transactions by detection. Each one
          is a proposal: no bill exists until a member confirms it, and nothing detection does changes
          a transaction.
        </p>
      </div>

      {mayAct && !stepIsDone ? (
        <div className="rounded-md border border-l-4 border-guide bg-guide-soft px-4 py-3">
          {/* `GST-R14`: one line, with no press of its own — the list it is about is right below it. */}
          <span className="flex items-center gap-2 text-sm text-text">
            <BulbGlyph />
            {THE_BILLS_HINT}
          </span>
        </div>
      ) : null}

      {dismiss.error === null || dismiss.error === undefined ? null : (
        <Banner title={refusalOf(dismiss.error) ?? "The dismissal was refused"} tone="alert" />
      )}

      {held.length === 0 ? (
        <Section>
          <Placeholder title="Nothing to confirm">
            <p>
              Detection found no repeating group that no bill has come from yet. A group a member has
              answered is not here: a confirmed one has a bill, and a dismissed one is away for six
              months.
            </p>
          </Placeholder>
        </Section>
      ) : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-2 text-lg font-semibold">{`Found (${String(held.length)})`}</h2>
          {held.map((candidate) => (
            <Finding
              key={candidate.id}
              candidate={candidate}
              labels={labels}
              zone={zone}
              mayAct={mayAct}
              onDismiss={(one) => dismiss.mutate(one)}
              busy={dismiss.isPending}
            />
          ))}
          <Note>
            Only the four facts a candidate holds are shown, so the run can be checked: what the
            merchant normalizes to, the cadence and the day the group keeps, the number of
            rows it saw, and the amount of the most recent one. Confirming opens the finding with
            those four already filled in, and every one of them stays editable. A run writes one
            finding per merchant, account and cadence however often it runs, and changes no
            transaction.
          </Note>
        </Section>
      )}
    </div>
  );
}
