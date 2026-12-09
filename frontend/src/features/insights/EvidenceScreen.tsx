/**
 * The transactions and months behind one insight: the rows themselves, and the arithmetic the estimate is.
 *
 * `docs/mocks/phase-07-insights/evidence.html` is the reference, and decision 7 is why this is a page of
 * its own: the fields of an insight and the tables behind it do not fit one screen. `INS-R02` requires a
 * finding to rest on rows a person can read, each resolving to the transaction, bill or month it names, so
 * the tables print **the rows** — under the heading the sheet of 2026-12-09 draws: the month they cover,
 * the count of them, and the same days in each of the months they are measured against — and never a
 * summary of them. `INS-R03` requires the figures in an insight's sentence to be the figures of its
 * evidence, which is what the two tables come to; and `INS-R04` requires an estimate to be derived from
 * that evidence, which is the subtraction at the foot of the page.
 *
 * **Two things the approved page draws are not drawn, because the answer does not hold them**: the
 * number of rows each month held (an evidence row carries a month, an amount and no count) and the
 * deduplication key, which belongs to the insight's own page. Nothing is invented in their place — a
 * table is drawn only where there are rows for it, and a subtraction only where there is something to
 * subtract.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { useParams } from "react-router";

import { Banner, Button, Section } from "../../components/ui/primitives";
import { readOneInsight } from "../../lib/api/insights";
import type { EvidenceFacts } from "../../lib/api/insights";
import { useViewer } from "../identity/useViewer";
import { Working } from "./Working";
import {
  averageOf,
  evidenceWords,
  magnitudeInWords,
  money,
  monthOfRowsWords,
  postedWords,
  rowsOfKind,
  sumOf,
} from "./wording";

/** `INS-R02`: one table of the rows a finding rests on, with the total its own figures come to. */
function TheRows({
  title,
  rows,
  currency,
  totalLabel,
  totalOf,
  dated = false,
}: {
  title: string;
  rows: EvidenceFacts[];
  currency: string;
  totalLabel: string;
  totalOf: (held: EvidenceFacts[]) => number;
  dated?: boolean;
}): JSX.Element {
  return (
    <div className="min-w-0">
      <p className="mt-0 mb-2 text-xs font-semibold uppercase tracking-wide text-text-muted">
        {title}
      </p>
      <div className="overflow-x-auto">
        <table aria-label={title} className="w-full min-w-[26rem] border-collapse text-sm">
          <thead>
            <tr className="text-left text-text-muted">
              {dated ? (
                <th scope="col" className="border-b border-line p-2">
                  Date
                </th>
              ) : null}
              <th scope="col" className="border-b border-line p-2">
                Description
              </th>
              <th scope="col" className="border-b border-line p-2 text-right">
                Amount
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={`${row.kind}-${row.reference}`}>
                {dated ? (
                  <td className="border-b border-line p-2">
                    {row.on === null ? "—" : postedWords(row.on)}
                  </td>
                ) : null}
                <td className="border-b border-line p-2 font-semibold">{row.label}</td>
                <td className="money border-b border-line p-2 text-right">
                  {money(row.amount_minor, currency)}
                </td>
              </tr>
            ))}
            <tr>
              <td className="border-b border-line p-2 font-semibold" colSpan={dated ? 2 : 1}>
                {totalLabel}
              </td>
              <td className="money border-b border-line p-2 text-right font-semibold">
                {money(totalOf(rows), currency)}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}


export function EvidenceScreen(): JSX.Element {
  const { insight_id: insightId = "" } = useParams();
  const viewer = useViewer();
  const currency = viewer.data?.household.currency ?? "USD";

  const finding = useQuery({
    queryKey: ["insight", insightId],
    queryFn: () => readOneInsight(insightId),
  });

  const heading = <h1 className="m-0 text-2xl font-semibold">What this is based on</h1>;

  if (finding.isPending) {
    return (
      <div className="flex flex-col gap-4">
        {heading}
        <Section>
          <span className="sr-only">Loading the evidence</span>
          <div className="flex flex-col gap-3" aria-hidden="true">
            <div className="skeleton h-5 w-64" />
            <div className="skeleton h-28" />
            <div className="skeleton h-28" />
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
        <Banner title="Couldn't load what this is based on." tone="alert" />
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
  const theRows = insight.evidence.filter((row) => row.kind !== "MONTH");
  const theMonths = rowsOfKind(insight.evidence, "MONTH");
  const dated = theRows.some((row) => row.on !== null);
  const hasAWorking = theRows.length > 0 && theMonths.length > 0;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        {heading}
        <p className="mt-1 text-sm text-text-muted">
          The transactions and months behind an insight.
        </p>
      </div>

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">
          {theRows.length === 0 ? "The bills it rests on" : `${monthOfRowsWords(theRows)}, so far`}
        </h2>
        <div className="grid gap-6 lg:grid-cols-2">
          <TheRows
            title={evidenceWords(theRows)}
            rows={theRows}
            currency={currency}
            totalLabel="Total"
            totalOf={sumOf}
            dated={dated}
          />
          {theMonths.length === 0 ? null : (
            <TheRows
              title="The same days in each of the last three months"
              rows={theMonths}
              currency={currency}
              totalLabel="Average"
              totalOf={averageOf}
            />
          )}
        </div>
        <p className="mt-4 mb-0 text-sm text-text-muted">
          Every row opens the transaction it names.
        </p>
      </Section>

      <Section>
        <h2 className="mt-0 mb-3 text-lg font-semibold">Could save</h2>
        {insight.estimate === null ? (
          <p className="m-0 text-sm text-text-muted">This insight carries no savings estimate.</p>
        ) : (
          <>
            <Working
              first={hasAWorking ? magnitudeInWords(sumOf(theRows), currency) : null}
              second={hasAWorking ? magnitudeInWords(averageOf(theMonths), currency) : null}
              result={insight.estimate.in_words}
            />
            <p className="mt-3 mb-0 text-sm text-text-muted">
              a month — an estimate, not money already saved
            </p>
          </>
        )}
      </Section>
    </div>
  );
}
