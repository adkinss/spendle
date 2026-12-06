# The narration payload: what a bill and an insight contribute to it

**Status: approved on 2026-12-06 by the user, who approved it together with the phase 10 mocks**
(`docs/mocks/phase-10-narration/`). `specs/010-ai-insights.md` is amended in the same change:
`LLM-R12` sends each confirmed bill's category, amount and due date and each open insight's rule,
severity and figures, and `LLM-S09` and `LLM-S10` read as this file writes them. `LLM-R13` does not
change, and neither does any other requirement. The question was put to the user as the first of five in
that phase's plan and accepted with it, which is recorded as **D30** in `PLAN.md`.

---

## 1. What the specification said, and where it disagreed with itself

`LLM-R12`:

> The payload SHALL be built by one function from summary figures only: the month's category totals,
> the forecast's period figures with their labels, the names and amounts of confirmed bills, and the
> text of open insights.

`LLM-R13`:

> The payload SHALL NEVER contain a transaction description, a payee, a note, an account name, an
> institution name, a member name, an internal id, a balance, a login name or a credential.

The two cannot both hold, and the code the two describe is why:

- **A confirmed bill's name is the merchant.** `BIL-R14` prefills a confirmed bill's description from
  the merchant the candidate was detected from, and `ACC-R24` makes that merchant the normalised
  transaction description — the very thing `LLM-R13` forbids. "Broadband", "Netflix", "Car insurance"
  and "Gym" are the names `docs/mocks/phase-08-dashboard/dashboard.html` draws, and every one of them
  is a payee.
- **Two of the six insight sentences begin with that merchant too.** `NEW_REPEATING_CHARGE` and
  `PRICE_INCREASED` open with the merchant's own text ("CLEANPRO has charged $95.00 a month four
  times", "NETFLIX rose from $15.99 to $18.00 a month"), because `INS-R03` asks a sentence to name the
  figures it rests on and the merchant is the subject of the finding.

So a payload built exactly as `LLM-R12` says would carry a payee whenever a household has such a bill,
and `LLM-S10` — which searches the body the fake provider received for a payee — would fail. The intent
of `R13` is not in doubt; it is the sentence after `R12` that has to give way, because `R13` is the one
that says what may leave the machine.

---

## 2. What is amended, and what deliberately is not

**Amended**

- **`LLM-R12`** — the payload is built from summary figures only: the month's category totals, each
  with the category's own name; the forecast's period figures, each with its label; **each confirmed
  bill's category, amount and due date**; and **each open insight's rule, severity and figures**.
- **`LLM-S09`** — the request the fake provider received holds the category totals, the forecast
  figures with their labels, **the bill categories and amounts**, and **the insights' rules and
  figures**.
- **`LLM-S10`** — unchanged in its list, and it gains the sentence that makes it checkable: **no
  merchant, bill name or insight sentence appears in the body either**, because `LLM-R13` forbids the
  text all three are built from.

**Not amended**

- **`LLM-R13`** as written. It is the requirement that wins where the two meet, and nothing is added to
  or taken from its list.
- **`LLM-R14`** to **`R16`**. The Owner still sees the exact body, the body is still the same for the
  same figures and reference date, and the instructions still tell the model to use no figure of its
  own — which now has a second use: a body with no merchant text in it is a body the model cannot
  quote one from.
- **`LLM-R19`**. The amount check is unchanged, and the amendment makes it no weaker: every amount the
  narration may name is still one of the payload's own.
- **The rest of the specification.** No other requirement or scenario mentions a bill's name or an
  insight's sentence.

---

## 3. What this means for the code, said now rather than discovered

- The payload's `bills` entries carry `category`, `amount` and `due`, and no `name`. A bill whose
  category is unset carries no category either, rather than falling back to its description.
- The payload's `insights` entries carry `rule`, `severity` and a list of labelled figures, and no
  `explanation`. The sentence stays where it belongs: on the Insights screen, drawn from `007`'s own
  store, which is where a member reads it.
- `LLM-S10`'s test searches the body the fake provider received for each forbidden field, and adds the
  three merchant-derived texts to that search: a bill name, a candidate label and an insight sentence.
- **The screens are drawn from this amendment**: `docs/mocks/phase-10-narration/preview.html` shows the
  body with `category`/`amount`/`due` for the bills and `rule`/`severity`/`figures` for the insights,
  and its "never in it" list names the merchant text as the reason.

---

## 4. The alternative not taken, and why

**Send the names and sentences and weaken `R13`** — the second option put to the user — would have kept
`R12` as written and narrowed the forbidden list to raw transaction fields. It was not taken because the
household's own rule is that a payee never leaves the machine, and "a name the household typed" is a
payee once it has been prefilled from the merchant: a reviewer would have had to trust that every
household renames its bills. **Replacing the names with neutral labels** ("bill 1", "bill 2") was the
third option and was not taken either, because a summary that cannot say *what* the largest bill is has
little left to say, while the category, the amount and the due date carry the substance of it.
