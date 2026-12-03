/**
 * Projected spending, category by category: one period's projection taken apart.
 *
 * `docs/mocks/phase-06-forecast/projected.html` is the reference, and decision 10 of that folder is
 * the shape here: a category whose whole average is a committed bill projects nothing and is **left
 * out** rather than drawn as a row of noughts (`FCT-R17`) — and the note names it, which is what
 * makes the omission visible rather than silent. `FCT-R15`'s subtraction is drawn as its own column,
 * because that is the arithmetic a member is being shown: the months' average, less the committed
 * amount of those same months, is what is left to project. `FCT-R21` is why the total row is a figure
 * of the answer rather than a sum this screen made: a total a screen added up would be a second
 * computation, and `FCT-R31` allows exactly one.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link, useParams } from "react-router";

import { readForecast } from "../../lib/api/forecast";
import { Banner, Button, Note, Pill, Section } from "../../components/ui/primitives";
import { NotInTheForecast, ProjectionNote, ProjectionRow, periodOf } from "./monthly";
import { FORECAST_PATH } from "./routes";
import { figureOf, figureWords, money, monthWords, monthsShortInWords, statusWords } from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

export function ProjectedScreen(): JSX.Element {
  const { month } = useParams();
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: readForecast });
  const answer = forecast.data;

  if (forecast.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Projected spending</h1>
        <Section>
          <span className="sr-only">Loading the projection</span>
          <div className="skeleton h-64" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (forecast.error !== null && forecast.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Projected spending</h1>
        <Banner title="The forecast could not be read" tone="alert">
          {refusalOf(forecast.error)}
        </Banner>
        <div>
          <Button onClick={() => void forecast.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  if (answer === undefined) {
    return <h1 className="m-0 text-2xl font-semibold">Projected spending</h1>;
  }
  const { period, horizon } = periodOf(answer, month);
  if (period === null) {
    return <NotInTheForecast horizon={horizon} />;
  }
  const rows = period.projected_spending.filter((one) => one.amount_minor !== 0);
  const scaled = period.is_in_progress
    ? `This month is still running, so each figure is scaled to the ${String(
        period.days_remaining,
      )} days ${monthWords(period.month)} has left of it (FCT-R16).`
    : "A month that has not begun carries its whole amount, so nothing here is scaled (FCT-R16).";

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {`${monthWords(period.month)}'s projected spending`}
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          Where the spending of this period is modelled from: each category&apos;s own months, its own
          average, and what its bills already account for (`FCT-R15`). Nothing here is a stored
          forecast point; it is worked out again on every read (`FCT-R04`).
        </p>
      </div>

      <Section className="min-w-0">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="m-0 text-lg font-semibold">
            {`${monthWords(period.month)}, category by category`}
          </h2>
          <Pill>{statusWords(period)}</Pill>
        </div>
        <div className="overflow-x-auto">
          <table
            aria-label={`${monthWords(period.month)}, category by category`}
            className="w-full min-w-[48rem] border-collapse text-sm"
          >
            <thead>
              <tr className="text-left text-text-muted">
                {[
                  "Category",
                  "3-month average",
                  "Less committed",
                  `Projected for ${monthWords(period.month)}`,
                ].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((one) => (
                <ProjectionRow key={one.category_id} one={one} />
              ))}
              <tr className="bg-surface-high font-semibold">
                <td className="p-2">{`${String(rows.length)} categories`}</td>
                <td className="p-2" />
                <td className="p-2" />
                <td className="money p-2 text-right">
                  {figureWords(figureOf(period.spending, "PROJECTED"))}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <ProjectionNote
          rows={period.projected_spending}
          months={monthsShortInWords(period.months_averaged)}
          scaled={scaled}
        />
        <Note>
          {`The figure the total carries is the answer's own: ${money(
            figureOf(period.spending, "PROJECTED")?.amount_minor ?? 0,
          )} for ${monthWords(period.month)}, which is the sum of the rows drawn above and of the categories left out at nought (FCT-R21).`}{" "}
          <Link className="text-accent-text" to={FORECAST_PATH}>
            Back to the forecast
          </Link>
        </Note>
      </Section>
    </div>
  );
}
