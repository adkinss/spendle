/**
 * The zones a member may choose.
 *
 * The list is the browser's own (`Intl.supportedValuesOf("timeZone")`), so it is the real set rather
 * than a shortlist invented here, and the household's zone is always in it and always first. A
 * browser that does not offer the list still gets the one zone that matters.
 */
export function zoneNames(around: string): string[] {
  const known = (Intl as unknown as { supportedValuesOf?: (key: string) => string[] })
    .supportedValuesOf;
  const all = known === undefined ? [] : known("timeZone");
  if (all.length === 0) {
    return [around];
  }
  return all.includes(around) ? all : [around, ...all];
}
