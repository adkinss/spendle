/**
 * The three things the forecast's detail screens share: which period they are about, what a screen
 * says when the address names a month the forecast does not cover, and the row the three tables draw
 * their categories with.
 *
 * `FCT-R05` is why the second exists at all: a past month is not in a forecast, and neither is a
 * month past the fourth, so an address that names one of those is a month this page has nothing to
 * say about — which is a stated absence rather than an error (`SPD-R25`). Nothing here reads the
 * API: every one of these screens draws the same single answer (`FCT-R31`), and the month in the
 * address only chooses which period of it to draw.
 */
import type { JSX } from "react";
import { Link } from "react-router";

import type { CategoryProjectionFacts, ForecastFacts, PeriodFacts } from "../../lib/api/forecast";
import { Note, Placeholder, Section } from "../../components/ui/primitives";
import { FORECAST_PATH } from "./routes";
import { money, monthWords } from "./wording";

/** `FCT-R01`: the period of this answer that the address named, or nothing if it names no period. */
export function periodOf(answer: ForecastFacts, month: string | undefined): {
  period: PeriodFacts | null;
  horizon: string;
} {
  const first = answer.months[0];
  const last = answer.months[answer.months.length - 1];
  const horizon =
    first === undefined || last === undefined
      ? "the four months ahead"
      : `${monthWords(first)} to ${monthWords(last)}`;
  return { period: answer.periods.find((one) => one.month === month) ?? null, horizon };
}

/** `FCT-R05`: an address naming a month the forecast does not cover, said rather than left blank. */
export function NotInTheForecast({ horizon }: { horizon: string }): JSX.Element {
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h1 className="m-0 text-2xl font-semibold">Not in this forecast</h1>
      <Section>
        <Placeholder title="That month is not in this forecast">
          <p>
            A forecast only covers {horizon}: the month the household is in and the three after it.
            A month that is over is history rather than a period of a forecast (`FCT-R05`).
          </p>
          <p className="mt-4">
            <Link className="text-accent-text" to={FORECAST_PATH}>
              Back to the forecast
            </Link>
          </p>
        </Placeholder>
      </Section>
    </div>
  );
}

/** One category's row of a projection table: its average, its committed part and what is left. */
export function ProjectionRow({ one }: { one: CategoryProjectionFacts }): JSX.Element {
  return (
    <tr>
      <td className="border-b border-line p-2 font-semibold">{one.name}</td>
      <td className="money border-b border-line p-2 text-right">{money(one.average_minor)}</td>
      <td className="money border-b border-line p-2 text-right">
        {one.committed_minor === 0 ? "—" : money(one.committed_minor)}
      </td>
      <td className="money border-b border-line p-2 text-right">{money(one.amount_minor)}</td>
    </tr>
  );
}

/** The note under a projection table, which is where every rule a reader needs is said. */
export function ProjectionNote({
  rows,
  months,
  scaled,
}: {
  rows: CategoryProjectionFacts[];
  months: string;
  scaled: string;
}): JSX.Element {
  const leftOut = rows.filter((one) => one.amount_minor === 0);
  return (
    <Note>
      {leftOut.length === 0
        ? "Every category of the set projects something, so none is left out. "
        : leftOut.map((one) => `${one.name} is not drawn here: ${whyLeftOut(one)}. `).join("")}
      {`Each figure is the category's monthly average less the committed amount of those same months, so a bill already counted as committed is never counted twice (FCT-R15). A projection is never negative: a subtraction that leaves nothing projects zero (FCT-R17). The months these figures were averaged from: ${months} (FCT-R20). ${scaled}`}
    </Note>
  );
}

/** `FCT-R17`, `FCT-R18`, `FCT-R16`: why one category's projected amount is nought. */
function whyLeftOut(one: CategoryProjectionFacts): string {
  if (one.average_minor === 0) {
    return "it has no history to be modelled from (FCT-R18)";
  }
  if (one.average_minor === one.committed_minor) {
    return "its whole three-month average is the committed amount of those months (FCT-R15, FCT-R17)";
  }
  return "the month has no days left to project into (FCT-R16)";
}
