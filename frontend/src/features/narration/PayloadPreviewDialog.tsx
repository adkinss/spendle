/**
 * The payload preview: `LLM-R04`, `LLM-R12` to `LLM-R16` and `D34`, drawn as `preview.html` draws it.
 *
 * This is the one place the body is ever shown. It is a **read** that sends nothing: asking for it builds
 * the body from the household's own figures and stops, so an Owner can see exactly what would leave the
 * machine before anything does (`LLM-R14`). The body is drawn as the text it is, in a block that does not
 * wrap its own line breaks, because those breaks are part of what is sent and the fingerprint is a digest
 * of the whole of it.
 *
 * **Confirming is the second step, and it carries the fingerprint** (`D34`). The button sends
 * `enabled: true` with the digest of the body that was shown, and the server builds the body again and
 * refuses when it has moved — which is why the refusal this dialog can meet is the rule's own words
 * about figures that have changed, shown here rather than on the page behind it. Nothing is turned on by
 * looking, and cancelling writes nothing at all.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";

import { ApiError } from "../../lib/api/client";
import { changeNarrationSettings, readThePayloadPreview } from "../../lib/api/narration";
import { Banner, Button, Note } from "../../components/ui/primitives";
import {
  IN_THE_BODY,
  NEVER_IN_IT,
  THE_FINGERPRINT_NOTE,
  previewReadAtWords,
  thePostAddressWords,
} from "./wording";

/** `LLM-R13`: one of the dialog's two lists. */
function TheList({ title, said }: { title: string; said: readonly string[] }): JSX.Element {
  return (
    <div>
      <p className="mb-1 text-sm font-semibold">{title}</p>
      <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm text-text-muted">
        {said.map((one) => (
          <li key={one}>{one}</li>
        ))}
      </ul>
    </div>
  );
}

export function PayloadPreviewDialog({
  baseUrl,
  onDone,
}: {
  /** `LLM-R14`: the household's own service address, so the caption names where the body would go. */
  baseUrl: string;
  onDone: () => void;
}): JSX.Element {
  const client = useQueryClient();
  const preview = useQuery({ queryKey: ["narration", "preview"], queryFn: readThePayloadPreview });
  const confirm = useMutation({
    mutationFn: (fingerprint: string) =>
      changeNarrationSettings({ enabled: true, previewed_fingerprint: fingerprint }),
    onSuccess: () => {
      // The settings, the card and the record all move when narration is turned on.
      void client.invalidateQueries();
      onDone();
    },
  });

  const body = preview.data;
  const refusal = confirm.error instanceof ApiError ? confirm.error.message : null;

  return (
    <div
      aria-labelledby="payload-dialog-title"
      aria-modal="true"
      className="fixed inset-0 z-10 flex items-start justify-center overflow-auto bg-black/60 p-4"
      role="dialog"
    >
      <div className="mt-8 w-full max-w-5xl rounded-lg border border-line bg-surface p-6">
        <h2 className="mt-0 mb-2 text-lg font-semibold" id="payload-dialog-title">
          This is what would be sent
        </h2>
        <Note>
          {body === undefined
            ? "Reading the body that would be sent. Nothing has been sent."
            : previewReadAtWords(body.as_of)}
        </Note>

        {preview.isPending ? (
          <div className="mt-4">
            <span className="sr-only">Reading what would be sent</span>
            <div className="skeleton h-64" aria-hidden="true" />
          </div>
        ) : null}

        {preview.error instanceof ApiError ? (
          <div className="mt-4 flex flex-col gap-3">
            {/* A failed read is one short banner (section 2 of the plain-words amendment). */}
            <Banner title="Couldn't load what would be sent." tone="alert" />
            <div>
              <Button variant="quiet" onClick={() => void preview.refetch()}>
                Try again
              </Button>
            </div>
          </div>
        ) : null}

        {body === undefined ? null : (
          <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <div className="min-w-0">
              <p className="mb-1 flex flex-wrap items-baseline justify-between gap-2 text-xs text-text-muted">
                <span>
                  <strong>What is sent</strong>
                  {/* `LLM-R14`: the address the body would go to, where the household has set one. */}
                  {baseUrl === "" ? null : (
                    <>
                      {" — "}
                      <code>{thePostAddressWords(baseUrl)}</code>
                    </>
                  )}
                </span>
                <span>
                  Fingerprint <span className="money">{body.fingerprint.slice(0, 16)}…</span>
                </span>
              </p>
              <pre
                className="m-0 overflow-x-auto rounded-md border border-line bg-surface-high p-3 text-xs"
                data-testid="the-payload-body"
              >
                {body.payload}
              </pre>
            </div>

            <div className="flex min-w-0 flex-col gap-4">
              <div>
                <p className="mb-1 text-sm font-semibold">Sent with it, as the instruction</p>
                <pre
                  className="m-0 rounded-md border border-line bg-surface-high p-3 text-xs whitespace-pre-wrap"
                  data-testid="the-instruction"
                >
                  {body.instruction}
                </pre>
              </div>
              <TheList said={IN_THE_BODY} title="What is in it" />
              <TheList said={NEVER_IN_IT} title="What is never in it" />
              <Note>{THE_FINGERPRINT_NOTE}</Note>
            </div>
          </div>
        )}

        {refusal === null ? null : (
          <div className="mt-4">
            <Banner title={refusal} tone="alert" />
          </div>
        )}

        <div className="mt-4 flex flex-wrap gap-3">
          <Button variant="quiet" onClick={onDone}>
            Cancel
          </Button>
          <Button
            disabled={body === undefined || confirm.isPending}
            onClick={() => confirm.mutate(body?.fingerprint ?? "")}
          >
            Turn on
          </Button>
        </div>
      </div>
    </div>
  );
}
