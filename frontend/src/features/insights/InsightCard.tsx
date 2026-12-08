/**
 * One finding, drawn as `docs/mocks/phase-07-insights/insights.html` draws a card.
 *
 * The card is the list's and the rules page's both, because the two draw the same facts, so it is here
 * rather than twice: the severity as a **word, a glyph and a border shape** (decision 2, `INS-R31`), the
 * type's own **plain name** (`INS-R32`), the engine's sentence as text (`INS-R03`), and the facts a
 * member weighs it by set out as **labelled rows** rather than run into one line — the estimate, the
 * confidence with the measure behind it, the rows it rests on, and when it was found (`INS-R33`,
 * `INS-R02`, `INS-R05`, `INS-R09`) — with the state a member's own act put it in and what brings it back
 * (`INS-R22` to `INS-R24`).
 *
 * What a screen puts *on* a card — the three acts on the list, nothing on the rules page — arrives as
 * `children`, so the card holds no control of its own and no screen draws its facts a second way. Each
 * act is an icon button whose words are its accessible name and its tooltip (`SPD-R37`), and the sync
 * behind the data is **not** on the card: it is named once for the whole list (`INS-R30`).
 */
import type { JSX, ReactNode } from "react";

import type { SeenInsightFacts } from "../../lib/api/insights";
import {
  backWords,
  byYouWords,
  confidenceWords,
  evidenceWords,
  foundWords,
  ROW_LABELS,
  ruleWords,
  severityEdge,
  severityGlyph,
  severitySkin,
  stateWords,
} from "./wording";

/** The pill a hidden finding's own state is drawn in, in the shape its act has (`INS-R31`). */
function stateSkin(state: SeenInsightFacts["state"]): string {
  if (state === "DISMISSED") {
    return "border-dashed border-alert text-alert";
  }
  return "border-dotted border-line-strong text-text-muted";
}

/** One labelled row of a card: the label a member reads down, and the value beside it (`INS-R33`). */
function Row({ label, value }: { label: string; value: ReactNode }): JSX.Element {
  return (
    <div className="flex flex-wrap gap-x-3">
      <dt className="text-text-muted sm:w-24 sm:shrink-0">{label}</dt>
      <dd className="m-0 min-w-0 flex-1">{value}</dd>
    </div>
  );
}

export function InsightCard({
  seen,
  zone,
  children,
  note,
}: {
  seen: SeenInsightFacts;
  zone: string;
  children?: ReactNode;
  note?: ReactNode;
}): JSX.Element {
  const finding = seen.insight;
  const back = backWords(seen, zone);

  return (
    <li
      className={`flex flex-col gap-2 rounded-lg border border-l-4 border-line bg-surface p-3 sm:p-4 ${severityEdge(
        finding.severity,
      )}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`inline-block rounded-full border px-2 py-0.5 text-xs font-semibold ${severitySkin(
            finding.severity,
          )}`}
        >
          <span aria-hidden="true">{severityGlyph(finding.severity)}</span>{" "}
          <span>{finding.severity_text}</span>
        </span>
        {/* `INS-R32`: the type's plain name — "Spending more than usual" — never its identifier. */}
        <span className="text-sm font-semibold">{ruleWords(finding.rule)}</span>
        {children === undefined ? null : (
          <span className="ml-auto flex flex-wrap items-center gap-1">{children}</span>
        )}
      </div>

      <p className="m-0 text-sm">{finding.explanation}</p>

      <dl className="m-0 flex flex-col gap-0.5 text-xs">
        {finding.estimate === null ? null : (
          <Row
            label={ROW_LABELS.couldSave}
            value={<span className="font-semibold">{finding.estimate.in_words}</span>}
          />
        )}
        <Row label={ROW_LABELS.howSure} value={confidenceWords(finding)} />
        <Row label={ROW_LABELS.basedOn} value={evidenceWords(finding.evidence)} />
        <Row label={ROW_LABELS.found} value={foundWords(finding, zone)} />
        {seen.state === "OPEN" ? null : (
          <Row
            label={stateWords(seen.state)}
            value={
              <>
                <span
                  className={`mr-2 inline-block rounded-full border px-2 py-0.5 font-semibold ${stateSkin(
                    seen.state,
                  )}`}
                >
                  {stateWords(seen.state)}
                </span>
                {byYouWords(seen, zone)}
              </>
            }
          />
        )}
        {back === null ? null : <Row label={ROW_LABELS.back} value={back} />}
      </dl>

      {note === undefined ? null : (
        <p className="m-0 text-xs text-text-muted">{note}</p>
      )}
    </li>
  );
}
