/**
 * The few pieces every identity screen is drawn from, so one screen does not style a banner
 * differently from its neighbour.
 *
 * Each piece is the approved mock's markup with its tokens turned into Tailwind utilities
 * (`docs/mocks/phase-01-identity/`, `docs/mocks/phase-00-foundation/sheet.css`). Nothing here is
 * specific to a screen: a panel is a panel, and a field marks its mistake in words as well as in
 * colour, because a state is never carried by colour alone (`SPD-R34`).
 */
import { Fragment, type JSX, type ReactNode } from "react";
import { Link, NavLink } from "react-router";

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
  variant?: "primary" | "quiet" | "danger";
  onClick?: () => void;
  disabled?: boolean;
}): JSX.Element {
  // `danger` is the mock's own `.button--danger`: the act is named and drawn in the alert colour rather
  // than filled like the primary one, because it is not the primary action of anything.
  const skin =
    variant === "primary"
      ? "border-primary-strong bg-primary-strong text-on-primary"
      : variant === "danger"
        ? "border-alert text-alert"
        : "border-line-strong bg-transparent text-text";
  // The line is the sheet's own 1.5rem rather than `text-sm`'s own 1.25rem, so a button is exactly as
  // tall as an `inputClass()` control — 42px — and the two stand level wherever a form draws them on
  // one line, which is what every sheet draws and what the member asked for on 2026-12-09.
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`rounded-md border px-4 py-2 text-sm leading-6 font-semibold disabled:opacity-60 ${skin}`}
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

/**
 * The line a control stands on, for the things that are not boxes.
 *
 * An `inputClass()` control is 42px — 1.5rem of line, 0.5rem of padding either side and a 1px border
 * — and a swatch, a row of swatches or a pair of buttons beside it stands in a band this tall, so
 * everything in the row shares one line whether or not it is a box. It is the input's own height
 * rather than a second number a screen invents, and the screens that lay a form out from its top
 * carry it (`PLAN.md`, the member's request of 2026-12-09). A shorter band would put its own control a
 * few pixels off the line, which is what a bottom-aligned row used to do.
 */
export const controlBand = "min-h-[2.625rem]";

/*
 * The pieces the money screens add to the identity ones, in the same place and for the same reason:
 * a panel is a panel, and a total is not styled twice. Three of them are `<section>` elements rather
 * than `<div>`s, because that is what the approved mocks use for a panel and what a screen's own test
 * reads a panel by.
 */

/** A panel of the money area: the same card, as the region it is (`docs/mocks/phase-02-accounts/`). */
export function Section({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}): JSX.Element {
  return (
    <section className={`rounded-lg border border-line bg-surface p-6 ${className}`}>{children}</section>
  );
}

/** An amount is drawn by the screens' own `money` (`spendle`'s `SPD-R08`); a panel is not. */

/**
 * One item of a sub-navigation.
 *
 * `count` is a figure drawn beside the label rather than a badge dot: `CAT-R26` asks the review
 * queue to show how many transactions await review, and `SPD-R34` forbids carrying anything by colour
 * alone, so the number is text a reader can see and a screener can read out.
 *
 * `note` is what stands where a figure would when there is no figure to draw, and `failure` is the
 * refusal named beside the item when the read behind the figure failed. Both are the Accounts area's
 * (`NAV-R11`, `SPD-R25`): an item whose count has not been read says so rather than showing a nought,
 * and a read that failed is named where the figure would be read rather than swallowed.
 */
export type NavSection = {
  path: string;
  label: string;
  exact?: boolean;
  count?: number;
  note?: string;
  failure?: string;
};

/** The sub-navigation an area with more than one screen carries (`SettingsLayout`, and the two areas). */
export function SectionNav({
  label,
  sections,
}: {
  label: string;
  sections: readonly NavSection[];
}): JSX.Element {
  return (
    <nav aria-label={label} className="flex flex-wrap items-center gap-1">
      {sections.map((section) => (
        <Fragment key={section.path}>
          <NavLink
            to={section.path}
            end={section.exact === true}
            className={({ isActive }) =>
              `flex items-center gap-2 rounded-md px-3 py-2 text-sm ${
                isActive ? "bg-surface-high text-accent-text" : "text-text-muted hover:text-text"
              }`
            }
          >
            {section.label}
            {section.count === undefined ? (
              section.note === undefined ? null : (
                <span className="text-xs text-text-muted">{section.note}</span>
              )
            ) : (
              <span className="money rounded-full border border-line-strong px-2 py-0.5 text-xs">
                {section.count}
              </span>
            )}
          </NavLink>
          {section.failure === undefined ? null : (
            <span role="status" className="text-xs text-alert">
              {section.failure}
            </span>
          )}
        </Fragment>
      ))}
    </nav>
  );
}

/** One figure with the words that say what it is, which is how every total here is drawn. */
export function TotalsItem({
  label,
  value,
  tone = "neutral",
}: {
  label: string;
  value: string;
  tone?: "neutral" | "positive" | "alert";
}): JSX.Element {
  const skin = tone === "positive" ? "text-positive" : tone === "alert" ? "text-alert" : "";
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">{label}</span>
      <span className={`money text-xl font-semibold ${skin}`}>{value}</span>
    </div>
  );
}

/** A row of figures, which the list's month and the report's counts both use.
 *
 * `equal` shares the width between the children: each is as wide as the others, and the row holds as
 * many as fit, wrapping only when a child would fall under its minimum. It is what `ACC-R41`'s five
 * counts are drawn with, so they sit on one line wherever there is room for a tile apiece rather than
 * the fifth dropping to a row of its own. Without it the row is the fixed four-across the other screens
 * keep.
 */
export function Totals({
  children,
  equal = false,
}: {
  children: ReactNode;
  equal?: boolean;
}): JSX.Element {
  return equal ? (
    <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(9rem,1fr))]">
      {children}
    </div>
  ) : (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-4">{children}</div>
  );
}

/** One count of a report, as the mocks draw them. */
export function Tile({ label, value }: { label: string; value: string }): JSX.Element {
  return (
    <div className="rounded-lg border border-line bg-surface-high p-4">
      <div className="text-xs font-semibold uppercase tracking-wide text-text-muted">{label}</div>
      <div className="money mt-1 text-2xl font-semibold">{value}</div>
    </div>
  );
}

/**
 * Where a page sits in a list, and the controls that move it.
 *
 * The words name both the page and the count over every page, because `ACC-R36` makes the count the
 * whole list's and a member reading "8 rows" would otherwise think the list held eight.
 *
 * Three things are the caller's, because two lists are not the same list. `edges` adds First and Last
 * at the ends of the walk, which the suggestions table and the transaction list offer (`ACC-R57`) and
 * the audit trail does not. `perPage` with `sizes` and `onSize` puts the page sizes at the pager's
 * left, which only a list whose own read takes a size can offer (`ACC-R57`). And `label` names this
 * pager, because a screen holding two of them — the transactions and the suggestions — has two sets of
 * buttons called Next, and a reader of the accessibility tree is owed the difference.
 */
export function Pager({
  number,
  pages,
  rows,
  totalCount,
  onPage,
  label,
  edges = false,
  perPage,
  sizes,
  onSize,
}: {
  number: number;
  pages: number;
  rows: number;
  totalCount: number;
  onPage: (page: number) => void;
  label?: string;
  edges?: boolean;
  perPage?: number;
  sizes?: readonly number[];
  onSize?: (perPage: number) => void;
}): JSX.Element {
  const last = Math.max(pages, 1);
  const sizePicker = perPage !== undefined && sizes !== undefined && onSize !== undefined;
  const walk = (
    <>
      {edges ? (
        <Button variant="quiet" onClick={() => onPage(1)} disabled={number <= 1}>
          First
        </Button>
      ) : null}
      <Button variant="quiet" onClick={() => onPage(number - 1)} disabled={number <= 1}>
        Previous
      </Button>
      <Button variant="quiet" onClick={() => onPage(number + 1)} disabled={number >= last}>
        Next
      </Button>
      {edges ? (
        <Button variant="quiet" onClick={() => onPage(last)} disabled={number >= last}>
          Last
        </Button>
      ) : null}
    </>
  );
  return (
    <div
      className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm"
      role={label === undefined ? undefined : "group"}
      aria-label={label}
    >
      {sizePicker ? (
        // A label around the select rather than beside it: a screen can hold two of these pickers —
        // the transaction list's and the suggestions' — and an `id` would be the same one twice.
        <label className="flex items-center gap-2 text-text-muted">
          Rows per page
          <select
            className={`${inputClass()} w-auto px-2 py-0.5 text-xs`}
            value={String(perPage)}
            onChange={(event) => onSize(Number(event.target.value))}
          >
            {sizes.map((size) => (
              <option key={size} value={size}>
                {size}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <span className="flex-1 text-center text-text-muted">{`Page ${number} of ${last} · ${rows} rows of ${totalCount}`}</span>
      <span className="flex flex-wrap gap-2">{walk}</span>
    </div>
  );
}

/**
 * A control drawn as an icon alone, and the words that name it.
 *
 * `SPD-R37`: the drawing is a shorthand for a reader's eye, and the words are what names the control —
 * as its accessible name, which is what a screen reader reads and what a test finds it by, and as its
 * `title`, which is what a mouse reads on hover. The two are the same string, handed in once, so a
 * renamed act cannot end up carrying a stale tooltip.
 *
 * The box is kept — the same skin a word button wears, only square — because a bare glyph at a phone
 * width is a target smaller than a finger. `IconLink` is the same control when the act is a navigation
 * rather than a press, which is what the row's *Edit* and *Split* are.
 *
 * `unavailable` is the act a row cannot do **now**: it is drawn, so a table's columns line up, it keeps
 * the words that say why as its name and its tooltip, and it is marked `aria-disabled` rather than
 * `disabled`. A disabled control leaves the tab order, so a reader without a mouse could never reach
 * the sentence that explains it; a press on this one does nothing, which is what the drawing asks for
 * (`docs/mocks/phase-21-connections/change.css`, `.icon-button[aria-disabled="true"]`).
 */
export type IconSkin = "quiet" | "primary" | "danger";

export function iconClass(skin: IconSkin = "quiet"): string {
  const boundary = skin === "primary" ? "border-primary-strong" : "border-line-strong";
  const fill = skin === "primary" ? "bg-primary-strong text-on-primary" : "bg-transparent text-text";
  const hover = skin === "primary" ? "" : skin === "danger" ? "hover:border-alert hover:text-alert" : "hover:bg-surface-high";
  return `inline-flex h-9 w-9 items-center justify-center rounded-md border ${boundary} ${fill} ${hover}`;
}

export function IconButton({
  label,
  skin = "quiet",
  onClick,
  disabled = false,
  unavailable = false,
  children,
}: {
  label: string;
  skin?: IconSkin;
  onClick?: () => void;
  disabled?: boolean;
  /** The act cannot be done now, and the words above say why. */
  unavailable?: boolean;
  children: ReactNode;
}): JSX.Element {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-disabled={unavailable ? true : undefined}
      onClick={unavailable ? undefined : onClick}
      disabled={disabled}
      className={`${iconClass(skin)}${unavailable ? " opacity-45" : ""} disabled:opacity-60`}
    >
      {children}
    </button>
  );
}

export function IconLink({
  label,
  to,
  skin = "quiet",
  children,
}: {
  label: string;
  to: string;
  skin?: IconSkin;
  children: ReactNode;
}): JSX.Element {
  return (
    <Link title={label} aria-label={label} to={to} className={iconClass(skin)}>
      {children}
    </Link>
  );
}

/** What a screen shows when it has nothing to show, with the way out of the state beside it. */
export function Placeholder({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}): JSX.Element {
  return (
    <div className="rounded-lg border border-dashed border-line-strong p-8 text-center">
      <p className="mt-0 mb-1 font-semibold text-text">{title}</p>
      {children === undefined ? null : (
        <div className="m-0 text-sm text-text-muted">{children}</div>
      )}
    </div>
  );
}
