/**
 * Transactions → To review: the transactions no rule categorized, and the two acts in a row.
 *
 * `docs/mocks/phase-04-categories/review.html` is the reference, and two of its decisions are here.
 * The queue lives in the money area rather than in Settings — a change to the sub-navigation phase 2
 * approved — because the queue is about transactions (`CAT-R24`), and the count is a figure on that
 * item rather than a badge dot (`CAT-R26`, `SPD-R34`). And the row's one action is *in the row*
 * (`CAT-R25`): setting a category, or making a rule from that transaction, without leaving the queue.
 *
 * Setting a category is not this screen's act: `CAT-R25` says the action in a row is a transaction's
 * own edit (`ACC-R22`), so it is `setTransactionCategory`, which sends the one field and leaves the
 * payee, the note and the report flag as the row has them. What this area adds is the read and
 * `CAT-R27`'s explicit act, which is what stops a rule filling the row in on the next sync.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";

import { setTransactionCategory } from "../../lib/api/accounts";
import {
  type WaitingTransactionFacts,
  createRuleFromTransaction,
  leaveUncategorized,
  readCategories,
  readReviewQueue,
  readRules,
} from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  Note,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
  inputClass,
} from "../../components/ui/primitives";
import { money, originWords, postedWords } from "../accounts/wording";
import { useViewer } from "../identity/useViewer";

function refusalOf(error: unknown): ApiError | null {
  return error instanceof ApiError ? error : null;
}

/** `CAT-R24`: where a row came from, which the queue shows so a synced row reads as one. */
function sourceWords(row: WaitingTransactionFacts): string {
  return `${originWords(row.origin).toLowerCase()} · ${row.account_name}`;
}

/**
 * `CAT-R18`: the rule a transaction hands its own facts to.
 *
 * The description, the payee and the account are the *transaction's*, which is why the act starts
 * here rather than on a blank editor; what a member states is the category and the priority, and the
 * rule is not created until they confirm it (`CAT-R18`, `CAT-S16`).
 */
function RuleFromRow({
  row,
  currency,
  onDone,
}: {
  row: WaitingTransactionFacts;
  currency: string;
  onDone: () => void;
}): JSX.Element {
  const [categoryId, setCategoryId] = useState("");
  const [priority, setPriority] = useState("");
  const [refused, setRefused] = useState<ApiError | null>(null);
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const make = useMutation({
    mutationFn: () =>
      createRuleFromTransaction(row.id, categoryId, Number(priority === "" ? "0" : priority)),
    onSuccess: onDone,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  const held = categories.data?.categories ?? [];
  return (
    <div
      className="flex flex-col gap-3 rounded-md border border-line p-4"
      role="group"
      aria-label={`A rule from ${row.description}`}
    >
      <p className="m-0 text-sm">
        {`From ${row.description}, ${postedWords(row.posted_date)}, ${money(row.amount_minor, currency)}, in ${row.account_name}. `}
        The rule below is what Spendle prefilled from it, and it is editable before it is created
        (CAT-R18).
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Category the rule assigns" htmlFor={`rule-category-${row.id}`}>
          <select
            className={inputClass()}
            id={`rule-category-${row.id}`}
            value={categoryId}
            onChange={(event) => setCategoryId(event.target.value)}
          >
            <option value="">Choose a category…</option>
            {held.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </Field>
        <Field
          label="Priority"
          htmlFor={`rule-priority-${row.id}`}
          hint="Lowest is tried first, and one priority belongs to one rule (CAT-R12)."
          error={refused?.field === "priority" ? refused.message : null}
        >
          <input
            className={inputClass(refused?.field === "priority")}
            id={`rule-priority-${row.id}`}
            inputMode="numeric"
            value={priority}
            onChange={(event) => setPriority(event.target.value)}
          />
        </Field>
        <Button
          onClick={() => make.mutate()}
          disabled={make.isPending || categoryId === ""}
        >
          Create the rule
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </div>
      {refused === null || refused.field !== null ? null : (
        <Banner title={refused.message} tone="alert" />
      )}
    </div>
  );
}

export function ReviewQueueScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const queue = useQuery({ queryKey: ["review-queue"], queryFn: readReviewQueue });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules });

  const [chosen, setChosen] = useState<Record<string, string>>({});
  const [makingRule, setMakingRule] = useState<string | null>(null);
  const [leftAlone, setLeftAlone] = useState<WaitingTransactionFacts | null>(null);
  const [refused, setRefused] = useState<ApiError | null>(null);

  const afterWriting = (): void => {
    setMakingRule(null);
    setRefused(null);
    void client.invalidateQueries();
  };
  const setCategory = useMutation({
    mutationFn: (row: WaitingTransactionFacts) =>
      setTransactionCategory(row.id, chosen[row.id] ?? null),
    onSuccess: afterWriting,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  const leave = useMutation({
    mutationFn: (row: WaitingTransactionFacts) => leaveUncategorized(row.id),
    onSuccess: (_answer: void, row: WaitingTransactionFacts) => {
      // The row leaves the queue, so what says it was left on purpose is the panel and not the row.
      setLeftAlone(row);
      afterWriting();
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  if (queue.isPending || viewer.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the queue</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const unreadable = queue.error instanceof ApiError ? queue.error.message : null;
  if (unreadable !== null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">To review</h1>
        <Banner title="The queue could not be read" tone="alert">
          {unreadable}
        </Banner>
        <div>
          <Button onClick={() => void queue.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const answer = queue.data;
  if (answer === undefined) {
    return (
      <Section>
        <span className="sr-only">Loading the queue</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }
  const waiting = answer.transactions;
  const held = categories.data?.categories ?? [];
  const activeRules = (rules.data?.rules ?? []).filter((one) => one.state === "ACTIVE").length;
  const oldest = waiting.at(-1) ?? null;
  const worth = waiting.reduce((sum, row) => sum + row.amount_minor, 0);

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">To review</h1>
        <p className="mt-1 text-sm text-text-muted">
          Transactions no rule categorized, newest first, over the accounts you may read (CAT-R24).
        </p>
      </div>

      <Section>
        <Totals>
          <TotalsItem label="Waiting for a category" value={String(answer.count)} />
          <TotalsItem
            label="Oldest"
            value={oldest === null ? "—" : postedWords(oldest.posted_date)}
          />
          <TotalsItem label="Worth" value={money(worth, currency)} />
          <TotalsItem label="Active rules" value={String(activeRules)} />
        </Totals>
        <Note>
          The count reaches zero only when every transaction in your scope carries a category
          (CAT-R26). A transaction a member explicitly leaves uncategorized is not waiting for one, so
          it leaves the queue too (CAT-R27). A rule answers the transactions created after it, so an
          empty queue is the state to aim for rather than the state to expect after a sync (CAT-R16).
        </Note>
      </Section>

      {refused === null ? null : <Banner title={refused.message} tone="alert" />}

      {waiting.length === 0 ? (
        <Section>
          <Placeholder title="Nothing to review">
            <p>
              Every transaction you may see carries a category, or has been left uncategorized on
              purpose. The next sync may bring more; a rule can answer those before they arrive.
            </p>
          </Placeholder>
        </Section>
      ) : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">{`Waiting — ${String(answer.count)}`}</h2>
          <div className="flex flex-col gap-3">
            {waiting.map((row) => (
              <div key={row.id} className="flex flex-col gap-3">
                <div
                  role="group"
                  aria-label={`${postedWords(row.posted_date)} · ${row.description}`}
                  className="grid grid-cols-1 items-center gap-3 border-b border-line pb-3 md:grid-cols-[8rem_minmax(0,2fr)_minmax(0,1fr)_8rem_minmax(0,2fr)]"
                >
                  <span className="text-sm">{postedWords(row.posted_date)}</span>
                  <span className="flex flex-col">
                    <span className="font-semibold">{row.description}</span>
                    <span className="text-xs text-text-muted">{sourceWords(row)}</span>
                  </span>
                  <span className="text-sm">{row.account_name}</span>
                  <span className="money text-sm font-semibold">
                    {money(row.amount_minor, currency)}
                  </span>
                  <span className="flex flex-wrap items-center gap-2">
                    {mayWrite ? (
                      <>
                        <select
                          className={inputClass()}
                          aria-label={`Category for ${row.description}`}
                          value={chosen[row.id] ?? ""}
                          onChange={(event) =>
                            setChosen({ ...chosen, [row.id]: event.target.value })
                          }
                        >
                          <option value="">Choose a category…</option>
                          {held.map((category) => (
                            <option key={category.id} value={category.id}>
                              {category.name}
                            </option>
                          ))}
                        </select>
                        <Button
                          onClick={() => setCategory.mutate(row)}
                          disabled={setCategory.isPending}
                        >
                          Save
                        </Button>
                        <Button
                          variant="quiet"
                          onClick={() => setMakingRule((open) => (open === row.id ? null : row.id))}
                        >
                          Make a rule
                        </Button>
                        <Button
                          variant="quiet"
                          onClick={() => leave.mutate(row)}
                          disabled={leave.isPending}
                        >
                          Leave uncategorized
                        </Button>
                      </>
                    ) : null}
                  </span>
                </div>
                {makingRule === row.id ? (
                  <RuleFromRow row={row} currency={currency} onDone={afterWriting} />
                ) : null}
              </div>
            ))}
          </div>
        </Section>
      )}

      <Section>
        <h2 className="mt-0 mb-2 text-lg font-semibold">Leaving one uncategorized, on purpose</h2>
        <Note>
          CAT-R27: some transactions are nobody&apos;s spending to name — a reimbursement, a
          transfer&apos;s other leg, a cash withdrawal. Saying so is an act, and the act is what takes
          the row out of the queue.
        </Note>
        {leftAlone === null ? null : (
          <p className="mt-4 mb-0 flex items-center gap-2 text-sm">
            <span aria-hidden="true">—</span>
            {`Left uncategorized on purpose: ${leftAlone.description}, ${postedWords(leftAlone.posted_date)}. `}
            No rule fills it in, now or on the next sync (CAT-R17, CAT-R24).
          </p>
        )}
        <p className="mt-3 mb-0 text-xs text-text-muted">
          It is still uncategorized spending, and it is still reported as such in the month&apos;s
          totals — the queue and the figures answer different questions (CAT-R33).
        </p>
      </Section>

      {mayWrite ? null : (
        <Section>
          <Banner title="Read the queue, change nothing in it">
            CAT-R28: a Viewer reads the queue, and setting a category from it is refused by role. The
            controls are absent rather than disabled, and the refusal is the server&apos;s when a
            request is made anyway.
          </Banner>
        </Section>
      )}
    </div>
  );
}
