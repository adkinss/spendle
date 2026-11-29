/**
 * The few pieces every identity screen is drawn from, so one screen does not style a banner
 * differently from its neighbour.
 *
 * Each piece is the approved mock's markup with its tokens turned into Tailwind utilities
 * (`docs/mocks/phase-01-identity/`, `docs/mocks/phase-00-foundation/sheet.css`). Nothing here is
 * specific to a screen: a panel is a panel, and a field marks its mistake in words as well as in
 * colour, because a state is never carried by colour alone (`SPD-R34`).
 */
import type { JSX, ReactNode } from "react";

export function Panel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}): JSX.Element {
  return (
    <div className={`rounded-lg border border-line bg-surface p-6 ${className}`}>{children}</div>
  );
}

export function PanelTitle({ children }: { children: ReactNode }): JSX.Element {
  return <h2 className="m-0 text-lg font-semibold">{children}</h2>;
}

/** The words above a form's own card, which is the page's name. */
export function AuthTitle({ children }: { children: ReactNode }): JSX.Element {
  return <h1 className="mt-0 mb-2 text-2xl font-semibold">{children}</h1>;
}

export function Note({ children }: { children: ReactNode }): JSX.Element {
  return <p className="text-sm text-text-muted">{children}</p>;
}

export function Caption({ children }: { children: ReactNode }): JSX.Element {
  return <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">{children}</p>;
}

export function Pill({ children }: { children: ReactNode }): JSX.Element {
  return (
    <span className="inline-block rounded-full border border-line-strong px-2 py-0.5 text-xs text-text-muted">
      {children}
    </span>
  );
}

/**
 * A refusal or a state, said twice over: a glyph and a colour, and the words that say which one it
 * is (`SPD-R34`). `tone` picks the colour; the title carries the meaning on its own.
 */
export function Banner({
  title,
  children,
  tone = "neutral",
}: {
  title: string;
  children?: ReactNode;
  tone?: "neutral" | "alert";
}): JSX.Element {
  const skin =
    tone === "alert"
      ? "border-alert bg-alert-soft text-alert"
      : "border-line-strong bg-surface-high text-text";
  return (
    <div role="status" className={`rounded-md border p-4 ${skin}`}>
      <p className="m-0 font-semibold">{title}</p>
      {children === undefined ? null : <p className="mt-1 mb-0 text-sm text-text-muted">{children}</p>}
    </div>
  );
}

export function Button({
  children,
  type = "button",
  variant = "primary",
  onClick,
  disabled = false,
}: {
  children: ReactNode;
  type?: "button" | "submit";
  variant?: "primary" | "quiet";
  onClick?: () => void;
  disabled?: boolean;
}): JSX.Element {
  const skin =
    variant === "primary"
      ? "border-primary-strong bg-primary-strong text-on-primary"
      : "border-line-strong bg-transparent text-text";
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`rounded-md border px-4 py-2 text-sm font-semibold disabled:opacity-60 ${skin}`}
    >
      {children}
    </button>
  );
}

/**
 * One labelled control. A mistake is shown under the field, in the API's own words, with the field
 * marked and a glyph beside it: on a form the cause is a value, and `IDN-S05` to `S07` require the
 * form to say so.
 */
export function Field({
  label,
  htmlFor,
  hint,
  error,
  children,
}: {
  label: string;
  htmlFor: string;
  hint?: string;
  error?: string | null;
  children: ReactNode;
}): JSX.Element {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-sm font-semibold" htmlFor={htmlFor}>
        {label}
      </label>
      {children}
      {hint === undefined ? null : <span className="text-xs text-text-muted">{hint}</span>}
      {error === null || error === undefined ? null : (
        <p className="m-0 flex items-start gap-1 text-sm text-alert">
          <span aria-hidden="true">⚠</span>
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}

/** The skin a text input wears, valid or refused. */
export function inputClass(invalid = false): string {
  return `rounded-md border bg-surface-high px-3 py-2 text-base text-text ${
    invalid ? "border-alert" : "border-line-strong"
  }`;
}
