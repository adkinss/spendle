/**
 * Forecast: the whole answer, drawn as the chart, the four periods and the statement.
 *
 * `docs/mocks/phase-06-forecast/forecast.html`, `periods.html` and `basis.html` are the reference,
 * and decision 1 of that folder is this page's shape: **three sections and no sub-navigation** — the
 * chart across the horizon, the four periods with every figure, and what the forecast says about
 * itself. The page names the horizon it covers and the instant it was read (`FCT-R01`, `FCT-R03`),
 * says that nothing here is stored (`FCT-R04`), and draws a past month nowhere (`FCT-R05`).
 *
 * Three of the mocks' decisions are held in the markup rather than in a note. The three kinds of
 * figure are named wherever they appear — in the chart's legend, in every table heading and beside
 * every amount (`SPD-R22`, `FCT-R26`). A month that has not begun shows an em dash rather than
 * `$0.00`, because nothing has happened there yet (`FCT-R06`, `SPD-R25`, decision 7). And each figure
 * that has something behind it is a link to the screen that takes it apart, with the note under the
 * table saying what is *not* counted and where that is shown (`FCT-R13`, `FCT-R21`, decision 8).
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link } from "react-router";

import { readForecast, type PeriodFacts } from "../../lib/api/forecast";
import { Banner, Button, Note, Pill, Section } from "../../components/ui/primitives";
import { SpendingChart } from "./SpendingChart";
import { COMMITTED_PATH, EXCLUDED_PATH, FORECAST_PATH, INCOME_PATH, PROJECTED_PATH } from "./routes";
import {
  daysWords,
  elapsedWords,
  figureOf,
  figureWords,
  freshnessWords,
  money,
  monthWords,
  monthsShortInWords,
  readOnWords,
  statusWords,
} from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

/** One figure with the words that say what it is, which is how every part of the statement is drawn. */
function Part({ label, value }: { label: string; value: string }): JSX.Element {
  return (
    <div className="flex flex-col gap-1">
      <dt className="text-xs font-semibold uppercase tracking-wide text-text-muted">{label}</dt>
      <dd className="money m-0 text-base font-semibold">{value}</dd>
    </div>
  );
}

/** One period of the strip: its three spending figures, and its days where it is the month running. */
function Strip({ period }: { period: PeriodFacts }): JSX.Element {
  const figures: [string, string][] = [
    ["Actual spend", figureWords(figureOf(period.spending, "ACTUAL"))],
    ["Committed", figureWords(figureOf(period.spending, "COMMITTED"))],
    ["Projected", figureWords(figureOf(period.spending, "PROJECTED"))],
  ];
  return (
    <article
      className={`flex flex-col gap-3 rounded-lg border bg-surface-high p-4 ${
        period.is_in_progress ? "border-accent-text" : "border-line"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold">{monthWords(period.month)}</span>
        <Pill>{statusWords(period)}</Pill>
      </div>
      <dl className="m-0 flex flex-col gap-1 text-sm">
        {figures.map(([label, value]) => (
          <div className="flex justify-between gap-2" key={label}>
            <dt className="text-text-muted">{label}</dt>
            <dd className="money m-0">{value}</dd>
          </div>
        ))}
      </dl>
      {period.is_in_progress ? (
        <p className="m-0 text-xs text-text-muted">{daysWords(period)}</p>
      ) : null}
    </article>
  );
}

export function ForecastScreen(): JSX.Element {
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: readForecast });

  if (forecast.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Forecast</h1>
        <Section>
          <span className="sr-only">Loading the forecast</span>
          <div className="skeleton h-64" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (forecast.error !== null && forecast.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Forecast</h1>
        <Banner title="The forecast could not be read" tone="alert">
          {refusalOf(forecast.error)}
        </Banner>
        <div>
          <Button onClick={() => void forecast.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const answer = forecast.data;
  if (answer === undefined) {
    return <h1 className="m-0 text-2xl font-semibold">Forecast</h1>;
  }
  const first = answer.months[0];
  const last = answer.months[answer.months.length - 1];
  const horizon =
    first === undefined || last === undefined
      ? "the four months ahead"
      : `${monthWords(first)} to ${monthWords(last)}`;

  const current = answer.periods[0];

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Forecast</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`Where the money is going. This covers the current month and the next three — ${horizon} — read on ${readOnWords(answer.freshness, answer.time_zone)}, in the household's own zone ${answer.time_zone}. Nothing here is stored: every figure is worked out again from the transactions, the bills and the categories each time it is read (FCT-R04).`}
        </p>
      </div>

      <Section className="min-w-0">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="m-0 text-lg font-semibold">Spending across the horizon</h2>
          {current?.is_in_progress === true ? (
            <Pill>{`${monthWords(current.month)} is in progress · ${String(current.days_remaining)} days left`}</Pill>
          ) : null}
        </div>
        <p className="mt-0 mb-4 text-xs uppercase tracking-wide text-text-muted">
          Each bar is one period. Actual is spend already made, committed is what a confirmed bill
          falls due for, and projected is modelled from the complete months behind the horizon. The
          figure above a bar is its three parts summed, and says so rather than being left to be
          inferred.
        </p>
        <SpendingChart periods={answer.periods} />
        <Note>
          {`Spending is drawn as magnitude; the signed figures — income among them — are in the period table. The three kinds are never added together silently: each is labelled where it is shown (FCT-R26, SPD-R22). A past month is not in a forecast at all — once a month is over it is history, and history is the dashboard's own chart (FCT-R05).`}
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">The horizon at a glance</h2>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {answer.periods.map((period) => (
            <Strip key={period.month} period={period} />
          ))}
        </div>
        <Note>
          A period that has not started has no actual figure at all: an em dash, not a zero, because
          nothing has happened there yet (`SPD-R25`). A whole month carries the full projected
          amount; the month still running carries only the days it has left (`FCT-R16`).
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">Every figure, by period</h2>
        <div className="overflow-x-auto">
          <table
            aria-label="Every figure, by period"
            className="w-full min-w-[52rem] border-collapse text-sm"
          >
            <thead>
              <tr className="text-left text-text-muted">
                {[
                  "Period",
                  "Status",
                  "Income — actual",
                  "Income — projected",
                  "Spend — actual",
                  "Spend — committed",
                  "Spend — projected",
                ].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {answer.periods.map((period) => (
                <tr key={period.month} className={period.is_in_progress ? "bg-surface-high" : ""}>
                  <td className="border-b border-line p-2">
                    <span className="font-semibold">{monthWords(period.month)}</span>
                    {period.is_in_progress ? (
                      <span className="block text-xs text-text-muted">{elapsedWords(period)}</span>
                    ) : null}
                  </td>
                  <td className="border-b border-line p-2">
                    <Pill>{statusWords(period)}</Pill>
                  </td>
                  <td className="money border-b border-line p-2 text-right">
                    {figureWords(figureOf(period.income, "ACTUAL"))}
                  </td>
                  <td className="border-b border-line p-2 text-right">
                    <Link className="money text-accent-text" to={`${INCOME_PATH}/${period.month}`}>
                      {figureWords(figureOf(period.income, "PROJECTED"))}
                    </Link>
                  </td>
                  <td className="money border-b border-line p-2 text-right">
                    {figureWords(figureOf(period.spending, "ACTUAL"))}
                  </td>
                  <td className="border-b border-line p-2 text-right">
                    <Link
                      className="money text-accent-text"
                      to={`${COMMITTED_PATH}/${period.month}`}
                    >
                      {figureWords(figureOf(period.spending, "COMMITTED"))}
                    </Link>
                  </td>
                  <td className="border-b border-line p-2 text-right">
                    <Link
                      className="money text-accent-text"
                      to={`${PROJECTED_PATH}/${period.month}`}
                    >
                      {figureWords(figureOf(period.spending, "PROJECTED"))}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Note>
          There is no committed income, because nothing commits money into an account — the committed
          part is a confirmed bill falling due (`FCT-R08`). Each committed and projected figure is a
          link to the screen that takes it apart: the dates it is the sum of (`FCT-R13`) and the
          categories it was built from (`FCT-R21`).{" "}
          <Link className="text-accent-text" to={EXCLUDED_PATH}>
            What is not counted
          </Link>{" "}
          is the other half of a committed figure.
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">The basis statement</h2>
        <blockquote className="m-0 rounded-lg border-l-4 border-accent-text bg-surface-high p-4">
          <p className="m-0 text-base">{answer.basis.statement}</p>
          <dl className="mt-4 grid grid-cols-2 gap-4 text-sm md:grid-cols-5">
            <Part label="Bills counted" value={String(answer.basis.bills_counted)} />
            <Part label="Their committed total" value={money(answer.basis.committed_total_minor)} />
            <Part
              label="Months averaged"
              value={`${String(answer.basis.months_averaged.length)} — ${monthsShortInWords(
                answer.basis.months_averaged,
              )}`}
            />
            <Part label="Variable categories" value={String(answer.basis.categories_counted)} />
            <Part label="Their projected total" value={money(answer.basis.projected_total_minor)} />
          </dl>
        </blockquote>
        <Note>
          The statement is generated from the figures it describes, so the sentence and the totals
          cannot disagree (`FCT-R29`). Every amount in it is the same figure the chart and the period
          table show, taken from one computation (`FCT-R31`).
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">
          How fresh the input is, and what may be named as missing
        </h2>
        <p className="mt-0 mb-4 text-sm text-text-muted">
          {freshnessWords(answer.freshness, answer.time_zone)}
        </p>
        <div className="overflow-x-auto">
          <table
            aria-label="An absence the answer may name"
            className="w-full min-w-[44rem] border-collapse text-sm"
          >
            <thead>
              <tr className="text-left text-text-muted">
                {[
                  "An absence the answer may name",
                  "Why a viewer can tell it is genuinely absent",
                ].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[
                [
                  "Too little history",
                  "the projected figures say how many months they used, and zero when there are none (FCT-R18)",
                ],
                [
                  "A sync that has never succeeded, or is stale",
                  "the answer states the last successful sync and its age (FCT-R30)",
                ],
                [
                  "A connection that stopped reporting",
                  "the connection's own state is visible to the member who owns it (SYN-R45)",
                ],
                [
                  "An account you may not read",
                  "never named, and never counted as missing — naming it would reveal it exists (FCT-R14, SPD-R12)",
                ],
              ].map(([named, why]) => (
                <tr key={named}>
                  <td className="border-b border-line p-2 font-semibold">{named}</td>
                  <td className="border-b border-line p-2 text-text-muted">{why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Note>
          <Link className="text-accent-text" to={FORECAST_PATH}>
            The forecast
          </Link>{" "}
          is one answer, read by this page and by the dashboard&apos;s panels alike (`FCT-R31`).
        </Note>
      </Section>
    </div>
  );
}
