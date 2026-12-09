/**
 * The guide's own page, at `/getting-started` (`GST-R10`, `GST-R12`).
 *
 * All nine steps in the order of `GST-R01`, each with its sentence, its figure where it has one, its
 * own state and the way to the screen it is done on — and, once every step that can be done is done,
 * the words that say so. The page is reached from the member's own menu at the header's end and from
 * the Dashboard's card, and it is not one of the six money destinations: it is a place a household
 * goes while it is still setting up, not a kind of transaction.
 *
 * **Opening it is what brings a hidden guide back** (`GST-R12`), which is why it shows it again as it
 * mounts: the card on the Dashboard comes back with it.
 *
 * **A Viewer is shown nothing** (`GST-R07`): every step is a change they cannot make, so a guide whose
 * every step would be refused is worse than no guide — the page says so in one line rather than
 * drawing nine steps nobody may act on.
 */
import { useEffect, type JSX } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";

import {
  ASK_THE_OWNER,
  OWNER_ONLY,
  STATE_WORDS,
  type Step,
} from "./GuideSteps";
import { GuideCard } from "./GuideCard";
import { hideGuide, showGuide } from "./hiding";
import { useGuide } from "./useGuide";

/** One step: its number, its title, its state, its sentence, and the way to it (`GST-R10`). */
function OneStep({
  step,
  onTryAgain,
}: {
  step: Step;
  onTryAgain: () => void;
}): JSX.Element {
  const state = step.theirsNotMine ? OWNER_ONLY : STATE_WORDS[step.state];
  return (
    <li
      aria-label={`${String(step.number)}. ${step.title}`}
      className="flex flex-col gap-2 border-b border-line py-4 last:border-b-0"
    >
      <div className="flex flex-wrap items-baseline gap-3">
        <span className="text-sm text-text-muted">{String(step.number)}</span>
        <span className="font-semibold">{step.title}</span>
        <span className="ml-auto rounded-full border border-line-strong px-2 py-0.5 text-xs text-text-muted">
          {state}
        </span>
      </div>

      <p className="m-0 text-sm text-text-muted">{step.sentence}</p>

      {step.theirsNotMine ? (
        <p className="m-0 text-sm text-text-muted">{ASK_THE_OWNER}</p>
      ) : step.state === "UNCHECKED" ? (
        // `GST-R05`: a read that failed is worth another ask, and this is the one control that helps.
        <button
          type="button"
          onClick={onTryAgain}
          className="self-start rounded-md border border-line-strong px-3 py-1 text-sm text-text"
        >
          Try again
        </button>
      ) : step.state === "CHECKING" ? null : (
        <Link className="self-start text-sm text-accent-text" to={step.path}>
          {step.go}
        </Link>
      )}
    </li>
  );
}

export function GettingStartedScreen(): JSX.Element {
  const guide = useGuide();
  const client = useQueryClient();

  // `GST-R12`: opening the page is how a member brings the guide back.
  useEffect(() => {
    showGuide();
  }, []);

  if (!guide.maySee) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Getting started</h1>
        <p className="m-0 text-sm text-text-muted">
          Viewers don&apos;t see the guide. Every step is a change, and a Viewer can&apos;t make
          changes.
        </p>
      </div>
    );
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="m-0 text-2xl font-semibold">Getting started</h1>
          <p className="mt-1 text-sm text-text-muted">
            Get Spendle set up. Steps tick off on their own as you go.
          </p>
        </div>
        <button
          type="button"
          onClick={hideGuide}
          className="rounded-md border border-line-strong px-4 py-2 text-sm text-text"
        >
          Hide guide
        </button>
      </div>

      <GuideCard guide={guide} />

      {guide.allDone ? (
        <div className="flex flex-col gap-3 rounded-lg border border-line-strong bg-surface p-4">
          <span className="text-lg font-semibold">You&apos;re all set</span>
          <p className="m-0 text-sm text-text-muted">
            Your Dashboard, Forecast and Insights are ready.
          </p>
          <Link
            className="self-start rounded-md border border-primary-strong bg-primary-strong px-3 py-1.5 text-sm font-semibold text-on-primary"
            to="/"
          >
            Go to Dashboard
          </Link>
        </div>
      ) : null}

      <ol className="m-0 list-none rounded-lg border border-line-strong bg-surface p-4">
        {guide.steps.map((step) => (
          <OneStep
            key={step.number}
            step={step}
            // `GST-R05`: **Try again** asks every question again, which is the same act a screen's
            // own retry is — the reads are the application's, so they are read again the same way.
            onTryAgain={() => {
              void client.invalidateQueries();
            }}
          />
        ))}
      </ol>
    </div>
  );
}
