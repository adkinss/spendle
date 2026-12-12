/**
 * One insight taken apart: everything it carries, the subtraction its estimate is, and its two acts.
 *
 * `docs/mocks/phase-07-insights/insight.html` is the reference, and the sheet of 2026-12-09
 * (`docs/amendments/000-vision-plain-words-second-pass.md`, section 4.4) is what renamed it: the page is
 * titled with the rule that raised the insight, the facts are the three rows the sheet draws — *How
 * sure*, *Found* and *Data from* — and the two acts carry the reason and the window as fields beside
 * them rather than as a table about hiding. The page still carries **every fact `INS-R01` names** that a
 * member can read (`INS-R05`, `INS-R09`, `INS-R30`, `INS-R31`), and the estimate is still drawn **as the
 * subtraction it is** (decision 8, `INS-R04`). The insights area's own decisions 6, 7 and 14 are why the
 * bar a rule had to clear is not repeated here (the rules page draws it), the rows behind the estimate
 * are a page of their own, and no screen offers a way to bring a hidden insight back.
 *
 * **A finding is read, never recomputed.** The page draws one read of the finding (`ReadOneInsight`), the
 * same one the evidence page makes, and an act's answer is that same record rather than a guess at what
 * changed (`INS-R22`, `INS-R30`). Nothing here writes anything but the member's own state of one finding.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useParams } from "react-router";

import {
  Banner,
  Button,
  Field,
  Section,
  inputClass,
} from "../../components/ui/primitives";
import { dismissInsight, readOneInsight, snoozeInsight } from "../../lib/api/insights";
import type { SeenInsightFacts } from "../../lib/api/insights";
import { useViewer, zoneOf } from "../identity/useViewer";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { theEvidencePath } from "./routes";
import { Working } from "./Working";
import {
  HIDING_WORDS,
  ROW_LABELS,
  averageOf,
  backWords,
  confidenceWords,
  foundWords,
  hiddenStateWords,
  magnitudeInWords,
  moment,
  rowsOfKind,
  ruleWords,
  severityGlyph,
  severitySkin,
  sumOf,
  syncedWords,
} from "./wording";

/** `INS-R24`: the longest a snooze may be, which the field offers and the API refuses beyond. */
const THE_MOST_DAYS = 90;
/** The window a member who has not touched the field gets, which is the approved page's own example. */
const A_SNOOZE_BY_DEFAULT = 30;

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

/** `INS-R24`: the days a member typed, or the page's own window where that is not a number. */
function theDaysOf(typed: string): number {
  const written = Number.parseInt(typed, 10);
  return Number.isNaN(written) ? A_SNOOZE_BY_DEFAULT : written;
}

export function InsightScreen(): JSX.Element {
  const { insight_id: insightId = "" } = useParams();
  const [reason, setReason] = useState("");
  const [days, setDays] = useState(String(A_SNOOZE_BY_DEFAULT));
  // `INS-R34`: the page's own *Dismiss* asks first, and this is the question it is asking.
  const [asking, setAsking] = useState(false);
  const client = useQueryClient();
  const viewer = useViewer();
  const zone = zoneOf(viewer.data);
  const currency = viewer.data?.household.currency ?? "USD";

  const finding = useQuery({
    queryKey: ["insight", insightId],
    queryFn: () => readOneInsight(insightId),
  });

  /** An act answers with the row itself, so the page is redrawn from the answer rather than guessing. */
  const afterAnAct = (answered: SeenInsightFacts): void => {
    client.setQueryData(["insight", answered.insight.id], answered);
    void client.invalidateQueries();
  };
  const dismiss = useMutation({
    mutationFn: () => dismissInsight(insightId, reason === "" ? null : reason),
    onSuccess: (answered) => {
      // The finding is dismissed for this member, so the question has been answered.
      setAsking(false);
      afterAnAct(answered);
    },
  });
  const snooze = useMutation({
    mutationFn: () =>
      snoozeInsight(insightId, theDaysOf(days), reason === "" ? null : reason),
    onSuccess: afterAnAct,
  });

  // The page cannot name the rule it is about until it has read which one, so the heading it draws
  // while the finding is on its way says what the page is (the sheet's own word for one: an insight).
  const heading = <h1 className="m-0 text-2xl font-semibold">Insight</h1>;

  if (finding.isPending) {
    return (
      <div className="flex flex-col gap-4">
        {heading}
        <Section>
          <span className="sr-only">Loading the finding</span>
          <div className="flex flex-col gap-3" aria-hidden="true">
            <div className="skeleton h-6 w-56" />
            <div className="skeleton h-4 w-80" />
            <div className="skeleton h-24" />
            <div className="skeleton h-24" />
          </div>
        </Section>
      </div>
    );
  }

  if (finding.error !== null && finding.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        {heading}
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load this insight." tone="alert" />
        <div>
          <Button onClick={() => void finding.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const seen = finding.data;
  if (seen === undefined) {
    return heading;
  }

  const insight = seen.insight;
  const theState = hiddenStateWords(seen, zone);
  const back = backWords(seen, zone);
  const theRows = insight.evidence.filter((one) => one.kind !== "MONTH");
  const theMonths = rowsOfKind(insight.evidence, "MONTH");
  const hasAWorking = theRows.length > 0 && theMonths.length > 0;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">{ruleWords(insight.rule)}</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`Found ${foundWords(insight, zone)}. Last synced ${
            seen.last_successful_sync_at === null
              ? "nothing yet"
              : moment(seen.last_successful_sync_at, zone)
          }. `}
          <Link className="text-accent-text" to={theEvidencePath(insight.id)}>
            See what it&apos;s based on
          </Link>
        </p>
      </div>

      <Section>
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-block rounded-full border px-2 py-0.5 text-xs font-semibold ${severitySkin(
              insight.severity,
            )}`}
          >
            <span aria-hidden="true">{severityGlyph(insight.severity)}</span>{" "}
            <span>{insight.severity_text}</span>
          </span>
        </div>
        <p className="mt-3 mb-0 text-lg">{insight.explanation}</p>
        {theState === null ? null : (
          <p className="mt-2 mb-0 flex flex-wrap items-center gap-2 text-sm text-text-muted">
            <span>{theState}</span>
            {back === null ? null : <span>· {back}</span>}
          </p>
        )}
      </Section>

      <Section>
        <h2 className="mt-0 mb-2 text-lg font-semibold">{ROW_LABELS.couldSave}</h2>
        {insight.estimate === null ? (
          <p className="m-0 text-sm text-text-muted">This insight carries no savings estimate.</p>
        ) : (
          <>
            <p className="mt-0 mb-3 text-sm text-text-muted">
              Worked out from the transactions below.
            </p>
            <Working
              first={hasAWorking ? magnitudeInWords(sumOf(theRows), currency) : null}
              second={hasAWorking ? magnitudeInWords(averageOf(theMonths), currency) : null}
              result={insight.estimate.in_words}
            />
            <p className="mt-3 mb-0 text-sm text-text-muted">
              An estimate for a month, not money already saved.
            </p>
          </>
        )}
      </Section>

      <Section>
        <table
          aria-label="The facts of this insight"
          className="w-full border-collapse text-sm"
        >
          <tbody>
            {[
              {
                name: ROW_LABELS.howSure,
                what: confidenceWords(insight),
              },
              {
                name: ROW_LABELS.found,
                what: foundWords(insight, zone),
              },
              {
                name: ROW_LABELS.dataFrom,
                what: syncedWords(seen, zone),
              },
            ].map((field) => (
              <tr key={field.name}>
                <th
                  scope="row"
                  className="w-40 border-b border-line p-2 text-left align-top font-semibold"
                >
                  {field.name}
                </th>
                <td className="border-b border-line p-2 align-top">{field.what}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section>
        <div className="flex flex-wrap items-end gap-4">
          <Field
            label="Reason (optional)"
            htmlFor="the-reason"
            hint="Saved with your answer"
          >
            <input
              id="the-reason"
              className={inputClass()}
              value={reason}
              onChange={(event) => {
                setReason(event.target.value);
              }}
            />
          </Field>
          <Field
            label="Snooze for (days)"
            htmlFor="the-days"
            hint={`Up to ${String(THE_MOST_DAYS)}`}
            error={refusalOf(snooze.error)}
          >
            <input
              id="the-days"
              className={inputClass(snooze.error !== null && snooze.error !== undefined)}
              type="number"
              min={1}
              max={THE_MOST_DAYS}
              value={days}
              onChange={(event) => {
                setDays(event.target.value);
              }}
            />
          </Field>
          <span className="flex gap-2">
            <Button
              disabled={dismiss.isPending || snooze.isPending}
              onClick={() => {
                setAsking(true);
              }}
            >
              Dismiss
            </Button>
            <Button
              variant="quiet"
              disabled={dismiss.isPending || snooze.isPending}
              onClick={() => {
                snooze.mutate();
              }}
            >
              Snooze
            </Button>
          </span>
        </div>

        <p className="mt-3 mb-0 text-sm text-text-muted">{HIDING_WORDS}</p>
      </Section>

      {/* `INS-R34`: the page's own *Dismiss* sends nothing, and this dialog's own press is the act. The
          words are the drawing's own
          (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html`), which names the
          finding and says it stays dismissed while its evidence is unchanged (`INS-R23`). The reason
          the member typed is the act's, so the dialog's own press carries it — and a refusal is drawn
          here rather than beside the form, because this is where the act was asked. */}
      {asking ? (
        <ConfirmDialog
          title="Dismiss this finding?"
          body="The finding leaves your list and stops being counted among the open ones. It stays dismissed while the figures behind it do not change, and it comes back if they do."
          summary={
            <dl className="my-4 grid grid-cols-[9rem_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-text-muted">The finding</dt>
              <dd className="m-0">{insight.explanation}</dd>
              <dt className="text-text-muted">{ROW_LABELS.found}</dt>
              <dd className="m-0">{foundWords(insight, zone)}</dd>
            </dl>
          }
          confirmLabel="Dismiss it"
          refusal={refusalOf(dismiss.error)}
          pending={dismiss.isPending}
          onCancel={() => {
            setAsking(false);
          }}
          onConfirm={() => {
            dismiss.mutate();
          }}
        />
      ) : null}
    </div>
  );
}
