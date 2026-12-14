/**
 * Settings → Connections → one connection → the act that reads a file: **Import file** for PayPal and
 * **Import statement** for Venmo, read to be checked and then stored (`PPL-R20` to `PPL-R23`,
 * `VNM-R12`).
 *
 * `docs/mocks/phase-23-paypal/import-file.html` is the approved drawing and its decisions are what
 * this file holds: two steps — the file, the account it feeds and the columns found; then the first
 * rows with the five counts and the press that stores them — with the two refusals that store nothing
 * drawn where they happen. `docs/mocks/phase-23-paypal/states.html` draws the two states between
 * them: the import in flight, and the report it ends with.
 *
 * **No column mapping is asked for** (`PPL-R21`): the file is read by its own header, so the page
 * names the columns the answer found rather than asking which column is which — that is `ACC-R39`'s
 * mapping, and a PayPal download always writes the same eight names. The account is the connection's
 * own (`PPL-R20`), so the page names it and offers no choice; a connection whose account is not
 * chosen yet is told to choose it on Edit first, because the act cannot be done before it is.
 *
 * The two acts are the same file sent twice, once for the preview and once to store it, because
 * `ACC-R41`'s *before anything is stored* and `ACC-R45`'s all-or-nothing write are two answers. The
 * report is the second answer rather than a page a client reads afterwards (`ACC-R47`), so it is
 * drawn in place of the steps, with the way back to the connection.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useParams } from "react-router";

import {
  Banner,
  Button,
  Field,
  Note,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
  inputClass,
} from "../../components/ui/primitives";
import { readAccounts } from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import {
  type ImportPreviewFacts,
  type ImportReportFacts,
  importPayPalFile,
  previewPayPalFile,
  readConnections,
  readReportedAccounts,
} from "../../lib/api/connections";
import { money, monthWords, postedWords, typeWords, visibilityWords } from "../accounts/wording";
import { useViewer } from "../identity/useViewer";
import { serviceFileAct, serviceFileNoun, serviceWords } from "./services";
import { sizeWords, wayWords, willWords } from "./wording";

/** The list this page's breadcrumb leads back to (`SYN-R56`). */
const CONNECTIONS_PATH = "/settings/connections";

/** A link drawn as a press keeps the press's look (`docs/mocks/phase-23-paypal/change.css`). */
const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text no-underline";

/** The refusal a page shows, in the API's own words (`SPD-R27`, `IDN-R50`). */
function refusalOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "The file could not be read.";
}

export function ImportFileScreen(): JSX.Element {
  const { connectionId = "" } = useParams();
  const client = useQueryClient();
  const viewer = useViewer();
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  // `PPL-R20`: the account a file feeds is the connection's own — the household-currency balance it
  // reports, mapped — so the page reads what the connection reported and the accounts area's list.
  const reported = useQuery({
    queryKey: ["reported-accounts", connectionId],
    queryFn: () => readReportedAccounts(connectionId),
  });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreviewFacts | null>(null);
  const [report, setReport] = useState<ImportReportFacts | null>(null);
  const [refused, setRefused] = useState<string | null>(null);

  /** `PPL-R20`, `PPL-R21`: the file and nothing else — no account, no mapping, no date format. */
  function theForm(): FormData {
    const form = new FormData();
    if (file !== null) {
      form.set("file", file);
    }
    return form;
  }

  const check = useMutation({
    mutationFn: () => previewPayPalFile(connectionId, theForm()),
    onSuccess: (answered) => {
      setPreview(answered.preview);
      setRefused(null);
    },
    onError: (error: unknown) => {
      // A file refused whole has nothing to show and nothing to store (`PPL-R21`, `ACC-R44`).
      setPreview(null);
      setRefused(refusalOf(error));
    },
  });
  const store = useMutation({
    mutationFn: () => importPayPalFile(connectionId, theForm()),
    onSuccess: (made) => {
      setReport(made.report);
      setRefused(null);
      void client.invalidateQueries();
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  const busy = check.isPending || store.isPending;

  if (connections.isPending) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <span className="sr-only">Loading the connection</span>
        <div className="skeleton h-6 w-64" aria-hidden="true" />
        <div className="skeleton h-40" aria-hidden="true" />
      </div>
    );
  }

  // `SYN-R01`: a Member and a Viewer are refused the connections by role, and the sentence is the
  // API's. A page that could not read the connection has no file to offer.
  if (connections.error !== null && connections.error !== undefined) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <Banner title="Couldn't load connections." tone="alert" />
        <div>
          <Button onClick={() => void connections.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const connection = (connections.data?.connections ?? []).find((one) => one.id === connectionId);
  if (connection === undefined) {
    return (
      <Placeholder title="No such connection">
        <p>
          This household has no connection at that address. Spendle deletes a connection when you
          remove it.
        </p>
        <p>
          <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
            Connections
          </Link>
        </p>
      </Placeholder>
    );
  }

  const currency = viewer.data?.household.currency ?? "USD";
  const feeds = (reported.data?.accounts ?? []).find(
    (one) => one.state === "MAPPED" && one.currency === currency,
  );
  const account = (accounts.data?.accounts ?? []).find(
    (one) => one.id === feeds?.spendle_account_id,
  );
  const chosen = account !== undefined;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <p className="m-0 mb-2 text-xs text-text-muted">
          <Link className="text-text-muted" to={CONNECTIONS_PATH}>
            Connections
          </Link>
          {` › `}
          <Link className="text-text-muted" to={`${CONNECTIONS_PATH}/${connection.id}`}>
            {connection.name}
          </Link>
          {` › ${serviceFileAct(connection.service)}`}
        </p>
        <span className="flex flex-wrap items-center gap-3">
          <h1 className="m-0 text-2xl font-semibold">
            {`Import a ${serviceWords(connection.service)} ${serviceFileNoun(connection.service)}`}
          </h1>
          {/* `SYN-R53`, `SYN-R58`: the service it was made with, and the way it reads. */}
          <span className="inline-flex items-center gap-2 whitespace-nowrap">
            {serviceWords(connection.service)}
            <span className="text-xs text-text-muted">{wayWords(connection.way)}</span>
          </span>
        </span>
        {/* The drawing's own sentence: this is the one act of the two that reaches nothing. It says the
            file is read on the household's own server, which is where Spendle runs. */}
        <p className="mt-1 text-sm text-text-muted">
          {`Spendle reads the file on your own server. Spendle sends nothing to ${serviceWords(
            connection.service,
          )}.`}
        </p>
      </div>

      {/* `PPL-R21`, `ACC-R44`: the API's own sentence, where the act that met it was pressed. */}
      {refused === null ? null : <Banner title={refused} tone="alert" />}

      {/* `PPL-R20`, `PPL-S22`: a connection with no chosen account cannot take a file — its rows would
          have nowhere to go — so the page says what to do first and offers no file at all. */}
      {!chosen ? (
        <Banner title="Choose the account of this connection first" tone="neutral">
          {`Open Edit, and add the ${serviceWords(connection.service)} balance as an account. Then you can import a file.`}
        </Banner>
      ) : null}

      {/* `ACC-R47`, `PPL-R23`: the report is the answer the import ended with, drawn in place of the
          steps — the counts, and every line Spendle could not read with the answer's own reason. */}
      {!chosen || report === null ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Import report</h2>
          <Totals equal>
            <TotalsItem label="Added" value={String(report.imported)} />
            <TotalsItem label="Fee rows" value={String(report.fee_rows)} />
            <TotalsItem label="Already in Spendle" value={String(report.duplicates)} />
            <TotalsItem label="Not complete" value={String(report.not_completed)} />
            <TotalsItem label="Rejected" value={String(report.rejected)} />
          </Totals>
          <Note>
            {`${report.file_name} into ${account.name}, of ${String(report.rows_in_the_file)} rows.`}
          </Note>
          {/* `VNM-R10`, `VNM-S12`: a statement's report says which balance was kept, with its own day
              and the account it belongs to — or that none was kept, because the file stated none, and
              that the rows were added all the same. */}
          {preview === null || preview.statement_last_day === null ? null : (
            <Note>
              {report.snapshot_balance_minor === null || report.snapshot_balance_date === null
                ? "The file has no balance for the end of the month. Spendle added the transactions."
                  + " Spendle kept no balance."
                : `Spendle kept ${money(
                    report.snapshot_balance_minor,
                    currency,
                    false,
                  )}, the balance on ${postedWords(
                    report.snapshot_balance_date,
                  )}, as the balance of ${account.name}.`}
            </Note>
          )}
          {report.rejected === 0 ? null : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[40rem] border-collapse text-sm">
                <thead>
                  <tr className="text-left text-text-muted">
                    {["Line", "Why Spendle rejected the row"].map((heading) => (
                      <th scope="col" className="border-b border-line p-2" key={heading}>
                        {heading}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {report.rejected_rows.map((refusedRow) => (
                    <tr key={refusedRow.line}>
                      <td className="border-b border-line p-2">{refusedRow.line}</td>
                      <td className="border-b border-line p-2 text-alert">{refusedRow.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-4">
            <Link className={LINK_BUTTON} to={`${CONNECTIONS_PATH}/${connection.id}`}>
              Go to the connection
            </Link>
          </p>
        </Section>
      )}

      {/* Step 1 (`PPL-R20`, `PPL-R21`): the file, and the account this connection feeds. */}
      {!chosen || report !== null ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">1. Choose the file</h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Field
              label="The file"
              htmlFor="paypal-file"
              hint={
                // `VNM-R04`, `VNM-R10`: once the file is read, the hint names what was read — its size,
                // the rows it holds and, for a statement, the month it covers beside them.
                preview === null || file === null
                  ? "A file is at most 5 MB and 20,000 rows, and a larger one is refused whole."
                  : `${sizeWords(file.size)} · ${String(preview.rows_in_the_file)} rows${
                      preview.statement_last_day === null
                        ? ""
                        : ` · ${monthWords(preview.statement_last_day.slice(0, 7))}`
                    }. A file can have a maximum of 5 MB and 20,000 rows.`
              }
            >
              <input
                className={inputClass()}
                id="paypal-file"
                type="file"
                onChange={(event) => {
                  setFile(event.target.files?.[0] ?? null);
                  setPreview(null);
                  setRefused(null);
                }}
              />
            </Field>
            <div className="flex flex-col gap-0.5">
              <span className="text-xs text-text-muted">Into this account</span>
              <span className="text-sm">
                <Link className="text-accent-text" to={`/accounts/${account.id}`}>
                  {account.name}
                </Link>
                {` · ${typeWords(account.type)} · ${visibilityWords(account.visibility)}`}
              </span>
              <span className="text-xs text-text-muted">
                The account of this connection. You change it on Edit.
              </span>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button disabled={file === null || busy} onClick={() => check.mutate()}>
              Check the file
            </Button>
            <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
              Cancel
            </Link>
          </div>

          {/* `PPL-R21`: the columns the file has, named by the answer — no mapping is asked for. */}
          {preview === null ? (
            <Note>Nothing is stored until the file is read and the rows are checked.</Note>
          ) : (
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="text-sm text-text-muted">
                Spendle found all the columns that it needs:
              </span>
              {preview.columns_found.map((column) => (
                <span
                  className="rounded-full border border-positive px-2 py-0.5 text-xs font-semibold text-positive"
                  key={column}
                >
                  {column}
                </span>
              ))}
            </div>
          )}
        </Section>
      )}

      {/* Step 2 (`ACC-R41`, `PPL-R15`, `PPL-R22`, `VNM-R10`): the first rows, the five counts and the
          press that stores them. Nothing is stored until that press (`ACC-R45`). */}
      {!chosen || preview === null || report !== null ? null : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-4 text-lg font-semibold">2. Check the first rows</h2>
          {/* `VNM-R10`: a statement's two balances are not rows of the file, so they stand in a band of
              their own above the preview — what the month opened with, and the balance the import will
              keep as the account's. */}
          {preview.statement_last_day === null ? null : (
            <div className="mb-4 flex flex-wrap gap-6 rounded-md border border-line p-4">
              {preview.beginning_balance_minor === null ||
              preview.statement_first_day === null ? null : (
                <span className="flex flex-col gap-1">
                  <span className="text-xs text-text-muted">
                    {`Balance on ${postedWords(preview.statement_first_day)}`}
                  </span>
                  <span className="text-sm tabular-nums">
                    {money(preview.beginning_balance_minor, currency, false)}
                  </span>
                </span>
              )}
              {preview.snapshot_balance_minor === null ||
              preview.snapshot_balance_date === null ? null : (
                <span className="flex flex-col gap-1">
                  <span className="text-xs text-text-muted">
                    {`Balance on ${postedWords(preview.snapshot_balance_date)}`}
                  </span>
                  <span className="text-sm tabular-nums">
                    {money(preview.snapshot_balance_minor, currency, false)}
                  </span>
                </span>
              )}
              {preview.snapshot_balance_minor === null ? null : (
                <span className="flex flex-col gap-1">
                  <span className="text-xs text-text-muted">After the import</span>
                  <span className="text-sm">
                    {`Spendle keeps ${money(
                      preview.snapshot_balance_minor,
                      currency,
                      false,
                    )} as the balance of this account.`}
                  </span>
                </span>
              )}
            </div>
          )}
          <Totals equal>
            <TotalsItem label="To add" value={String(preview.to_add)} />
            <TotalsItem label="Fee rows" value={String(preview.fee_rows)} />
            <TotalsItem label="Already in Spendle" value={String(preview.duplicates)} />
            <TotalsItem label="Not complete" value={String(preview.not_completed)} />
            <TotalsItem label="Rejected" value={String(preview.rejected)} />
          </Totals>
          <Note>
            {`${String(preview.rows_in_the_file)} rows in the file, of which ${String(
              preview.will_be_stored,
            )} will be stored. Nothing is stored yet.`}
          </Note>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[40rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {["Date", "Description", "Amount", "Spendle will"].map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((row) => (
                  <tr key={`${String(row.line)}-${String(row.is_a_fee_row)}`}>
                    <td className="border-b border-line p-2">
                      {row.posted_date === null ? "—" : postedWords(row.posted_date)}
                    </td>
                    <td className="border-b border-line p-2">
                      <span className="block font-semibold">{row.description}</span>
                      {row.payee === null || row.payee === row.description ? null : (
                        <span className="block text-xs text-text-muted">{row.payee}</span>
                      )}
                    </td>
                    <td className="border-b border-line p-2 text-right">
                      {row.amount_minor === null ? "—" : money(row.amount_minor, currency)}
                    </td>
                    {/* `PPL-R15`, `PPL-R22`, `PPL-R17`: what Spendle will do with this line, in the
                        answer's own words. */}
                    <td className="border-b border-line p-2">{willWords(row)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Button disabled={busy} onClick={() => store.mutate()}>
              {`Import ${String(preview.will_be_stored)} rows`}
            </Button>
            <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
              Cancel
            </Link>
            {/* `docs/mocks/phase-23-paypal/states.html`: while the server reads the file the press
                stands and is not available, and the sentence says what is being read. */}
            {store.isPending && file !== null ? (
              <Note>
                {`Spendle reads ${file.name}. This can take a minute for a large file.`}
              </Note>
            ) : null}
          </div>
        </Section>
      )}
    </div>
  );
}
