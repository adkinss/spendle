/**
 * The services the box offers, and the number of connections each one may hold.
 *
 * `SYN-R53`'s list is the server's (`spendle/sync/domain/services.py`) and it is a **fixed list a later
 * specification extends**; this module is that list as a screen needs it — the words a tile and a row
 * name a service with, the mark it wears, and the number the tile counts against (`SYN-R55`, `SYN-R06`).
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
import type { JSX } from "react";

import { BankGlyph, WalletGlyph } from "../../app/icons";
import type { ConnectionFacts, ServiceCode } from "../../lib/api/connections";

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
  /**
   * The mark the tile and the row's Service column wear.
   *
   * It is the drawn mark rather than the service's own logo (the amendment's choice 8), and it names
   * nothing on its own: the service's words stand beside it wherever it is drawn (`SYN-R54`, `SYN-R55`).
   */
  mark: (props: { size?: number }) => JSX.Element;
};

/**
 * `SYN-R55`: SimpleFIN Bridge, the first service of `SYN-R53`'s list.
 *
 * It is its own binding as well as the list's first entry, because the service's page is about this one
 * service and reads its words, its number and its address: a page that looked the entry up and handled
 * a missing one would be handling a state that cannot happen while `SERVICES` holds it.
 */
export const SIMPLEFIN: ServiceFacts = {
  code: "SIMPLEFIN",
  name: "SimpleFIN Bridge",
  words: "SimpleFIN",
  what: "Reads your bank and card accounts.",
  limit: 5,
  page: "/settings/connections/new/simplefin",
  mark: BankGlyph,
};

/**
 * `SYN-R55`, `PPL-R01`: PayPal, which is read one of two ways — its API with a client ID and secret, or
 * the activity file a member downloads. The tile counts both ways against PayPal's own number of five,
 * because the number belongs to the service and not to a way (`SYN-R06`).
 */
export const PAYPAL: ServiceFacts = {
  code: "PAYPAL",
  name: "PayPal",
  words: "PayPal",
  what: "Syncs a business account, or reads the activity file of any account.",
  limit: 5,
  page: "/settings/connections/new/paypal",
  mark: WalletGlyph,
};

export const SERVICES: ServiceFacts[] = [SIMPLEFIN, PAYPAL];

/**
 * How many of a service's own connections the household holds, which is what its tile counts
 * (`SYN-R06`) and what its page counts before it offers the form.
 *
 * A `DISCONNECTED` connection does not count: it holds no credential and reaches no bank. The box and
 * the page read this one function, so the number a tile shows and the number its page decides with are
 * one number.
 */
export function liveCountOf(held: ConnectionFacts[], service: ServiceCode): number {
  return held.filter((one) => one.service === service && one.state !== "DISCONNECTED").length;
}

/** The word a connection's own service is said in, or the code itself when there is no word for it. */
export function serviceWords(service: ServiceCode): string {
  return SERVICES.find((one) => one.code === service)?.words ?? service;
}

/**
 * The mark a connection's own service wears, or the bank's when this list has no entry for it.
 *
 * The fallback is the same shape as `serviceWords`': a service a later specification adds arrives with
 * its own entry, and a connection of one this screen has no entry for is still drawn as a connection
 * rather than as nothing.
 */
export function serviceMark(service: ServiceCode): (props: { size?: number }) => JSX.Element {
  return SERVICES.find((one) => one.code === service)?.mark ?? BankGlyph;
}
