/**
 * Projected income, computed by exactly the same arithmetic as the spending.
 *
 * `docs/mocks/phase-06-forecast/income.html` is the reference. `FCT-R19` is the whole point of this
 * screen: income is projected the way spending is — the same months, the same subtraction, the same
 * scaling for the month still running (`FCT-R16`) — so the two screens are one table over two lists
 * of categories, and neither can drift from the other. `FCT-R20` is why the months it averaged are
 * named here, and `FCT-R21` why every category is a row: a total can be taken apart.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link, useParams } from "react-router";

import { readForecast } from "../../lib/api/forecast";
import { Banner, Button, Note, Pill, Section } from "../../components/ui/primitives";
import { NotInTheForecast, ProjectionNote, ProjectionRow, periodOf } from "./monthly";
import { FORECAST_PATH } from "./routes";
import { figureOf, figureWords, monthWords, monthsShortInWords, statusWords } from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

export function IncomeScreen(): JSX.Element {
  const { month } = useParams();
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: readForecast });
  const answer = forecast.data;

  if (forecast.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Projected income</h1>
        <Section>
          <span className="sr-only">Loading the projected income</span>
          <div className="skeleton h-64" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (forecast.error !== null && forecast.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Projected income</h1>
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
    return <h1 className="m-0 text-2xl font-semibold">Projected income</h1>;
  }
  const { period, horizon } = periodOf(answer, month);
  if (period === null) {
    return <NotInTheForecast horizon={horizon} />;
  }
  const rows = period.projected_income.filter((one) => one.amount_minor !== 0);
  const scaled = period.is_in_progress
    ? `This month is still running, so each figure is scaled to the ${String(
        period.days_remaining,
      )} days ${monthWords(period.month)} has left of it (FCT-R16).`
    : "A month that has not begun carries its whole amount, so nothing here is scaled (FCT-R16).";

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {`${monthWords(period.month)}'s income, projected the same way`}
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          The same months, the same subtraction and the same scaling the spending is projected by, run
          over the household&apos;s income categories instead (`FCT-R19`). The answer names the months
          it averaged and carries every category&apos;s own figure (`FCT-R20`, `FCT-R21`).
        </p>
      </div>

      <Section className="min-w-0">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="m-0 text-lg font-semibold">
            {`${monthWords(period.month)}'s income, category by category`}
          </h2>
          <Pill>{statusWords(period)}</Pill>
        </div>
        <div className="overflow-x-auto">
          <table
            aria-label={`${monthWords(period.month)}'s income, category by category`}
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
                <td className="p-2">{`${String(rows.length)} income categories`}</td>
                <td className="p-2" />
                <td className="p-2" />
                <td className="money p-2 text-right">
                  {figureWords(figureOf(period.income, "PROJECTED"))}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <ProjectionNote
          rows={period.projected_income}
          months={monthsShortInWords(period.months_averaged)}
          scaled={scaled}
        />
        <Note>
          The period table beside this screen shows the same two income figures for every period of
          the horizon, taken from this one answer (`FCT-R31`).{" "}
          <Link className="text-accent-text" to={FORECAST_PATH}>
            Back to the forecast
          </Link>
        </Note>
      </Section>
    </div>
  );
}
