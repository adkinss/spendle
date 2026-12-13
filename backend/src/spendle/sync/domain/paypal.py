"""`PPL-R03`: the one base address PayPal is called at, and the values the setting may hold.

Unlike a SimpleFIN setup token, nothing a member pastes chooses the address Spendle calls: PayPal's
host is fixed, and `PAYPAL_API_BASE` is the deployment's one way to point a household at the
sandbox. The two allowed values are PayPal's live host and its sandbox host, and any other value is
refused, naming the setting, before a request is made. The one exception is the test-only setting of
section 4 of `specs/014-paypal.md`, which lets the tests reach a loopback fake and is off in every
deployment.
"""

from __future__ import annotations

from spendle.sync.domain.errors import PayPalBaseNotAllowed

#: `PPL-R03`: PayPal's live host, and the value the setting takes when it is not set at all.
LIVE_BASE = "https://api-m.paypal.com"
#: `PPL-R03`: PayPal's sandbox host, the setting's other allowed value.
SANDBOX_BASE = "https://api-m.sandbox.paypal.com"
#: `PPL-R03`: the two addresses Spendle will call, and no others.
ALLOWED_BASES: tuple[str, ...] = (LIVE_BASE, SANDBOX_BASE)
#: `PPL-R03`: the setting a refusal names.
SETTING = "PAYPAL_API_BASE"


def base_address(setting: str | None) -> str:
    """`PPL-R03`: the base address a setting names, or the refusal that names the setting back.

    An unset setting is PayPal's live host, which is what a household runs. Any other value is
    refused: the setting is the one place the address is chosen, and a value that is not one of the
    two would be a host PayPal does not answer on — or one nobody meant to call.
    """
    if not setting:
        return LIVE_BASE
    if setting not in ALLOWED_BASES:
        raise PayPalBaseNotAllowed(setting=setting, allowed=ALLOWED_BASES)
    return setting
