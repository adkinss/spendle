# Plaid: the one answer that carries a link token, and what the keys' facts say

**Drafted and approved by the user on 2026-12-15, and applied to `specs/016-plaid.md` in slice 27.3.** `PLD-R02` restated, `PLD-S03` restated, and
`PLD-R21` and `PLD-S25` added to `specs/016-plaid.md`. No other spec moves. This is found by slice 27.3 of
`PLAN.md` (D73), before any of its tests were written. The user chose this amendment on 2026-12-15 when
asked how to settle the conflict in section 1.

---

## 1. The conflict

`PLD-R02` says that no API response SHALL contain the secret, an access token, **a link token**, a public
token or the client ID. `PLD-R05` says that *Connect a bank* SHALL ask the server for a link token, and
only then load Plaid Link. Link opens with that token, and only the browser can open Link. So one answer
has to carry a link token, and `PLD-R02` as written forbids it. Both rules cannot hold.

There is a second, smaller conflict. The approved page `docs/mocks/phase-27-plaid/add-plaid.html` shows
the stored keys as *Client ID ends in 4f7a*, *Secret ••••••••••••* and *Checked 12 Nov 2026, by Sam*.
`PLD-R02` forbids the client ID in a response. The last four characters are not the client ID, but the
rule does not say so.

## 2. What stays the same

- The **secret**, the **access token**, a **public token** and the **whole client ID** appear in no
  response, no log line, no error message, no exception trace, no audit record and no run record, and
  they are stored encrypted (`SYN-R09`, `SYN-R10`). A public token travels the other way: Link gives it
  to the page and the page sends it to the server. It is in a request and in no answer.
- A **link token** appears in no log line, no error message, no exception trace, no audit record, no run
  record and no table.

## 3. The restated rule

**PLD-R02 (restated).** The keys and every access token SHALL be stored encrypted by the rule and the key
of `SYN-R09` and `SYN-R10`. No API response, log line, error message, exception trace, audit record or run
record SHALL contain the secret, an access token, a public token or the whole client ID (`SYN-R11`,
`SPD-R30`). **One exception:** the one answer of *Connect a bank* and of *Reconnect with Plaid*
(`PLD-R05`, `PLD-R08`) SHALL carry the link token that it was asked for, to the `ACTIVE` Owner who asked
for it, and to nobody else. A link token SHALL NOT be stored, logged, audited or put in any other
answer.

**PLD-R21 (new).** The Plaid page SHALL show what Spendle holds about the household's keys, and nothing
more: whether keys are held, the last four characters of the client ID, when they were last checked, and
which Owner checked them. The secret and the rest of the client ID SHALL NOT be shown or sent. A household
that holds no keys SHALL be told so by the same answer.

## 4. The restated and the new scenarios

**PLD-S03 (restated)** *(R02)* GIVEN a connection whose sync failed and one whose sync succeeded, and a
link token that was asked for, WHEN the database, the log lines, every route's answers, the audit trail
and the run records are read, THEN none holds the secret, an access token, a public token or the whole
client ID in plain text; and the link token is in no place except the one answer that returned it.

**PLD-S25** *(R21)* GIVEN an Owner who entered keys that the fake accepts, WHEN the Plaid page reads the
keys' facts, THEN it is told that keys are held, the last four characters of the client ID, the time of
the check and the name of the Owner who checked; and the answer holds neither the secret nor the whole
client ID. GIVEN a household with no keys, THEN the answer says that none are held and holds nothing
else. GIVEN a `MEMBER` or a `VIEWER`, THEN the read is refused by role.

## 5. The effect on the pins

`PLD` gains one rule and one scenario: `PLD-R01` to `R21` and `PLD-S01` to `S25`, so the scenario pin
moves **577 → 578** and the `PLD` count **24 → 25**. A slice moves the pin with the spec edit, as 27.1 did.

## 6. What this does not do

It does not let any other answer carry a link token, and it does not let the secret leave the server. A
household's Owner can read the last four characters of a client ID that they typed in themselves.
