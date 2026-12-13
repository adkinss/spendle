/**
 * The services the box offers, and the number of connections each one may hold.
 *
 * `SYN-R53`'s list is the server's (`spendle/sync/domain/services.py`) and it is a **fixed list a later
 * specification extends**; this module is that list as a screen needs it — the words a tile and a row
 * name a service with, and the number the tile counts against (`SYN-R55`, `SYN-R06`).
 *
 * **Why the screen holds this at all.** The amendment of 2026-12-12 adds no route, so no read answers
 * the list: the tile's own words and its number are the screen's, and the connection's own service
 * arrives with each connection (`ConnectionFacts.service`). The number is therefore a **courtesy and
 * never the rule**: the server counts its own service's live connections and refuses a claim beyond
 * that service's number in its own words, and the screen prints that sentence where it stands. A tile
 * that said *4 of 5 in use* while the server had room, or the reverse, would be a stale figure beside a
 * refusal that is right — which is why the two are one number here and the refusal is never replaced.
 *
 * Adding a service is one entry: the tile, the row's word and the number come from it, and no screen
 * changes.
 */
import type { ServiceCode } from "../../lib/api/connections";

export type ServiceFacts = {
  code: ServiceCode;
  /** The tile's own words (`SYN-R55`), as the approved drawing names them. */
  name: string;
  /** The word a row's Service column says (`SYN-R54`), which is the word the server's own refusal uses. */
  words: string;
  /** What the service reads, under the tile's name. */
  what: string;
  /** `SYN-R06`: the number of live connections of this service a household may hold. */
  limit: number;
  /** `SYN-R55`: the service's own page, which is where a connection of it is claimed. */
  page: string;
};

export const SERVICES: ServiceFacts[] = [
  {
    code: "SIMPLEFIN",
    name: "SimpleFIN Bridge",
    words: "SimpleFIN",
    what: "Reads your bank and card accounts.",
    limit: 5,
    page: "/settings/connections/new/simplefin",
  },
];

/** The word a connection's own service is said in, or the code itself when there is no word for it. */
export function serviceWords(service: ServiceCode): string {
  return SERVICES.find((one) => one.code === service)?.words ?? service;
}
