"""`PLD-R03`: the one base address Plaid is called at, and the values the setting may hold.

Nothing a member enters chooses the address Spendle calls: Plaid's two hosts are fixed, and
`PLAID_ENV` is the deployment's one way to pick between them. The two allowed values are
`production`, which is also what an unset or empty setting means, and `sandbox`; any other value is
refused, naming the setting, before a request is made. The one exception is the test-only setting of
section 4 of `specs/016-plaid.md`, which lets the tests reach a loopback fake and is off in every
deployment.
"""

from __future__ import annotations

from spendle.sync.domain.errors import PlaidEnvNotAllowed

#: `PLD-R03`: Plaid's production host, which is what the setting means when it is not set at all.
PRODUCTION_BASE = "https://production.plaid.com"
#: `PLD-R03`: Plaid's sandbox host, the setting's other allowed value.
SANDBOX_BASE = "https://sandbox.plaid.com"
#: `PLD-R03`: the setting's allowed values, each with the host it names.
HOSTS: dict[str, str] = {"production": PRODUCTION_BASE, "sandbox": SANDBOX_BASE}
#: `PLD-R03`: the setting a refusal names.
SETTING = "PLAID_ENV"


def base_address(setting: str | None) -> str:
    """`PLD-R03`: the host a `PLAID_ENV` value names, or the refusal that names the setting."""
    if not setting:
        return PRODUCTION_BASE
    host = HOSTS.get(setting)
    if host is None:
        raise PlaidEnvNotAllowed(setting=setting, allowed=tuple(HOSTS))
    return host


def plaid_base(setting: str | None, *, allow_local: bool) -> str:
    """`PLD-R03`: the address Plaid is called at, judged once, where the application is built.

    With the test-only setting off, which is every deployment, the value is `base_address`'s and a
    value that is neither environment refuses the start. With it on, `PLAID_ENV` may hold the
    loopback address of the fake of `specs/016-plaid.md` section 4, because the setting is the one
    place the address is chosen and a test that reached the fake any other way would prove nothing
    about the code a deployment runs.
    """
    if allow_local and setting and setting.startswith("https://"):
        return setting.rstrip("/")
    return base_address(setting)
