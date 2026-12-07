/**
 * What became of a file: the report an import ends with.
 *
 * `ACC-R47` asks for the rows imported, the rows skipped as duplicates and each rejected row with its
 * line and its reason, and `ACC-R48` is why the file's name, the account and the member are named at
 * the top. The report is the *answer* to the import that was just made — no route reads one back — so
 * this page is reached from the import and holds what that answer carried; a page opened without one
 * says so rather than showing an empty report. The export sits at the foot of it because the mock's
 * decision 9 puts it there (`ACC-R54`).
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link, useLocation } from "react-router";

import { type ImportReportFacts, exportCsvHref, readAccounts } from "../../lib/api/accounts";
import { Note, Placeholder, Section, Tile, Totals } from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { money, moment, postedWords } from "./wording";

export function ImportReportScreen(): JSX.Element {
  const location = useLocation();
  const viewer = useViewer();
  const zone = zoneOf(viewer.data);

  const carried = (location.state ?? null) as { report?: ImportReportFacts } | null;
  const report = carried?.report ?? null;
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });

  if (report === null) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Import report</h1>
        <Section>
          <Placeholder title="Nothing to report">
            <p>
              A report is the answer to an import that was just made, and this page was opened
              without one.
            </p>
            <p className="mt-4">
              <Link className="text-accent-text underline" to="/transactions/import">
                Import a file
              </Link>
            </p>
          </Placeholder>
        </Section>
      </div>
    );
  }

  const accountName =
    accounts.data?.accounts.find((one) => one.id === report.account_id)?.name ?? report.account_id;
  const who =
    report.imported_by_member_id === viewer.data?.member.id
      ? (viewer.data?.member.display_name ?? "you")
      : report.imported_by_member_id.slice(0, 8);

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Import report</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`${report.file_name} into ${accountName}, ${moment(report.imported_at, zone)}, by ${who}.`}
        </p>
      </div>

      <Totals equal>
        <Tile label="Imported" value={String(report.imported)} />
        <Tile label="Restored" value={String(report.restored)} />
        <Tile label="Duplicates" value={String(report.duplicates)} />
        <Tile label="Rejected" value={String(report.rejected)} />
        <Tile label="Rows in the file" value={String(report.rows_in_the_file)} />
      </Totals>

      {report.rejected === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">
            {`Rejected rows — ${String(report.rejected)}`}
          </h2>
          <table className="w-full min-w-[40rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Line", "As the file reads", "Why it was refused"].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {report.rejected_rows.map((refused) => (
                <tr key={refused.line}>
                  <td className="border-b border-line p-2">{refused.line}</td>
                  <td className="border-b border-line p-2">{refused.as_the_file_reads}</td>
                  <td className="border-b border-line p-2 text-alert">{refused.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Note>
            Each one names its line and its reason. Nothing about these rows was guessed (`ACC-R40`,
            `ACC-R47`), and the rows around them still imported (`ACC-R43`).
          </Note>
        </Section>
      )}

      {report.restored === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">
            {`Restored rows — ${String(report.restored)}`}
          </h2>
          <table className="w-full min-w-[40rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Line", "The row", "Brought back"].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {report.restored_rows.map((row) => (
                <tr key={row.line}>
                  <td className="border-b border-line p-2">{row.line}</td>
                  <td className="border-b border-line p-2">{row.as_the_file_reads}</td>
                  <td className="border-b border-line p-2">
                    {`${postedWords(row.restored.posted_date)} · ${money(
                      row.restored.amount_minor,
                      viewer.data?.household.currency ?? "USD",
                    )}`}
                    {row.restored.import_file_name == null ? null : (
                      <span className="block text-xs text-text-muted">
                        {`from ${row.restored.import_file_name}, imported ${moment(row.restored.created_at, zone)}`}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Note>
            These rows were on this account but deleted, and this file is the act that made them, so
            the import brought them back: the same row, with every value it had (`ACC-R56`). No second
            row was written.
          </Note>
        </Section>
      )}

      {report.duplicates === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">
            {`Duplicates — ${String(report.duplicates)}`}
          </h2>
          <table className="w-full min-w-[40rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Line", "The row", "Already stored"].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {report.duplicate_rows.map((duplicate) => (
                <tr key={duplicate.line}>
                  <td className="border-b border-line p-2">{duplicate.line}</td>
                  <td className="border-b border-line p-2">{duplicate.as_the_file_reads}</td>
                  <td className="border-b border-line p-2">
                    {duplicate.already_stored === null
                      ? "a row written between this import's read and its own write"
                      : `${postedWords(duplicate.already_stored.posted_date)} · ${money(
                          duplicate.already_stored.amount_minor,
                          viewer.data?.household.currency ?? "USD",
                        )}`}
                    {duplicate.already_stored?.import_file_name == null ? null : (
                      <span className="block text-xs text-text-muted">
                        {`from ${duplicate.already_stored.import_file_name}, imported ${moment(duplicate.already_stored.created_at, zone)}`}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Note>
            These rows are already live on this account, so no second row was written (`ACC-R46`).
            Running the same file twice leaves the data identical.
          </Note>
        </Section>
      )}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Export as CSV</h2>
        <Note>
          The rows the member may see, with the same filters the list carries, written as one file:
          account, posted date, the amount in minor units, the amount as a decimal, description,
          payee, note, category, origin and source id (`ACC-R54`). A header row, dates in ISO form and
          no thousands separators, so importing the file back into Spendle recreates the same
          transactions (`ACC-R55`).
        </Note>
        <p className="mt-4">
          <a
            className="rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text"
            href={exportCsvHref({ account_id: report.account_id })}
          >
            Export the account as CSV
          </a>
        </p>
      </Section>
    </div>
  );
}
