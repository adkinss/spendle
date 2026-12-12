/**
 * The tags area's calls: the path and the method of each, and the four shapes a screen must not be
 * free to invent.
 *
 * What is proved here is our own behaviour rather than the API's, as `categories.test.ts` proves the
 * categories area's. The four are decisions slice 16.4's backend half took: the set is the one read,
 * and it is also the read a delete is confirmed from (`TAG-R08`), so no call asks for one tag; a
 * create states its scope as `category_id`, and a global tag states it as nothing at all rather than
 * as an empty word (`TAG-R04`); a rename and a recolour are two acts on one tag, each carrying one
 * field, so neither can move the scope (`TAG-R04`, `TAG-R07`); and a delete has nothing to say that
 * the set before it did not. `fetch` is stubbed with a real `Response`, so the code under test reads
 * an answer exactly as it does in a browser.
 */
import { createTag, deleteTag, readTags, recolorTag, renameTag } from "./tags";

function respond(body: unknown, status = 200): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>();

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(() => Promise.resolve(respond({})));
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The call `index` was made with, which is one call per test unless a test says otherwise. */
function call(index = 0): [string, RequestInit] {
  const made = fetchMock.mock.calls[index];
  if (made === undefined) {
    throw new Error(`no call was made at ${String(index)}`);
  }
  return [String(made[0]), made[1] ?? {}];
}

function bodyOf(init: RequestInit): unknown {
  return init.body === undefined ? undefined : (JSON.parse(String(init.body)) as unknown);
}

describe("the tags client", () => {
  it("TAG-R06 reads the household's set from the one path, counts and all", async () => {
    fetchMock.mockImplementation(() =>
      Promise.resolve(
        respond({
          tags: [
            {
              id: "tg-horse",
              name: "Horse",
              color: "chart-3",
              category_id: null,
              category_name: null,
              created_at: "2026-11-20T12:00:00+00:00",
              transactions: 3,
            },
          ],
        }),
      ),
    );
    const held = await readTags();
    const [url, init] = call();
    expect(url).toBe("/api/tags");
    // `TAG-R08`: the count a delete is confirmed from travels with the row, so nothing asks again.
    expect(init.method ?? "GET").toBe("GET");
    expect(held.tags[0]?.transactions).toBe(3);
    expect(held.tags[0]?.category_name).toBeNull();
  });

  it("TAG-R01 TAG-R04 makes a tag with the scope the member chose", async () => {
    await createTag({ name: "Takeout", color: "chart-6", category_id: "c-dining" });
    const [url, init] = call();
    expect(url).toBe("/api/tags");
    expect(init.method).toBe("POST");
    expect(bodyOf(init)).toEqual({ name: "Takeout", color: "chart-6", category_id: "c-dining" });
  });

  it("TAG-R04 states a global tag as no scope at all rather than as an empty one", async () => {
    await createTag({ name: "Horse", color: "chart-3", category_id: null });
    expect(bodyOf(call()[1])).toEqual({ name: "Horse", color: "chart-3", category_id: null });
  });

  it("TAG-R04 TAG-R07 addresses a rename and a recolour by the tag, each with its one field", async () => {
    await renameTag("tg-horse", "Pony");
    const [renamed, renameInit] = call();
    expect(renamed).toBe("/api/tags/tg-horse/rename");
    expect(renameInit.method).toBe("POST");
    // `TAG-R04`: the scope is settled at creation, so neither act carries one.
    expect(bodyOf(renameInit)).toEqual({ name: "Pony" });

    await recolorTag("tg-horse", "chart-5");
    const [recoloured, recolorInit] = call(1);
    expect(recoloured).toBe("/api/tags/tg-horse/recolor");
    expect(recolorInit.method).toBe("POST");
    expect(bodyOf(recolorInit)).toEqual({ color: "chart-5" });
  });

  it("TAG-R08 deletes at the tag's own path, and sends no body", async () => {
    await deleteTag("tg-horse");
    const [url, init] = call();
    expect(url).toBe("/api/tags/tg-horse");
    expect(init.method).toBe("DELETE");
    expect(init.body).toBeUndefined();
  });
});
