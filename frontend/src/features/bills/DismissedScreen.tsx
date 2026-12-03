/**
 * Bills → Dismissed: the groups a member has answered "no" to, with the date each comes back, and the
 * restore that ends one by hand.
 *
 * `docs/mocks/phase-05-bills/dismissed.html` is the reference, and its fifth decision is the point: a
 * dismissal is drawn against the three facts it is against — the merchant, the account and the
 * cadence — because that is what a run reads to decide whether to propose the group again (`BIL-R11`)
 * — and the six months is drawn as the date it comes off rather than as a rule to remember
 * (`BIL-R12`). A dismissal is never deleted: a restored one keeps its row and its restorer, and says
 * so.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link } from "react-router";

import { type DismissalFacts, readDismissals, restoreDismissal } from "../../lib/api/bills";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Note, Placeholder, Section } from "../../components/ui/primitives";
import { ownerWords } from "../accounts/wording";
import { useViewer, zoneOf } from "../identity/useViewer";
import { BILLS_PATH } from "./BillsLayout";
import { useLabels, type Labels } from "./names";
import { cadenceWords, dayWords } from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

function Row({
  dismissal,
  labels,
  zone,
  memberId,
  mayAct,
  onRestore,
  busy,
}: {
  dismissal: DismissalFacts;
  labels: Labels;
  zone: string;
  memberId: string | null;
  mayAct: boolean;
  onRestore: (one: DismissalFacts) => void;
  busy: boolean;
}): JSX.Element {
  return (
    <tr>
      <td className="border-b border-line p-2">
        <span className="font-semibold">{dismissal.merchant}</span>
      </td>
      <td className="border-b border-line p-2">{cadenceWords(dismissal.cadence, null)}</td>
      <td className="border-b border-line p-2">{labels.accountName(dismissal.account_id)}</td>
      <td className="border-b border-line p-2">
        {`${ownerWords(dismissal.dismissed_by_member_id, memberId)}, ${dayWords(
          dismissal.dismissed_at,
          zone,
        )}`}
      </td>
      <td className="border-b border-line p-2">{dayWords(dismissal.keeps_it_away_until, zone)}</td>
      {mayAct ? (
        <td className="border-b border-line p-2">
          {dismissal.in_force ? (
            <Button variant="quiet" onClick={() => onRestore(dismissal)} disabled={busy}>
              Restore
            </Button>
          ) : (
            <span className="text-xs text-text-muted">
              {dismissal.restored_at === null
                ? "the window has run out"
                : `restored ${dayWords(dismissal.restored_at, zone)}`}
            </span>
          )}
        </td>
      ) : null}
    </tr>
  );
}

export function DismissedScreen(): JSX.Element {
  const viewer = useViewer();
  const labels = useLabels();
  const client = useQueryClient();
  const dismissals = useQuery({ queryKey: ["bill-dismissals"], queryFn: readDismissals });
  const restore = useMutation({
    mutationFn: (one: DismissalFacts) => restoreDismissal(one.id),
    onSuccess: () => {
      void client.invalidateQueries();
    },
  });
  const mayAct = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";
  const zone = zoneOf(viewer.data);
  const memberId = viewer.data?.member.id ?? null;

  if (dismissals.isPending) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Dismissed</h1>
        <Section>
          <span className="sr-only">Loading the dismissals</span>
          <div className="skeleton h-40" aria-hidden="true" />
        </Section>
      </div>
    );
  }

  if (dismissals.error !== null && dismissals.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Dismissed</h1>
        <Banner title="The dismissals could not be read" tone="alert">
          {refusalOf(dismissals.error)}
        </Banner>
        <div>
          <Button onClick={() => void dismissals.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = dismissals.data?.dismissals ?? [];
  const headings = mayAct
    ? ["Merchant", "Cadence", "Account", "Dismissed by", "Proposed again from", "Actions"]
    : ["Merchant", "Cadence", "Account", "Dismissed by", "Proposed again from"];
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Dismissed</h1>
        <p className="mt-1 text-sm text-text-muted">
          Groups a member has answered with &quot;no&quot;: they are not proposed again for six
          months, and any member may put one back into the findings by hand, at any time (`BIL-R12`).
        </p>
      </div>

      {restore.error === null || restore.error === undefined ? null : (
        <Banner title={refusalOf(restore.error) ?? "The restore was refused"} tone="alert" />
      )}

      {held.length === 0 ? (
        <Section>
          <Placeholder title="Nothing dismissed">
            <p>
              Every finding detection makes is waiting on the findings screen, and nothing has been
              answered with &quot;no&quot;.
            </p>
            <p className="mt-4 flex justify-center">
              <Link
                className="inline-block rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary"
                to={`${BILLS_PATH}/candidates`}
              >
                Go to the findings
              </Link>
            </p>
          </Placeholder>
        </Section>
      ) : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-4 text-lg font-semibold">
            {`Away, with the date they come back (${String(held.length)})`}
          </h2>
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
                {held.map((one) => (
                  <Row
                    key={one.id}
                    dismissal={one}
                    labels={labels}
                    zone={zone}
                    memberId={memberId}
                    mayAct={mayAct}
                    onRestore={(target) => restore.mutate(target)}
                    busy={restore.isPending}
                  />
                ))}
              </tbody>
            </table>
          </div>
          <Note>
            A dismissal is against the merchant, the account and the cadence together (`BIL-R11`), so
            dismissing a group on one account says nothing about the same merchant on another.
            Restoring one ends the dismissal; the group itself is untouched, and the next run that
            finds it proposes it again (`BIL-R12`).
          </Note>
        </Section>
      )}
    </div>
  );
}
