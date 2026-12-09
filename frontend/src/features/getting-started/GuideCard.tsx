/**
 * The guide's card: the progress, and the first step that is not done (`GST-R09`).
 *
 * It is drawn twice from one component, which is the specification's own decision: on the Dashboard
 * above the month's figures, where the words **See all steps** lead to the page, and at the head of
 * the page itself. Two drawings of one thing are one component, so the figure, the bar and the step
 * that is next can never say two different things.
 *
 * **What it says**: the progress as a figure and as words (`3 of 8 done`, or **Checking…** while the
 * reads are still on their way), a bar of the same figure, then the first step that is not done with
 * its own sentence and the control that opens it. When a read could not be checked it says so rather
 * than counting it (`GST-R05`), and when every step that can be done is done the next step's line is
 * simply absent — on the Dashboard the card is not drawn at all in that state (`GST-R09`).
 *
 * **Hiding is offered here and on the page** (`GST-R12`): the card takes the press where it is drawn
 * on the Dashboard, and the page draws its own.
 */
import type { JSX } from "react";
import { Link } from "react-router";

import { progressWords, uncheckedWords } from "./GuideSteps";
import { GETTING_STARTED_PATH } from "./routes";
import type { Guide } from "./useGuide";

/** How full the bar is, which is the same figure the words say (`GST-R09`). */
function theFill(guide: Guide): string {
  return guide.total === 0 ? "0%" : `${String(Math.round((guide.done / guide.total) * 100))}%`;
}

export function GuideCard({
  guide,
  seeAllSteps = false,
  onHide = null,
}: {
  guide: Guide;
  seeAllSteps?: boolean;
  onHide?: (() => void) | null;
}): JSX.Element {
  const unchecked = uncheckedWords(guide);
  return (
    <div
      role="region"
      aria-label="Getting started"
      className="flex flex-col gap-3 rounded-lg border border-line-strong bg-surface p-4"
    >
      <div className="flex flex-wrap items-baseline gap-3">
        <span className="text-lg font-semibold">{progressWords(guide)}</span>
        {seeAllSteps ? (
          <Link className="text-sm text-accent-text" to={GETTING_STARTED_PATH}>
            See all steps
          </Link>
        ) : null}
        {onHide === null ? null : (
          <button
            type="button"
            onClick={onHide}
            className="ml-auto rounded-md border border-line-strong px-3 py-1 text-sm text-text"
          >
            Hide guide
          </button>
        )}
      </div>

      {/* A shape as well as a colour, and the figure beside it says the same thing (`SPD-R34`). */}
      <div
        className="h-2 w-full overflow-hidden rounded-full bg-surface-high"
        role="progressbar"
        aria-valuenow={guide.done}
        aria-valuemin={0}
        aria-valuemax={guide.total}
        aria-label="Steps done"
      >
        <div className="h-full rounded-full bg-primary-strong" style={{ width: theFill(guide) }} />
      </div>

      {unchecked === null ? null : <p className="m-0 text-sm text-text-muted">{unchecked}</p>}

      {guide.next === null ? null : (
        <>
          <p className="m-0 text-sm">
            {`Next: ${guide.next.sentence}`}
          </p>
          {/* `GST-R08`: a step the member reading cannot do offers no control, so the card offers
              none either — it says whose step it is instead. */}
          {guide.next.theirsNotMine ? null : (
            <Link
              className="self-start rounded-md border border-primary-strong bg-primary-strong px-3 py-1.5 text-sm font-semibold text-on-primary"
              to={guide.next.path}
            >
              {guide.next.go}
            </Link>
          )}
        </>
      )}
    </div>
  );
}
