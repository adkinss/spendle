/**
 * Move feed: the two steps of `docs/mocks/phase-27-plaid/move-feed.html` and `move-feed-confirm.html`
 * (`SYN-R61`, `SYN-R62`, `SYN-S61`).
 *
 * Step one is a choice: the reported accounts of the household's **other live connections** that no
 * account uses. Step two is a confirmation that names both connections, says what stays, and states the
 * price of the switch-over date. **Cancel sends nothing**, and so does *Continue*: the one call is the
 * second step's *Move the feed*. A refusal is printed in the API's own sentence inside the dialog, which
 * is where the act was asked (`SPD-R27`).
 *
 * One dialog serves two doors: Move feed on a mapped account's row, where the member picks the other
 * side from the list, and *Move the feed to it* on a twin's warning, where the member already chose it.
 *
 * **One thing the drawing has and this does not.** The drawing names the date of the account's last
 * transaction. No read answers it for an account that is fed, and the server fixes the switch-over date
 * when the act is made (`SYN-R62`), so the confirmation says what the rule is and names no date.
 */
import { useMutation, useQueries, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";

import { Button, Field, Note, inputClass } from "../../components/ui/primitives";
import { ApiError } from "../../lib/api/client";
import {
  type ConnectionFacts,
  type ReportedAccountFacts,
  moveFeed,
  readReportedAccounts,
} from "../../lib/api/connections";
import type { MemberFacts } from "../../lib/api/identity";
import { MOVE_FEED_PRICE, connectionWords, moveFeedSentence } from "./plaidWording";

/** One account that can take the feed, found among another connection's reported accounts. */
export type Target = {
  connection: ConnectionFacts;
  account: ReportedAccountFacts;
};

/** The value a choice carries: both ids, because two connections may report one source id. */
const keyOf = (target: Target): string => `${target.connection.id}:${target.account.id}`;

/**
 * What a Move feed moves: the mapped reported account the feed leaves, and the connection it is on.
 *
 * `to` is fixed when the dialog is opened from a twin's warning, where the member already chose the
 * other side; it is nothing when the member picks from the list.
 */
export type TheMove = {
  /** The connection the feed leaves, and the reported account that is mapped there. */
  from: { connection: ConnectionFacts; reportedAccountId: string };
  /** The Spendle account whose feed moves, by the name it has. */
  accountName: string;
  to: Target | null;
};

type Props = {
  move: TheMove;
  connections: ConnectionFacts[];
  members: MemberFacts[];
  onCancel: () => void;
  onMoved: () => void;
};

export function MoveFeedDialog({ move, connections, members, onCancel, onMoved }: Props): JSX.Element {
  const client = useQueryClient();
  const [chosen, setChosen] = useState<string>(move.to === null ? "" : keyOf(move.to));
  const [confirming, setConfirming] = useState(move.to !== null);
  const [refusal, setRefusal] = useState<string | null>(null);

  // `SYN-R61`: the other live connections of the household, and what each reports. A connection that is
  // disconnected holds no credential and feeds nothing, so it is not offered.
  const others = connections.filter(
    (one) => one.id !== move.from.connection.id && one.state !== "DISCONNECTED",
  );
  const reads = useQueries({
    queries: others.map((one) => ({
      queryKey: ["reported-accounts", one.id],
      queryFn: () => readReportedAccounts(one.id),
    })),
  });
  const offered: Target[] = others.flatMap((one, at) =>
    (reads[at]?.data?.accounts ?? [])
      .filter((account) => account.state === "UNMAPPED" && account.not_mappable_because === null)
      .map((account) => ({ connection: one, account })),
  );
  const ownerName = (memberId: string): string =>
    members.find((one) => one.id === memberId)?.display_name ?? memberId.slice(0, 8);
  const target: Target | null = move.to ?? offered.find((one) => keyOf(one) === chosen) ?? null;

  const send = useMutation({
    mutationFn: (to: Target) =>
      moveFeed(move.from.connection.id, move.from.reportedAccountId, {
        to_connection_id: to.connection.id,
        to_reported_account_id: to.account.id,
      }),
    onSuccess: () => {
      void client.invalidateQueries();
      onMoved();
    },
    onError: (error: unknown) => {
      setRefusal(error instanceof ApiError ? error.message : "The feed could not be moved.");
    },
  });

  const title = `Move the feed of ${move.accountName}?`;
  const shell = "rounded-md border border-line-strong bg-surface-high p-4";

  if (confirming && target !== null) {
    const owner = (one: ConnectionFacts): string => ownerName(one.created_by_member_id);
    return (
      <section aria-labelledby="move-feed-title" className={shell}>
        <h3 id="move-feed-title" className="mt-0 mb-2 text-base font-semibold">
          {title}
        </h3>
        <p className="m-0 text-sm">
          {moveFeedSentence(move.accountName, move.from.connection, target.connection)}
        </p>
        <dl className="mt-4 mb-0 grid grid-cols-[8rem_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm">
          <dt className="text-text-muted">From</dt>
          <dd className="m-0">
            {connectionWords(move.from.connection.name, move.from.connection.service, owner(move.from.connection))}
          </dd>
          <dt className="text-text-muted">To</dt>
          <dd className="m-0">
            {`${connectionWords(target.connection.name, target.connection.service, owner(target.connection))}, ${target.account.name}`}
          </dd>
        </dl>
        <div className="mt-4 flex flex-col gap-2">
          <Note>
            Spendle stores no transaction from the new connection that is dated on or before the day of
            the newest transaction that the account holds now.
          </Note>
          <Note>{MOVE_FEED_PRICE}</Note>
        </div>
        {refusal === null ? null : (
          <p className="mt-3 mb-0 text-sm text-alert" role="status">
            {refusal}
          </p>
        )}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button variant="quiet" onClick={onCancel} disabled={send.isPending}>
            Cancel
          </Button>
          <Button onClick={() => send.mutate(target)} disabled={send.isPending}>
            Move the feed
          </Button>
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby="move-feed-title" className={shell}>
      <h3 id="move-feed-title" className="mt-0 mb-2 text-base font-semibold">
        {title}
      </h3>
      <Note>Choose the account at another connection that Spendle reads from now on.</Note>
      <div className="mt-4 max-w-[36rem]">
        <Field label="Read it from" htmlFor="move-feed-to">
          <select
            className={inputClass()}
            id="move-feed-to"
            value={chosen}
            onChange={(event) => setChosen(event.target.value)}
          >
            <option value="">Choose an account</option>
            {offered.map((one) => {
              const ends = one.account.mask === null ? "" : `, ends in ${one.account.mask}`;
              const who = connectionWords(
                one.connection.name,
                one.connection.service,
                ownerName(one.connection.created_by_member_id),
              );
              return (
                <option key={keyOf(one)} value={keyOf(one)}>
                  {`${who} \u00b7 ${one.account.name}${ends}`}
                </option>
              );
            })}
          </select>
        </Field>
      </div>
      <p className="mt-2 mb-0 text-xs text-text-muted">
        This list holds the accounts of your other connections that Spendle does not read yet.
      </p>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="quiet" onClick={onCancel}>
          Cancel
        </Button>
        <Button onClick={() => setConfirming(true)} disabled={target === null}>
          Continue
        </Button>
      </div>
    </section>
  );
}
