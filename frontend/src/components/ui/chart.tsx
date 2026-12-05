/**
 * The pieces both charts are drawn from: the scale, the axis, the legend and the hatch.
 *
 * `docs/mocks/phase-08-dashboard/README.md` puts it plainly: what phase 6 drew for the forecast's
 * chart and phase 8 draws for the dashboard's "is one component under `frontend/src/components/ui/`"
 * in the application, repeated only inside a mock folder, because a mock folder is read and rendered
 * on its own. So the four things two charts would otherwise each write live here — a round top for
 * the axis, since `DSH-R17` and `FCT-R17` both make a chart state its unit and its range; the axis
 * column itself; the legend, which is where `SPD-R22` and `DSH-R18` make every series be named; and
 * the hatch a projected amount is drawn with, so a projection is told apart by shape as well as by
 * colour (`SPD-R34`).
 *
 * Nothing here knows what a chart is about: the labels are the caller's words, which is why the axis
 * takes a `label` rather than reaching for a money renderer of its own.
 */
import type { CSSProperties, JSX, ReactNode } from "react";

/** The hatch a projected amount is drawn with — the shape that tells it apart from a solid series. */
export const HATCH: CSSProperties = {
  backgroundColor: "var(--color-surface-high)",
  backgroundImage:
    "repeating-linear-gradient(45deg, var(--color-chart-1) 0, var(--color-chart-1) 3px, transparent 3px, transparent 8px)",
};

/** A round number at or above an amount, so an axis reads in round figures. */
export function niceTop(amount: number): number {
  if (amount <= 0) {
    return 1;
  }
  const magnitude = 10 ** Math.floor(Math.log10(amount));
  for (const step of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) {
    const candidate = step * magnitude;
    if (candidate >= amount) {
      return candidate;
    }
  }
  return 10 * magnitude;
}

/** One part's height as a share of the bar it sits in, so a stack always comes to the whole. */
export function shareOf(part: number, whole: number): string {
  return `${String((part / whole) * 100)}%`;
}

/** The axis beside a plot: five labels from the top of the scale down to nought. */
export function AxisColumn({
  top,
  height,
  label,
  className = "",
}: {
  top: number;
  height: string;
  label: (value: number) => string;
  className?: string;
}): JSX.Element {
  return (
    <div
      className={`money flex w-16 flex-col justify-between text-right text-xs text-text-muted ${className}`}
      style={{ height }}
      aria-hidden="true"
    >
      {[top, (top * 3) / 4, top / 2, top / 4, 0].map((line) => (
        <span key={line}>{label(line)}</span>
      ))}
    </div>
  );
}

/**
 * The legend under a plot, where every series is named.
 *
 * `note` is where a chart that states its unit and its range a second time puts them (`DSH-R17`); a
 * chart whose own head already says them passes nothing.
 */
export function Legend({ children, note }: { children: ReactNode; note?: string }): JSX.Element {
  return (
    <div className="flex flex-wrap items-center gap-6 border-t border-line pt-4 text-sm">
      {children}
      {note === undefined ? null : <span className="text-xs text-text-muted">{note}</span>}
    </div>
  );
}

/** One named series of a legend, with the shape and colour it is drawn in beside its name. */
export function LegendItem({
  swatch,
  children,
}: {
  swatch: JSX.Element;
  children: ReactNode;
}): JSX.Element {
  return (
    <span className="inline-flex items-center gap-2">
      {swatch}
      {children}
    </span>
  );
}

/** A series' own swatch: solid and coloured, or hatched where the series is a projection. */
export function LegendSwatch({
  className,
  hatched = false,
}: {
  className: string;
  hatched?: boolean;
}): JSX.Element {
  return (
    <span
      className={`h-3 w-4 rounded-sm border ${className}`}
      style={hatched ? HATCH : undefined}
      aria-hidden="true"
    />
  );
}
