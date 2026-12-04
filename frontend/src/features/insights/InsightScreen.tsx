/**
 * One finding taken apart: everything it carries, the subtraction its estimate is, and its two acts.
 *
 * `docs/mocks/phase-07-insights/insight.html` is the reference, and three of its decisions live here.
 * The page carries **every fact `INS-R01` names** — the rule, the severity as a word, the confidence with
 * the measure it came from, the sentence, the identity and the sync behind the data (`INS-R05`, `INS-R11`,
 * `INS-R30`, `INS-R31`) — with the bar the rule had to clear beside it (decision 6). The estimate is
 * drawn **as the subtraction it is** (decision 8, `INS-R04`), which is `Working`'s business. And the two
 * acts are here as **the forms that can carry a reason and a window** (decision 14, `INS-R22` to
 * `INS-R25`): the list's cards press once with nothing to say, and this page is where a member says why
 * and for how long, which is the reason `dismissed.html` reads back.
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
import { theEvidencePath } from "./routes";
import { Working } from "./Working";
import {
  HIDING_WAYS,
  averageOf,
  backWords,
  confidenceWords,
  hiddenStateWords,
  magnitudeInWords,
  raisedWords,
  rowsOfKind,
  RULE_THRESHOLDS,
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
    onSuccess: afterAnAct,
  });
  const snooze = useMutation({
    mutationFn: () =>
      snoozeInsight(insightId, theDaysOf(days), reason === "" ? null : reason),
    onSuccess: afterAnAct,
  });

  const heading = <h1 className="m-0 text-2xl font-semibold">One finding taken apart</h1>;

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
        <Banner title="The finding could not be read" tone="alert">
          {refusalOf(finding.error)}
        </Banner>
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
        {heading}
        <p className="mt-1 text-sm text-text-muted">
          {"Everything this finding carries, and the subtraction its estimate is. Its rows are on "}
          <Link className="text-accent-text" to={theEvidencePath(insight.id)}>
            the evidence behind it
          </Link>
          .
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
          <span className="font-mono text-xs text-text-muted">{insight.rule}</span>
        </div>
        <p className="mt-3 mb-0 text-lg">{insight.explanation}</p>
        <p className="mt-2 mb-0 text-sm text-text-muted">
          The sentence the engine wrote, carrying the figures of its own evidence — never a figure
          without the rows behind it (INS-R03).
        </p>
        {theState === null ? null : (
          <p className="mt-2 mb-0 flex flex-wrap items-center gap-2 text-sm text-text-muted">
            <span>{theState}</span>
            {back === null ? null : <span>· {back}</span>}
          </p>
        )}
      </Section>

      <Section>
        <h2 className="mt-0 mb-2 text-lg font-semibold">The estimate</h2>
        {insight.estimate === null ? (
          <p className="m-0 text-sm text-text-muted">
            This finding carries no savings estimate (INS-R01).
          </p>
        ) : (
          <>
            <p className="mt-0 mb-3 text-sm text-text-muted">
              Worked out from the rows it rests on, not guessed (INS-R04).
            </p>
            <Working
              first={hasAWorking ? magnitudeInWords(sumOf(theRows), currency) : null}
              second={hasAWorking ? magnitudeInWords(averageOf(theMonths), currency) : null}
              result={insight.estimate.in_words}
            />
            <p className="mt-3 mb-0 text-sm text-text-muted">
              What has gone out on this finding&apos;s own rows, less the same point in the months it is
              measured against. It is a monthly estimate in whole cents, and it is not money already
              saved (INS-R04, INS-R29).
            </p>
          </>
        )}
      </Section>

      <Section>
        <h2 className="mt-0 mb-3 text-lg font-semibold">What this finding is</h2>
        <table aria-label="What this finding is" className="w-full border-collapse text-sm">
          <tbody>
            {[
              {
                name: "Rule",
                what: RULE_THRESHOLDS[insight.rule],
                why: "a named, separately tested function (INS-R06)",
              },
              {
                name: "Severity",
                what: `${insight.severity_text} — named in words, with its own glyph and shape, never carried by colour alone (INS-R31)`,
                why: "",
              },
              {
                name: "Confidence",
                what: confidenceWords(insight),
                why: "the measure it came from is named with it (INS-R05)",
              },
              {
                name: "Raised",
                what: raisedWords(insight, zone),
                why: "by the run that followed the sync below (INS-R09)",
              },
              {
                name: "The data behind it",
                what: syncedWords(seen, zone),
                why: "the last successful sync, which is what a finding names (INS-R30)",
              },
              {
                name: "Identity",
                what: insight.id,
                why: "kept when its evidence changes and its figures are updated (INS-R11). The deduplication key the engine keys a repeated run by is not part of this answer.",
              },
            ].map((field) => (
              <tr key={field.name}>
                <th
                  scope="row"
                  className="w-40 border-b border-line p-2 text-left align-top font-semibold"
                >
                  {field.name}
                </th>
                <td className="border-b border-line p-2 align-top">
                  <span className={field.name === "Identity" ? "font-mono text-xs" : ""}>
                    {field.what}
                  </span>
                  {field.why === "" ? null : (
                    <span className="mt-1 block text-xs text-text-muted">{field.why}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section>
        <h2 className="mt-0 mb-3 text-lg font-semibold">The two ways you could hide it</h2>
        <table
          aria-label="The two ways you could hide it"
          className="w-full border-collapse text-sm"
        >
          <thead>
            <tr className="text-left text-text-muted">
              {["Act", "What it does, for you", "What brings it back"].map((heading) => (
                <th scope="col" className="border-b border-line p-2" key={heading}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {HIDING_WAYS.map((way) => (
              <tr key={way.act}>
                <td className="border-b border-line p-2 align-top font-semibold">{way.act}</td>
                <td className="border-b border-line p-2 align-top text-text-muted">{way.hides}</td>
                <td className="border-b border-line p-2 align-top text-text-muted">
                  {way.bringsBack}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="mt-4 flex flex-wrap items-end gap-4">
          <Field
            label="Why are you hiding it? (optional)"
            htmlFor="the-reason"
            hint="recorded with your answer, so a finding read later says why (INS-R22)"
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
            label="Days to hide it for"
            htmlFor="the-days"
            hint={`up to ${String(THE_MOST_DAYS)} days (INS-R24)`}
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
                dismiss.mutate();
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

        {dismiss.error === null || dismiss.error === undefined ? null : (
          <div className="mt-3">
            <Banner title="That finding could not be hidden" tone="alert">
              {refusalOf(dismiss.error)}
            </Banner>
          </div>
        )}

        <p className="mt-3 mb-0 text-sm text-text-muted">
          Both acts are yours alone and change no money, and any member may use them (INS-R25). The rows
          this finding rests on are the ones the evidence page lists, and they are read rather than
          recomputed (INS-R02 to INS-R04, INS-R14).
        </p>
      </Section>
    </div>
  );
}
