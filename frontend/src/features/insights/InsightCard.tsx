/**
 * One finding, drawn as `docs/mocks/phase-07-insights/insights.html` draws a card.
 *
 * The card is the list's and the rules page's both, because the two draw the same facts, so it is here
 * rather than twice: the severity as a **word, a glyph and a border shape** (decision 2, `INS-R31`), the
 * rule's own name in monospace (decision 10), the engine's sentence as text (`INS-R03`), the facts a
 * member weighs it by — the rows it rests on, the confidence and the measure behind it, when it was
 * raised and the sync behind its data (`INS-R02`, `INS-R05`, `INS-R30`) — the state a member's own act
 * put it in, with what brings it back (`INS-R22` to `INS-R24`), and the estimate **as the answer's own
 * label** (`INS-R04`, `SPD-R23`).
 *
 * What a screen puts *on* a card — the two acts on the list, nothing on the rules page — arrives as
 * `children`, so the card holds no control of its own and no screen draws its facts a second way.
 */
import type { JSX, ReactNode } from "react";

import type { SeenInsightFacts } from "../../lib/api/insights";
import {
  backWords,
  confidenceWords,
  evidenceWords,
  hiddenStateWords,
  raisedWords,
  severityEdge,
  severityGlyph,
  severitySkin,
  stateWords,
  syncedWords,
} from "./wording";

/** The pill a hidden finding's own state is drawn in, in the shape its act has (`INS-R31`). */
function stateSkin(state: SeenInsightFacts["state"]): string {
  if (state === "DISMISSED") {
    return "border-dashed border-alert text-alert";
  }
  return "border-dotted border-line-strong text-text-muted";
}

export function InsightCard({
  seen,
  zone,
  children,
}: {
  seen: SeenInsightFacts;
  zone: string;
  children?: ReactNode;
}): JSX.Element {
  const finding = seen.insight;
  const hidden = hiddenStateWords(seen, zone);
  const back = backWords(seen, zone);

  return (
    <li
      className={`flex flex-wrap items-start justify-between gap-3 rounded-lg border border-l-4 border-line bg-surface p-4 ${severityEdge(
        finding.severity,
      )}`}
    >
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-block rounded-full border px-2 py-0.5 text-xs font-semibold ${severitySkin(
              finding.severity,
            )}`}
          >
            <span aria-hidden="true">{severityGlyph(finding.severity)}</span>{" "}
            <span>{finding.severity_text}</span>
          </span>
          <span className="font-mono text-xs text-text-muted">{finding.rule}</span>
        </div>

        <p className="mt-2 mb-0">{finding.explanation}</p>

        <p className="mt-2 mb-0 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-text-muted">
          <span>{evidenceWords(finding.evidence)}</span>
          <span>{confidenceWords(finding)}</span>
          <span>{raisedWords(finding, zone)}</span>
          <span>{syncedWords(seen, zone)}</span>
          {children === undefined ? null : (
            <span className="flex flex-wrap items-center gap-2">{children}</span>
          )}
        </p>

        {hidden === null ? null : (
          <p className="mt-1 mb-0 flex flex-wrap items-center gap-2 text-xs text-text-muted">
            <span
              className={`inline-block rounded-full border px-2 py-0.5 font-semibold ${stateSkin(
                seen.state,
              )}`}
            >
              {stateWords(seen.state)}
            </span>
            <span>{hidden}</span>
          </p>
        )}

        {back === null ? null : (
          <p className="mt-1 mb-0 text-xs text-text-muted">
            <span>{back}</span>
          </p>
        )}
      </div>

      {finding.estimate === null ? null : (
        <p className="m-0 text-sm font-semibold">
          <span>{finding.estimate.in_words}</span>
        </p>
      )}
    </li>
  );
}
