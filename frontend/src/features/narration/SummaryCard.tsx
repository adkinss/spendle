/**
 * The summary card: `LLM-R17`, `LLM-R21` to `LLM-R23`, and the states of `states.html`.
 *
 * The card is a panel of the dashboard, under the three tiles and above the panels that follow, because
 * `LLM-R21` wants a summary *beside the figures it describes* and the dashboard is where those figures
 * are (`D33`). Three things about it are rules rather than layout.
 *
 * **Nothing is drawn until the settings say narration is on** (`LLM-R01`). The card reads the settings
 * first and, while that read is pending or refused, draws nothing at all: no card, no skeleton and no
 * request to the narration's own route. A card drawn on a refusal would be a claim about a provider
 * nobody asked, and "off" is exactly the dashboard a household had before this feature existed.
 *
 * **It replaces nothing** (`LLM-R21`). The text is prose and is drawn as the text it is — no figure is
 * parsed out of it, no money is formatted from it, and the tiles, the chart, the bills and the category
 * rows beside it are the same reads they always were. A call that fails is contained here
 * (`LLM-R09`), which is what `LLM-S07`'s page half is about.
 *
 * **It is asked for rather than pushed** (`LLM-R17`): the card's one control asks, and every member may
 * use it, a `VIEWER` included (`LLM-R23`). What the answer came to decides what is drawn: a narration
 * is read, a discard is said with its reason (`LLM-R19`, `LLM-R20`), and a refusal is said in its own
 * terms — the provider that did not answer, or the household's own day's limit with the moment it
 * lifts (`LLM-R10`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";

import { ApiError } from "../../lib/api/client";
import {
  askForANarration,
  readNarrationSettings,
  readTheNarration,
  type NarrationFacts,
} from "../../lib/api/narration";
import { Banner, Button, Note } from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { SUMMARY_LABEL, madeByWords, moment } from "./wording";

/** `LLM-R09`, `LLM-R19`, `LLM-R10`: a failure, said in the words of the approved `states.html`. */
function theFailure(error: ApiError): { title: string; body: string; askAgain: boolean } {
  if (error.code === "narration_provider_unreachable") {
    return {
      title: "Summary unavailable",
      body:
        "The provider did not answer within 30 seconds, and one retry was made. Nothing on this page " +
        "has changed, and no figure beside this card was waiting on it.",
      askAgain: true,
    };
  }
  if (error.code === "daily_limit_reached") {
    // `LLM-R10`: the refusal already names the moment the limit lifts, in the household's own zone, so
    // the card repeats it rather than working the hour out a second time.
    return { title: "The daily limit is reached", body: error.message, askAgain: false };
  }
  return { title: "The summary could not be shown", body: error.message, askAgain: true };
}

export function SummaryCard(): JSX.Element | null {
  const client = useQueryClient();
  const viewer = useViewer();
  const settings = useQuery({
    queryKey: ["narration", "settings"],
    queryFn: readNarrationSettings,
  });
  const isOn = settings.data?.enabled === true;
  const narration = useQuery({
    queryKey: ["narration"],
    queryFn: readTheNarration,
    // `LLM-R01`: nothing is read from this route while narration is off, which is why "off" costs no
    // request at all.
    enabled: isOn,
  });
  const ask = useMutation({
    mutationFn: askForANarration,
    onSuccess: (answer: NarrationFacts) => {
      client.setQueryData(["narration"], answer);
      // A call may have been recorded, so the Owner's own panel is stale rather than wrong.
      void client.invalidateQueries({ queryKey: ["narration", "calls"] });
    },
  });

  // `LLM-R01`: off — or a settings read that did not answer, which is not evidence that it is on.
  if (!isOn) {
    return null;
  }

  const zone = zoneOf(viewer.data);
  /**
   * A failure the card must say, or `null`.
   *
   * `no_narration_yet` is deliberately not one: `LLM-R17` makes a summary something a member asks for,
   * so having none yet is the card's empty state with the button that asks, not an error. A settings
   * read that failed is not one either — that is `LLM-R01`'s off, above.
   */
  const theRefusal = (error: unknown): ApiError | null =>
    error instanceof ApiError && error.code !== "no_narration_yet" ? error : null;
  const refusal = theRefusal(ask.error) ?? theRefusal(narration.error);
  const neverAsked =
    narration.error instanceof ApiError && narration.error.code === "no_narration_yet";
  const answer = narration.data ?? null;
  const pending = (narration.isPending && refusal === null) || ask.isPending;

  /** The one control: it asks, and it is the same control for every role (`LLM-R17`, `LLM-R23`). */
  const theButton = (
    <Button variant="quiet" disabled={ask.isPending} onClick={() => ask.mutate()}>
      {answer === null ? "Ask for a summary" : "Ask for a new summary"}
    </Button>
  );

  return (
    <section aria-labelledby="summary-title" className="rounded-lg border border-line bg-surface p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="m-0 text-base font-semibold" id="summary-title">
          {SUMMARY_LABEL}
        </h2>
        <span className="text-xs text-text-muted">asked for, not automatic</span>
      </div>

      {pending ? (
        <div className="flex flex-col gap-2">
          <span className="sr-only">Asking for a summary</span>
          <div className="skeleton h-4 w-[94%]" aria-hidden="true" />
          <div className="skeleton h-4 w-[88%]" aria-hidden="true" />
          <div className="skeleton h-4 w-[62%]" aria-hidden="true" />
        </div>
      ) : null}

      {pending || refusal !== null ? null : (
        <>
          {answer === null ? (
            <Note>
              {neverAsked
                ? "No summary has been asked for yet. Ask for one and it is made from the figures this page already draws, for your own accounts alone."
                : "No summary is being shown. Ask for one and it is made from the figures on this page."}
            </Note>
          ) : null}

          {answer !== null && answer.outcome === "DISCARDED" ? (
            <Banner title="This summary was discarded" tone="alert">
              {`${answer.reason ?? "It named an amount that is not in the figures it was given."} `}
              The whole answer was thrown away rather than part of it shown as though it were true, and
              the rule-based insights are what is shown, exactly as they are.
            </Banner>
          ) : null}

          {answer !== null && answer.outcome === "SUCCEEDED" && answer.text !== null ? (
            <>
              <p className="m-0 text-sm leading-relaxed">{answer.text}</p>
              <p className="mt-3 mb-0 text-xs text-text-muted">{madeByWords(answer, zone)}</p>
            </>
          ) : null}

          <div className="mt-3 flex flex-wrap items-center gap-3">
            {theButton}
            {answer !== null && answer.outcome === "DISCARDED" ? (
              <span className="text-xs text-text-muted">
                {`made by ${answer.model} at ${moment(answer.made_at, zone)}`}
              </span>
            ) : null}
          </div>
        </>
      )}

      {refusal === null ? null : (
        <>
          <Banner title={theFailure(refusal).title} tone="alert">
            {theFailure(refusal).body}
          </Banner>
          {theFailure(refusal).askAgain ? (
            <div className="mt-3">
              <Button variant="quiet" disabled={ask.isPending} onClick={() => ask.mutate()}>
                Ask again
              </Button>
            </div>
          ) : null}
        </>
      )}
    </section>
  );
}
