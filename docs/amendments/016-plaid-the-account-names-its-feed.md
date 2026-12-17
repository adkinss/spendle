# An amendment to `003-simplefin.md`: an account's page can read which connection feeds it

**Status: drafted on 2026-12-16 for slice 27.8d of `PLAN.md` (D73). APPROVED by the user on 2026-12-16 and applied to `specs/003-simplefin.md` (`SYN-R63`, `SYN-S65`).** Nothing
in `specs/` had changed when it was drafted; it was applied after the approval. The user chose this shape on 2026-12-16 when asked
how the account page learns its feed: *a small read route in the sync area, readable by anyone who may read
the account, with the amendment first.*

---

## 1. Why

`SYN-R62` says the account's page SHALL name the switch-over date and the connection that fed the account
before. No route answers that today. `AccountFacts` holds only `linked: bool`, and the connections read is
for an `ACTIVE` Owner alone (`SYN-R01`), so a Member or a Viewer who may read the account cannot learn which
connection feeds it. The accounts area cannot import the sync area, so the answer belongs to the sync area.

## 2. The behaviour proposed

- **SYN-R63 (new).** `GET /api/accounts/{account_id}/feed` SHALL answer, for any `ACTIVE` member who may read
  the account (`ACC-R11`), what feeds it. An account the member may not read, and an account that does not
  exist, SHALL get the same `404`. The answer SHALL be `{"feed": null}` for an account that no live
  connection feeds, and otherwise `{"feed": {...}}` holding exactly:
  - `connection_id`, `connection_name` and `service` of the connection that feeds it;
  - `switch_over_date`, or none for a mapping that has no date;
  - `switched_from`, which is `{connection_id, connection_name, service}` of the connection that fed it
    before, or none. A connection that was removed since SHALL still be named by the name it had;
  - `skipped_before_the_switch`, the sum of `before_the_switch` over the runs of the feeding connection.
  The answer SHALL hold no credential, no cursor, no Item id and no account number (`SYN-R11`).
- **SYN-S65 (new)** *(R62, R63)* GIVEN *Joint Checking* moved from a SimpleFIN connection to a Plaid
  connection with a switch-over date of 2026-11-30 and a first sync that counted 31 rows *before the switch*,
  WHEN a `MEMBER` who may read the account reads its feed, THEN the answer names the Plaid connection, the
  SimpleFIN connection that read it before, the date and 31; and WHEN the account is private and the member
  may not read it, THEN the answer is the `404` of an account that is not there; and GIVEN an account that
  nothing feeds, THEN the answer is `{"feed": null}`.

## 3. Choices that are the user's

1. **A `MEMBER` or a `VIEWER` learns the names of two connections** and their service. They cannot read the
   connections list today. The names are household configuration, not a secret, and the account's own page
   already says *Institution*. If the user prefers, the answer can hold the service words alone for a member
   who is not an Owner.
2. **The count is per connection, not per account.** A run counts rows for a connection, and a connection can
   feed several accounts. The line therefore reads *31 transactions skipped by this connection*, never
   *by this account*. A per-account count would need a column on `sync_runs` or a new table.
3. **The drawing's line *reads this account since 12 Nov 2026* is not drawn.** No date of the mapping is
   stored (`reported_at` is the last time the source reported the account). The switch-over date is the
   nearest stored fact and the page names that. Storing the day of the mapping is a column `0037` could add;
   it is not proposed here.

## 4. What this does not do

It changes no write, no run, no migration and no existing answer. It adds one read and one sentence on the
account's page, drawn from `docs/mocks/phase-27-plaid/account-feed.html` with the line of item 3 removed.
The frontend half is slice 27.8d, after this amendment is approved and applied to `specs/003-simplefin.md`
(`SYN` + 1 requirement and 1 scenario, so the scenario total moves 577 → 578 plus whatever `ACC-S85` has
already moved).
