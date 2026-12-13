/**
 * Settings → Connections → one connection → **Import file**: a PayPal activity file, read once to be
 * checked and once to be stored (`PPL-R20` to `PPL-R23`).
 *
 * `docs/mocks/phase-23-paypal/import-file.html` is the approved drawing and
 * `docs/mocks/phase-23-paypal/states.html` draws the two states this page has while it works — an
 * import in flight, and the report it ends with. What only this page can be held to is what the two
 * acts send and what the answer is drawn as: the file goes to the connection's own two addresses and
 * carries nothing else (`PPL-R20`, `PPL-R21` — there is no mapping to ask for), the columns the file
 * has are named from the answer (`PPL-R21`), the five counts and the preview's own column are the
 * answer's facts (`ACC-R41`, `PPL-R15`, `PPL-R22`), and the report is the answer to the import
 * (`ACC-R47`, `PPL-R23`).
 *
 * Whether a file without a column is refused whole, whether a date in another form rejects its row
 * and whether a row the account already holds is a duplicate are the reader's and the server's
 * (`PPL-S23` to `PPL-S25`), and they are `backend/tests/unit/sync/test_activity_file.py`'s. What is
 * here is the page's own half: that it prints those answers rather than inventing one, and that a
 * connection with no account chosen is told to choose one first (`PPL-S22`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
import { ImportFileScreen } from "./ImportFileScreen";
import { connectionsRoutes } from "./routes";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-03T12:00:00+00:00",
};
const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    sync_hour: 6,
    created_at: "2026-11-03T12:00:00+00:00",
  },
  member: SAM,
  time_zone: "UTC",
};

/** `PPL-R04`, `SYN-R58`: the connection by file the drawing's own example imports through. */
const ALEXS_PAYPAL = {
  id: "c-1",
  name: "Alex's PayPal",
  service: "PAYPAL",
  way: "FILE",
  state: "ACTIVE",
  // What the server writes for a PayPal connection in this state (`PPL-R19`): its own word for
  // PayPal. That it says nothing about the way is the gap this slice records.
  state_text: "Everything is working. Spendle checks PayPal once a day.",
  created_by_member_id: "m-1",
  created_at: "2026-11-03T12:00:00+00:00",
  last_successful_sync_at: null,
  last_attempt_at: null,
  last_attempt_outcome: null,
};

/** `SYN-R15`: the one account the connection feeds, which is where a file's rows go (`PPL-R20`). */
const THE_ACCOUNT = {
  id: "a-1",
  name: "Alex's PayPal",
  reported_name: null,
  type: "WALLET",
  institution_name: "PayPal",
  owner_member_id: "m-1",
  visibility: "SHARED",
  status: "ACTIVE",
  linked: true,
  opening_balance_minor: 0,
  created_at: "2026-11-03T12:00:00+00:00",
  balance: null,
};

/** The connection's own reported account, mapped, which is the one a file feeds (`PPL-R20`). */
const REPORTED = {
  connection_id: "c-1",
  reported_by: "Alex's PayPal",
  last_reported_at: "2026-11-03T12:00:00+00:00",
  counts: { reported: 1, mapped: 1, ignored: 0, not_tracked: 0, duplicates: 0 },
  accounts: [
    {
      id: "r-1",
      source_account_id: "USD",
      conn_id: "c-1",
      name: "PayPal balance",
      currency: "USD",
      state: "MAPPED",
      spendle_account_id: "a-1",
      reported_at: "2026-11-03T12:00:00+00:00",
      no_longer_reported: false,
      duplicate_of_connection_id: null,
    },
  ],
};

/** `PPL-R21`: the ten columns the drawing's file has, the eight required ones and the two optional. */
const COLUMNS_FOUND = [
  "Date",
  "Name",
  "Type",
  "Status",
  "Currency",
  "Gross",
  "Fee",
  "Transaction ID",
  "Subject",
  "Transaction Event Code",
];

/**
 * `PPL-R21` to `PPL-R23`, `ACC-R41`: the drawing's own file, as the server answers for it.
 *
 * The six rows are the six the drawing shows: a purchase, its card funding credit (`PPL-R15`), a
 * payment received, that payment's fee row (`PPL-R14`), a row PayPal has not completed and a row
 * Spendle already holds — the last two with the sentence the answer carries (`PPL-R22`).
 */
const PREVIEW = {
  file_name: "Download.CSV",
  connection_id: "c-1",
  account_id: "a-1",
  columns_found: COLUMNS_FOUND,
  rows_in_the_file: 212,
  shown: 6,
  rows: [
    {
      line: 2,
      what: "ADD",
      posted_date: "2026-11-05",
      description: "Corner Bookshop",
      payee: "Corner Bookshop",
      amount_minor: -4200,
      will_say: null,
      is_a_fee_row: false,
    },
    {
      line: 3,
      what: "ADD_LEFT_OUT_OF_REPORTS",
      posted_date: "2026-11-05",
      description: "Visa ••4412",
      payee: "Visa ••4412",
      amount_minor: 4200,
      will_say: null,
      is_a_fee_row: false,
    },
    {
      line: 4,
      what: "ADD",
      posted_date: "2026-11-04",
      description: "Jordan Lee",
      payee: "Jordan Lee",
      amount_minor: 10000,
      will_say: null,
      is_a_fee_row: false,
    },
    {
      line: 5,
      what: "ADD",
      posted_date: "2026-11-04",
      description: "PayPal fee",
      payee: null,
      amount_minor: -320,
      will_say: null,
      is_a_fee_row: true,
    },
    {
      line: 6,
      what: "SKIP_NOT_COMPLETED",
      posted_date: "2026-11-03",
      description: "Garden Supply Co",
      payee: "Garden Supply Co",
      amount_minor: -1875,
      will_say: "Skip. PayPal has not completed it.",
      is_a_fee_row: false,
    },
    {
      line: 7,
      what: "SKIP_DUPLICATE",
      posted_date: "2026-11-02",
      description: "Northfield Bank",
      payee: "Northfield Bank",
      amount_minor: 25000,
      will_say: "Skip. Spendle has this row.",
      is_a_fee_row: false,
    },
  ],
  to_add: 164,
  fee_rows: 9,
  duplicates: 38,
  not_completed: 7,
  rejected: 3,
  will_be_stored: 173,
};

/** `ACC-R47`, `PPL-R23`: what the import did, and the three lines it could not read. */
const REPORT = {
  file_name: "Download.CSV",
  connection_id: "c-1",
  account_id: "a-1",
  imported_at: "2026-11-27T21:40:00+00:00",
  imported_by_member_id: "m-1",
  rows_in_the_file: 212,
  imported: 164,
  fee_rows: 9,
  duplicates: 38,
  not_completed: 7,
  rejected: 3,
  rejected_rows: [
    {
      line: 14,
      as_the_file_reads: "2026-11-05,…",
      reason: "The date 2026-11-05 is not in the form MM/DD/YYYY.",
    },
    {
      line: 87,
      as_the_file_reads: "…,EUR,…",
      reason: "The row is in EUR. Spendle keeps one currency, USD.",
    },
    {
      line: 150,
      as_the_file_reads: "…,12.3.4,…",
      reason: "The Gross value 12.3.4 is not a number.",
    },
  ],
  duplicate_rows: [],
  run: {
    id: "run-1",
    connection_id: "c-1",
    started_at: "2026-11-27T21:40:00+00:00",
    ended_at: "2026-11-27T21:41:00+00:00",
    outcome: "SUCCEEDED",
    added: 173,
    updated: 0,
    duplicates: 38,
    rejected: 3,
    snapshots: 0,
    error_text: "Imported Download.CSV by Sam Rivera.",
  },
};

/** The file the member chose, which is what both acts send (`PPL-R20`). */
const A_CSV = "Date,Name,Type,Status,Currency,Gross,Fee,Transaction ID\n";

/** The page at its own address, which is the address the table's third act opens (`SYN-R54`). */
const THE_PAGE = "/settings/connections/c-1/import";

function thePage(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  const api = stubApi({
    "GET /me": { body: VIEWER },
    "GET /connections": { body: { connections: [ALEXS_PAYPAL] } },
    "GET /connections/c-1/reported-accounts": { body: REPORTED },
    "GET /accounts": { body: { accounts: [THE_ACCOUNT] } },
    ...routes,
  });
  mountScreen(<ImportFileScreen />, {
    route: "/settings/connections/:connectionId/import",
    at: THE_PAGE,
  });
  return api;
}

/** The file field, chosen the way a browser sends one (`ACC-R48`). */
async function chooseTheFile(): Promise<void> {
  fireEvent.change(await screen.findByLabelText("The file"), {
    target: { files: [new File([A_CSV], "Download.CSV")] },
  });
}

/** The preview, standing: the press that reads the file is pressed and its answer waited for. */
async function checkTheFile(): Promise<void> {
  fireEvent.click(screen.getByRole("button", { name: "Check the file" }));
  await screen.findByText("To add");
  // The read is over when the press that started it is available again — so a test that presses
  // another act next is pressing it against a settled page rather than one mid-read.
  await waitFor(() => {
    const pressing = screen.getByRole("button", { name: "Check the file" });
    expect((pressing as HTMLButtonElement).disabled).toBe(false);
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the Import file page of a connection", () => {
  it("PPL-R20 PPL-R21 names the account the file feeds and asks for no mapping", async () => {
    thePage();

    // `PPL-R20`: the page is one connection's own, and it says where the rows will go — the account
    // that connection feeds, named, with the way to change it.
    expect(await screen.findByRole("heading", { name: "Import a PayPal file" })).toBeDefined();
    expect(
      screen.getByText("Spendle reads the file on this computer and sends nothing to PayPal."),
    ).toBeDefined();
    expect(screen.getByText("PayPal")).toBeDefined();
    expect(screen.getByText("by file")).toBeDefined();
    expect(await screen.findByText("Into this account")).toBeDefined();
    expect(screen.getByText(/Wallet · Shared/)).toBeDefined();
    expect(screen.getByText("The account of this connection. You change it on Edit.")).toBeDefined();
    // The account is a link to itself, and the breadcrumb's own link is the connection (`NAV-R17`).
    expect(
      screen
        .getAllByRole("link", { name: "Alex's PayPal" })
        .map((one) => one.getAttribute("href")),
    ).toEqual(["/settings/connections/c-1", "/accounts/a-1"]);

    // `PPL-R21`: the file is read by its own header, so there is nothing to map and nothing to choose
    // beyond the file itself.
    expect(screen.queryByLabelText(/^Read /)).toBeNull();
    expect(screen.getByLabelText("The file")).toBeDefined();

    // The way back to the list the page was opened from (`docs/mocks/phase-23-paypal/import-file.html`).
    expect(screen.getByRole("link", { name: "Connections" }).getAttribute("href")).toBe(
      "/settings/connections",
    );
  });

  it("PPL-R20 PPL-R21 ACC-R41 sends the file alone, and names the columns it found with the counts", async () => {
    const api = thePage({ "POST /connections/c-1/import/preview": { body: { preview: PREVIEW } } });
    await screen.findByRole("heading", { name: "Import a PayPal file" });

    await chooseTheFile();
    await checkTheFile();

    // `PPL-R20`, `PPL-R21`: one call, carrying the file and nothing else — no account, no mapping, no
    // date format, because the header says all of it.
    const [asked] = callsTo(api.calls, "/connections/c-1/import/preview");
    expect(asked?.method).toBe("POST");
    expect(asked?.body).toEqual({ file: "Download.CSV" });

    // `PPL-R21`: the columns the file has are named, and each one is the file's own word.
    const found = screen.getByText("Spendle found all the columns that it needs:").parentElement;
    for (const column of COLUMNS_FOUND) {
      expect(within(found as HTMLElement).getByText(column)).toBeDefined();
    }

    // `ACC-R41`: the five counts of the approved page, in its own order, before anything is stored.
    const counts: [string, string][] = [
      ["To add", "164"],
      ["Fee rows", "9"],
      ["Already in Spendle", "38"],
      ["Not completed", "7"],
      ["Rejected", "3"],
    ];
    for (const [label, figure] of counts) {
      const tile = screen.getByText(label).parentElement;
      expect(within(tile as HTMLElement).getByText(figure)).toBeDefined();
    }

    // `ACC-R45`: the press says how many rows it will store, and the file's own size is named.
    expect(screen.getByRole("button", { name: "Import 173 rows" })).toBeDefined();
    expect(screen.getByText(/212 rows in the file/)).toBeDefined();
  });

  it("PPL-R15 PPL-R22 ACC-R41 draws the rows and what Spendle will do with each", async () => {
    thePage({ "POST /connections/c-1/import/preview": { body: { preview: PREVIEW } } });
    await screen.findByRole("heading", { name: "Import a PayPal file" });

    await chooseTheFile();
    await checkTheFile();

    // `ACC-R41`: the first rows as they would be, a skipped one in its place, with its date, its
    // description and its amount in the household's own money.
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows[0]?.textContent).toContain("5 Nov 2026");
    expect(rows[0]?.textContent).toContain("Corner Bookshop");
    expect(rows[0]?.textContent).toContain("-$42.00");
    expect(rows[0]?.textContent).toContain("Add");

    // `PPL-R15`: the funding row says before the import that it will not count as income.
    expect(rows[1]?.textContent).toContain("Visa ••4412");
    expect(rows[1]?.textContent).toContain("Add, left out of reports");

    // `PPL-R14`: a fee row is a row of its own, drawn beside the row it belongs to.
    expect(rows[3]?.textContent).toContain("PayPal fee");
    expect(rows[3]?.textContent).toContain("-$3.20");

    // `PPL-R22`, `PPL-R17`: the two rows Spendle will skip, each with the answer's own sentence.
    expect(rows[4]?.textContent).toContain("Skip. PayPal has not completed it.");
    expect(rows[5]?.textContent).toContain("Skip. Spendle has this row.");
  });

  it("PPL-R20 ACC-R47 ACC-R48 imports the file, and ends with the report it answers with", async () => {
    const api = thePage({
      "POST /connections/c-1/import/preview": { body: { preview: PREVIEW } },
      "POST /connections/c-1/import": { status: 201, body: { report: REPORT } },
    });
    await screen.findByRole("heading", { name: "Import a PayPal file" });

    await chooseTheFile();
    await checkTheFile();
    fireEvent.click(screen.getByRole("button", { name: "Import 173 rows" }));

    // `PPL-R20`: the same file, to the connection's own address, and nothing else in the body.
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/import").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/c-1/import")[0]?.body).toEqual({ file: "Download.CSV" });

    // `ACC-R47`, `PPL-R23`: the counts the run recorded, and every line it could not read with the
    // answer's own reason.
    expect(await screen.findByRole("heading", { name: "Import report" })).toBeDefined();
    const counted: [string, string][] = [
      ["Added", "164"],
      ["Fee rows", "9"],
      ["Already in Spendle", "38"],
      ["Not completed", "7"],
      ["Rejected", "3"],
    ];
    for (const [label, figure] of counted) {
      const tile = screen.getByText(label).parentElement;
      expect(within(tile as HTMLElement).getByText(figure)).toBeDefined();
    }
    expect(screen.getByText("The date 2026-11-05 is not in the form MM/DD/YYYY.")).toBeDefined();
    expect(screen.getByText("The row is in EUR. Spendle keeps one currency, USD.")).toBeDefined();
    expect(screen.getByText("The Gross value 12.3.4 is not a number.")).toBeDefined();
    expect(screen.getByText("14")).toBeDefined();

    // `docs/mocks/phase-23-paypal/states.html`: the report's own way out is the connection.
    expect(screen.getByRole("link", { name: "Go to the connection" }).getAttribute("href")).toBe(
      "/settings/connections/c-1",
    );
  });

  it("PPL-R20 PPL-S22 says to choose the account on Edit first when none is chosen", async () => {
    // `PPL-R20`: a connection with no mapped account refuses the file, and the refusal says what to do
    // first — a page that offered the file would be offering an act that cannot be done.
    thePage({
      "GET /connections/c-1/reported-accounts": {
        body: {
          ...REPORTED,
          counts: { reported: 1, mapped: 0, ignored: 0, not_tracked: 1, duplicates: 0 },
          accounts: [{ ...REPORTED.accounts[0], state: "UNMAPPED", spendle_account_id: null }],
        },
      },
    });

    expect(await screen.findByText("Choose the account of this connection first")).toBeDefined();
    expect(
      screen.getByText(
        "Open Edit, and add the PayPal balance as an account. Then you can import a file.",
      ),
    ).toBeDefined();
    expect(screen.queryByLabelText("The file")).toBeNull();
    expect(screen.queryByRole("button", { name: "Check the file" })).toBeNull();
  });

  it("PPL-R21 PPL-S23 shows the server's own sentence when a file has no column, and stores nothing", async () => {
    thePage({
      "POST /connections/c-1/import/preview": {
        status: 422,
        body: {
          error: {
            code: "activity_columns_missing",
            message:
              "This file has no Gross column and no Transaction ID column. Download the file again"
              + " from PayPal in the CSV format. Spendle stored nothing.",
          },
        },
      },
    });
    await screen.findByRole("heading", { name: "Import a PayPal file" });

    await chooseTheFile();
    fireEvent.click(screen.getByRole("button", { name: "Check the file" }));

    // The API's own sentence, and no counts and no preview: a file refused whole has nothing to store
    // and nothing to show (`PPL-R21`, `ACC-R44`).
    expect(
      await screen.findByText(
        "This file has no Gross column and no Transaction ID column. Download the file again from"
        + " PayPal in the CSV format. Spendle stored nothing.",
      ),
    ).toBeDefined();
    expect(screen.queryByText("To add")).toBeNull();
    expect(screen.queryByRole("button", { name: /^Import / })).toBeNull();
  });

  it("PPL-R20 draws the import as in progress while it is, and offers no second press", async () => {
    thePage({
      "POST /connections/c-1/import/preview": { body: { preview: PREVIEW } },
      // A file is read by the server, so the press stands until the answer arrives — which is what the
      // drawing's own in-progress panel is (`docs/mocks/phase-23-paypal/states.html`).
      "POST /connections/c-1/import": {
        afterMs: 300,
        then: { status: 201, body: { report: REPORT } },
      },
    });
    await screen.findByRole("heading", { name: "Import a PayPal file" });

    await chooseTheFile();
    await checkTheFile();
    fireEvent.click(screen.getByRole("button", { name: "Import 173 rows" }));

    const pressing = screen.getByRole("button", { name: "Import 173 rows" });
    await waitFor(() => {
      expect((pressing as HTMLButtonElement).disabled).toBe(true);
    });
    expect(
      screen.getByText("Spendle reads Download.CSV. This can take a minute for a large file."),
    ).toBeDefined();

    // And the report arrives when the server has read it.
    expect(await screen.findByRole("heading", { name: "Import report" })).toBeDefined();
  });

  it("the address the table's third act opens is a route that draws this page", async () => {
    thePage();
    // `SYN-R54`: a connection by file's third act opens the file page of `PPL-R20`, and the route table
    // the application mounts answers at that address with this page.
    mount([{ path: "/settings", children: [connectionsRoutes] }], { at: THE_PAGE });

    expect(await screen.findByRole("heading", { name: "Import a PayPal file" })).toBeDefined();
  });
});
