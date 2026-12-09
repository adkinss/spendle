/**
 * The household window's first day (`GST-R03`, `SPD-R06`).
 *
 * The window is the three complete months before the month the household is in, plus the month it is
 * in, computed in the household's own time zone (`/api/me` answers it). It is the window the Forecast
 * and the Insights read (`FCT-R15`, `INS-R17`), so it is the window the guide asks a household to
 * categorize first — step 6 and the queue's own press are both about it.
 *
 * Read on 8 December 2026 in `America/New_York`, the window begins on 1 September 2026.
 *
 * `en-CA` is used because it writes a year and a month the way the rest of the application writes
 * them, `YYYY-MM`, so the month needs no reassembly from the parts of a `Date`.
 */

/** The month the household is in, as `YYYY-MM` (`SPD-R06`). */
export function theMonthIn(timeZone: string, now: Date): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
  }).format(now);
}

/**
 * `GST-R03`: the day the household window begins — the first day of the month three months before the
 * month the household is in.
 */
export function theWindowStart(timeZone: string, now: Date): string {
  const [year, month] = theMonthIn(timeZone, now).split("-");
  // Months are counted from one here, so the arithmetic runs from nought and comes back.
  const counted = Number(year) * 12 + (Number(month) - 1) - 3;
  const theYear = Math.floor(counted / 12);
  const theMonth = (counted % 12) + 1;
  return `${String(theYear)}-${String(theMonth).padStart(2, "0")}-01`;
}

/** The day before a day, which is what step 4 asks about: history older than the window. */
export function theDayBefore(day: string): string {
  const at = new Date(`${day}T00:00:00Z`);
  at.setUTCDate(at.getUTCDate() - 1);
  return at.toISOString().slice(0, 10);
}
