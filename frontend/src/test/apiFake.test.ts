/**
 * The API the screen tests answer with.
 *
 * A fake that quietly answers the wrong thing would make every screen test lie, so what it promises
 * is checked here: a planned route is answered with the status and the body it was given, a call is
 * recorded with its method, path, body and headers, and a route nobody planned for is refused the way
 * the API refuses an unknown path.
 */
import { apiRequest, ApiError } from "../lib/api/client";
import { callsTo, stubApi } from "./apiFake";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the API fake", () => {
  it("answers a planned route with a real response whose body reads as the JSON it was given", async () => {
    const body = { error: { code: "setup_already_done", message: "This instance has already been set up." } };
    stubApi({ "GET /setup": { status: 409, body } });
    const raw = await fetch("/api/setup");
    expect(raw.status).toBe(409);
    const text = await raw.text();
    expect(text).toBe(JSON.stringify(body));
    expect(JSON.parse(text)).toEqual(body);
  });

  it("answers a planned route with the body it was given, read as JSON", async () => {
    const body = { error: { code: "setup_already_done", message: "This instance has already been set up." } };
    stubApi({ "GET /setup": { status: 409, body } });
    const error = (await apiRequest("setup").catch((each: unknown) => each)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(409);
    expect(error.code).toBe("setup_already_done");
    expect(error.message).toBe("This instance has already been set up.");
  });

  it("records every call with its method, path, body and headers", async () => {
    const api = stubApi({ "POST /sign-in": { body: { member: { id: "m-1" } } } });
    await apiRequest("sign-in", {
      method: "POST",
      body: JSON.stringify({ login_name: "sam" }),
      headers: { "X-CSRF-Token": "the-token" },
    });
    const [made] = callsTo(api.calls, "/sign-in");
    expect(made?.method).toBe("POST");
    expect(made?.body).toEqual({ login_name: "sam" });
    expect(made?.headers.get("X-CSRF-Token")).toBe("the-token");
  });

  it("refuses a route nobody planned for rather than answering it by accident", async () => {
    stubApi({});
    await expect(apiRequest("members")).rejects.toMatchObject({ status: 404 });
  });

  it("reads a multipart body as its fields, with a file under the name it was sent with", async () => {
    const api = stubApi({ "POST /imports/preview": { body: { file_name: "northfield.csv" } } });
    const form = new FormData();
    form.append("account_id", "a-1");
    form.append("file", new File(["Date,Description,Amount\n"], "northfield-nov-2026.csv"));

    await apiRequest("imports/preview", { method: "POST", body: form });

    const [made] = callsTo(api.calls, "/imports/preview");
    expect(made?.body).toEqual({ account_id: "a-1", file: "northfield-nov-2026.csv" });
  });
});
