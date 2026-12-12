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

import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  IconButton,
  IconLink,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
} from "../../components/ui/primitives";
import { ClockGlyph, DismissGlyph, MagnifierGlyph } from "../../app/icons";
import { dismissInsight, readInsights, RULES, snoozeInsight } from "../../lib/api/insights";
import type { RuleName, SeenInsightFacts, TheListFacts } from "../../lib/api/insights";
import { useViewer, zoneOf } from "../identity/useViewer";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { InsightCard } from "./InsightCard";
import { INSIGHTS_PATH, THE_RULES_PATH } from "./routes";
import {
  BY_TYPE_HEAD,
  CARD_ACTS,
  CHIPS,
  chipWords,
  COULD_NOT_READ_BODY,
  COULD_NOT_READ_TITLE,
  foundWords,
  headerWords,
  hiddenCount,
  hiddenTotal,
  NO_INSIGHTS_AFTER,
  NO_INSIGHTS_WORDS,
  NOTHING_MATCHES_WORDS,
  ROW_LABELS,
  savingsLabel,
  showingWords,
  ruleWords,
  type Chip,
} from "./wording";

/** `INS-R27`: the window this screen asks for, which is the approved page's own "25 to a page". */
const PAGE_SIZE = 25;
/** `INS-R24`: the window a card's one-press snooze takes, which is the approved page's own example. */
const A_SNOOZE_FROM_A_CARD = 30;

/** `INS-R34`: the refusal a dismissal met, in the API's own sentence. */
function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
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

export function InsightsScreen(): JSX.Element {
  const [chip, setChip] = useState<Chip>("OPEN");
  const [rule, setRule] = useState<RuleName | "">("");
  const [offset, setOffset] = useState(0);
  // `INS-R34`: the finding a card's *Dismiss* would take away, held while the confirmation is open.
  const [dismissing, setDismissing] = useState<SeenInsightFacts | null>(null);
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
    onSuccess: (answered) => {
      // The finding is out of this member's open list, so the confirmation has nothing left to ask.
      setDismissing(null);
      afterAnAct(answered);
    },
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
        <Banner title={COULD_NOT_READ_TITLE} tone="alert">
          {COULD_NOT_READ_BODY}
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
  const inTheHiddenStates = chip === "DISMISSED" || chip === "SNOOZED";

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        {heading}
        {/* `INS-R30`, `INS-S38`: the sync every finding rests on, said once for the whole list. */}
        <p className="mt-1 text-sm text-text-muted">{headerWords(answer, zone)}</p>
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
              Type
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
              <option value="">All types</option>
              {RULES.map((one) => (
                <option key={one} value={one}>
                  {ruleWords(one)}
                </option>
              ))}
            </select>
          </div>

          {/* `INS-R29`, `SPD-R23`: the one figure beside the filter, named for the state being looked
              at and never as money already saved. The two counts went: the chips carry them. */}
          <Totals>
            <TotalsItem label={savingsLabel(chip)} value={answer.savings.in_words} />
          </Totals>
        </div>

        {answer.insights.length === 0 ? (
          <Placeholder title={theWholeListIsEmpty ? NO_INSIGHTS_WORDS : NOTHING_MATCHES_WORDS}>
            {theWholeListIsEmpty
              ? NO_INSIGHTS_AFTER
              : "The counts beside the filter are the whole list's, and no type is silenced by it."}
          </Placeholder>
        ) : (
          <ul aria-label="The findings" className="m-0 flex list-none flex-col gap-3 p-0">
            {answer.insights.map((seen) => (
              <InsightCard key={seen.insight.id} seen={seen} zone={zone}>
                {/* `INS-R33`, `SPD-R37`: three icon buttons, each carrying its words twice. */}
                <IconLink label={CARD_ACTS.review} to={`${INSIGHTS_PATH}/${seen.insight.id}`}>
                  <MagnifierGlyph />
                </IconLink>
                <IconButton
                  label={CARD_ACTS.snooze}
                  onClick={() => {
                    snooze.mutate(seen.insight.id);
                  }}
                >
                  <ClockGlyph />
                </IconButton>
                <IconButton
                  label={CARD_ACTS.dismiss}
                  onClick={() => {
                    setDismissing(seen);
                  }}
                >
                  <DismissGlyph />
                </IconButton>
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

        {/* `INS-R28`: what each type raised for this member and what they have hidden of it, as a
            small table rather than one sentence of six identifiers and twelve numbers. */}
        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <caption className="sr-only">What each type raised for you, and what you have hidden</caption>
            <thead>
              <tr>
                <th scope="col" className="border-b border-line py-1 text-left font-semibold">
                  {BY_TYPE_HEAD}
                </th>
                <th scope="col" className="border-b border-line py-1 text-right font-semibold">
                  Open
                </th>
                <th scope="col" className="border-b border-line py-1 text-right font-semibold">
                  Hidden
                </th>
              </tr>
            </thead>
            <tbody>
              {answer.per_rule.map((one) => (
                <tr key={one.rule}>
                  <td className="py-1">{ruleWords(one.rule)}</td>
                  <td className="py-1 text-right tabular-nums">{String(one.raised)}</td>
                  <td className="py-1 text-right tabular-nums">{String(one.withheld)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 mb-0 text-sm text-text-muted">
          <Link className="text-accent-text" to={THE_RULES_PATH}>
            How each type is found
          </Link>
          .
        </p>

        {inTheHiddenStates ? (
          <p className="mt-3 mb-0 text-sm text-text-muted">
            Hidden only for you. Others in your household still see them.
          </p>
        ) : null}
      </Section>

      {/* `INS-R34`: a card's own *Dismiss* sends nothing, and this dialog's own press is the act. The
          words are the drawing's own
          (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html`), which names the
          finding and says it stays dismissed while its evidence is unchanged (`INS-R23`). The finding
          is named by the engine's own sentence (`INS-R03`) and the instant it was read, which are the
          two facts the card carries under *Found*. */}
      {dismissing === null ? null : (
        <ConfirmDialog
          title="Dismiss this finding?"
          body="The finding leaves your list and stops being counted among the open ones. It stays dismissed while the figures behind it do not change, and it comes back if they do."
          summary={
            <dl className="my-4 grid grid-cols-[9rem_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-text-muted">The finding</dt>
              <dd className="m-0">{dismissing.insight.explanation}</dd>
              <dt className="text-text-muted">{ROW_LABELS.found}</dt>
              <dd className="m-0">{foundWords(dismissing.insight, zone)}</dd>
            </dl>
          }
          confirmLabel="Dismiss it"
          refusal={refusalOf(dismiss.error)}
          pending={dismiss.isPending}
          onCancel={() => setDismissing(null)}
          onConfirm={() => dismiss.mutate(dismissing.insight.id)}
        />
      )}
    </div>
  );
}
