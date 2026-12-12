/**
 * The tags area's calls, one function per route of `013-tags.md`.
 *
 * Every screen of this area reaches the API through this module and never through `fetch`, so the
 * shape of an answer is named once and a screen cannot invent a path. Reads carry nothing; every
 * write repeats the session's token in the header of `IDN-R41`.
 *
 * **The set is the only read, and it is also the read a delete is confirmed from.** `TAG-R08` asks
 * the read a delete is confirmed from to report how many transactions carry the tag, and
 * `GET /api/tags` answers every row with its count, so nothing here asks for one tag: the approved
 * `settings-tags.html` draws a *Transactions* column, and the number a member presses *Delete*
 * beside is the number the act removes.
 *
 * **Three shapes are decisions slice 16.4's backend half took**, and each is a shape a screen must
 * not be free to choose. A create states its scope as `category_id`, and a global tag states it as
 * nothing at all — `null` — rather than as an empty word, because a tag is global or tied to exactly
 * one category (`TAG-R04`). A rename and a recolour are two acts on one tag, each carrying one
 * field, so neither can move a scope (`TAG-R04`, `TAG-R07`). And a delete answers `204`: what it
 * removes is read before it is asked for, from the set itself.
 *
 * `TagColor` is declared here rather than imported from `./categories`, which declares the same
 * eight slots: two areas do not reach into one another's modules, and the API states the same shape
 * twice for the same reason (`QueuePageFacts` in `categories/api/facts.py`). The palette's own names
 * are the values in both, so a tag and a category draw the same eight colours (`TAG-R03`, `CAT-R05`).
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";

/** `TAG-R03` with `CAT-R05`: the palette's own names, so a screen draws a colour with its token. */
export type TagColor =
  | "chart-1"
  | "chart-2"
  | "chart-3"
  | "chart-4"
  | "chart-5"
  | "chart-6"
  | "chart-7"
  | "chart-8";

/** `TAG-R01`, `TAG-R04`: one tag, with the facts a screen draws it by. */
export type TagFacts = {
  id: string;
  name: string;
  color: TagColor;
  /** The one category a tag is tied to, or nothing for a global tag (`TAG-R04`). */
  category_id: string | null;
  /** The name of that category, which is the word a scope is drawn with, or nothing. */
  category_name: string | null;
  created_at: string;
};

/** `TAG-R08`: the same tag with how many transactions carry it, which the set answers with. */
export type TagRowFacts = TagFacts & { transactions: number };

function write(method: string, body?: unknown): RequestInit {
  const headers = new Headers(csrfHeaders());
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return { method, headers, ...(body === undefined ? {} : { body: JSON.stringify(body) }) };
}

/** `TAG-R06`, `TAG-R08`: the set, which every member reads the same and which a delete is read from. */
export const readTags = (): Promise<{ tags: TagRowFacts[] }> => apiRequest("tags");

/** `TAG-R01` to `TAG-R05`, `TAG-R07`: an active member's new tag, global or tied to one category. */
export const createTag = (submission: {
  name: string;
  color: TagColor;
  category_id: string | null;
}): Promise<{ tag: TagFacts }> => apiRequest("tags", write("POST", submission));

/** `TAG-R02`, `TAG-R04`: the name changes, and the scope does not. */
export const renameTag = (tagId: string, name: string): Promise<{ tag: TagFacts }> =>
  apiRequest(`tags/${tagId}/rename`, write("POST", { name }));

/** `TAG-R03`, `TAG-R04`: the colour changes, and the scope does not. */
export const recolorTag = (tagId: string, color: TagColor): Promise<{ tag: TagFacts }> =>
  apiRequest(`tags/${tagId}/recolor`, write("POST", { color }));

/** `TAG-R08`: the tag goes, and every row that carries it stops carrying it. */
export const deleteTag = (tagId: string): Promise<void> =>
  apiRequest(`tags/${tagId}`, write("DELETE"));
