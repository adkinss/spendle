/**
 * The transfer suggestions as a table: a page of pairs, a tick a row, and the presses that answer them.
 *
 * `ACC-R57` and `ACC-R58` are the whole of this component. A suggestion is a *pair*, so it is one row
 * with both halves on it and one tick to the row; the count above the table is what the presses act on
 * — the pairs ticked on the page shown — and the heading's tick is that page's own select-all and says
 * so, because the read is paged and a tick that reached pairs a member has never seen would be a link
 * nobody chose. Each press is one request carrying the ticked pairs (`ACC-R58`); the answer names what
 * was answered and what was refused, and a refused pair is marked in its own row rather than stopping
 * the others. A row's own two presses are the same act over a set of one, so the table has one way of
 * answering a suggestion rather than two.
 *
 * Two things are this component's own state. The tick set, which is forgotten when the page or the
 * page size changes — a tick on a row nobody can see is a tick nobody can unmake — and the answer to
 * the last press, which is what the banner above the table and the refused rows are drawn from. The
 * page and the page size live in the address instead, so a page of a long queue can be linked to and a
 * reload lands where the member was.
 *
 * A `VIEWER` reads the same rows and answers none (`ACC-R13`): no tick column and no presses, because a
 * control that cannot be used is a promise this screen cannot keep, and the refusal is the API's when
 * a request is made anyway.
 *
 * `docs/mocks/phase-02-accounts/suggestions.html` is the approved look, and its `suggestions-states.html`
 * the approved loading, empty, unreadable and refused states.
 */
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { useSearchParams } from "react-router";

import {
  type AccountFacts,
  type BulkAction,
  type BulkAnswerFacts,
  type TransactionFacts,
  type TransferPairFacts,
  type TransferSuggestionFacts,
  TRANSFER_SUGGESTIONS_PER_PAGE,
  TRANSFER_SUGGESTION_SIZES,
  answerTransfers,
  readTransferSuggestions,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { SELECT_ALL, THE_TRANSFERS_HINT } from "../getting-started/hints";
import {
  Banner,
  Button,
  IconButton,
  Pager,
  Placeholder,
  Section,
} from "../../components/ui/primitives";
import { BulbGlyph, DismissGlyph, LinkGlyph } from "../../app/icons";
import { money, postedWords } from "./wording";

/** The two words the address carries, so the page and the size survive a reload and a shared link. */
export const PAGE_WORD = "suggestions_page";
export const SIZE_WORD = "suggestions_per_page";

/**
 * The page and the size the address asks for, and the key the read is cached under.
 *
 * The key is the address's own words rather than a number a caller picked, because **two readers share
 * it**: this table, and the Accounts item that carries the count over the whole scope (`NAV-R06`). One
 * key means one read, so the item's figure and the page's own count are the same answer and cannot
 * disagree (decision 7 of `docs/mocks/phase-13-accounts-destination/README.md`).
 */
export function suggestionsPageOf(params: URLSearchParams): {
  page: number | undefined;
  perPage: number;
  onThisPage: string;
} {
  const asked = params.get(PAGE_WORD);
  const page = asked === null ? undefined : Number(asked);
  const perPage = Number(params.get(SIZE_WORD) ?? TRANSFER_SUGGESTIONS_PER_PAGE);
  return { page, perPage, onThisPage: `${page ?? 1}/${perPage}` };
}

/** One pair's key: its two rows, in the order the pair was read. */
function pairKeyOf(pair: { transaction_a_id: string; transaction_b_id: string }): string {
  return `${pair.transaction_a_id}~${pair.transaction_b_id}`;
}

/**
 * What a press came to, in words (`ACC-R58`): what was answered, and what was refused.
 *
 * The member's words of 2026-12-08 (`docs/mocks/phase-13-accounts-destination/README.md`): **Linked 11.
 * 1 could not be linked.** rather than "Linked 11 as transfers · 1 refused", which says the same thing
 * in a machine's voice.
 */
function answerWords(answer: BulkAnswerFacts): string {
  const act = answer.action === "LINK" ? "linked" : "dismissed";
  const done = answer.action === "LINK" ? "Linked" : "Dismissed";
  const head =
    answer.answered.length === 0
      ? `Nothing was ${act}.`
      : `${done} ${answer.answered.length}.`;
  return answer.refused.length === 0
    ? head
    : `${head} ${answer.refused.length} could not be ${act}.`;
}

/** The heading: every pair there is, which is the count over every page (`ACC-R57`). */
function pairsHeading(total: number): string {
  return `${total} possible ${total === 1 ? "transfer" : "transfers"}`;
}

/** One half of a pair as the mock draws it: the day and the account, then what the row says. */
function Leg({ row, name }: { row: TransactionFacts; name: string }): JSX.Element {
  return (
    <span>
      <span className="block font-semibold">{`${postedWords(row.posted_date)} · ${name}`}</span>
      <span className="block text-xs text-text-muted">{row.description}</span>
    </span>
  );
}

export function TransferSuggestions({
  names,
  currency,
  mayWrite,
  onAnswered,
  hint = false,
}: {
  names: Map<string, AccountFacts>;
  currency: string;
  mayWrite: boolean;
  onAnswered: () => void;
  /** `GST-R14`: whether the guide's line belongs above the table, while step 5 is not done. */
  hint?: boolean;
}): JSX.Element {
  const [params, setParams] = useSearchParams();
  const { page, perPage, onThisPage } = suggestionsPageOf(params);
  const [ticks, setTicks] = useState<{ on: string; pairs: string[] }>({ on: "", pairs: [] });
  // A tick belongs to the page it was made on, so this is empty the moment the page or the size moves.
  const ticked = ticks.on === onThisPage ? ticks.pairs : [];

  const suggestions = useQuery({
    queryKey: ["transfer-suggestions", onThisPage],
    queryFn: () => readTransferSuggestions(page, perPage),
    // The rows a member is already reading stay while the next page is on its way.
    placeholderData: keepPreviousData,
  });
  const answer = useMutation({
    mutationFn: (pressed: { action: BulkAction; pairs: TransferPairFacts[] }) =>
      answerTransfers(pressed.action, pressed.pairs),
    onSuccess: (done) => {
      // The answered pairs are gone from the next read, so their ticks go with them. A refused pair
      // keeps its tick, because its answer is still the member's to make.
      const gone = new Set(done.answered.map(pairKeyOf));
      setTicks({ on: onThisPage, pairs: ticked.filter((key) => !gone.has(key)) });
      onAnswered();
    },
  });

  function walkTo(number: number): void {
    const next = new URLSearchParams(params);
    next.set(PAGE_WORD, String(number));
    setParams(next);
  }

  function readAtSize(size: number): void {
    const next = new URLSearchParams(params);
    next.set(SIZE_WORD, String(size));
    // A size of its own is a list of its own: page 47 of sizes of ten is not page 47 of sizes of five
    // hundred, so a new size starts at the first page.
    next.delete(PAGE_WORD);
    setParams(next);
  }

  // One tick change at a time: a row's own tick, the heading's whole-page tick, and the ticks a press
  // leaves behind.
  function tickOn(pairs: string[]): void {
    setTicks({ on: onThisPage, pairs });
  }

  if (suggestions.data === undefined) {
    return (
      <Section>
        {suggestions.error == null ? (
          <>
            <span className="sr-only">Reading the transfer suggestions</span>
            <div className="skeleton h-24" aria-hidden="true" />
          </>
        ) : (
          <>
            {/* `SPD-R27`: the failure is the suggestions' own, so the list above stays drawn and
                nothing here pretends the queue is empty. */}
            <Banner title="The suggestions could not be read" tone="alert">
              {suggestions.error instanceof ApiError
                ? suggestions.error.message
                : "The suggestions could not be read."}
            </Banner>
            <div className="mt-4">
              <Button onClick={() => void suggestions.refetch()}>Try again</Button>
            </div>
          </>
        )}
      </Section>
    );
  }

  const held = suggestions.data;
  const rows = held.suggestions;
  const refused = new Map(
    (answer.data?.refused ?? []).map((one) => [pairKeyOf(one), one.message]),
  );
  const nameOf = (row: TransactionFacts): string => names.get(row.account_id)?.name ?? row.account_id;
  // A row's key and the pair a press sends are the same pair, in the two shapes the two give it.
  const keyOfRow = (row: TransferSuggestionFacts): string =>
    pairKeyOf({ transaction_a_id: row.transaction_a.id, transaction_b_id: row.transaction_b.id });
  const pairOfRow = (row: TransferSuggestionFacts): TransferPairFacts => ({
    transaction_a_id: row.transaction_a.id,
    transaction_b_id: row.transaction_b.id,
  });
  // The pairs a press is about are the ticked ones, in the order the page draws them.
  const chosenPairs = (): TransferPairFacts[] =>
    rows.filter((row) => ticked.includes(keyOfRow(row))).map(pairOfRow);

  return (
    <Section>
      <h2 className="mt-0 mb-2 text-lg font-semibold">{pairsHeading(held.total_count)}</h2>

      {held.total_count === 0 ? (
        <div className="mt-4">
          {/* An empty queue is not an empty table: it says which it is (`ACC-R30`). */}
          <Placeholder title="No transfers to review">
            <p>New ones show up after a sync if money moves between your accounts.</p>
          </Placeholder>
        </div>
      ) : (
        <>
          {answer.data === undefined ? null : (
            <div className="my-4">
              {/* `ACC-R58`: what the press did, and what it could not do. The body is drawn only when
                  something was refused, because that is what it is about. */}
              <Banner title={answerWords(answer.data)}>
                {answer.data.refused.length === 0
                  ? undefined
                  : "It is still selected below, so you can try again or dismiss it."}
              </Banner>
            </div>
          )}

          {hint && mayWrite ? (
            <div className="my-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-l-4 border-guide bg-guide-soft px-4 py-3">
              {/* `GST-R14`: the guide's line, above the screen's own controls. The press beside it is
                  the page's own select-all, made nearer — the same act the heading's tick makes. */}
              <span className="flex items-center gap-2 text-sm text-text">
                <BulbGlyph />
                {THE_TRANSFERS_HINT}
              </span>
              <Button onClick={() => tickOn(rows.map(keyOfRow))}>{SELECT_ALL}</Button>
            </div>
          ) : null}

          {mayWrite ? (
            <div className="my-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-surface-high px-4 py-3">
              {/* `ACC-R58`: the count says what the presses would act on, and that is this page. */}
              <span className="text-sm text-text-muted">{`${ticked.length} selected`}</span>
              <span className="flex flex-wrap gap-2">
                <Button
                  disabled={ticked.length === 0}
                  onClick={() => answer.mutate({ action: "LINK", pairs: chosenPairs() })}
                >
                  {`Link ${ticked.length}`}
                </Button>
                <Button
                  variant="quiet"
                  disabled={ticked.length === 0}
                  onClick={() => answer.mutate({ action: "DISMISS", pairs: chosenPairs() })}
                >
                  {`Dismiss ${ticked.length}`}
                </Button>
              </span>
            </div>
          ) : null}

          <div className="overflow-x-auto">
            <table className="w-full min-w-[56rem] border-collapse text-sm">
              <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
                Suggested transfers, the most recent pair first
              </caption>
              <thead>
                <tr className="text-left text-text-muted">
                  {mayWrite ? (
                    <th scope="col" className="w-10 border-b border-line p-2 text-center">
                      {/* `ACC-R58`: the heading's tick is the page's own select-all, and it says so
                          here as well as in the line above the table. */}
                      <input
                        type="checkbox"
                        aria-label="Tick every pair on this page"
                        checked={rows.length > 0 && ticked.length === rows.length}
                        onChange={() => tickOn(ticked.length === rows.length ? [] : rows.map(keyOfRow))}
                      />
                    </th>
                  ) : null}
                  {[
                    { id: "out", heading: "The money out", amount: false },
                    { id: "out-amount", heading: "Amount", amount: true },
                    { id: "in", heading: "The money in", amount: false },
                    { id: "in-amount", heading: "Amount", amount: true },
                  ].map((column) => (
                    <th
                      scope="col"
                      className={`border-b border-line p-2 ${column.amount ? "text-right" : ""}`}
                      key={column.id}
                    >
                      {column.heading}
                    </th>
                  ))}
                  {mayWrite ? (
                    <th scope="col" className="border-b border-line p-2">
                      Transfers
                    </th>
                  ) : null}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const key = keyOfRow(row);
                  const reason = refused.get(key);
                  return (
                    // `ACC-R58`: a refused pair is marked in its own row, because the refusal is a
                    // fact about that pair rather than about the press.
                    <tr key={key} className={reason === undefined ? "" : "bg-alert-soft"}>
                      {mayWrite ? (
                        <td className="border-b border-line p-2 text-center">
                          <input
                            type="checkbox"
                            aria-label={`Tick the pair across ${nameOf(row.transaction_a)} and ${nameOf(row.transaction_b)}`}
                            checked={ticked.includes(key)}
                            onChange={() =>
                              tickOn(
                                ticked.includes(key)
                                  ? ticked.filter((each) => each !== key)
                                  : [...ticked, key],
                              )
                            }
                          />
                        </td>
                      ) : null}
                      <td className="border-b border-line p-2">
                        <Leg row={row.transaction_a} name={nameOf(row.transaction_a)} />
                      </td>
                      <td className="border-b border-line p-2 text-right">
                        <span className="money">
                          {money(row.transaction_a.amount_minor, currency)}
                        </span>
                      </td>
                      <td className="border-b border-line p-2">
                        <Leg row={row.transaction_b} name={nameOf(row.transaction_b)} />
                      </td>
                      <td className="border-b border-line p-2 text-right">
                        <span className="money">
                          {money(row.transaction_b.amount_minor, currency)}
                        </span>
                      </td>
                      {mayWrite ? (
                        <td className="border-b border-line p-2">
                          {reason === undefined ? (
                            // A row's own presses are that pair's own act (`ACC-R27`, `ACC-R30`), and
                            // each is an icon carrying its words (`SPD-R37`).
                            <span className="flex flex-wrap gap-2">
                              <IconButton
                                label="Link as a transfer"
                                skin="primary"
                                onClick={() =>
                                  answer.mutate({ action: "LINK", pairs: [pairOfRow(row)] })
                                }
                              >
                                <LinkGlyph />
                              </IconButton>
                              <IconButton
                                label="Dismiss"
                                onClick={() =>
                                  answer.mutate({ action: "DISMISS", pairs: [pairOfRow(row)] })
                                }
                              >
                                <DismissGlyph />
                              </IconButton>
                            </span>
                          ) : (
                            // `ACC-R58`: the refusal is named in the API's own words, in the row it is
                            // about. The wording pass of 2026-12-08 took the "Refused:" label away — the
                            // row's own colour and the sentence say it — and left the sentence itself,
                            // which is the refusal's own words rather than one this screen invented.
                            <span className="text-xs text-alert">{reason}</span>
                          )}
                        </td>
                      ) : null}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <Pager
            number={held.page.number}
            pages={held.page.pages}
            rows={held.page.rows}
            totalCount={held.total_count}
            onPage={walkTo}
            label="The suggestions, page by page"
            edges
            perPage={perPage}
            sizes={TRANSFER_SUGGESTION_SIZES}
            onSize={readAtSize}
          />
        </>
      )}
    </Section>
  );
}
