/** The rail's glyphs, the same six drawings the approved mock uses, so nothing here is new art. */
import type { JSX, ReactNode } from "react";

function Glyph({ size, children }: { size: number; children: ReactNode }): JSX.Element {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

export function DashboardGlyph({ size = 22 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <rect x="3.5" y="3.5" width="7" height="7" rx="1.5" />
      <rect x="13.5" y="3.5" width="7" height="7" rx="1.5" />
      <rect x="3.5" y="13.5" width="7" height="7" rx="1.5" />
      <rect x="13.5" y="13.5" width="7" height="7" rx="1.5" />
    </Glyph>
  );
}

export function TransactionsGlyph({ size = 22 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M4 8h13l-3-3M20 16H7l3 3" />
    </Glyph>
  );
}

export function BillsGlyph({ size = 22 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M6 3h8l4 4v14H6z" />
      <path d="M9 12h6M9 16h4" />
    </Glyph>
  );
}

export function ForecastGlyph({ size = 22 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M3 17l5-5 4 3 7-8" />
      <path d="M16 7h4v4" />
    </Glyph>
  );
}

export function InsightsGlyph({ size = 22 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M5 20V10M12 20V5M19 20v-7" />
    </Glyph>
  );
}

export function SettingsGlyph({ size = 22 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M4 7h16M4 17h16" />
      <circle cx="9" cy="7" r="2.5" />
      <circle cx="15" cy="17" r="2.5" />
    </Glyph>
  );
}

export function SunGlyph({ size = 16 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19" />
    </Glyph>
  );
}

export function MoonGlyph({ size = 16 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z" />
    </Glyph>
  );
}

export function WarningGlyph({ size = 20 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M12 3l9 16H3z" />
      <path d="M12 9v5M12 17.5v.5" />
    </Glyph>
  );
}
