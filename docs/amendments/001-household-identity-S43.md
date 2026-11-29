# A proposed amendment to `IDN-S43`

**Status: proposed. Awaiting the user's decision, and nothing in `specs/` has been changed.** Slice
1.8 raises this because the scenario, as written, cannot be tested as written.

## What the spec says

`specs/001-household-identity.md`, section 4.7:

> **IDN-S43** *(R45)* GIVEN a household whose only active Owner is `sam`, WHEN another Owner attempts
> to deactivate `sam`, THEN it is refused.

## Why the two halves cannot both be true

`IDN-R09` and `IDN-R50` put every change of membership with an **active Owner**, and the application
decides that before any other check (`require_an_owner_who_may_act`, slice 1.5). Whoever attempts a
deactivation is therefore an `ACTIVE` Owner.

- If the household holds another `ACTIVE` Owner, then `sam` is not its *only* active Owner, so the
  GIVEN does not hold.
- If `sam` *is* the only `ACTIVE` Owner, the only member who could attempt the act is `sam`, and
  `IDN-R10` refuses a member acting on themselves before the household is even considered.

There is also a third way to see it: `check_deactivation` reads the household as the change would
leave it, and the member acting is always *in* that household and always `ACTIVE`, so the household
`IDN-R07` describes can never be broken by a route that got as far as the check.

**The rule is not unenforced.** `IDN-R45`'s "not below one `ACTIVE` Owner" is refused where it *is*
reachable: at commit, by the deferred constraint trigger of `IDN-R07`
(`backend/tests/integration/identity/test_schema.py`), and by `require_an_active_owner`
(`backend/tests/unit/identity/test_members.py`, including its property test that walks every actor,
target and role). What cannot be done is reaching that refusal *through the route the scenario names*.

## What slice 1.8 asserted instead

`backend/tests/integration/identity/test_deactivation.py`, in the test named after `IDN-S43`:

- GIVEN a household whose only active Owner is `sam` (its other Owner is deactivated),
- WHEN `sam` attempts to deactivate himself, THEN it is refused (`409 self_change`), and
- WHEN the other Owner attempts it, THEN that Owner has no session to act with at all
  (`401 session_expired`, `IDN-R42`), and signing in is refused with the one sentence of `IDN-R34`,
- and the household, its members and its trail are unchanged;
- beside it, the other half of `IDN-R45`: with a second `ACTIVE` Owner, the deactivation succeeds and
  one active Owner remains.

Both halves of the scenario's THEN — "it is refused" — are therefore asserted for the GIVEN it names.

## The proposed wording

The smallest change that keeps the scenario's intent and matches what can happen:

> **IDN-S43** *(R45)* GIVEN a household whose only active Owner is `sam`, WHEN an Owner attempts to
> deactivate `sam`, THEN it is refused, because the only Owner who could act is `sam` himself, whom
> `IDN-R10` forbids, and the household still holds one `ACTIVE` Owner.

An alternative, if the literal reading is preferred: move the scenario's GIVEN to a household with two
`ACTIVE` Owners and assert that deactivating one of them is allowed while the other remains — which is
what `IDN-R45` actually adds to `IDN-R44`, and which the same test file already asserts under
`test_IDN_R45_an_owner_deactivates_another_while_an_active_owner_remains`.

Neither proposal changes `IDN-R45` itself, and neither asks for a route that would let a `MEMBER` or a
`VIEWER` deactivate anybody: that would contradict `IDN-R09` and `IDN-R50`.
