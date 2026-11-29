import { useId, type JSX } from "react";

/**
 * The Spendle mark, the same drawing as `docs/mocks/phase-00-foundation/logo.svg` and approved there.
 *
 * Two ribbon arms of one stroke, each a 250-degree arc of a circle of radius 20 whose round ends
 * overlap in the middle into one continuous ribbon, plus the small "eye" the supplied logo carries.
 * The gradient and the eye read the tokens, so the mark is right in both themes without a second
 * file. `title` is what a screen reader announces; leave it out where the wordmark stands beside the
 * mark, so the brand is announced once.
 */
type LogoProps = {
  size?: number;
  title?: string;
};

export function Logo({ size = 28, title }: LogoProps): JSX.Element {
  // Two marks on one page must not share a gradient id, or the second would borrow the first's paint.
  const gradientId = `spendle-mark-${useId()}`;
  return (
    <svg
      viewBox="0 0 96 96"
      width={size}
      height={size}
      role={title === undefined ? undefined : "img"}
      aria-hidden={title === undefined ? true : undefined}
      aria-label={title}
    >
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--color-logo-from, #34d399)" />
          <stop offset="1" stopColor="var(--color-logo-to, #06b6d4)" />
        </linearGradient>
      </defs>
      <g fill="none" stroke={`url(#${gradientId})`} strokeWidth="19" strokeLinecap="round">
        <path d="M66.8 23.2 A20 20 0 1 0 48 50" />
        <path d="M48 46 A20 20 0 1 1 28.3 69.5" />
      </g>
      <circle cx="48" cy="30" r="6" fill="var(--color-logo-to, #06b6d4)" />
    </svg>
  );
}
