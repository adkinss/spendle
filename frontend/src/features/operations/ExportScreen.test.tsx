/**
 * Settings → Export: everything a member may read, as one ZIP (`OPS-R27` to `OPS-R31`).
 *
 * The page is a list and a link, and both are claims. The list is `OPS-R27`'s twelve files and `OPS-R30`'s
 * README, named exactly as the archive names them, because what a member reads here is what they go
 * looking for in the ZIP. `OPS-S23` is the half that differs by role: an Owner's page lists the three
 * files an Owner's export adds — the members, the settings and the trail — and a Member's page does not
 * name them at all, rather than showing them and refusing. `OPS-R30` is the panel that says what is
 * never in any of it. The download itself is `OPS-R27`'s link to the API's one export route, which is
 * why the control is a link: the browser saves the file, and no page holds a copy of it.
 */
import { screen, within } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { ExportScreen } from "./ExportScreen";

const SETTINGS = {
  id: "h-1",
  name: "Rivera Household",
  currency: "USD",
  time_zone: "America/New_York",
  created_at: "2026-11-01T12:00:00+00:00",
  sync_hour: 6,
  backup_hour: 3,
  detailed_logging: false,
};

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-01T12:00:00+00:00",
};
const ALEX = { ...SAM, id: "m-2", login_name: "alex", display_name: "Alex Chen", role: "MEMBER" };

function viewerFor(member: typeof SAM): {
  household: typeof SETTINGS;
  member: typeof SAM;
  time_zone: string;
} {
  return { household: SETTINGS, member, time_zone: SETTINGS.time_zone };
}

/** `OPS-R27`: the thirteen files every member's export holds, in the requirement's own order. */
const EVERYONES_FILES = [
  "accounts.csv",
  "balance-snapshots.csv",
  "transactions.csv",
  "splits.csv",
  "transfer-links.csv",
  "paid-through-links.csv",
  "categories.csv",
  "rules.csv",
  "tags.csv",
  "transaction-tags.csv",
  "bills.csv",
  "bill-occurrences.csv",
  "price-history.csv",
];

/** `OPS-R29`: the three an Owner's export adds. */
const AN_OWNERS_FILES = ["members.csv", "settings.csv", "audit-trail.csv"];

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the export screen", () => {
  it("OPS-S21 OPS-R27 OPS-R30 names the twelve files and the README, and downloads them as one ZIP", async () => {
    stubApi({ "GET /me": { body: viewerFor(ALEX) } });
    mountScreen(<ExportScreen />);

    const panel = (await screen.findByRole("heading", { name: "Download your data" })).closest(
      "section",
    );
    expect(panel).not.toBeNull();
    for (const file of [...EVERYONES_FILES, "README.txt"]) {
      expect(within(panel as HTMLElement).getByText(file)).toBeTruthy();
    }
    // One control, and it is a link: a download is the browser's to make (`ACC-R55`'s pattern).
    const download = within(panel as HTMLElement).getByRole("link", { name: "Download" });
    expect(download.getAttribute("href")).toBe("/api/export");
    // The sentence under the heading is the approved one, and the two-archive line is gone with it.
    expect(screen.getByText(/Everything you can see in Spendle/)).toBeTruthy();
    expect(screen.queryByText(/same rows in the same order/)).toBeNull();
  });

  it("OPS-S23 OPS-R29 lists the three files an Owner's export adds, marked as an Owner's", async () => {
    stubApi({ "GET /me": { body: viewerFor(SAM) } });
    mountScreen(<ExportScreen />);

    await screen.findByRole("heading", { name: "Download your data" });
    // The role arrives with `/me`, so the test waits for the page to know who is reading it before
    // counting the rows an Owner alone is offered.
    await screen.findByText(/Read as Sam Rivera/);
    // Defect 2 of section 8: the role is the word a member reads, not the API's code.
    expect(screen.getByText(/Read as Sam Rivera \(Owner\)/)).toBeTruthy();
    expect(screen.queryByText(/\(OWNER\)/)).toBeNull();
    const marked = screen.getAllByText("Owners only");
    expect(marked).toHaveLength(3);
    for (const file of AN_OWNERS_FILES) {
      expect(screen.getByText(file)).toBeTruthy();
    }
    expect(screen.getByText(/members\.csv/).closest("li")?.textContent).toContain("Owners only");
    // What a file is a copy of, in the sentence section 5.3 approved for it.
    expect(screen.getByText(/A file is a copy of what you may read/)).toBeTruthy();
  });

  it("OPS-R29 a Member's list is the thirteen files they get, with nothing shown and refused", async () => {
    stubApi({ "GET /me": { body: viewerFor(ALEX) } });
    mountScreen(<ExportScreen />);

    const panel = (await screen.findByRole("heading", { name: "Download your data" })).closest(
      "section",
    );
    // The three files an Owner's export adds are not on the page at all, rather than greyed out: a
    // Member's export must not read like an Owner's with three things missing.
    expect(within(panel as HTMLElement).getAllByRole("listitem")).toHaveLength(
      EVERYONES_FILES.length + 1,
    );
    for (const file of AN_OWNERS_FILES) {
      expect(screen.queryByText(file)).toBeNull();
    }
    expect(screen.queryByText("Owners only")).toBeNull();
  });

  it("OPS-R30 says what is never in an export, whatever else it holds", async () => {
    stubApi({ "GET /me": { body: viewerFor(SAM) } });
    mountScreen(<ExportScreen />);

    await screen.findByRole("heading", { name: "Never included" });
    for (const never of [
      "Passwords",
      "Sign-in sessions",
      "Invite and reset links",
      "Your bank login",
      "The encryption key",
    ]) {
      expect(screen.getByText(never)).toBeTruthy();
    }
    // Section 5.3 removed the pill beside each line, so the list is words and nothing else.
    expect(screen.queryByText("Never")).toBeNull();
  });

  it("draws the two columns level, with the title and its sentence above them", async () => {
    stubApi({ "GET /me": { body: viewerFor(SAM) } });
    mountScreen(<ExportScreen />);

    // No requirement covers where a panel sits, and jsdom lays nothing out, so this holds the
    // *cause* of the two columns' tops falling level — `docs/mocks/phase-09-operations/export.png`
    // holds their pixels. The page's own title and the sentence under it stand above the grid
    // rather than inside its left column, and each column begins with a panel, so neither column
    // has a heading stacked over it that the other has not got. A title moved back inside a column
    // pushes that column's panel down while the other column's stays at the grid's top.
    const title = await screen.findByRole("heading", { name: "Export" });
    const download = screen
      .getByRole("heading", { name: "Download your data" })
      .closest("section") as HTMLElement;
    const never = screen
      .getByRole("heading", { name: "Never included" })
      .closest("section") as HTMLElement;
    const left = download.parentElement as HTMLElement;
    const right = never.parentElement as HTMLElement;
    const grid = left.parentElement as HTMLElement;

    // The two columns are the grid's own two children, in this order.
    expect(grid).toBe(right.parentElement);
    expect(Array.from(grid.children)).toEqual([left, right]);
    // Each column's first child is its panel, so both start at the grid's own top.
    expect(left.firstElementChild).toBe(download);
    expect(right.firstElementChild).toBe(never);
    // The title and its sentence are outside that grid, above it.
    expect(grid.contains(title)).toBe(false);
    expect(title.parentElement).toBe(grid.parentElement);
  });
});
