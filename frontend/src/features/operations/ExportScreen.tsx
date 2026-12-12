/**
 * Settings → Export: everything a member may read, as one ZIP (`OPS-R27` to `OPS-R31`).
 *
 * Three things the page says, and each is a rule. **What is in the archive** (`OPS-R27`, `OPS-R30`):
 * the twelve CSVs and the README, named exactly as the archive names them, so what a member reads here is
 * what they go looking for inside the ZIP — the list is `wording.ts`'s, and a backend test holds it to
 * the domain's own list. **Who gets more** (`OPS-R29`): an Owner's export also holds the members, the
 * settings and the trail, and those three rows carry the words rather than a shade of grey. A Member's
 * page does not list them at all, because a Member's export must not read like an Owner's with three
 * files missing. **What is never in it** (`OPS-R29`, `OPS-R30`): the credentials, the token hashes and
 * the encryption key, said in the panel beside the list.
 *
 * The download is a link rather than a call (`OPS-R27`): the API answers the archive with
 * `Content-Disposition: attachment`, so the browser saves the file without this page ever holding it.
 *
 * **The words are section 5.3 of the plain-words amendment's**, which is the approved `export.html`
 * redrawn in this pass: the sentence under the heading, the file list's own descriptions (the same
 * ones the README inside the ZIP carries), *Never included* with no pill beside each line, the
 * README's own sentence, one *Download* button, and **the role in words** — the page drew the API's
 * code, `OWNER`, until this pass (defect 2 of section 8).
 *
 * **The title and the sentence under it stand above the two columns** rather than inside the left
 * one, which is how the approved `export.png` draws them: each column then begins with a panel, so
 * the two tops fall level instead of the right column's starting a heading higher.
 */
import type { JSX } from "react";

import { exportZipHref } from "../../lib/api/operations";
import { Note, Pill, Section } from "../../components/ui/primitives";
import type { Role } from "../../lib/api/identity";
import { useViewer } from "../identity/useViewer";
import { ROLE_WORDS } from "../identity/wording";
import { NEVER_IN_AN_EXPORT, EXPORT_FILES } from "./wording";

/** A role as a member reads it, because the API's own code is never drawn (`SPD-R10`). */
function roleWord(role: Role | undefined): string {
  return role === undefined ? "…" : ROLE_WORDS[role];
}

/** A link that saves the archive, drawn as the page's one button (`OPS-R27`). */
function DownloadLink(): JSX.Element {
  return (
    <a
      className="inline-block rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary"
      href={exportZipHref()}
    >
      Download
    </a>
  );
}

export function ExportScreen(): JSX.Element {
  const viewer = useViewer();
  const isOwner = viewer.data?.member.role === "OWNER";
  const files = EXPORT_FILES.filter((file) => isOwner || !file.ownerOnly);

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h2 className="m-0 text-lg font-semibold">Export</h2>
      <p className="m-0 text-sm text-text-muted">
        Everything you can see in Spendle, as CSV files in one ZIP.
      </p>

      <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-6">
          <Section className="flex flex-col gap-4">
            <h3 className="m-0 text-base font-semibold">Download your data</h3>
            <Note>
              Made when you ask for it. Nothing about an account you may not read appears in any file.
            </Note>

            <ul className="flex list-none flex-col gap-2 p-0 text-sm">
              {files.map((file) => (
                <li
                  className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line pb-2"
                  key={file.name}
                >
                  <span>
                    <code className="font-mono">{file.name}</code>
                    {` — ${file.holds}`}
                  </span>
                  {file.ownerOnly ? <Pill>Owners only</Pill> : null}
                </li>
              ))}
            </ul>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <Note>
                {/* Defect 2 of section 8: the role is the word a member reads, not `OWNER`. */}
                {`Read as ${viewer.data?.member.display_name ?? "you"} (${roleWord(viewer.data?.member.role)}), in the household's own time zone.`}
              </Note>
              <DownloadLink />
            </div>
          </Section>
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <Section className="min-w-0">
            <h3 className="mt-0 mb-2 text-base font-semibold">Never included</h3>
            <ul className="flex list-none flex-col gap-2 p-0 text-sm">
              {NEVER_IN_AN_EXPORT.map((never) => (
                <li key={never}>
                  <span>{never}</span>
                </li>
              ))}
            </ul>
            <Note>A file is a copy of what you may read, never of Spendle&rsquo;s own keys.</Note>
          </Section>

          <Section className="min-w-0">
            <h3 className="mt-0 mb-2 text-base font-semibold">The README inside</h3>
            <Note>
              Every file is described inside the ZIP. <code>amount</code> is in cents: negative is
              money out.
            </Note>
          </Section>
        </div>
      </div>
    </div>
  );
}
