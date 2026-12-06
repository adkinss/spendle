# Child Specification 010: Optional AI Narration

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `LLM`
- **Status:** draft for the user's approval, 2026-11-28.
- **Owns:** the optional narrated summary of a month, the provider it talks to, what may leave the
  machine, who may see a summary, how an answer is checked before it is shown, and the record each call
  leaves.

---

## 1. Scope

This specification covers one optional feature: a short written summary of the household's month,
produced by a language model the Owner has configured. It adds no finding of its own — it describes
figures that `004`, `006` and `007` already produced.

It does not cover the rules that produce insights (`007`), the dashboard's panels (`008`), or the
SimpleFIN connection (`003`).

**This is the only feature of Spendle that sends anything to a system the household does not own.**

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Narration** — the written summary this feature produces. It is text, never a figure the rest of the
  application reads.
- **Payload** — the exact JSON body sent to the provider, built only from the summary figures of
  section 3.3.
- **Fake provider** — a local HTTP server used only by tests, standing in for the configured service
  (`SPD-R27`).

---

## 3. Requirements

### 3.1 Off by default, and who controls it

- **LLM-R01** Narration SHALL be off in every new install, and SHALL make no outbound request until an
  `ACTIVE` Owner turns it on.
- **LLM-R02** Only an `ACTIVE` Owner SHALL be able to turn narration on or off, or change its settings.
  A `MEMBER` and a `VIEWER` SHALL be refused by role (`IDN-R11`).
- **LLM-R03** The settings SHALL be the base URL, the model name, the API key and a daily limit, which
  defaults to 20 narrations per household per day (`OPS-R32`).
- **LLM-R04** Turning narration on SHALL require the Owner to first see the payload preview of `LLM-R13`
  and to confirm it.
- **LLM-R05** Every change to these settings SHALL be recorded in the audit trail with the acting
  member, and the API key SHALL never be returned by any route after it is saved (`SYN-R11`).

### 3.2 The provider

- **LLM-R06** The provider SHALL be any service that offers an OpenAI-style chat completion endpoint,
  reached by the configured base URL: a public service such as OpenAI or OpenRouter, or a local server
  such as Ollama or llama.cpp running on the household's network.
- **LLM-R07** A base URL whose scheme is `http` SHALL be accepted only when its host is a loopback or a
  private-network address, so a local model works and a public one cannot be used in the clear. This
  follows the same rule as the bank connection (`SYN-R03`).
- **LLM-R08** The API key SHALL be stored encrypted with the key from the environment, exactly as the
  SimpleFIN credential is (`SYN-R09`, `SYN-R10`), and SHALL NOT appear in a log, an error message or an
  audit record (`SYN-R11`).
- **LLM-R09** A call SHALL use a timeout of 30 seconds, SHALL be retried at most once, and a call that
  still fails SHALL leave every other part of the page working (`SPD-R27`).
- **LLM-R10** The household's daily limit SHALL be enforced on the server, and a request beyond it
  SHALL be refused with a message naming when the limit resets.
- **LLM-R11** Narration SHALL use the HTTP client the project already has, and SHALL NOT add a
  provider-specific software library.

### 3.3 What leaves the machine

- **LLM-R12** The payload SHALL be built by one function from summary figures only: the month's
  category totals, the forecast's period figures with their labels, each confirmed bill's category,
  amount and due date, and each open insight's rule, severity and figures. *(Amended on 2026-12-06 by
  `docs/amendments/010-narration-payload-text.md`: a bill's name and an insight's sentence are built
  from the merchant, which `R13` forbids, so neither is sent.)*
- **LLM-R13** The payload SHALL NEVER contain a transaction description, a payee, a note, an account
  name, an institution name, a member name, an internal id, a balance, a login name or a credential.
- **LLM-R14** The Owner SHALL be able to see the exact payload that would be sent, built from the
  household's real figures, before turning the feature on (`LLM-R04`).
- **LLM-R15** The payload SHALL be the same for the same figures and the same reference date, so what
  was sent can be reproduced and read later (`SPD-R19`).
- **LLM-R16** The requirements text sent to the provider SHALL instruct it to use no figure other than
  those in the payload, and the answer SHALL be checked against that rule (`LLM-R19`).

### 3.4 Who sees a summary, and how it is checked

- **LLM-R17** A narration SHALL be produced when a member asks for one, and SHALL be built from that
  member's own figures, so a narration can never describe an account the member may not read
  (`ACC-R12`, `SPD-R12`).
- **LLM-R18** An identical request — the same figures, the same date and the same member — SHALL reuse
  a stored answer for 24 hours rather than call the provider again.
- **LLM-R19** Every money amount in a narration SHALL equal one of the amounts in the payload. A
  narration that names an amount of its own SHALL be discarded whole, and only the rule-based insights
  of `007` SHALL be shown.
- **LLM-R20** A discarded narration SHALL be recorded as discarded with the reason, so a provider that
  invents figures is visible to the Owner (`SPD-R23`).
- **LLM-R21** A narration SHALL be shown as plain text, labelled "AI-generated summary", beside the
  figures it describes, and SHALL NEVER replace a figure, an insight or a forecast (`SPD-R21`).
- **LLM-R22** A narration SHALL name the time it was made and the model that made it, so a reader can
  judge how current it is (`SPD-R24`).
- **LLM-R23** Every member SHALL be able to read a narration of their own figures, including a
  `VIEWER`, and none of them may change a figure through it (`IDN-R12`).

### 3.5 The record each call leaves, and the tests

- **LLM-R24** Each call SHALL be recorded with its time, the member, the model, the token counts, the
  outcome and a fingerprint of the payload — and SHALL NOT record the payload itself or the narration
  (`SYN-R11`).
- **LLM-R25** A discarded narration SHALL be recorded as `DISCARDED` with the reason (`LLM-R20`), and a
  reused answer SHALL NOT be recorded as a call (`LLM-R18`).
- **LLM-R26** Tests SHALL use a local fake provider (`LLM-R27`) and SHALL NEVER reach a real service,
  and no test SHALL require an API key.
- **LLM-R27** The plan SHALL name the fake as an approved stand-in for an outside system we do not
  control (`SPD-R27`): a local HTTP server, built on the standard library, that answers an OpenAI-style
  chat completion request with a normal reply, a reply that invents an amount, a delay beyond the
  timeout, a refusal and a malformed body.
- **LLM-R28** The fake SHALL record the request it received, so a test can show that the payload
  contains no forbidden field of `LLM-R13`.
- **LLM-R29** A real call against a configured provider SHALL be a manual step, documented and never
  part of the automated gate.

---

## 4. Acceptance Scenarios

### 4.1 Off by default, and who controls it

- **LLM-S01** *(R01)* GIVEN a new install, WHEN the narration endpoint is read and the network is
  watched, THEN narration is off and no outbound request has been made.
- **LLM-S02** *(R02)* GIVEN a `MEMBER` and a `VIEWER`, WHEN each attempts to turn narration on or to
  change a setting, THEN each is refused by role and no setting changes.
- **LLM-S03** *(R03, R10)* GIVEN narration on with a daily limit of 20, WHEN 20 narrations have been
  made today, THEN the 21st is refused with a message naming when the limit resets.
- **LLM-S04** *(R04, R14)* GIVEN an Owner turning narration on, WHEN they have not yet seen the payload
  preview, THEN the feature is not enabled; WHEN they have seen it and confirmed, THEN it is enabled.
- **LLM-S05** *(R05, R08)* GIVEN an Owner who saves an API key, WHEN any route is read afterwards, THEN
  no response contains the key; WHEN the stored setting is read directly, THEN it is encrypted; WHEN
  the audit trail is read, THEN the change is recorded and the key is not.

### 4.2 The provider

- **LLM-S06** *(R06, R07)* GIVEN a base URL of `https://api.example.com/v1`, WHEN it is saved, THEN it
  is accepted; GIVEN `http://api.example.com/v1`, THEN it is refused naming the scheme rule; GIVEN
  `http://192.168.1.50:11434/v1`, THEN it is accepted.
- **LLM-S07** *(R09)* GIVEN the fake provider answering after 31 seconds, WHEN a narration is
  requested, THEN the answer is "summary unavailable" within about a minute, one retry was made, and
  every other panel on the page still works.
- **LLM-S08** *(R11)* GIVEN the project's dependency list, WHEN it is read, THEN no provider-specific
  software library appears and the request is made with the library already in use.

### 4.3 What leaves the machine

- **LLM-S09** *(R12)* GIVEN a month with categories, bills and insights, WHEN a narration is requested,
  THEN the request the fake provider received holds the category totals, the forecast figures with
  their labels, the bill categories and amounts, and the insights' rules and figures.
- **LLM-S10** *(R13, R28)* GIVEN the same request, WHEN the received body is searched, THEN it holds no
  transaction description, payee, note, account name, institution name, member name, balance, login
  name or credential — and no merchant, bill name or insight sentence either, because `R13` forbids the
  text all three are built from.
- **LLM-S11** *(R15)* GIVEN the same figures and reference date, WHEN the payload is built twice, THEN
  the two bodies are identical.
- **LLM-S12** *(R16)* GIVEN a payload, WHEN the requirements text is read, THEN it tells the model to
  use no figure other than those provided.

### 4.4 Who sees a summary, and how it is checked

- **LLM-S13** *(R17)* GIVEN `sam`'s private account and another member, WHEN that member asks for a
  narration, THEN the payload holds no figure from that account, and WHEN `sam` asks, THEN it does.
- **LLM-S14** *(R18)* GIVEN a narration made at 09:00 for the same figures and date, WHEN another is
  requested at 10:00, THEN the stored answer is returned and no second call reaches the provider.
- **LLM-S15** *(R19, R20)* GIVEN the fake provider answering with an amount that is not in the payload,
  WHEN the narration is requested, THEN it is discarded whole, only the rule-based insights are shown,
  and the record says `DISCARDED` with the reason.
- **LLM-S16** *(R21)* GIVEN a narration on screen, WHEN the page is read, THEN it is plain text labelled
  "AI-generated summary" and every figure, insight and forecast beside it is unchanged.
- **LLM-S17** *(R22)* GIVEN a narration made by model "example-small" at 09:00, WHEN it is read, THEN it
  names that model and that time.
- **LLM-S18** *(R23)* GIVEN a `VIEWER`, WHEN they ask for a narration, THEN it is returned, and WHEN
  they attempt to change a figure through the narration screen, THEN that is refused by role.

### 4.5 The record each call leaves, and the tests

- **LLM-S19** *(R24)* GIVEN one successful call, WHEN the call record is read, THEN it names the time,
  the member, the model, the token counts, the outcome and a payload fingerprint, and it holds neither
  the payload nor the narration text.
- **LLM-S20** *(R25)* GIVEN a reused answer and a discarded one, WHEN the call records are read, THEN
  the reuse left no call record and the discard left one marked `DISCARDED` with its reason.
- **LLM-S21** *(R26, R27, R28)* GIVEN the test suite, WHEN it runs, THEN every narration test talks to
  the local fake provider, no test requires an API key, and the fake's recorded request is available to
  the test that asserts on it.
- **LLM-S22** *(R29)* GIVEN the automated gate, WHEN it runs, THEN it reaches no real provider, and the
  manual step against a real provider is described in the documentation instead.

