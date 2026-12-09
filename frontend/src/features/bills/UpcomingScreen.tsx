/**
 * Bills → Next 30 days: the dates the household's bills fall due on in the next thirty days, by
 * date, each naming its bill, its amount, its date, its state and its account.
 *
 * `docs/mocks/phase-05-bills/upcoming.html` is the reference. `BIL-R33` makes the list a list of
 * *dates* and not of bills, so a bill that comes round twice appears twice (PAPER does, five times),
 * and a date a member has paid or skipped is not in it at all — it needs nothing from them. A paused
 * bill's dates stay in it, shown as paused rather than hidden (`BIL-R32`). The five facts `R33` asks
 * an entry to name are the columns of the table, and every one of them comes from the read rather
 * than being worked out here.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link } from "react-router";

import { readUpcoming } from "../../lib/api/bills";
import { Banner, Button, Note, Placeholder, Section } from "../../components/ui/primitives";
import { money, postedWords } from "../accounts/wording";
import { useViewer } from "../identity/useViewer";
import { BILLS_PATH } from "./BillsLayout";
import { useLabels } from "./names";
import { StatePill } from "./StatePill";

export function UpcomingScreen(): JSX.Element {
  const viewer = useViewer();
  const labels = useLabels();
  const upcoming = useQuery({ queryKey: ["bills", "upcoming"], queryFn: readUpcoming });
  const mayAct = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  if (upcoming.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Next 30 days</h1>
        <Section>
          <span className="sr-only">Loading the dates</span>
          <div className="skeleton h-48" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (upcoming.error !== null && upcoming.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Next 30 days</h1>
        <Banner title="Couldn't load the due dates." tone="alert" />
        <div>
          <Button onClick={() => void upcoming.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = upcoming.data?.entries ?? [];
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Next 30 days</h1>
        <p className="mt-1 text-sm text-text-muted">Bills due in the next 30 days, in date order.</p>
      </div>

      {held.length === 0 ? (
        <Section>
          <Placeholder title="Nothing due in the next 30 days" />
        </Section>
      ) : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-4 text-lg font-semibold">{`${String(held.length)} due dates`}</h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[48rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {["Date", "Bill", "Amount", "Status", "Account"].map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {held.map((entry) => (
                  <tr key={entry.occurrence.id}>
                    <td className="border-b border-line p-2">{postedWords(entry.occurrence.due_date)}</td>
                    <td className="border-b border-line p-2">
                      {mayAct ? (
                        <Link className="text-accent-text" to={`${BILLS_PATH}/${entry.bill.id}`}>
                          {entry.bill.description}
                        </Link>
                      ) : (
                        entry.bill.description
                      )}
                    </td>
                    <td className="money border-b border-line p-2 text-right">
                      {money(entry.occurrence.expected_amount_minor, "USD")}
                    </td>
                    <td className="border-b border-line p-2">
                      <StatePill state={entry.occurrence.state} text={entry.occurrence.text} />
                    </td>
                    <td className="border-b border-line p-2">
                      {labels.accountName(entry.bill.account_id)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Note>Paid and skipped dates aren&apos;t shown — they need nothing from you.</Note>
        </Section>
      )}
    </div>
  );
}
