/**
 * Forecast: the whole answer, drawn as the chart, the four periods and the statement.
 *
 * `docs/mocks/phase-06-forecast/forecast.html`, `periods.html` and `basis.html` are the reference,
 * and decision 1 of that folder is this page's shape: **three sections and no sub-navigation** — the
 * chart across the horizon, the four periods with every figure, and what the forecast is based on —
 * with one line under them naming the last sync and the next one (`FCT-R30`). The page names the
 * horizon it covers (`FCT-R01`) and draws a past month nowhere (`FCT-R05`). Its words are the plain
 * ones the member approved on 2026-12-07
 * (`docs/amendments/006-forecast-plain-words-and-next-sync.md`).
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
import { COMMITTED_PATH, EXCLUDED_PATH, INCOME_PATH, PROJECTED_PATH } from "./routes";
import {
  daysWords,
  elapsedWords,
  figureOf,
  figureWords,
  freshnessWords,
  money,
  monthWords,
  monthsShortInWords,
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

/**
 * `FCT-R06`, `FCT-R16`: the note under the four periods, in the approved words of 2026-12-07.
 *
 * The month in progress is named with its own days left, because only those days are estimated.
 */
function glanceWords(current: PeriodFacts | undefined): string {
  const dash = "Months that haven't started show a dash, because nothing has been spent yet.";
  if (current?.is_in_progress !== true) {
    return dash;
  }
  const name = monthWords(current.month).split(" ")[0] ?? current.month;
  return `${dash} For ${name}, only the ${String(current.days_remaining)} days left are estimated.`;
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
          {`Money coming in and going out, this month and the next three (${horizon}).`}
        </p>
      </div>

      <Section className="min-w-0">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="m-0 text-lg font-semibold">Spending across the horizon</h2>
          {current?.is_in_progress === true ? (
            <Pill>{`${monthWords(current.month)} is in progress · ${String(current.days_remaining)} days left`}</Pill>
          ) : null}
        </div>
        <SpendingChart periods={answer.periods} />
        <Note>
          Each bar is one month&apos;s spending, and the number above it is the total of all three
          parts. Income is in the table below, and past months are on the Dashboard.
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">The horizon at a glance</h2>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {answer.periods.map((period) => (
            <Strip key={period.month} period={period} />
          ))}
        </div>
        <Note>{glanceWords(current)}</Note>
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
                ].map((heading, at) => (
                  // `FCT-R39`: the five money headings sit over their figures (`SPD-R08`).
                  <th
                    scope="col"
                    className={`border-b border-line p-2${at >= 2 ? " text-right" : ""}`}
                    key={heading}
                  >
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
          Select an amount to see what&apos;s in it. Paid, skipped and paused bills aren&apos;t
          included.{" "}
          <Link className="text-accent-text underline" to={EXCLUDED_PATH}>
            See what&apos;s left out
          </Link>
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">The basis statement</h2>
        <blockquote className="m-0 rounded-lg border-l-4 border-accent-text bg-surface-high p-4">
          <p className="m-0 text-base">{answer.basis.statement}</p>
          <dl className="mt-4 grid grid-cols-2 gap-4 text-sm md:grid-cols-5">
            <Part label="Bills due" value={String(answer.basis.bills_counted)} />
            <Part label="Bills total" value={money(answer.basis.committed_total_minor)} />
            <Part
              label="Months used"
              value={`${String(answer.basis.months_averaged.length)} — ${monthsShortInWords(
                answer.basis.months_averaged,
              )}`}
            />
            <Part label="Spending categories" value={String(answer.basis.categories_counted)} />
            <Part label="Other spending a month" value={money(answer.basis.projected_total_minor)} />
          </dl>
        </blockquote>
        <Note>These are the same numbers the chart and the table use.</Note>
      </Section>

      {/* `FCT-R30`, `SPD-R24`: the last sync and the next one, in the one line that replaced the box. */}
      <p className="m-0 text-sm text-text-muted">
        {freshnessWords(answer.freshness, answer.time_zone)}
      </p>
    </div>
  );
}
