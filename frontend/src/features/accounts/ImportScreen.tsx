/**
 * Importing a file: the four steps, and nothing stored until the last of them.
 *
 * `ACC-R39` to `ACC-R43` are the mapping and the rows, `ACC-R44` and `ACC-R45` are the limits and the
 * all-or-nothing write, `ACC-R46` to `ACC-R48` are the duplicate, the report and the account, and
 * `ACC-R49` to `ACC-R53` are the same steps for a file that carries its own account, currency and
 * transactions — a statement, which has nothing to map (decision 8 of the mock sheet).
 *
 * Two things this screen does that are worth saying out loud. It reads the file's *first line* in the
 * browser so the mapping table can name the columns the member's own bank wrote; that is a header and
 * nothing else — every row is the server's to parse (`ACC-R39`'s reader is `adapters/csv_file.py`) —
 * and the preview is the server's answer, which is the check that matters. And it sends the file
 * twice, once for the preview and once to store it, because `ACC-R41`'s "before anything is stored"
 * and `ACC-R45`'s all-or-nothing rule are two separate answers.
 */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { useNavigate } from "react-router";

import {
  type ImportPreviewFacts,
  importCsv,
  importOfx,
  previewImport,
  previewOfx,
  readAccounts,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  Note,
  Section,
  Tile,
  Totals,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { money, postedWords } from "./wording";

/** What a column of the file may be read as, which is `ACC-R39`'s list and an ignore. */
const ROLES: { value: string; label: string }[] = [
  { value: "", label: "Ignored" },
  { value: "posted_date", label: "Posted date" },
  { value: "description", label: "Description" },
  { value: "amount", label: "Amount" },
  { value: "debit", label: "Debit" },
  { value: "credit", label: "Credit" },
  { value: "payee", label: "Payee" },
  { value: "category", label: "Category" },
  { value: "note", label: "Note" },
];

const DATE_FORMATS = ["MM/DD/YYYY", "DD/MM/YYYY", "YYYY-MM-DD"];

/** The name the API's form gives each role, which is not quite the role's own name (`ACC-R39`). */
const FIELD_OF_ROLE: Record<string, string> = {
  posted_date: "date_column",
  description: "description_column",
  amount: "amount_column",
  debit: "debit_column",
  credit: "credit_column",
  payee: "payee_column",
  category: "category_column",
  note: "memo_column",
};

/** The words a bank's export uses for a column, so the suggestion is the name's own. */
const SUGGESTED: { words: string; role: string }[] = [
  { words: "date", role: "posted_date" },
  { words: "description", role: "description" },
  { words: "amount", role: "amount" },
];

/** The first line of a file, split into its columns with the quoting a CSV allows (`ACC-R39`). */
export async function firstLineColumns(file: File): Promise<string[]> {
  const line = (await file.text()).split("\n", 1)[0] ?? "";
  const columns: string[] = [];
  let current = "";
  let quoted = false;
  for (let at = 0; at < line.length; at += 1) {
    const character = line[at];
    if (quoted) {
      if (character === '"' && line[at + 1] === '"') {
        current += '"';
        at += 1;
      } else if (character === '"') {
        quoted = false;
      } else {
        current += character;
      }
    } else if (character === '"') {
      quoted = true;
    } else if (character === ",") {
      columns.push(current);
      current = "";
    } else {
      current += character;
    }
  }
  columns.push(current);
  return columns.map((each) => each.trim()).filter((each) => each !== "");
}

/** A statement carries its own account, currency and transactions, so there is nothing to map. */
function isAStatement(file: File | null): boolean {
  return file !== null && /\.(ofx|qfx)$/i.test(file.name);
}

export function ImportScreen(): JSX.Element {
  const navigate = useNavigate();
  const viewer = useViewer();
  const [accountId, setAccountId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [columns, setColumns] = useState<string[]>([]);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [dateFormat, setDateFormat] = useState("MM/DD/YYYY");
  const [preview, setPreview] = useState<ImportPreviewFacts | null>(null);
  const [refused, setRefused] = useState<string | null>(null);

  const currency = viewer.data?.household.currency ?? "USD";
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const statement = isAStatement(file);

  function theForm(): FormData {
    const form = new FormData();
    if (file !== null) {
      form.set("file", file);
    }
    form.set("account_id", accountId);
    if (!statement) {
      for (const [column, role] of Object.entries(mapping)) {
        if (role !== "") {
          const field = FIELD_OF_ROLE[role];
          if (field !== undefined) {
            form.set(field, column);
          }
        }
      }
      form.set("date_format", dateFormat);
    }
    return form;
  }

  const check = useMutation({
    mutationFn: () => (statement ? previewOfx(theForm()) : previewImport(theForm())),
    onSuccess: (answered) => {
      setPreview(answered);
      setRefused(null);
    },
    onError: (error: unknown) => {
      setPreview(null);
      setRefused(error instanceof ApiError ? error.message : "The file could not be read.");
    },
  });
  const store = useMutation({
    mutationFn: () => (statement ? importOfx(theForm()) : importCsv(theForm())),
    onSuccess: (made) => {
      void navigate("/transactions/import/report", { state: { report: made.report } });
    },
    onError: (error: unknown) => {
      setRefused(error instanceof ApiError ? error.message : "The file could not be read.");
    },
  });

  async function choose(chosen: File | null): Promise<void> {
    setFile(chosen);
    setPreview(null);
    setRefused(null);
    if (chosen === null || isAStatement(chosen)) {
      setColumns([]);
      setMapping({});
      return;
    }
    const written = await firstLineColumns(chosen);
    setColumns(written);
    const suggested: Record<string, string> = {};
    for (const column of written) {
      suggested[column] =
        SUGGESTED.find((each) => column.toLowerCase().includes(each.words))?.role ?? "";
    }
    setMapping(suggested);
  }

  const names = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one.name]));
  const accountName = names.get(accountId) ?? accountId;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Import a file</h1>
        <p className="mt-1 text-sm text-text-muted">
          Bring transactions in from a CSV, OFX or QFX file, into one account you choose.
        </p>
      </div>

      {refused === null ? null : <Banner title={refused} tone="alert" />}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">
          {statement ? "1. Choose the file and the account" : "1. Choose the file and the account"}
        </h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Field
            label="Into this account"
            htmlFor="imp-account"
            hint="An import targets one account, chosen here (ACC-R48). Archived accounts are not offered."
          >
            <select
              className={inputClass()}
              id="imp-account"
              value={accountId}
              onChange={(event) => setAccountId(event.target.value)}
            >
              <option value="">Choose an account…</option>
              {(accounts.data?.accounts ?? []).map((one) => (
                <option key={one.id} value={one.id}>
                  {`${one.name} — ${one.type} · ${one.visibility}`}
                </option>
              ))}
            </select>
          </Field>
          <Field
            label="The file"
            htmlFor="imp-file"
            hint="Read from this computer. A file is at most 5 MB and 20,000 rows, and a larger one is refused whole (ACC-R44)."
          >
            <input
              className={inputClass()}
              id="imp-file"
              type="file"
              onChange={(event) => void choose(event.target.files?.[0] ?? null)}
            />
          </Field>
        </div>
        <Note>
          {statement
            ? "A statement names its own account and currency, so there is nothing to map (ACC-R49)."
            : "A table of rows has to be mapped: which column is the date, which is the description, and which carries the amount (ACC-R39)."}
        </Note>
      </Section>

      {statement || columns.length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">2. Match the columns</h2>
          <table className="w-full min-w-[32rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Column in the file", "Read as"].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {columns.map((column) => (
                <tr key={column}>
                  <td className="border-b border-line p-2 font-semibold">{column}</td>
                  <td className="border-b border-line p-2">
                    <label className="sr-only" htmlFor={`read-${column}`}>
                      {`Read ${column} as`}
                    </label>
                    <select
                      className={inputClass()}
                      id={`read-${column}`}
                      value={mapping[column] ?? ""}
                      onChange={(event) =>
                        setMapping({ ...mapping, [column]: event.target.value })
                      }
                    >
                      {ROLES.map((role) => (
                        <option key={role.value} value={role.value}>
                          {role.label}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <Field
              label="Date format"
              htmlFor="imp-format"
              hint="The day-first answer is the one where the format alone is ambiguous. A date that does not match rejects its row with its line and is never guessed (ACC-R40)."
            >
              <select
                className={inputClass()}
                id="imp-format"
                value={dateFormat}
                onChange={(event) => setDateFormat(event.target.value)}
              >
                {DATE_FORMATS.map((format) => (
                  <option key={format} value={format}>
                    {format}
                  </option>
                ))}
              </select>
            </Field>
          </div>
          <Note>
            One signed amount column, or a debit and a credit pair — either is read here. The optional
            columns are a payee, a category and a memo (`ACC-R39`).
          </Note>
        </Section>
      )}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">3. Check the rows, then import</h2>
        <div className="flex flex-wrap gap-2">
          <Button
            disabled={file === null || accountId === "" || check.isPending}
            onClick={() => check.mutate()}
          >
            Check the file
          </Button>
        </div>

        {preview === null ? (
          <Note>
            Nothing is stored until the file is read and the rows are checked (`ACC-R41`).
          </Note>
        ) : (
          <>
            <Totals equal>
              <Tile label="Rows in the file" value={String(preview.rows_in_the_file)} />
              <Tile label="Accepted" value={String(preview.accepted)} />
              <Tile label="Restored" value={String(preview.restored)} />
              <Tile label="Duplicates" value={String(preview.duplicates)} />
              <Tile label="Rejected" value={String(preview.rejected)} />
            </Totals>
            <Note>
              {`${preview.will_be_stored} will be stored, and nothing is stored yet (ACC-R41). A row whose account and fingerprint, or whose account and source id, a live row already holds is counted as a duplicate and not written again (ACC-R46); a row whose identity only a row whose delete is in force holds is brought back instead (ACC-R56).`}
            </Note>
            {preview.file_account_id === null ? null : (
              <Note>
                {`${preview.file_name} names account ${preview.file_account_id}, in ${preview.file_currency ?? "the household's currency"} (ACC-R49).`}
              </Note>
            )}
            <table className="mt-4 w-full min-w-[40rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {["Line", "Posted date", "Amount", "Description"].map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((shown) => (
                  <tr key={shown.line}>
                    <td className="border-b border-line p-2">{shown.line}</td>
                    <td className="border-b border-line p-2">
                      {shown.refused === null
                        ? postedWords(shown.posted_date ?? "")
                        : shown.refused}
                    </td>
                    <td className="border-b border-line p-2 text-right">
                      {shown.amount_minor === null ? "—" : money(shown.amount_minor, currency)}
                    </td>
                    <td className="border-b border-line p-2">{shown.description ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <Button
                disabled={store.isPending || preview.will_be_stored === 0}
                onClick={() => store.mutate()}
              >
                {`Import ${String(preview.will_be_stored)} rows into ${accountName}`}
              </Button>
              <Note>
                The {preview.will_be_stored} rows either all store or none do, in one transaction
                (`ACC-R45`). When it is done the report names what happened to every row (`ACC-R47`).
              </Note>
            </div>
          </>
        )}
      </Section>
    </div>
  );
}
