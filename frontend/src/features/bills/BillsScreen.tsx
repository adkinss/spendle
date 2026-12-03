/**
 * Bills → the list: what the household pays again, soonest due first, each with the state of the date
 * it falls due on next.
 *
 * `docs/mocks/phase-05-bills/bills.html` is the reference, and its decisions are what this file
 * holds. The list is ordered by the next date each bill falls due (decision 3: the read answers
 * soonest first and the order is a screen's). The next-date cell carries the state of that date in
 * words, which is how an overdue bill is visible at all (decision 4). A bill's account and category
 * sit under its name rather than in columns of their own (decision 5). A paused bill stays in the
 * list with its own state, and a `DISMISSED` bill is never drawn, because nothing in `005` moves a
 * confirmed bill to it (decision 6). And a Viewer sees no control at all — no Add, no Open — because
 * `BIL-R15` gives a Viewer the read and nothing else (decisions 13 and 14).
 *
 * `BIL-R36` is why the list says nothing about what it left out: a bill on an account a member may
 * not read is not in their list, and the list makes no mention of it (`SPD-R12`).
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link } from "react-router";

import { type BillWithItsNextDateFacts, readBills } from "../../lib/api/bills";
import { Banner, Button, Note, Placeholder, Section } from "../../components/ui/primitives";
import { money, postedWords } from "../accounts/wording";
import { useViewer } from "../identity/useViewer";
import { BILLS_PATH } from "./BillsLayout";
import { useLabels, type Labels } from "./names";
import { StatePill } from "./StatePill";
import { billCadenceWords, billStateWords } from "./wording";

/** A link drawn as the mock's primary button, since a navigation is not a `Button`. */
const LINK_BUTTON =
  "inline-block rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary";
const QUIET_LINK =
  "inline-block rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

/** One bill's row: its name and where it sits, its cadence, its amount, its next date and its state. */
function Row({
  entry,
  labels,
  mayAct,
}: {
  entry: BillWithItsNextDateFacts;
  labels: Labels;
  mayAct: boolean;
}): JSX.Element {
  const { bill, next } = entry;
  return (
    <tr className={next?.state === "OVERDUE" ? "bg-alert-soft" : ""}>
      <td className="border-b border-line p-2">
        {mayAct ? (
          <Link className="font-semibold text-accent-text" to={`${BILLS_PATH}/${bill.id}`}>
            {bill.description}
          </Link>
        ) : (
          <span className="font-semibold">{bill.description}</span>
        )}
        <span className="block text-xs text-text-muted">
          {`${labels.accountName(bill.account_id)} · ${labels.categoryName(bill.category_id)}`}
        </span>
      </td>
      <td className="border-b border-line p-2">{billCadenceWords(bill)}</td>
      <td className="money border-b border-line p-2 text-right">
        {money(bill.expected_amount_minor, "USD")}
      </td>
      <td className="border-b border-line p-2">
        {next === null ? (
          <span className="text-text-muted">nothing due</span>
        ) : (
          <>
            <span>{postedWords(next.due_date)}</span>
            <span className="mt-1 block">
              <StatePill state={next.state} text={next.text} />
            </span>
          </>
        )}
      </td>
      <td className="border-b border-line p-2">{billStateWords(bill.state)}</td>
      {mayAct ? (
        <td className="border-b border-line p-2">
          <Link className="text-sm text-accent-text" to={`${BILLS_PATH}/${bill.id}`}>
            Open
          </Link>
        </td>
      ) : null}
    </tr>
  );
}

export function BillsScreen(): JSX.Element {
  const viewer = useViewer();
  const labels = useLabels();
  const bills = useQuery({ queryKey: ["bills"], queryFn: readBills });
  // A control is drawn only once the role is known and is not a Viewer's (`BIL-R15`, decision 13).
  const mayAct = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  if (bills.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Bills</h1>
        <Section>
          <span className="sr-only">Loading the bills</span>
          <div className="skeleton h-48" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (bills.error !== null && bills.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Bills</h1>
        <Banner title="The bills could not be read" tone="alert">
          {refusalOf(bills.error)}
        </Banner>
        <div>
          <Button onClick={() => void bills.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = bills.data?.bills ?? [];
  const headings = mayAct
    ? ["Bill", "Cadence", "Expected", "Next date", "State", "Actions"]
    : ["Bill", "Cadence", "Expected", "Next date", "State"];

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="m-0 text-2xl font-semibold">Bills</h1>
          <p className="mt-1 text-sm text-text-muted">
            What this household pays again: the bill or subscription, how often it comes round, what
            it is expected to cost and which account it leaves. The list is in the order the next
            date falls due, soonest first.
          </p>
        </div>
        {mayAct ? (
          <Link className={LINK_BUTTON} to={`${BILLS_PATH}/new`}>
            Add a bill by hand
          </Link>
        ) : null}
      </div>

      {held.length === 0 ? (
        <Section>
          <Placeholder title="No bills yet">
            <p>
              Detection finds groups to confirm, and a bill can also be added by hand. Until one is
              confirmed or made, nothing is committed and the forecast has nothing of this area to
              count.
            </p>
            {mayAct ? (
              <p className="mt-4 flex flex-wrap justify-center gap-3">
                <Link className={LINK_BUTTON} to={`${BILLS_PATH}/candidates`}>
                  Go to the findings
                </Link>
                <Link className={QUIET_LINK} to={`${BILLS_PATH}/new`}>
                  Add a bill by hand
                </Link>
              </p>
            ) : null}
          </Placeholder>
        </Section>
      ) : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-4 text-lg font-semibold">{`The bills (${String(held.length)})`}</h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[52rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {headings.map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {held.map((entry) => (
                  <Row key={entry.bill.id} entry={entry} labels={labels} mayAct={mayAct} />
                ))}
              </tbody>
            </table>
          </div>
          <Note>
            Every bill here is one a member confirmed or made by hand. A bill on an account a member
            may not read is not in their list at all, and the list says nothing about what it left
            out (`BIL-R36`). A date nobody paid, whose window has closed, says so in words on the
            date (`BIL-R31`) — and it is still there, because nothing rolls a bill&apos;s dates
            forward behind a member&apos;s back. A paused bill keeps its dates and its history and
            stops being counted as committed money (`BIL-R21`).
          </Note>
        </Section>
      )}
    </div>
  );
}
