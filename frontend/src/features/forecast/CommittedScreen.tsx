/**
 * Committed, taken apart: the dates one period's committed figure is the sum of.
 *
 * `docs/mocks/phase-06-forecast/committed.html` is the reference. `FCT-R13` requires the answer to
 * carry the bills and occurrences that produced the figure, so this screen draws them with the total
 * as a row of the same table — decision 8 of the mocks, because a total whose bills are out of sight
 * is exactly the figure that requirement exists to prevent. `FCT-R11`'s overdue date is drawn as the
 * exception it is (decision 9): "overdue" and "not counted" read alike and are opposites, so every
 * row says in words why it counts. The four ways a date is *not* counted have a screen of their own,
 * which is linked from here.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link, useParams } from "react-router";

import { readForecast, type PeriodFacts } from "../../lib/api/forecast";
import { Banner, Button, Note, Pill, Section } from "../../components/ui/primitives";
import { NotInTheForecast, periodOf } from "./monthly";
import { EXCLUDED_PATH } from "./routes";
import {
  figureOf,
  figureWords,
  monthWords,
  postedWords,
  statusWords,
  whyCountedWords,
} from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

/** `FCT-R13`: the bills behind a committed figure, which is what the total is a sum of. */
function billsCounted(period: PeriodFacts): number {
  return new Set(period.committed_occurrences.map((one) => one.bill_id)).size;
}

export function CommittedScreen(): JSX.Element {
  const { month } = useParams();
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: readForecast });
  const answer = forecast.data;

  if (forecast.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Committed</h1>
        <Section>
          <span className="sr-only">Loading the committed figure</span>
          <div className="skeleton h-64" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (forecast.error !== null && forecast.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Committed</h1>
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
    return <h1 className="m-0 text-2xl font-semibold">Committed</h1>;
  }
  const { period, horizon } = periodOf(answer, month);
  if (period === null) {
    return <NotInTheForecast horizon={horizon} />;
  }
  const drawn = period.committed_occurrences;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {`${monthWords(period.month)}'s committed figure, taken apart`}
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          Every date this month&apos;s committed figure is the sum of, and why each one counts. The
          committed part is what a confirmed bill falls due for and nothing else (`FCT-R08`), read in
          the household&apos;s own zone from the one computation the whole page is drawn from
          (`FCT-R31`).
        </p>
      </div>

      <Section className="min-w-0">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="m-0 text-lg font-semibold">
            {`The dates behind ${monthWords(period.month)}`}
          </h2>
          <Pill>{statusWords(period)}</Pill>
        </div>
        {drawn.length === 0 ? (
          <Note>
            {`No confirmed bill falls due in ${monthWords(period.month)}, so nothing is committed in it (FCT-R08).`}
          </Note>
        ) : (
          <div className="overflow-x-auto">
            <table
              aria-label={`The dates behind ${monthWords(period.month)}`}
              className="w-full min-w-[48rem] border-collapse text-sm"
            >
              <thead>
                <tr className="text-left text-text-muted">
                  {["Bill", "Due date", "Amount — committed", "Why it counts"].map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {drawn.map((one) => (
                  <tr key={one.occurrence_id}>
                    <td className="border-b border-line p-2 font-semibold">{one.description}</td>
                    <td className="border-b border-line p-2">{postedWords(one.due_date)}</td>
                    <td className="money border-b border-line p-2 text-right">
                      {figureWords({ kind: "COMMITTED", amount_minor: one.amount_minor })}
                    </td>
                    <td className="border-b border-line p-2 text-text-muted">
                      {whyCountedWords(one.due_date, answer)}
                    </td>
                  </tr>
                ))}
                <tr className="bg-surface-high font-semibold">
                  <td className="p-2">
                    {`${String(billsCounted(period))} bills — the month's committed figure`}
                  </td>
                  <td className="p-2">{monthWords(period.month)}</td>
                  <td className="money p-2 text-right">
                    {figureWords(figureOf(period.spending, "COMMITTED"))}
                  </td>
                  <td className="p-2 text-xs font-normal text-text-muted">
                    The sum of the amounts above, carried by the answer itself (FCT-R13)
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        )}
        <Note>
          Each amount is the date&apos;s own, so a price a member has accepted moves the dates it
          applies to and no others (`FCT-R12`). A date past and unpaid is counted in the month in
          progress rather than dropped, so an overdue bill does not vanish from the picture
          (`FCT-R11`).{" "}
          <Link className="text-accent-text" to={EXCLUDED_PATH}>
            What is not counted
          </Link>{" "}
          is the other half of this figure.
        </Note>
      </Section>
    </div>
  );
}
