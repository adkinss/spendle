/**
 * The cadences a member picks from, named the way the approved mocks name them (`BIL-R03`).
 *
 * A finding always repeats, so the confirm sheet offers these five and no more. A bill a member adds
 * by hand may be a one-off, which carries no cadence at all (`BIL-R13`); the form adds that sixth
 * option itself, because it is the absence of a cadence rather than one of these.
 */
import type { Cadence } from "../../lib/api/bills";

export const CADENCES: { value: Cadence; label: string }[] = [
  { value: "WEEKLY", label: "Weekly" },
  { value: "FORTNIGHTLY", label: "Every 2 weeks" },
  { value: "MONTHLY", label: "Monthly" },
  { value: "QUARTERLY", label: "Quarterly" },
  { value: "ANNUAL", label: "Yearly" },
];
