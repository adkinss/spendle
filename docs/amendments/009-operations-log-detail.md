# Detailed logging: the fifth setting an Owner may change

**Status: approved on 2026-12-05 by the user, who chose option (a) of the two questions this proposal
put to them.** `specs/009-operations.md` is amended in the same change that approves this file:
`OPS-R32` and `OPS-R35` name **five** settings rather than four, the fifth being detailed logging.
`OPS-R38` does not change, and neither does any scenario — `OPS-S25` reads "the four settings" and
becomes "the settings", and `OPS-S30` already asks for exactly the behaviour this file describes.

---

## 1. What the specification said, and where it disagreed with itself

`OPS-R38`:

> A raise in log detail for debugging SHALL be a setting that an Owner can turn on, SHALL be recorded
> in the audit trail, and SHALL still redact credentials.

`OPS-R35`:

> The settings SHALL be readable by every member, and only the four of `OPS-R32` SHALL be changeable,
> so no hidden setting can change behaviour without a record.

`OPS-R32` names the four: the household name, the display time zone, the daily sync hour and the
backup hour. Detailed logging is not among them, so a screen that drew a switch for it would be
drawing a setting the specification says cannot be changed — and a route that accepted it would be
accepting what `OPS-R35` forbids. The intent of `R35` is not "four", it is the clause after the comma:
**no setting changes behaviour without a record**. `R38`'s logging switch is not an exception to that
intent; it is one more thing that must be a record, which is what `R38` itself asks for.

`OPS-S25` inherits the wording — "all three see the four settings" — so it moves with `R32` and `R35`.

---

## 2. What is amended, and what deliberately is not

**Amended**

- **`OPS-R32`** names five settings: the household name, the display time zone, the daily sync hour,
  the backup hour, and detailed logging (on or off, off by default).
- **`OPS-R35`** says "only the settings of `OPS-R32` SHALL be changeable", so the count is stated once,
  in the requirement that owns the list.
- **`OPS-S25`** says "the settings" rather than "the four settings", and keeps its role half: a Member
  and a Viewer are refused by role when they attempt a change.

**Not amended**

- **`OPS-R38`** as written. Its three clauses are exactly the behaviour: it is a setting, it is audited,
  and credentials are still redacted. `OPS-R37`'s normal level is untouched: credential redaction is
  unconditional at every level, and what `detail` adds is the household figures `R37` leaves out.
- **`OPS-R37`**. Its "SHALL NOT contain a transaction description, an amount, an account name or an
  institution name at their normal level" is the level the switch raises, and it stays the default.
- **`OPS-R34`**. A change to any of the five is recorded with the acting member, the old value and the
  new value. Nothing new is needed for the fifth.

---

## 3. What this means for the code, said now rather than discovered

- The household row gains a column for it, `NOT NULL` with a server default of off, so a household that
  already exists is given the safe value rather than a null.
- The column is read by the API and the worker at startup **and** when it changes. The `detail` flag
  `OPS-R38` describes already exists in the logging adapter (`spendle.operations.adapters.logging`), and
  what is missing is who decides it: today it is the container's `LOG_LEVEL`, and after this the
  household's own setting is the switch, with `LOG_LEVEL` as the baseline the container starts at.
- The settings read (`OPS-R32`, `OPS-R35`) returns it to every member, so a Member can see that
  detailed logging is on even though only an Owner may change it.
- The audit record is the same one every other settings change writes (`OPS-R34`), with `old` and `new`
  being `false` and `true`, which is what `OPS-S30` reads.
- **The screen is drawn from this amendment**: `docs/mocks/phase-09-operations/household.html` shows
  all five settings with the switch, and the Member's read-only view of it.

---

## 4. The second question this proposal answered, and the plan's other half

The same review settled how a dump is made, because `OPS-R17`, `R23` to `R26` need one and the plan did
not say. The user chose: **a pinned `postgresql-client-16` from the PostgreSQL apt repository, installed
into the backend image**, so the worker's backup job and the operator's commands call `pg_dump` and
`pg_restore` and the result is a standard dump any operator can restore by hand. That is recorded as
**D20** in `PLAN.md`, with the package added to section 2's dependency list, because a dependency the
approved plan does not name is not one a slice may install.
