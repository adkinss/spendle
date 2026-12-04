/**
 * Insights: the findings the household's own data made worth telling, on one list.
 *
 * `docs/mocks/phase-07-insights/insights.html` is the reference, and decision 1 is the page's shape:
 * **one list with a four-way state filter and no sub-navigation**, because the four states are one list
 * seen four ways (`INS-R28`). Four more of that folder's decisions live in this file. The totals beside
 * the chips are **the answer's own counts** for the state being looked at (`INS-R26`, `INS-R29`), with
 * the period named so a total is never read as money already saved (`SPD-R23`). The page asks for
 * **25 to a page** and says so under the list, because no requirement sets a page size and the order it
 * came in is the answer's (`INS-R27`). Each rule's own line says **what it raised for this member and
 * what they have hidden** — which is what `per_rule` counts, since nothing records what a rule examined
 * (`INS-R28`, and `PLAN.md`'s 7.4d note) — and links to the page that takes each rule apart. And a
 * hidden finding is **drawn in full** under its own chip, with the act, the time and the reason on it,
 * because a count is not an answer to "what did I hide" (decision 9).
 *
 * Nothing here sorts, adds up or re-labels what the answer gave: the order, the counts and the
 * estimate's own label all cross the wire, and a screen that recomputed one of them would be a second
 * opinion (`SPD-R36`).
 *
 * **Two states the approved page draws are not drawn, and `PLAN.md`'s 7.5 pin says why.** A rule that
 * *failed* is recorded by the engine and served nowhere, so no banner claims one (`INS-R10`); and an
 * empty list says what the answer holds rather than naming a run's instant, which no read answers with.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link } from "react-router";

import {
  Banner,
  Button,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
} from "../../components/ui/primitives";
import { dismissInsight, readInsights, RULES, snoozeInsight } from "../../lib/api/insights";
import type { RuleCountFacts, RuleName, SeenInsightFacts, TheListFacts } from "../../lib/api/insights";
import { useViewer, zoneOf } from "../identity/useViewer";
import { InsightCard } from "./InsightCard";
import { INSIGHTS_PATH, THE_RULES_PATH } from "./routes";
import {
  CHIPS,
  chipWords,
  hiddenCount,
  hiddenTotal,
  hiddenWords,
  moment,
  savingsLabel,
  showingWords,
  type Chip,
} from "./wording";

/** `INS-R27`: the window this screen asks for, which is the approved page's own "25 to a page". */
const PAGE_SIZE = 25;
/** `INS-R24`: the window a card's one-press snooze takes, which is the approved page's own example. */
const A_SNOOZE_FROM_A_CARD = 30;

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

/** `INS-R26`, `INS-R28`: the count one chip carries, which is the answer's rather than the page's. */
function countFor(chip: Chip, answer: TheListFacts): number {
  if (chip === "OPEN") {
    return answer.open_total;
  }
  if (chip === "ALL") {
    return answer.open_total + hiddenTotal(answer.hidden);
  }
  return hiddenCount(answer.hidden, chip);
}

/** `INS-R28`: each rule's own line, with what it holds for this member and nothing it cannot hold. */
function countsLine(perRule: RuleCountFacts[]): string {
  return perRule
    .map((one) => `${one.rule} ${String(one.raised)} open, ${String(one.withheld)} hidden`)
    .join(" · ");
}

export function InsightsScreen(): JSX.Element {
  const [chip, setChip] = useState<Chip>("OPEN");
  const [rule, setRule] = useState<RuleName | "">("");
  const [offset, setOffset] = useState(0);
  const client = useQueryClient();
  const viewer = useViewer();
  const zone = zoneOf(viewer.data);

  const theList = useQuery({
    queryKey: ["insights", chip, rule, offset],
    queryFn: () =>
      readInsights({
        limit: PAGE_SIZE,
        offset,
        state: chip === "ALL" ? null : chip,
        rule: rule === "" ? null : rule,
      }),
  });

  /** An act answers with the row itself, so the card is redrawn from it and the list read again. */
  const afterAnAct = (answered: SeenInsightFacts): void => {
    client.setQueryData(["insight", answered.insight.id], answered);
    void client.invalidateQueries();
  };
  const dismiss = useMutation({
    mutationFn: (insightId: string) => dismissInsight(insightId),
    onSuccess: afterAnAct,
  });
  const snooze = useMutation({
    mutationFn: (insightId: string) => snoozeInsight(insightId, A_SNOOZE_FROM_A_CARD),
    onSuccess: afterAnAct,
  });

  const heading = <h1 className="m-0 text-2xl font-semibold">Insights</h1>;

  if (theList.isPending) {
    return (
      <div className="flex flex-col gap-4">
        {heading}
        <Section>
          <span className="sr-only">Loading the insights</span>
          <div className="flex flex-col gap-3" aria-hidden="true">
            <div className="skeleton h-6 w-48" />
            <div className="skeleton h-4 w-80" />
            <div className="skeleton h-24" />
            <div className="skeleton h-24" />
            <div className="skeleton h-24" />
          </div>
        </Section>
      </div>
    );
  }

  if (theList.error !== null && theList.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        {heading}
        <Banner title="The insights could not be read" tone="alert">
          {refusalOf(theList.error)}
        </Banner>
        <div>
          <Button onClick={() => void theList.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const answer = theList.data;
  if (answer === undefined) {
    return heading;
  }

  const hidden = hiddenTotal(answer.hidden);
  const theWholeListIsEmpty = answer.open_total === 0 && hidden === 0;
  const synced = answer.insights[0]?.last_successful_sync_at ?? null;
  const inTheHiddenStates = chip === "DISMISSED" || chip === "SNOOZED";

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        {heading}
        <p className="mt-1 text-sm text-text-muted">
          {"What the household's own data made worth telling you. "}
          {String(answer.open_total)}
          {" are open for you"}
          {hidden === 0 ? "" : ` and ${String(hidden)} are hidden by your own answers`}
          {". The six rules ran over your stored data and changed nothing in it (INS-R14)"}
          {synced === null
            ? "."
            : `, and the data behind these findings was last synced ${moment(synced, zone)} (INS-R30).`}
        </p>
      </div>

      <Section>
        <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <span
              id="the-state-being-looked-at"
              className="text-xs font-semibold uppercase tracking-wide text-text-muted"
            >
              State
            </span>
            <div
              role="group"
              aria-labelledby="the-state-being-looked-at"
              className="flex flex-wrap gap-1"
            >
              {CHIPS.map((one) => (
                <button
                  key={one}
                  type="button"
                  aria-pressed={chip === one}
                  onClick={() => {
                    setChip(one);
                    setOffset(0);
                  }}
                  className={`rounded-md border px-3 py-1.5 text-sm ${
                    chip === one
                      ? "border-accent-text bg-surface-high text-accent-text"
                      : "border-line-strong text-text-muted"
                  }`}
                >
                  {chipWords(one)} <span className="money">{countFor(one, answer)}</span>
                </button>
              ))}
            </div>
            <label
              className="text-xs font-semibold uppercase tracking-wide text-text-muted"
              htmlFor="insight-rule"
            >
              Rule
            </label>
            <select
              id="insight-rule"
              value={rule}
              onChange={(event) => {
                setRule(event.target.value as RuleName | "");
                setOffset(0);
              }}
              className="rounded-md border border-line-strong bg-surface-high px-3 py-2 text-sm text-text"
            >
              <option value="">All six rules</option>
              {RULES.map((one) => (
                <option key={one} value={one}>
                  {one}
                </option>
              ))}
            </select>
          </div>

          <Totals>
            <TotalsItem label="Open, for you" value={String(answer.open_total)} />
            <TotalsItem
              label={`Hidden from you · ${hiddenWords(answer.hidden)}`}
              value={String(hidden)}
            />
            <TotalsItem label={savingsLabel(chip)} value={answer.savings.in_words} />
          </Totals>
        </div>

        {answer.insights.length === 0 ? (
          <Placeholder
            title={theWholeListIsEmpty ? "No insights" : "Nothing is in what you asked for"}
          >
            {theWholeListIsEmpty
              ? "Every rule ran and none of them found anything worth telling you: no category is above its usual by both thresholds, no price has moved, no bill was paid twice in one window, no repeating charge waits for an answer, and no fee is worth a word."
              : "No finding is in the state and rule you asked for. The counts above are the whole list's, and no rule is silenced by a filter (INS-R28)."}
          </Placeholder>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {answer.insights.map((seen) => (
              <InsightCard key={seen.insight.id} seen={seen} zone={zone}>
                <Button
                  onClick={() => {
                    dismiss.mutate(seen.insight.id);
                  }}
                >
                  Dismiss
                </Button>
                <Button
                  variant="quiet"
                  onClick={() => {
                    snooze.mutate(seen.insight.id);
                  }}
                >
                  Snooze
                </Button>
                <Link className="text-accent-text" to={`${INSIGHTS_PATH}/${seen.insight.id}`}>
                  Why?
                </Link>
              </InsightCard>
            ))}
          </ul>
        )}

        {answer.insights.length === 0 ? null : (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="m-0 text-sm text-text-muted">{showingWords(answer)}</p>
            {answer.has_more || answer.offset > 0 ? (
              <span className="flex gap-2">
                <Button
                  variant="quiet"
                  disabled={answer.offset === 0}
                  onClick={() => {
                    setOffset(Math.max(answer.offset - PAGE_SIZE, 0));
                  }}
                >
                  Previous
                </Button>
                <Button
                  variant="quiet"
                  disabled={!answer.has_more}
                  onClick={() => {
                    setOffset(answer.offset + PAGE_SIZE);
                  }}
                >
                  Next
                </Button>
              </span>
            ) : null}
          </div>
        )}

        <p className="mt-3 mb-0 text-sm text-text-muted">
          {"Each rule reports what it raised for you and what you have hidden: "}
          {countsLine(answer.per_rule)}
          {". What each rule raised, and the bar it has to clear, is on "}
          <Link className="text-accent-text" to={THE_RULES_PATH}>
            what each rule raised
          </Link>
          .
        </p>

        {inTheHiddenStates ? (
          <p className="mt-3 mb-0 text-sm text-text-muted">
            Each of these is hidden from you alone: the same finding stays open for every other member,
            because what one member hides changes no money and no other member&apos;s view (INS-R22,
            INS-R25).
          </p>
        ) : null}
      </Section>
    </div>
  );
}
