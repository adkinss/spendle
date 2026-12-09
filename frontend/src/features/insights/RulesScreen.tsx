/**
 * How insights are found: one card per kind, in the engine's own order.
 *
 * `docs/mocks/phase-07-insights/rules.html` is the reference, and the sheet of 2026-12-09
 * (`docs/amendments/000-vision-plain-words-second-pass.md`, section 4.6) is what renamed the page and
 * shortened what a card says. This is the page the list's counts line links to (`INS-R06`, `INS-R28`).
 * Every kind is drawn whether or not it found anything — **a kind that found nothing is a kind that
 * looked** (`INS-R06`, `INS-S02`) — so a quiet kind is a card whose pill says *Nothing found* rather than
 * a nought drawn as an insight. Each card carries **the bar its rule had to clear** (decision 6,
 * `INS-R15` to `INS-R20`), because an insight without the bar it cleared is one a member cannot weigh.
 * And the two counts on the card are the answer's own `per_rule` (decision 5), which reports what a kind
 * has open for this member and what they have hidden from it.
 *
 * **The page reads the list once per kind, asking for the whole state.** A card draws the insight its
 * rule raised for this member however their own act left it — open, dismissed or snoozed — so the read
 * carries no state filter and its first row is the one to draw, because `INS-R27`'s order puts the
 * highest severity that rule raised first (`INS-R22`, `INS-R28`). The counts come from that same answer,
 * so the card and the line under the list are one number told twice (`SPD-R36`).
 *
 * **One fact the approved page draws is not drawn, and `PLAN.md`'s 7.5 pin says why.** "Its last run
 * failed and is recorded" is a fact about a run, and nothing reads a run back: no route answers with one,
 * so no card claims one (`INS-R10`). Nothing here counts what a kind looked at either, because this
 * application keeps no record of it (7.4d) — which is why the page's own line says that no button here
 * changes money rather than reproducing the page's longer note about the two counts.
 */
import { useQueries } from "@tanstack/react-query";
import type { JSX } from "react";

import { Banner, Button, Section } from "../../components/ui/primitives";
import { readInsights, RULES } from "../../lib/api/insights";
import type { RuleName } from "../../lib/api/insights";
import { useViewer, zoneOf } from "../identity/useViewer";
import { InsightCard } from "./InsightCard";
import { RULE_THRESHOLDS, ruleCountWords, ruleWords } from "./wording";

/** `INS-R27`, `INS-R28`: the one row each rule's own card draws, of the whole state it asked for. */
const ONE_ROW = 1;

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
          Nothing found
        </span>
      </div>
      <p className="mt-2 mb-0 text-sm text-text-muted">{RULE_THRESHOLDS[rule]}</p>
      <p className="mt-2 mb-0 text-sm font-semibold">{counts}</p>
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

  const heading = <h1 className="m-0 text-2xl font-semibold">How insights are found</h1>;
  const intro = (
    <p className="mt-1 text-sm text-text-muted">
      Six kinds of insight. Spendle looks for all of them after each sync. A kind with nothing under it
      found nothing for you.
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
        <Banner title="Couldn't load the rules." tone="alert" />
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

        <p className="mt-4 mb-0 text-sm text-text-muted">No button here changes your money.</p>
      </Section>
    </div>
  );
}
