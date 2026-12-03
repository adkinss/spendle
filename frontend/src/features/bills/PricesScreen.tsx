/**
 * Bills → one bill → its price history: the prices a bill has moved to, and the one act a member has
 * about them.
 *
 * `docs/mocks/phase-05-bills/prices.html` is the reference, and its eighth decision is the point: a
 * price change is **recorded, not applied**. The entry shows what a date expected and what the
 * payment was, with the bill's own expected amount still the old one beside it (`SPD-R18`), because
 * nothing moves a bill's amount except a member (`BIL-R35`). Accepting is the act that makes an entry
 * the bill's own expectation and moves the open dates with it, and the entry then keeps the member
 * who accepted it and the moment (`BIL-R35`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";
import { useNavigate, useParams } from "react-router";

import {
  type PriceChangeFacts,
  acceptPriceChange,
  readBillPrices,
  readOneBill,
} from "../../lib/api/bills";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Note, Placeholder, Section } from "../../components/ui/primitives";
import { money, moment, ownerWords, postedWords } from "../accounts/wording";
import { useViewer, zoneOf } from "../identity/useViewer";
import { BILLS_PATH } from "./BillsLayout";
import { kindWords } from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

function Entry({
  change,
  zone,
  memberId,
  mayAct,
  onAccept,
  busy,
}: {
  change: PriceChangeFacts;
  zone: string;
  memberId: string | null;
  mayAct: boolean;
  onAccept: (change: PriceChangeFacts) => void;
  busy: boolean;
}): JSX.Element {
  const accepted = change.accepted_at !== null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line py-4">
      <span className="flex items-center gap-4">
        <span>
          <span className="money text-lg">{money(change.previous_amount_minor, "USD")}</span>
          <span className="block text-xs text-text-muted">what the date expected</span>
        </span>
        <span aria-hidden="true">&rarr;</span>
        <span>
          <span className="money text-lg font-semibold">{money(change.new_amount_minor, "USD")}</span>
          <span className="block text-xs text-text-muted">
            {accepted
              ? `accepted by ${ownerWords(change.accepted_by_member_id ?? "", memberId)}, ${moment(
                  change.accepted_at ?? "",
                  zone,
                )}`
              : "what the payment was"}
          </span>
        </span>
      </span>
      <span className="text-xs text-text-muted">{`recorded ${postedWords(change.changed_on)}`}</span>
      {accepted ? (
        <span className="inline-block rounded-full border border-positive px-2 py-0.5 text-xs text-positive">
          The bill&apos;s amount
        </span>
      ) : mayAct ? (
        <Button onClick={() => onAccept(change)} disabled={busy}>
          Make it the bill&apos;s amount
        </Button>
      ) : null}
    </div>
  );
}

export function PricesScreen(): JSX.Element {
  const { billId = "" } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const viewer = useViewer();
  const bill = useQuery({ queryKey: ["bill", billId], queryFn: () => readOneBill(billId) });
  const prices = useQuery({
    queryKey: ["bill", billId, "prices"],
    queryFn: () => readBillPrices(billId),
  });
  const accept = useMutation({
    mutationFn: (change: PriceChangeFacts) => acceptPriceChange(change.id),
    onSuccess: () => {
      void client.invalidateQueries();
    },
  });
  const mayAct = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";
  const zone = zoneOf(viewer.data);
  const memberId = viewer.data?.member.id ?? null;

  if (bill.isPending || prices.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the price history</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  if (bill.error !== null && bill.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <Banner title="This bill could not be read" tone="alert">
          {refusalOf(bill.error)}
        </Banner>
        <div>
          <Button variant="quiet" onClick={() => navigate(BILLS_PATH)}>
            Back to the bills
          </Button>
        </div>
      </div>
    );
  }

  const held = bill.data?.bill;
  const changes = prices.data?.prices ?? [];
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="m-0 text-2xl font-semibold">
            {`${held?.description ?? "A bill"} — its price history`}
          </h1>
          {held === undefined ? null : (
            <span className="inline-block rounded-full border border-line-strong px-2 py-0.5 text-xs text-text-muted">
              {kindWords(held.kind)}
            </span>
          )}
        </div>
        <p className="mt-1 text-sm text-text-muted">
          What this bill has cost, what it costs now, and which of the two a member has made the
          bill&apos;s own expectation.
        </p>
      </div>

      {accept.error === null || accept.error === undefined ? null : (
        <Banner title={refusalOf(accept.error) ?? "The acceptance was refused"} tone="alert" />
      )}

      <Section>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="m-0 text-lg font-semibold">
            {`Prices it moved to (${String(changes.length)})`}
          </h2>
          <span>
            <span className="block text-xs font-semibold uppercase tracking-wide text-text-muted">
              The bill expected
            </span>
            <span className="money text-xl font-semibold">
              {held === undefined ? "—" : money(held.expected_amount_minor, "USD")}
            </span>
          </span>
        </div>
        {changes.length === 0 ? (
          <Placeholder title="No prices yet">
            <p>
              A price is recorded when a payment outside the bill&apos;s tolerance is tied to one of
              its dates by hand (`BIL-R34`).
            </p>
          </Placeholder>
        ) : (
          changes.map((change) => (
            <Entry
              key={change.id}
              change={change}
              zone={zone}
              memberId={memberId}
              mayAct={mayAct}
              onAccept={(target) => accept.mutate(target)}
              busy={accept.isPending}
            />
          ))
        )}
        <Note>
          An entry is a record and not a change: the bill&apos;s own amount stays where it was until a
          member makes an entry the bill&apos;s amount (`BIL-R35`, `SPD-R18`). Accepting moves the open
          dates with the amount and leaves a settled date keeping what it was paid at, and no date is
          re-matched (`BIL-R35`).
        </Note>
      </Section>
    </div>
  );
}
