/**
 * What is not counted: the four ways an occurrence is kept out of a committed figure.
 *
 * `docs/mocks/phase-06-forecast/excluded.html` is the reference. A forecast carries the dates it
 * counts and the evidence for them (`FCT-R13`) and says nothing about the ones it left out, so this
 * screen reads the bills area's own answers for them — the household's bills (`BIL-R10`) and their
 * dates with the state each one is in (`BIL-R29`, `BIL-R31`) — and names the rule that keeps each one
 * out (`FCT-R09`, `FCT-R10`). The fourth way is drawn as a *silence* rather than as a row of data
 * (decision 12): an occurrence on an account the member may not read is not in their bills at all,
 * and saying so would reveal that the account exists (`FCT-R14`, `SPD-R12`).
 *
 * `FCT-R11`'s overdue date is the opposite of an exclusion, so it is drawn apart from these, in a
 * section of its own: a date past and unpaid *counts*, and a screen that filed it with the paid and
 * skipped ones would say the opposite of the rule.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link } from "react-router";

import { readBillOccurrences, readBills, type ShownOccurrenceFacts } from "../../lib/api/bills";
import { readForecast } from "../../lib/api/forecast";
import { Banner, Button, Note, Placeholder, Section } from "../../components/ui/primitives";
import { EM_DASH, isPast, postedWords } from "./wording";
import { FORECAST_PATH } from "./routes";

/** One date that is not counted, with what happened to it and the rule that keeps it out. */
type NotCounted = { description: string; due_date: string; happened: string; reason: string };

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

/** `FCT-R09`, `FCT-R10`: what happened to one date, as the approved `excluded.html` says it. */
function happenedWords(occurrence: ShownOccurrenceFacts, paused: boolean): string {
  if (occurrence.paid_transaction_id !== null) {
    return "paid by a transaction";
  }
  if (occurrence.skipped_at !== null) {
    return "skipped by a member";
  }
  if (paused) {
    return "its bill is paused";
  }
  return occurrence.text;
}

/** `FCT-R09`, `FCT-R10`: why this date is not counted as committed money, or nothing if it is. */
function notCountedWords(occurrence: ShownOccurrenceFacts, paused: boolean): string {
  if (occurrence.paid_transaction_id !== null) {
    return "no — it already happened (FCT-R10)";
  }
  if (occurrence.skipped_at !== null) {
    return "no — a member said so (FCT-R10)";
  }
  if (paused) {
    return "no — a paused bill commits nothing (FCT-R09)";
  }
  return EM_DASH;
}

export function ExcludedScreen(): JSX.Element {
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: readForecast });
  const bills = useQuery({ queryKey: ["bills"], queryFn: readBills });
  const held = bills.data?.bills ?? [];
  const dates = useQuery({
    queryKey: ["bill-occurrences", held.map((one) => one.bill.id)],
    queryFn: async (): Promise<NotCounted[]> => {
      const each = await Promise.all(
        held.map(async (one) => ({
          bill: one.bill,
          occurrences: (await readBillOccurrences(one.bill.id)).occurrences,
        })),
      );
      return each
        .flatMap(({ bill, occurrences }) =>
          occurrences.map((occurrence) => ({
            description: bill.description,
            due_date: occurrence.due_date,
            happened: happenedWords(occurrence, bill.state === "PAUSED"),
            reason: notCountedWords(occurrence, bill.state === "PAUSED"),
          })),
        )
        .filter((one) => one.reason !== EM_DASH);
    },
    enabled: bills.data !== undefined,
  });

  const waiting =
    forecast.isPending || bills.isPending || (bills.data !== undefined && dates.isPending);
  if (waiting) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">What is not counted</h1>
        <Section>
          <span className="sr-only">Loading the rules</span>
          <div className="skeleton h-64" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  const failed = forecast.error ?? bills.error ?? dates.error;
  if (failed !== null && failed !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">What is not counted</h1>
        <Banner title="The rules could not be read" tone="alert">
          {refusalOf(failed)}
        </Banner>
        <div>
          <Button
            onClick={() => {
              void forecast.refetch();
              void bills.refetch();
              void dates.refetch();
            }}
          >
            Try again
          </Button>
        </div>
      </div>
    );
  }

  const answer = forecast.data;
  const notCounted = dates.data ?? [];
  const counted =
    answer === undefined
      ? []
      : answer.periods.flatMap((period) =>
          period.committed_occurrences
            .filter((one) => isPast(one.due_date, answer))
            .map((one) => `${one.description}, ${postedWords(one.due_date)}`),
        );

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">What is not counted</h1>
        <p className="mt-1 text-sm text-text-muted">
          A committed figure is as much about what it leaves out as what it holds. Four things keep an
          occurrence out of it, and one of them is not an absence at all (`FCT-R09`, `FCT-R10`,
          `FCT-R14`).
        </p>
      </div>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">
          The four ways an occurrence is not counted
        </h2>
        {notCounted.length === 0 && counted.length === 0 ? (
          <Placeholder title="Nothing is excluded">
            <p>
              No date of this household&apos;s bills has been paid, skipped or paused, so nothing is
              being left out of the committed figures.
            </p>
          </Placeholder>
        ) : (
          <div className="overflow-x-auto">
            <table
              aria-label="The four ways an occurrence is not counted"
              className="w-full min-w-[48rem] border-collapse text-sm"
            >
              <thead>
                <tr className="text-left text-text-muted">
                  {["Occurrence", "What happened to it", "Counted as committed"].map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {notCounted.map((one) => (
                  <tr key={`${one.description}-${one.due_date}`}>
                    <td className="border-b border-line p-2">
                      {`${one.description}, ${postedWords(one.due_date)}`}
                    </td>
                    <td className="border-b border-line p-2">{one.happened}</td>
                    <td className="border-b border-line p-2">{one.reason}</td>
                  </tr>
                ))}
                <tr>
                  <td className="border-b border-line p-2">
                    <span className="font-semibold">An account you may not read</span>
                    <span className="block text-xs text-text-muted">
                      which is here as a silence, not as an absence
                    </span>
                  </td>
                  <td className="border-b border-line p-2">nothing is said about it</td>
                  <td className="border-b border-line p-2">
                    never named, and never counted as missing — naming it would reveal it exists
                    (`FCT-R14`, `SPD-R12`)
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        )}
        <Note>
          A date already paid or skipped needs nothing from anybody, so it is not committed money
          (`FCT-R10`); a paused bill&apos;s dates are kept and counted nowhere (`FCT-R09`). An
          occurrence on an account the member may not read is not in their bills at all, and nothing
          in this answer hints that it exists (`FCT-R14`, `SPD-R12`).
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">
          The one that counts although it looks past
        </h2>
        {counted.length === 0 ? (
          <Note>
            Nothing is overdue in the month in progress, so no date is counted for the reason
            `FCT-R11` gives.
          </Note>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
            {counted.map((one) => (
              <li className="flex flex-wrap justify-between gap-2" key={one}>
                <span>{one}</span>
                <span className="text-text-muted">
                  yes — it counts in the month in progress (`FCT-R11`)
                </span>
              </li>
            ))}
          </ul>
        )}
        <Note>
          <Link className="text-accent-text" to={FORECAST_PATH}>
            Back to the forecast
          </Link>
        </Note>
      </Section>
    </div>
  );
}
