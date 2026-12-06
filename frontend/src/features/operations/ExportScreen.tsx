/**
 * Settings → Export: everything a member may read, as one ZIP (`OPS-R27` to `OPS-R31`).
 *
 * Three things the page says, and each is a rule. **What is in the archive** (`OPS-R27`, `OPS-R30`):
 * the ten CSVs and the README, named exactly as the archive names them, so what a member reads here is
 * what they go looking for inside the ZIP — the list is `wording.ts`'s, and a backend test holds it to
 * the domain's own list. **Who gets more** (`OPS-R29`): an Owner's export also holds the members, the
 * settings and the trail, and those three rows carry the words rather than a shade of grey. A Member's
 * page does not list them at all, because a Member's export must not read like an Owner's with three
 * files missing. **What is never in it** (`OPS-R29`, `OPS-R30`): the credentials, the token hashes and
 * the encryption key, said in the panel beside the list.
 *
 * The download is a link rather than a call (`OPS-R27`): the API answers the archive with
 * `Content-Disposition: attachment`, so the browser saves the file without this page ever holding it.
 */
import type { JSX } from "react";

import { exportZipHref } from "../../lib/api/operations";
import { Note, Pill, Section } from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { NEVER_IN_AN_EXPORT, EXPORT_FILES } from "./wording";

/** A link that saves the archive, drawn as the page's one button (`OPS-R27`). */
function DownloadLink(): JSX.Element {
  return (
    <a
      className="inline-block rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary"
      href={exportZipHref()}
    >
      Download the ZIP
    </a>
  );
}

export function ExportScreen(): JSX.Element {
  const viewer = useViewer();
  const isOwner = viewer.data?.member.role === "OWNER";
  const files = EXPORT_FILES.filter((file) => isOwner || !file.ownerOnly);

  return (
    <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <div className="flex min-w-0 flex-col gap-6">
        <Section className="flex flex-col gap-4">
          <h2 className="m-0 text-lg font-semibold">Download your data</h2>
          <Note>
            One ZIP, made when you ask for it. It holds the accounts you may read and everything that
            hangs off them; nothing of an account you may not read appears in any file, and the export
            does not say that such an account exists.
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
              {`Read as ${viewer.data?.member.display_name ?? "you"} (${viewer.data?.member.role ?? "…"}), in the household's own time zone.`}
            </Note>
            <DownloadLink />
          </div>
          <Note>
            Exporting the same data twice gives the same rows in the same order, so two archives can be
            compared line by line.
          </Note>
        </Section>
      </div>

      <div className="flex min-w-0 flex-col gap-6">
        <Section className="min-w-0">
          <h2 className="mt-0 mb-2 text-lg font-semibold">What is never in it</h2>
          <ul className="flex list-none flex-col gap-2 p-0 text-sm">
            {NEVER_IN_AN_EXPORT.map((never) => (
              <li className="flex flex-wrap items-baseline justify-between gap-3" key={never}>
                <span>{never}</span>
                <Pill>Never</Pill>
              </li>
            ))}
          </ul>
          <Note>
            The member list carries a name, a login name, a role, a status and the dates that matter —
            and nothing a person could sign in with. A file is a copy of what a member may read, not a
            copy of the instance's secrets.
          </Note>
        </Section>

        <Section className="min-w-0">
          <h2 className="mt-0 mb-2 text-lg font-semibold">The README inside</h2>
          <Note>
            Every file is described inside the ZIP, so a copy taken today reads the same way in a year.
            The README lists each file's columns and what each one means.
          </Note>
        </Section>
      </div>
    </div>
  );
}
