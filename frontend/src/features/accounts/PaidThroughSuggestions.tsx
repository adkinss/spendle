/**
 * The purchases paid through a wallet as a table: a page of pairs, a tick a row, and the presses.
 *
 * `ACC-R76` and `ACC-R77` are the whole of this component, and `ACC-R77` says these pairs are read and
 * answered as `ACC-R57` and `ACC-R58` say of the transfers. So this table is the transfers' own shape
 * with this kind's facts in it: a suggestion is a *pair* and is one row with both ends on it and one
 * tick to the row; the count above the table is what the presses act on — the pairs ticked on the page
 * shown — and the heading's tick is that page's own select-all. Each press is one request carrying the
 * ticked pairs, and a refused pair is marked in its own row rather than stopping the others. The words
 * the two tables must say identically are `suggestionTable.ts`'s, so one page answers one press one way.
 *
 * **The columns are the two ends by their role** — *Purchase* and *Paid by* — because a paid-through
 * pair is not money moving from one side to the other, and *From* and *To* would say it was (decision 1
 * of `docs/mocks/phase-22-paid-through/README.md`). Each end names its own account with the day, and the
 * purchase's carries the drawn wallet in front of the wallet's name (`ACC-R02`), so the side a member
 * reads a pair for is found by reading.
 *
 * Two things are this component's own state, as they are the transfers': the tick set, which is
 * forgotten when the page or the page size changes, and the answer to the last press. The page and the
 * page size live in the address instead, under this table's own two words, so the two tables of the
 * review page are paged apart and a reload lands where the member was.
 *
 * A `VIEWER` reads the same rows and answers none (`ACC-R13`): no tick column and no presses.
 *
 * `docs/mocks/phase-22-paid-through/review.html` is the approved look, and its `review-states.html` the
 * approved loading, empty, unreadable, refused and Viewer states.
 */
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { useSearchParams } from "react-router";

import {
  type AccountFacts,
  type BulkAction,
  type PaidThroughSuggestionFacts,
  type TransactionFacts,
  type TransferPairFacts,
  PAID_THROUGH_SUGGESTIONS_PER_PAGE,
  PAID_THROUGH_SUGGESTION_SIZES,
  answerPaidThrough,
  readPaidThroughSuggestions,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  IconButton,
  Pager,
  Placeholder,
  Section,
} from "../../components/ui/primitives";
import { DismissGlyph, LinkGlyph } from "../../app/icons";
import { AccountName } from "./AccountName";
import { answerWords, thePageAsked, TICK_THE_PAGE, tickWords } from "./suggestionTable";
import { money, postedWords } from "./wording";

/** The two words the address carries, so this table's page and size survive a reload and a link. */
export const PAGE_WORD = "purchases_page";
export const SIZE_WORD = "purchases_per_page";

/** The page and the size the address asks for, and the key the read is cached under (`NAV-R06`). */
export function paidThroughPageOf(params: URLSearchParams): {
  page: number | undefined;
  perPage: number;
  onThisPage: string;
} {
  return thePageAsked(params, {
    page: PAGE_WORD,
    size: SIZE_WORD,
    defaultSize: PAID_THROUGH_SUGGESTIONS_PER_PAGE,
  });
}

/** One pair's key: its two ends, in the order the pair was read — the purchase, then the row that paid. */
function pairKeyOf(pair: { purchase: TransactionFacts; funding: TransactionFacts }): string {
  return `${pair.purchase.id}~${pair.funding.id}`;
}

/**
 * The heading: every purchase there is, which is the count over every page (`ACC-R77`, `ACC-R57`).
 *
 * A wallet's pair is a purchase and the row that paid for it, so the count is of *purchases*, which is
 * what a member is answering — one row, two ends.
 */
function purchasesHeading(total: number): string {
  const purchase = total === 1 ? "purchase" : "purchases";
  return `${total.toLocaleString("en-US")} possible ${purchase} paid through a wallet`;
}

/** One end of a pair as the drawing has it: the day and the account, then what the row says. */
function End({ row, names }: { row: TransactionFacts; names: Map<string, AccountFacts> }): JSX.Element {
  return (
    <span>
      <span className="block font-semibold">
        {`${postedWords(row.posted_date)} · `}
        <AccountName account={names.get(row.account_id)} id={row.account_id} />
      </span>
      <span className="block text-xs text-text-muted">{row.description}</span>
    </span>
  );
}

export function PaidThroughSuggestions({
  names,
  currency,
  mayWrite,
  onAnswered,
}: {
  names: Map<string, AccountFacts>;
  currency: string;
  mayWrite: boolean;
  onAnswered: () => void;
}): JSX.Element {
  const [params, setParams] = useSearchParams();
  const { page, perPage, onThisPage } = paidThroughPageOf(params);
  const [ticks, setTicks] = useState<{ on: string; pairs: string[] }>({ on: "", pairs: [] });
  // A tick belongs to the page it was made on, so this is empty the moment the page or the size moves.
  const ticked = ticks.on === onThisPage ? ticks.pairs : [];

  const suggestions = useQuery({
    queryKey: ["paid-through-suggestions", onThisPage],
    queryFn: () => readPaidThroughSuggestions(page, perPage),
    // The rows a member is already reading stay while the next page is on its way.
    placeholderData: keepPreviousData,
  });
  const answer = useMutation({
    mutationFn: (pressed: { action: BulkAction; pairs: TransferPairFacts[] }) =>
      answerPaidThrough(pressed.action, pressed.pairs),
    onSuccess: (done) => {
      // The answered pairs are gone from the next read, so their ticks go with them. A refused pair
      // keeps its tick, because its answer is still the member's to make.
      const gone = new Set(done.answered.map((pair) => `${pair.transaction_a_id}~${pair.transaction_b_id}`));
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
    // A size of its own is a list of its own, so a new size starts at the first page.
    next.delete(PAGE_WORD);
    setParams(next);
  }

  function tickOn(pairs: string[]): void {
    setTicks({ on: onThisPage, pairs });
  }

  if (suggestions.data === undefined) {
    return (
      <Section>
        {suggestions.error == null ? (
          <>
            <span className="sr-only">Reading the purchases paid through a wallet</span>
            <div className="skeleton h-24" aria-hidden="true" />
          </>
        ) : (
          <>
            {/* `SPD-R27`: the failure is this table's own, so the transfers' table above stays drawn
                and nothing here pretends the queue is empty. */}
            <Banner title="The purchases paid through a wallet could not be read" tone="alert">
              {suggestions.error instanceof ApiError
                ? suggestions.error.message
                : "The purchases paid through a wallet could not be read."}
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
    (answer.data?.refused ?? []).map((one) => [
      `${one.transaction_a_id}~${one.transaction_b_id}`,
      one.message,
    ]),
  );
  const nameOf = (row: TransactionFacts): string => names.get(row.account_id)?.name ?? row.account_id;
  // A row's key and the pair a press sends are the same pair, in the two shapes the two give it.
  const keyOfRow = (row: PaidThroughSuggestionFacts): string => pairKeyOf(row);
  const pairOfRow = (row: PaidThroughSuggestionFacts): TransferPairFacts => ({
    transaction_a_id: row.purchase.id,
    transaction_b_id: row.funding.id,
  });
  // The pairs a press is about are the ticked ones, in the order the page draws them.
  const chosenPairs = (): TransferPairFacts[] =>
    rows.filter((row) => ticked.includes(keyOfRow(row))).map(pairOfRow);

  return (
    <Section>
      <h2 className="mt-0 mb-2 text-lg font-semibold">{purchasesHeading(held.total_count)}</h2>

      {/* The drawing's own lead: what a pair is, and what the funding does to the figures
          (`ACC-R74`). It is drawn only where there is a pair to read it about. */}
      {held.total_count === 0 ? null : (
        <p className="mt-0 mb-4 text-sm text-text-muted">
          The purchase is in your wallet and keeps its category. The row that paid for it stays in its
          account, and Spendle does not count it as spending.
        </p>
      )}

      {held.total_count === 0 ? (
        <div className="mt-4">
          {/* An empty queue is not an empty table: it says which it is (`ACC-R76`). */}
          <Placeholder title="No purchases to review">
            <p>New ones show up when a wallet and another account hold the same purchase.</p>
          </Placeholder>
        </div>
      ) : (
        <>
          {answer.data === undefined ? null : (
            <div className="my-4">
              {/* `ACC-R77`, `ACC-R58`: what the press did, and what it could not do. */}
              <Banner title={answerWords(answer.data)}>
                {answer.data.refused.length === 0
                  ? undefined
                  : "It is still selected below, so you can try again or dismiss it."}
              </Banner>
            </div>
          )}

          {mayWrite ? (
            <div className="my-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-surface-high px-4 py-3">
              {/* The count says what the presses would act on, and that is this page. */}
              <span className="text-sm text-text-muted">{`${String(ticked.length)} selected`}</span>
              <span className="flex flex-wrap gap-2">
                <Button
                  disabled={ticked.length === 0}
                  onClick={() => answer.mutate({ action: "LINK", pairs: chosenPairs() })}
                >
                  {`Link ${String(ticked.length)}`}
                </Button>
                <Button
                  variant="quiet"
                  disabled={ticked.length === 0}
                  onClick={() => answer.mutate({ action: "DISMISS", pairs: chosenPairs() })}
                >
                  {`Dismiss ${String(ticked.length)}`}
                </Button>
              </span>
            </div>
          ) : null}

          <div className="overflow-x-auto">
            <table className="w-full min-w-[56rem] border-collapse text-sm">
              <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
                Suggested purchases, the most recent pair first
              </caption>
              <thead>
                <tr className="text-left text-text-muted">
                  {mayWrite ? (
                    <th scope="col" className="w-10 border-b border-line p-2 text-center">
                      {/* The heading's tick is the page's own select-all, and it says so. */}
                      <input
                        type="checkbox"
                        aria-label={TICK_THE_PAGE}
                        checked={rows.length > 0 && ticked.length === rows.length}
                        onChange={() =>
                          tickOn(ticked.length === rows.length ? [] : rows.map(keyOfRow))
                        }
                      />
                    </th>
                  ) : null}
                  {[
                    { id: "purchase", heading: "Purchase", amount: false },
                    { id: "purchase-amount", heading: "Amount", amount: true },
                    { id: "funding", heading: "Paid by", amount: false },
                    { id: "funding-amount", heading: "Amount", amount: true },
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
                      Purchases
                    </th>
                  ) : null}
                </tr>
              </thead>

              <tbody>
                {rows.map((row) => {
                  const key = keyOfRow(row);
                  const reason = refused.get(key);
                  return (
                    // `ACC-R77`, `ACC-R58`: a refused pair is marked in its own row.
                    <tr key={key} className={reason === undefined ? "" : "bg-alert-soft"}>
                      {mayWrite ? (
                        <td className="border-b border-line p-2 text-center">
                          <input
                            type="checkbox"
                            aria-label={tickWords(nameOf(row.purchase), nameOf(row.funding))}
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
                        <End row={row.purchase} names={names} />
                      </td>
                      <td className="border-b border-line p-2 text-right">
                        <span className="money">{money(row.purchase.amount_minor, currency)}</span>
                      </td>
                      <td className="border-b border-line p-2">
                        <End row={row.funding} names={names} />
                      </td>
                      <td className="border-b border-line p-2 text-right">
                        <span className="money">{money(row.funding.amount_minor, currency)}</span>
                      </td>
                      {mayWrite ? (
                        <td className="border-b border-line p-2">
                          {reason === undefined ? (
                            // A row's own presses are that pair's own act (`ACC-R76`), and each is an
                            // icon carrying its words (`SPD-R37`).
                            <span className="flex flex-wrap gap-2">
                              <IconButton
                                label="Link as paid through"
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
                            // The refusal is named in the API's own words, in the row it is about.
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
            label="The purchases, page by page"
            edges
            perPage={perPage}
            sizes={PAID_THROUGH_SUGGESTION_SIZES}
            onSize={readAtSize}
          />
        </>
      )}
    </Section>
  );
}
