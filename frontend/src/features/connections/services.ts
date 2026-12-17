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

import { BankGlyph, ImportGlyph, WalletGlyph } from "../../app/icons";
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
   * The word a screen's own sentence says this service by.
   *
   * Two pages have sentences about the source itself — View's *Reported by the bank* (`SYN-R14`) and
   * the words beside Disconnect — and for SimpleFIN the source is the household's bank, which is what
   * the approved phase 21 drawings say. PayPal is not a bank, and its own drawings name it
   * (`view-paypal.html`, `edit-paypal.html`), so the word is the service's own.
   */
  subject: string;
  /**
   * `PPL-R20`, `SYN-R54`: the file this service's connections take, as the two words for it — or
   * nothing for a service whose connections take none.
   *
   * It is a fact of the service rather than of the way, because a PayPal connection by sync takes one
   * too — that is how its account gets history older than the API reaches — so a screen asking whether
   * to offer an import asks about the service (`SYN-R56`), while the table's third act asks about the
   * way (`SYN-R54`). The two words are `SYN-R54`'s own: **Import file** for PayPal and **Import
   * statement** for Venmo, which is the act's word, and the noun the page's own title and sentence
   * name the file by.
   */
  file: { act: string; noun: string } | null;
  /**
   * `VNM-R02`, `PPL-R04`, `SYN-R15` as restated: the one type this service's reported account is, or
   * `null` for a service whose bank reports accounts of several kinds and leaves the type to the
   * member's own answer (`ACC-R02`).
   *
   * It is the same shape as `file`: a fact of the service that a screen reads rather than decides.
   * `PAYPAL` and `VENMO` each report one balance — the household's balance at that payment service —
   * and a balance at a payment service is a wallet by `ACC-R02`'s own definition, so neither the form
   * nor the act has a choice to offer or to take. `SIMPLEFIN` reports accounts of several kinds and
   * only its holder knows which is which, so its type stays the member's answer.
   *
   * The server holds the same fact for its own side (`spendle.sync.domain.services`), where the act
   * reads it and refuses any other type. This copy is the screen's, because no route answers the
   * server's: the amendment of 2026-12-12 adds no read for the list, so the tile's words and this
   * fact live here. A third service that keeps a balance is therefore one entry in this list and one
   * in the server's, and no screen or act changes.
   */
  accountType: string | null;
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
  subject: "the bank",
  // `PPL-R20`: a bank's rows come from the bridge, and a statement is imported through the accounts
  // area's own page (`ACC-R39`), so this service's connections take no activity file — and there is no
  // act for one to be named.
  file: null,
  // `SYN-R15`, `VNM-R02`, `PPL-R04`: the bank reports accounts of several kinds, so this service has
  // no type of its own to give and the member answers for each account.
  accountType: null,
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
  // `PPL-R19`: PayPal's own sentences name PayPal where the bank's name the bank, so a screen's
  // sentences do too.
  subject: "PayPal",
  // `PPL-R20`: either way of a PayPal connection takes the activity file the member downloads.
  file: { act: "Import file", noun: "file" },
  // `PPL-R04`: the balance at PayPal is a wallet, and the form draws that word rather than offering
  // one (`ACC-R02`).
  accountType: "WALLET",
  mark: WalletGlyph,
};

/**
 * `SYN-R53`, `SYN-R55`, `VNM-R01`: Venmo, whose connections are read one way and one way only — the
 * account statement a member downloads (`VNM-R04`). It counts against Venmo's own number of five, and
 * its mark is the import glyph rather than the wallet's, because nothing of Venmo is reached.
 */
export const VENMO: ServiceFacts = {
  code: "VENMO",
  // `SYN-R55` as restated: the tile's own words, which name the statement rather than the service
  // alone — that is what a member looks for under Add connection.
  name: "Venmo statement",
  // `SYN-R54`: the word a row's Service column says, which is the word the server's own refusal uses.
  words: "Venmo",
  what: "Imports the statement file that you download from Venmo.",
  limit: 5,
  page: "/settings/connections/new/venmo",
  // `VNM-R14`: Venmo's own sentences name Venmo, and none of them says Spendle checks anything —
  // nothing is scheduled and nothing is called (`VNM-R03`).
  subject: "Venmo",
  // `VNM-R01`, `SYN-R54`: a Venmo connection takes a statement and calls nothing, so the act is
  // Import statement wherever one is offered.
  file: { act: "Import statement", noun: "statement" },
  // `VNM-R02`: the Venmo balance is a wallet, and the form draws that word rather than offering one
  // (`ACC-R02`).
  accountType: "WALLET",
  mark: ImportGlyph,
};

/**
 * `SYN-R55`, `PLD-R04`: Plaid, a fourth service, read by sync with the household's own keys.
 *
 * Its tile says what SimpleFIN Bridge's says, on one line (the review of 2026-12-15), and counts against
 * Plaid's own number of 10 (`SYN-R06` as restated). Plaid reports accounts of several kinds, so the
 * member answers for each one's type, as for SimpleFIN. It takes no file.
 */
export const PLAID: ServiceFacts = {
  code: "PLAID",
  name: "Plaid",
  words: "Plaid",
  what: "Reads your bank and card accounts.",
  limit: 10,
  page: "/settings/connections/new/plaid",
  // `PLD-R19`: Plaid's own sentences name Plaid where SimpleFIN's name the bank.
  subject: "Plaid",
  file: null,
  accountType: null,
  mark: BankGlyph,
};

/** The tiles stand in the approved drawing's order (`docs/mocks/phase-27-plaid/connections.html`). */
export const SERVICES: ServiceFacts[] = [SIMPLEFIN, PLAID, PAYPAL, VENMO];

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

/**
 * The word a screen's own sentence says this service by, or *the bank* when this list has no entry.
 *
 * The fallback is `serviceWords`' own shape and for the same reason: a service a later specification
 * adds arrives with its own entry, and a connection of one this screen has no entry for is still
 * talked about as a source rather than as nothing.
 */
export function serviceSubject(service: ServiceCode): string {
  return SERVICES.find((one) => one.code === service)?.subject ?? "the bank";
}

/** `PPL-R20`, `SYN-R56`: whether this service's connections can take a file, or `false` if unknown. */
export function serviceTakesFiles(service: ServiceCode): boolean {
  return SERVICES.find((one) => one.code === service)?.file != null;
}

/**
 * `VNM-R02`, `PPL-R04`, `SYN-R15` as restated: the one type this service's reported account is, or
 * `null` for a service whose reported accounts are of several kinds and whose type is the member's
 * answer.
 *
 * There is no fallback here, unlike `serviceWords` and `serviceMark`: a service this list has no entry
 * for has no type of its own to give either, so `null` is the honest answer and the form draws its
 * select. The act refuses any other type for the services that have one
 * (`spendle.sync.domain.services`), so a screen that guessed here would offer an answer the API
 * refuses.
 */
export function serviceAccountType(service: ServiceCode): string | null {
  return SERVICES.find((one) => one.code === service)?.accountType ?? null;
}

/**
 * `SYN-R54`, `VNM-R01`: the word this service's third act carries — *Import file* for PayPal and
 * *Import statement* for Venmo — or the PayPal one when this list has no entry for the service.
 *
 * The fallback is `serviceWords`' own shape and for the same reason: a service a later specification
 * adds arrives with its own entry, and a row of one this screen has no entry for still offers the act
 * rather than nothing.
 */
export function serviceFileAct(service: ServiceCode): string {
  return SERVICES.find((one) => one.code === service)?.file?.act ?? "Import file";
}

/**
 * The noun a screen's own title and sentence name this service's file by — *file* for PayPal and
 * *statement* for Venmo — so that *Import a Venmo statement* and *Import a PayPal file* are one rule
 * rather than two written titles.
 */
export function serviceFileNoun(service: ServiceCode): string {
  return SERVICES.find((one) => one.code === service)?.file?.noun ?? "file";
}
