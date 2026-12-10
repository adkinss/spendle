/**
 * Importing a file, and what became of it: the four steps of `import.html` and the report of
 * `import-report.html`.
 *
 * `ACC-R39` to `ACC-R43` are the mapping and the rows, `ACC-R44` and `ACC-R45` are the limits and the
 * all-or-nothing write, `ACC-R46` to `ACC-R48` are the duplicate, the report and the account, `ACC-R56`
 * is the row a file brings back — the count the report and the preview each show apart from the
 * duplicates — and `ACC-R49` to `ACC-R53` are the same four steps for a statement that carries its own
 * account and currency. The report is the answer to the import that was just made — no route reads a report back
 * — so this file drives both screens through the router the way a member does.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mount } from "../../test/mount";
import { ImportReportScreen } from "./ImportReportScreen";
import { ImportScreen } from "./ImportScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    created_at: "2026-11-29T12:00:00+00:00",
  },
  member: SAM,
  time_zone: "UTC",
};

const REWARDS = {
  id: "a-1",
  name: "Rewards Card",
  reported_name: null,
  type: "CREDIT_CARD",
  institution_name: "Northfield Bank",
  owner_member_id: "m-1",
  visibility: "SHARED",
  status: "ACTIVE",
  linked: false,
  opening_balance_minor: 0,
  created_at: "2026-11-29T12:00:00+00:00",
  balance: null,
};

const A_CSV = [
  "Transaction Date,Description,Amount,Payee,Memo",
  "02/11/2026,SQ *COFFEE CO.,-18.40,Coffee Co,card 4471",
  "07/11/2026,CORNER STORE,-9.10,,",
].join("\n");

const PREVIEW = {
  file_name: "northfield-nov-2026.csv",
  account_id: "a-1",
  rows_in_the_file: 118,
  shown: 2,
  rows: [
    {
      line: 2,
      as_the_file_reads: "02/11/2026,SQ *COFFEE CO.,-18.40",
      posted_date: "2026-11-02",
      amount_minor: -1840,
      description: "SQ *COFFEE CO.",
      payee: "Coffee Co",
      note: "card 4471",
      refused: null,
    },
    {
      line: 7,
      as_the_file_reads: "31/02/2026,CORNER STORE,-9.10",
      posted_date: null,
      amount_minor: -910,
      description: "CORNER STORE",
      payee: null,
      note: null,
      refused: "31/02/2026 is not a date that exists.",
    },
  ],
  accepted: 116,
  duplicates: 1,
  restored: 0,
  rejected: 1,
  will_be_stored: 116,
  file_account_id: null,
  file_currency: null,
};

const STORED_ROW = {
  id: "t-9",
  account_id: "a-1",
  posted_date: "2026-11-26",
  amount_minor: -8900,
  description: "SQ *HARBOUR CYCLE",
  payee: null,
  note: null,
  category_id: null,
  origin: "IMPORT",
  source_id: null,
  fingerprint: "abc",
  excluded_from_reports: false,
  created_at: "2026-11-28T09:04:00+00:00",
  deleted_at: null,
  transfer_link_id: null,
  import_file_name: "northfield-nov-2026.csv",
  imported_by_member_id: "m-1",
};

/** `ACC-R56`: a row the account held only as deleted, which a reimport brought back. */
const RESTORED_ROW = {
  ...STORED_ROW,
  id: "t-3",
  posted_date: "2026-11-03",
  amount_minor: -900,
  description: "The one deleted",
};

const REPORT = {
  file_name: "northfield-nov-extra.csv",
  account_id: "a-1",
  imported_at: "2026-11-29T09:31:00+00:00",
  imported_by_member_id: "m-1",
  rows_in_the_file: 10,
  imported: 8,
  restored: 0,
  duplicates: 1,
  rejected: 1,
  rejected_rows: [
    {
      line: 34,
      as_the_file_reads: "31/02/2026, CORNER STORE, -9.10",
      reason: "31 February 2026 is not a date that exists.",
    },
  ],
  restored_rows: [],
  duplicate_rows: [
    {
      line: 41,
      as_the_file_reads: "26/11/2026, SQ *HARBOUR CYCLE, -89.00",
      already_stored: STORED_ROW,
    },
  ],
  file_account_id: null,
  file_currency: null,
};

/** The two screens on their own routes, so the import may walk to its report. */
function theScreens(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": { body: { accounts: [REWARDS] } },
    ...routes,
  });
}

function atTheImport(): ReturnType<typeof mount> {
  return mount(
    [
      { path: "/transactions/import", element: <ImportScreen /> },
      { path: "/transactions/import/report", element: <ImportReportScreen /> },
    ],
    { at: "/transactions/import" },
  );
}

/**
 * The account the file goes into.
 *
 * The accounts list is a read of its own, so its options are not there the moment the select is: a
 * test waits for the one it is going to choose, and a select changed before its option exists keeps
 * the value it had.
 */
async function chooseTheAccount(): Promise<void> {
  await screen.findByRole("option", { name: "Rewards Card — CREDIT_CARD · SHARED" });
  fireEvent.change(screen.getByLabelText("Into this account"), { target: { value: "a-1" } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("importing a file", () => {
  it("ACC-R39 ACC-R41 maps the file's own columns and previews the rows it would store", async () => {
    const api = theScreens({
      "POST /imports/preview": { body: PREVIEW },
      "POST /imports": { status: 201, body: { report: REPORT } },
    });
    atTheImport();

    await chooseTheAccount();
    fireEvent.change(screen.getByLabelText("The file"), {
      target: { files: [new File([A_CSV], "northfield-nov-2026.csv")] },
    });

    // The mapping is a table of the file's own columns, so a member maps what their bank wrote.
    fireEvent.change(await screen.findByLabelText("Read Transaction Date as"), {
      target: { value: "posted_date" },
    });
    fireEvent.change(screen.getByLabelText("Read Description as"), {
      target: { value: "description" },
    });
    fireEvent.change(screen.getByLabelText("Read Amount as"), { target: { value: "amount" } });
    fireEvent.change(screen.getByLabelText("Read Payee as"), { target: { value: "payee" } });
    fireEvent.change(screen.getByLabelText("Date format"), {
      target: { value: "DD/MM/YYYY" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Check the file" }));

    await waitFor(() => {
      const [asked] = callsTo(api.calls, "/imports/preview");
      expect(asked?.method).toBe("POST");
      expect(asked?.body).toEqual({
        account_id: "a-1",
        file: "northfield-nov-2026.csv",
        date_column: "Transaction Date",
        description_column: "Description",
        amount_column: "Amount",
        payee_column: "Payee",
        date_format: "DD/MM/YYYY",
      });
    });

    // The preview is the first rows as they would be stored, with a rejected row in its place.
    expect(await screen.findByText("SQ *COFFEE CO.")).toBeDefined();
    expect(screen.getByText("2 Nov 2026")).toBeDefined();
    expect(screen.getByText("31/02/2026 is not a date that exists.")).toBeDefined();
    expect(screen.getByText(/116 will be stored/)).toBeDefined();
    // The five counts share one row, each tile as wide as the others (`ACC-R41`).
    const counts = screen.getByText("Rows in the file").closest(".grid");
    expect(counts?.className).toContain("grid-template-columns:repeat(auto-fit,minmax(9rem,1fr))");

    // And the last step names how many rows will be stored, before it applies the rule (`ACC-R45`).
    expect(
      screen.getByRole("button", { name: "Import 116 rows into Rewards Card" }),
    ).toBeDefined();
  });

  it("ACC-R47 ACC-R48 imports the file and reports what became of every row", async () => {
    const api = theScreens({
      "POST /imports/preview": { body: PREVIEW },
      "POST /imports": { status: 201, body: { report: REPORT } },
    });
    atTheImport();

    await chooseTheAccount();
    fireEvent.change(screen.getByLabelText("The file"), {
      target: { files: [new File([A_CSV], "northfield-nov-2026.csv")] },
    });
    fireEvent.change(await screen.findByLabelText("Read Transaction Date as"), {
      target: { value: "posted_date" },
    });
    fireEvent.change(screen.getByLabelText("Read Description as"), {
      target: { value: "description" },
    });
    fireEvent.change(screen.getByLabelText("Read Amount as"), { target: { value: "amount" } });
    fireEvent.click(screen.getByRole("button", { name: "Check the file" }));
    fireEvent.click(await screen.findByRole("button", { name: "Import 116 rows into Rewards Card" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/imports").filter((call) => call.method === "POST");
      expect(made?.body).toEqual({
        account_id: "a-1",
        file: "northfield-nov-2026.csv",
        date_column: "Transaction Date",
        description_column: "Description",
        amount_column: "Amount",
        date_format: "MM/DD/YYYY",
      });
    });

    // The report is the page the import ends on: every count, and every row that did not store.
    expect(await screen.findByRole("heading", { name: "Import report" })).toBeDefined();
    expect(screen.getByText(/northfield-nov-extra.csv into Rewards Card/)).toBeDefined();
    expect(screen.getByText(/by Sam Rivera/)).toBeDefined();
    const importedTile = screen.getByText("Imported").parentElement;
    const rowsTile = screen.getByText("Rows in the file").parentElement;
    expect(within(importedTile as HTMLElement).getByText("8")).toBeDefined();
    expect(within(rowsTile as HTMLElement).getByText("10")).toBeDefined();

    expect(screen.getByText("31 February 2026 is not a date that exists.")).toBeDefined();
    expect(screen.getByText("34")).toBeDefined();
    // A duplicate names the row already stored, so a member can see which one it is (`ACC-R47`).
    expect(screen.getByText(/26 Nov 2026 · -\$89\.00/)).toBeDefined();
    expect(screen.getByText(/from northfield-nov-2026.csv/)).toBeDefined();

    // And the export of the account is at the foot of it (`ACC-R54`, the mock's decision 9).
    const exportLink = screen.getByRole("link", { name: "Export the account as CSV" });
    expect(exportLink.getAttribute("href")).toContain("account_id=a-1");
  });

  it("ACC-R49 sends a statement to the file's own reader, with nothing to map", async () => {
    const api = theScreens({
      "POST /imports/ofx/preview": {
        body: {
          ...PREVIEW,
          file_name: "northfield-nov-2026.qfx",
          file_account_id: "1234567890",
          file_currency: "USD",
        },
      },
    });
    atTheImport();

    await chooseTheAccount();
    fireEvent.change(screen.getByLabelText("The file"), {
      target: { files: [new File(["OFXHEADER:100\n"], "northfield-nov-2026.qfx")] },
    });

    // Nothing to map: the account, the currency and the transactions are the file's own.
    await waitFor(() => {
      expect(screen.queryByLabelText("Date format")).toBeNull();
    });
    fireEvent.click(screen.getByRole("button", { name: "Check the file" }));

    await waitFor(() => {
      const [asked] = callsTo(api.calls, "/imports/ofx/preview");
      expect(asked?.body).toEqual({
        account_id: "a-1",
        file: "northfield-nov-2026.qfx",
      });
    });
    expect(await screen.findByText(/account 1234567890/)).toBeDefined();
    expect(screen.getByText(/USD/)).toBeDefined();
  });

  it("ACC-R45 shows the API's own sentence when the file cannot be read to its end", async () => {
    theScreens({
      "POST /imports/preview": {
        status: 422,
        body: {
          error: {
            code: "file_cannot_be_read",
            message: "The file stops at line 96 inside a quoted field.",
          },
        },
      },
    });
    atTheImport();

    await chooseTheAccount();
    fireEvent.change(screen.getByLabelText("The file"), {
      target: { files: [new File([A_CSV], "broken.csv")] },
    });
    fireEvent.change(await screen.findByLabelText("Read Transaction Date as"), {
      target: { value: "posted_date" },
    });
    fireEvent.change(screen.getByLabelText("Read Description as"), {
      target: { value: "description" },
    });
    fireEvent.change(screen.getByLabelText("Read Amount as"), { target: { value: "amount" } });
    fireEvent.click(screen.getByRole("button", { name: "Check the file" }));

    expect(
      await screen.findByText("The file stops at line 96 inside a quoted field."),
    ).toBeDefined();
    // Nothing was stored, so the last step is not offered at all.
    expect(screen.queryByRole("button", { name: /^Import \d/ })).toBeNull();
  });

  it("says so when a report page is opened without an import behind it", async () => {
    theScreens();
    mount([{ path: "/transactions/import/report", element: <ImportReportScreen /> }], {
      at: "/transactions/import/report",
    });

    expect(await screen.findByText("Nothing to report")).toBeDefined();
    expect(screen.getByRole("link", { name: "Import a file" })).toBeDefined();
  });

  it("ACC-R56 counts a restored row apart from a duplicate, and names the row it is", async () => {
    const previewed = {
      ...PREVIEW,
      rows_in_the_file: 4,
      accepted: 4,
      restored: 2,
      duplicates: 2,
      will_be_stored: 2,
    };
    const reported = {
      ...REPORT,
      rows_in_the_file: 4,
      imported: 0,
      restored: 2,
      duplicates: 2,
      rejected: 0,
      rejected_rows: [],
      restored_rows: [
        {
          line: 3,
          as_the_file_reads: "2026-11-03, The one deleted, -9.00",
          restored: RESTORED_ROW,
        },
        {
          line: 5,
          as_the_file_reads: "2026-11-05, Also back, -12.00",
          restored: {
            ...RESTORED_ROW,
            id: "t-4",
            posted_date: "2026-11-05",
            amount_minor: -1200,
          },
        },
      ],
      duplicate_rows: [],
    };
    theScreens({
      "POST /imports/preview": { body: previewed },
      "POST /imports": { status: 201, body: { report: reported } },
    });
    atTheImport();

    await chooseTheAccount();
    fireEvent.change(screen.getByLabelText("The file"), {
      target: { files: [new File([A_CSV], "northfield-nov-2026.csv")] },
    });
    fireEvent.change(await screen.findByLabelText("Read Transaction Date as"), {
      target: { value: "posted_date" },
    });
    fireEvent.change(screen.getByLabelText("Read Description as"), {
      target: { value: "description" },
    });
    fireEvent.change(screen.getByLabelText("Read Amount as"), { target: { value: "amount" } });
    fireEvent.click(screen.getByRole("button", { name: "Check the file" }));

    // The preview counts the rows it would bring back, apart from the duplicates (`ACC-R41`).
    const previewTile = (await screen.findByText("Restored")).parentElement;
    expect(within(previewTile as HTMLElement).getByText("2")).toBeDefined();
    // And the button counts them, so a file whose rows are all restorable is still pressable.
    fireEvent.click(
      await screen.findByRole("button", { name: "Import 2 rows into Rewards Card" }),
    );

    // The report names a restored row and the row it is (`ACC-R47`, `ACC-R56`).
    expect(await screen.findByRole("heading", { name: "Import report" })).toBeDefined();
    const reportTile = screen.getByText("Restored").parentElement;
    expect(within(reportTile as HTMLElement).getByText("2")).toBeDefined();
    expect(screen.getByRole("heading", { name: "Restored rows — 2" })).toBeDefined();
    expect(screen.getByText("2026-11-03, The one deleted, -9.00")).toBeDefined();
    expect(screen.getByText(/3 Nov 2026 · -\$9\.00/)).toBeDefined();
    // Both restored rows carry the file they first came in through.
    expect(screen.getAllByText(/from northfield-nov-2026\.csv/).length).toBe(2);
  });
});
