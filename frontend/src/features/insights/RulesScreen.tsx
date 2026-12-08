/**
 * What each rule looked at: one card per rule of version 1, in the engine's own order.
 *
 * `docs/mocks/phase-07-insights/rules.html` is the reference, and this is the page the list's counts line
 * links to (`INS-R06`, `INS-R28`). Three of the folder's decisions live here. Every rule is drawn
 * whether or not it found anything — **a rule that found nothing is a rule that looked** (`INS-R06`,
 * `INS-S02`) — so a silent rule is a card that says so in words rather than a nought drawn as a finding.
 * Each card carries **the bar its rule had to clear** (decision 6, `INS-R15` to `INS-R20`), because a
 * finding without the bar it cleared is a finding a member cannot weigh. And the two counts on the card
 * are the answer's own `per_rule` (decision 5), which reports what a rule raised for this member and what
 * they have hidden from it.
 *
 * **The page reads the list once per rule, asking for the whole state.** A card draws the finding its
 * rule raised for this member however their own act left it — open, dismissed or snoozed — so the read
 * carries no state filter and its first row is the one to draw, because `INS-R27`'s order puts the
 * highest severity that rule raised first (`INS-R22`, `INS-R28`). The counts come from that same answer,
 * so the card and the line under the list are one number told twice (`SPD-R36`).
 *
 * **One fact the approved page draws is not drawn, and `PLAN.md`'s 7.5 pin says why.** "Its last run
 * failed and is recorded" is a fact about a run, and nothing reads a run back: no route answers with one,
 * so no card claims one (`INS-R10`). Nothing here counts what a rule looked at either, because this
 * application keeps no record of it (7.4d) — which is why the note under the cards says what the two
 * counts are rather than reproducing the page's "1 raised · 11 withheld".
 */
import { useQueries } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link } from "react-router";

import { Banner, Button, Section } from "../../components/ui/primitives";
import { readInsights, RULES } from "../../lib/api/insights";
import type { RuleName } from "../../lib/api/insights";
import { useViewer, zoneOf } from "../identity/useViewer";
import { InsightCard } from "./InsightCard";
import { INSIGHTS_PATH } from "./routes";
import { RULE_THRESHOLDS, ruleCountWords, ruleWords } from "./wording";

/** `INS-R27`, `INS-R28`: the one row each rule's own card draws, of the whole state it asked for. */
const ONE_ROW = 1;

function refusalOf(error: unknown): string | null {
  return error instanceof Error ? error.message : null;
}

/**
 * `INS-R06`, `INS-S02`: a rule that looked and found nothing, drawn as a rule rather than as a nought.
 *
 * It carries the same bar as a rule that did find something, because the bar is the rule's own
 * definition, and it carries no sentence, no severity and no estimate — a silence is not a finding with
 * a zero in it, which is the confusion `INS-R10` keeps apart from a failed run.
 */
function SilentRule({ rule, counts }: { rule: RuleName; counts: string }): JSX.Element {
  return (
    <li className="rounded-lg border border-dashed border-line-strong bg-surface p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold text-text-muted">{ruleWords(rule)}</span>
        <span className="inline-block rounded-full border border-dotted border-line-strong px-2 py-0.5 text-xs text-text-muted">
          Silent
        </span>
      </div>
      <p className="mt-2 mb-0 text-sm text-text-muted">{RULE_THRESHOLDS[rule]}</p>
      <p className="mt-2 mb-0 text-sm font-semibold">{counts}</p>
      <p className="mt-1 mb-0 text-sm text-text-muted">
        It found nothing for you in this household, so there is no sentence, no severity and no estimate
        to draw: a rule that finds nothing is silent rather than reporting a nought.
      </p>
    </li>
  );
}

export function RulesScreen(): JSX.Element {
  const viewer = useViewer();
  const zone = zoneOf(viewer.data);

  /** One read per rule, each asking for that rule's list with the whole state on it (`INS-R28`). */
  const theRules = useQueries({
    queries: RULES.map((rule) => ({
      queryKey: ["insights", "by-rule", rule],
      queryFn: () => readInsights({ limit: ONE_ROW, offset: 0, state: null, rule }),
    })),
  });

  const heading = <h1 className="m-0 text-2xl font-semibold">What each rule looked at</h1>;
  const intro = (
    <p className="mt-1 text-sm text-text-muted">
      {"The six rules of version 1, one card each: the bar it has to clear, the finding it raised for you, "}
      {"and what you have hidden from it. A rule with no card on "}
      <Link className="text-accent-text" to={INSIGHTS_PATH}>
        Insights
      </Link>
      {" is a rule that looked and found nothing."}
    </p>
  );

  if (theRules.every((one) => one.isPending)) {
    return (
      <div className="flex flex-col gap-4">
        <div>
          {heading}
          {intro}
        </div>
        <Section>
          <span className="sr-only">Loading the rules</span>
          <div className="flex flex-col gap-3" aria-hidden="true">
            {RULES.map((rule) => (
              <div key={rule} className="skeleton h-24" />
            ))}
          </div>
        </Section>
      </div>
    );
  }

  const refused = theRules.find((one) => one.error !== null && one.error !== undefined);
  if (refused !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <div>
          {heading}
          {intro}
        </div>
        <Banner title="The rules could not be read" tone="alert">
          {refusalOf(refused.error)}
        </Banner>
        <div>
          <Button
            onClick={() => {
              void Promise.all(theRules.map((one) => one.refetch()));
            }}
          >
            Try again
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        {heading}
        {intro}
      </div>

      <Section>
        <ul className="m-0 flex list-none flex-col gap-3 p-0">
          {RULES.map((rule, at) => {
            const answer = theRules[at]?.data;
            if (answer === undefined) {
              return null;
            }
            const counts = ruleCountWords(answer.per_rule, rule);
            const raised = answer.insights[0];
            return raised === undefined ? (
              <SilentRule key={rule} rule={rule} counts={counts} />
            ) : (
              <InsightCard
                key={rule}
                seen={raised}
                zone={zone}
                note={
                  <>
                    {" "}
                    {RULE_THRESHOLDS[rule]}{" "}
                    <span className="font-semibold">{counts}</span>
                  </>
                }
              />
            );
          })}
        </ul>

        <p className="mt-4 mb-0 text-sm text-text-muted">
          What a rule raised for you and what you have hidden from it are the two counts this application
          keeps; nothing counts what a rule looked at.
        </p>
      </Section>
    </div>
  );
}
