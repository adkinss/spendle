/**
 * The typed client: the only place the browser talks to the API.
 *
 * Two things it does that matter to the shell. It always asks the same origin, under `/api`, which is
 * where Nginx proxies the backend in the image and where `vite dev` proxies it in development
 * (`OPS-R04`), and it turns every kind of failure into one typed `ApiError`, so a screen shows a
 * contained, named failure rather than an empty panel or a raw `TypeError` (`SPD-R27`).
 *
 * A later phase adds one function per endpoint beside this one; nothing here is specific to a screen.
 */

export type ApiFailureKind =
  | "refused" // the API answered, and said no
  | "unreachable" // the request never arrived: the API is down, or the network is
  | "unreadable"; // the API answered with something that is not the shape it promises

const BASE = "/api";

export class ApiError extends Error {
  readonly kind: ApiFailureKind;
  readonly status: number;
  readonly code: string;
  /** The form field a refusal is about, where the API named one (`IDN-S05` to `S07`). */
  readonly field: string | null;
  /**
   * The other facts a refusal carries beside its sentence, by name (`SpendleError.as_body`).
   *
   * A refusal that names a moment — the hour a sync may be asked for again (`SYN-R22`), or the midnight
   * a day's summaries reset at (`LLM-R10`) — puts it here, so a screen renders it in the household's own
   * clock (`SPD-R05`) rather than reading a time out of the prose it prints.
   */
  readonly facts: Readonly<Record<string, unknown>>;

  constructor(
    message: string,
    details: {
      kind: ApiFailureKind;
      status: number;
      code: string;
      field?: string | null;
      facts?: Readonly<Record<string, unknown>>;
      cause?: unknown;
    },
  ) {
    super(message, details.cause === undefined ? undefined : { cause: details.cause });
    this.name = "ApiError";
    this.kind = details.kind;
    this.status = details.status;
    this.code = details.code;
    this.field = details.field ?? null;
    this.facts = details.facts ?? {};
  }
}

/**
 * What the API promises to say when it refuses something: one shape for every refusal, with a stable
 * code a client branches on, a sentence, the form field the refusal came from where there was one, and
 * any further facts of the refusal beside them
 * (`spendle/operations/api/errors.py`, `SpendleError.as_body`) — `{"error": {...}}`, never flat.
 */
type RefusalBody = {
  error?: {
    code?: unknown;
    message?: unknown;
    field?: unknown;
  } & Record<string, unknown>;
};

async function refusal(response: Response): Promise<ApiError> {
  const body = await response.text().catch(() => "");
  let parsed: RefusalBody = {};
  try {
    parsed = JSON.parse(body) as RefusalBody;
  } catch {
    parsed = {}; // not the shape it promises: the status is all there is to go on
  }
  const refused = parsed.error ?? {};
  const message =
    typeof refused.message === "string" && refused.message !== ""
      ? refused.message
      : `The API refused this request (${String(response.status)}).`;
  const code =
    typeof refused.code === "string" && refused.code !== ""
      ? refused.code
      : `HTTP_${String(response.status)}`;
  const field = typeof refused.field === "string" && refused.field !== "" ? refused.field : null;
  // Everything beside the code, the sentence and the field is a fact of the refusal — `resets_at`, for
  // instance — and it travels on the error rather than being read out of the sentence.
  const facts: Record<string, unknown> = {};
  for (const [name, value] of Object.entries(refused)) {
    if (name !== "code" && name !== "message" && name !== "field") {
      facts[name] = value;
    }
  }
  return new ApiError(message, { kind: "refused", status: response.status, code, field, facts });
}

/** Ask the API for something, and answer with its body or throw an `ApiError`. */
export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = `${BASE}/${path.replace(/^\/+/, "")}`;
  const headers = new Headers(init.headers);
  headers.set("accept", "application/json");

  let response: Response;
  try {
    response = await fetch(url, { ...init, headers, credentials: "same-origin" });
  } catch (cause) {
    throw new ApiError("The API could not be reached.", {
      kind: "unreachable",
      status: 0,
      code: "UNREACHABLE",
      cause,
    });
  }

  if (!response.ok) {
    throw await refusal(response);
  }
  if (response.status === 204) {
    // A 204 has no body to read. There is no value to give back, and the caller asked for a write.
    return undefined as T;
  }
  try {
    return (await response.json()) as T;
  } catch (cause) {
    throw new ApiError("The API answered with a body that could not be read.", {
      kind: "unreadable",
      status: response.status,
      code: "UNREADABLE",
      cause,
    });
  }
}
