/** The destinations' glyphs, the same six drawings the approved mock uses, so nothing here is new art. */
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

/*
 * The disclosure caret the member's menu opens with (`docs/mocks/phase-11-shell-header/`). It is the
 * one new standard mark this change adds, drawn in the same 24-unit stroke as the sun and the moon
 * beside it, so it is a shared glyph rather than new art direction.
 */
export function CaretGlyph({ size = 16 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M6 9l6 6 6-6" />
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

/*
 * `GST-R14`: the bulb that heads a guide's one-line hint, so the hint is read as a *tip* and not only
 * as an amber box (`SPD-R34` — the meaning is carried by a shape as well as by a colour). Drawn in the
 * same 24-unit stroke as the glyphs beside it, and the mock draws the same path
 * (`docs/mocks/phase-14-getting-started/hints.html`).
 */
export function BulbGlyph({ size = 16 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M9 18h6" />
      <path d="M10 21h4" />
      <path d="M12 3a6.5 6.5 0 0 0-3.5 12v1.5h7V15A6.5 6.5 0 0 0 12 3z" />
    </Glyph>
  );
}

/*
 * `SPD-R37`: the acts a screen draws as icons. The rail's six above are destinations; these eleven are
 * the controls of a table's row and of the review queue, and each is drawn at 18 — the size a control
 * inside a cell holds — in the same 24-unit stroke the rail uses, so nothing here is new art direction
 * and the mocks draw the same paths (`docs/mocks/phase-02-accounts/transactions.html`,
 * `docs/mocks/phase-04-categories/review.html`).
 *
 * They are glyphs and nothing more: the words that name each one live beside the control that wears it
 * (`IconButton`/`IconLink` in `components/ui/primitives`), because a glyph that decided its own name
 * would be the second place an act is named.
 */

export function PencilGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M4 20h3.5L18 9.5 14.5 6 4 16.5z" />
      <path d="M13 7.5l3.5 3.5" />
    </Glyph>
  );
}

export function SplitGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <circle cx="12" cy="12" r="7.5" />
      <path d="M12 4.5v15" />
    </Glyph>
  );
}

export function NoteGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M6 3h8l4 4v14H6z" />
      <path d="M13.5 3v4.5H18" />
      <path d="M9.5 13h5M9.5 16.5h3.5" />
    </Glyph>
  );
}

export function IncludeGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M2.5 12s3.5-5.5 9.5-5.5S21.5 12 21.5 12s-3.5 5.5-9.5 5.5S2.5 12 2.5 12z" />
      <circle cx="12" cy="12" r="3" />
    </Glyph>
  );
}

export function TrashGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M4 7h16" />
      <path d="M9 7V4.5h6V7" />
      <path d="M6.5 7l1 13h9l1-13" />
      <path d="M10 11v5M14 11v5" />
    </Glyph>
  );
}

export function OpenPairGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M13 5h6v6" />
      <path d="M19 5l-9 9" />
      <path d="M11 5H6a1 1 0 0 0-1 1v12a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-5" />
    </Glyph>
  );
}

export function LinkGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M9.5 14.5l5-5" />
      <path d="M8 11.5 6 13.5a3.5 3.5 0 0 0 5 5l2-2" />
      <path d="M16 12.5l2-2a3.5 3.5 0 0 0-5-5l-2 2" />
    </Glyph>
  );
}

export function UnlinkGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M13.5 10.5l2-2a3.5 3.5 0 0 0-5-5l-2 2" />
      <path d="M10.5 13.5l-2 2a3.5 3.5 0 0 0 5 5l2-2" />
    </Glyph>
  );
}

/**
 * The wallet, as phase 21 drew it for PayPal and as `docs/mocks/phase-22-paid-through/` draws it in
 * front of a wallet's account name (`ACC-R02`, decision 2 of that folder's README).
 */
export function WalletGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M4 7.5h14.5a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18V6a1.5 1.5 0 0 1 1.5-1.5H16" />
      <path d="M16 13.5h1.5" />
    </Glyph>
  );
}

export function DismissGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M6 6l12 12M18 6L6 18" />
    </Glyph>
  );
}

export function TickGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M5 13l4 4L19 7" />
    </Glyph>
  );
}

export function WandGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M4 20L15 9" />
      <path d="M17 4l.9 2.1L20 7l-2.1.9L17 10l-.9-2.1L14 7l2.1-.9z" />
    </Glyph>
  );
}

/*
 * `INS-R33`: the two acts on an insight's card. The magnifier is *Review*, which opens the finding's
 * own page; the clock is *Snooze for 30 days*, the window the list's one-press snooze takes. They are
 * drawn in the same 24-unit stroke as the eleven above, and the mock folder draws the same paths
 * (`docs/mocks/phase-07-insights/insights.html`).
 */

export function MagnifierGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="M15.6 15.6L20 20" />
    </Glyph>
  );
}

export function ClockGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7v5.5l3.5 2" />
    </Glyph>
  );
}

/*
 * The three glyphs the settings tables' acts wear, drawn in the same 24-unit stroke as the fourteen
 * above and with the same paths the approved drawing uses
 * (`docs/mocks/phase-20-confirmations-and-icon-acts/categories.html`, `.../rules.html`, symbols
 * `glyph-recolor`, `glyph-pause` and `glyph-resume`).
 *
 * *Recolor* is the paint drop a category's own colour is changed with; *Pause* and *Resume* are one
 * control wearing two drawings, because a rule is paused and resumed by the same press (`CAT-R19`), and
 * the play triangle is what the drawing gives the resuming state. The pencil and the trashcan the other
 * acts wear are the two `SPD-R37` already drew for the transaction list and the queue, so nothing here
 * is a second drawing of the same act.
 */

export function RecolorGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M12 3.5c0 0 5.5 6.4 5.5 9.9a5.5 5.5 0 0 1-11 0C6.5 9.9 12 3.5 12 3.5z" />
      <path d="M9.6 13.4a2.6 2.6 0 0 0 2.4 2.6" />
    </Glyph>
  );
}

export function PauseGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M9.5 5.5v13M14.5 5.5v13" />
    </Glyph>
  );
}

export function PlayGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M8.5 5.5l9.5 6.5-9.5 6.5z" />
    </Glyph>
  );
}

/*
 * The three glyphs this change adds, drawn in the same 24-unit stroke as the ones above and with the
 * same paths the approved drawing uses (`docs/mocks/phase-21-connections/connections.html`, symbols
 * `glyph-view`, `glyph-sync` and `glyph-bank`).
 *
 * *View* is the eye a connection is read through; *Sync* is the pair of arrows a sync is started with;
 * and *Bank* is the mark a service wears, on its tile and in a row's Service column. The mark names
 * nothing on its own, which is why the service's own words stand beside it everywhere it is drawn
 * (`SYN-R54`, `SYN-R55`); the pencil *Edit* wears is the one `SPD-R37` already drew.
 */

export function EyeGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M2.5 12s3.5-5.5 9.5-5.5S21.5 12 21.5 12s-3.5 5.5-9.5 5.5S2.5 12 2.5 12z" />
      <circle cx="12" cy="12" r="3" />
    </Glyph>
  );
}

export function SyncGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M19.5 11A7.5 7.5 0 0 0 6 6.5L4.5 8" />
      <path d="M4.5 4v4h4" />
      <path d="M4.5 13A7.5 7.5 0 0 0 18 17.5l1.5-1.5" />
      <path d="M19.5 20v-4h-4" />
    </Glyph>
  );
}

export function BankGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M3.5 9.5L12 4.5l8.5 5" />
      <path d="M5.5 10v8M10 10v8M14 10v8M18.5 10v8" />
      <path d="M3.5 20h17" />
    </Glyph>
  );
}

/**
 * *Import file*: the page a file is read into, with an arrow going down into it.
 *
 * It is the third act of a connection that reads by file (`SYN-R54`), and it is drawn only where those
 * words stand beside it, as every icon of the area is (`SPD-R37`).
 */
export function ImportGlyph({ size = 18 }: { size?: number }): JSX.Element {
  return (
    <Glyph size={size}>
      <path d="M6 3h8l4 4v14H6z" />
      <path d="M12 10v6.5" />
      <path d="M9.25 13.75L12 16.5l2.75-2.75" />
    </Glyph>
  );
}


