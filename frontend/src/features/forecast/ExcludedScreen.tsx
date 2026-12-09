/**
 * What's left out: the bills the forecast doesn't count, and the one overdue date it does.
 *
 * `docs/mocks/phase-06-forecast/excluded.html` is the reference. A forecast carries the dates it
 * counts and the evidence for them (`FCT-R13`) and says nothing about the ones it left out, so this
 * screen reads the bills area's own answers for them — the household's bills (`BIL-R10`) and their
 * dates with the state each one is in (`BIL-R29`, `BIL-R31`) — and names why each one is not counted
 * (`FCT-R09`, `FCT-R10`). A date on an account the member may not read is a *silence* rather than a
 * row of data (decision 12): the screen draws nothing about it, because a row about it is what would
 * say the account exists (`FCT-R14`, `SPD-R12`) — which is why the approved sheet of 2026-12-09
 * removed the row that used to name it.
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
import { isPast, monthNameWords, postedWords, todayInZone } from "./wording";
import { FORECAST_PATH } from "./routes";

/** One date that is not counted, and why not — the two columns of the approved table. */
type NotCounted = { description: string; due_date: string; why: string };

/**
 * `FCT-R09`, `FCT-R10`: why one date is not counted, in the approved `excluded.html`'s words, or
 * `null` for a date that counts and so does not belong in this table.
 *
 * The day a date was skipped is read where the household is (`SPD-R06`), which is why the zone is
 * handed in: a member's answer is about their own calendar, not the one the server wrote.
 */
function whyNotCountedWords(
  occurrence: ShownOccurrenceFacts,
  paused: boolean,
  timeZone: string | undefined,
): string | null {
  if (occurrence.paid_transaction_id !== null) {
    return "Already paid";
  }
  if (occurrence.skipped_at !== null) {
    const day =
      timeZone === undefined
        ? occurrence.skipped_at.slice(0, 10)
        : todayInZone(occurrence.skipped_at, timeZone);
    return `Skipped on ${postedWords(day)}`;
  }
  if (paused) {
    return "Bill is paused";
  }
  return null;
}

export function ExcludedScreen(): JSX.Element {
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: readForecast });
  const bills = useQuery({ queryKey: ["bills"], queryFn: readBills });
  const held = bills.data?.bills ?? [];
  const zone = forecast.data?.time_zone;
  const dates = useQuery({
    queryKey: ["bill-occurrences", held.map((one) => one.bill.id)],
    queryFn: async (): Promise<NotCounted[]> => {
      const each = await Promise.all(
        held.map(async (one) => ({
          bill: one.bill,
          occurrences: (await readBillOccurrences(one.bill.id)).occurrences,
        })),
      );
      return each.flatMap(({ bill, occurrences }) =>
        occurrences
          .map((occurrence) => ({
            description: bill.description,
            due_date: occurrence.due_date,
            why: whyNotCountedWords(occurrence, bill.state === "PAUSED", zone),
          }))
          .filter((one): one is NotCounted => one.why !== null),
      );
    },
    enabled: bills.data !== undefined,
  });

  const waiting =
    forecast.isPending || bills.isPending || (bills.data !== undefined && dates.isPending);
  if (waiting) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">What&apos;s left out</h1>
        <Section>
          <span className="sr-only">Loading the bills the forecast leaves out</span>
          <div className="skeleton h-64" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  const failed = forecast.error ?? bills.error ?? dates.error;
  if (failed !== null && failed !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">What&apos;s left out</h1>
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load the forecast." tone="alert" />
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
            .map((one) => ({
              key: one.occurrence_id,
              text: `${one.description}, ${postedWords(one.due_date)}`,
              month: monthNameWords(period.month),
            })),
        );

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">What&apos;s left out</h1>
        <p className="mt-1 text-sm text-text-muted">
          Bills the forecast doesn&apos;t count, and why.
        </p>
      </div>

      <Section className="min-w-0">
        {notCounted.length === 0 && counted.length === 0 ? (
          <Placeholder title="Nothing is left out">
            <p>
              No date of this household&apos;s bills has been paid, skipped or paused, so nothing is
              being left out of the committed figures.
            </p>
          </Placeholder>
        ) : (
          <div className="overflow-x-auto">
            <table
              aria-label={`Bills the forecast doesn't count, and why`}
              className="w-full min-w-[48rem] border-collapse text-sm"
            >
              <thead>
                <tr className="text-left text-text-muted">
                  {["Bill", "Why it isn't counted"].map((heading) => (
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
                    <td className="border-b border-line p-2">{one.why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Note>
          A bill&apos;s amount is the one it expects now. An overdue date is still counted, in this
          month.
        </Note>
      </Section>

      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">Overdue, still counted</h2>
        {counted.length === 0 ? (
          <Note>Nothing is overdue.</Note>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
            {counted.map((one) => (
              <li className="flex flex-wrap justify-between gap-2" key={one.key}>
                <span>{one.text}</span>
                <span className="text-text-muted">{`counted in ${one.month}`}</span>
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
