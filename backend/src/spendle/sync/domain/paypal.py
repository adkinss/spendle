"""`PPL-R03`: the one base address PayPal is called at, and the values the setting may hold.

Unlike a SimpleFIN setup token, nothing a member pastes chooses the address Spendle calls: PayPal's
host is fixed, and `PAYPAL_API_BASE` is the deployment's one way to point a household at the
sandbox. The two allowed values are PayPal's live host and its sandbox host, and any other value is
refused, naming the setting, before a request is made. The one exception is the test-only setting of
section 4 of `specs/014-paypal.md`, which lets the tests reach a loopback fake and is off in every
deployment.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from spendle.shared.domain.errors import CredentialUnreadable
from spendle.sync.domain import mapping
from spendle.sync.domain.errors import PayPalBaseNotAllowed

#: `PPL-R03`: PayPal's live host, and the value the setting takes when it is not set at all.
LIVE_BASE = "https://api-m.paypal.com"
#: `PPL-R03`: PayPal's sandbox host, the setting's other allowed value.
SANDBOX_BASE = "https://api-m.sandbox.paypal.com"
#: `PPL-R03`: the two addresses Spendle will call, and no others.
ALLOWED_BASES: tuple[str, ...] = (LIVE_BASE, SANDBOX_BASE)
#: `PPL-R03`: the setting a refusal names.
SETTING = "PAYPAL_API_BASE"
#: `PPL-R04`: the word a connection is named when the form left its name empty, and the name the one
#: account it reports at once carries. `SYN-R55` draws both on the approved page.
DEFAULT_PAYPAL_NAME = "PayPal"


@dataclass(frozen=True)
class PayPalCredential:
    """`PPL-R02`, `PPL-R05`: the two values of the holder's own REST app, together a secret.

    Both values are treated as secrets (`PPL-R05`): a client ID names an app and is not a password,
    but it is half of a credential and `SYN-R11` forbids it the five places a secret may not be. The
    stored form is the JSON `as_text` writes, encrypted by the repository's own cipher (`SYN-R09`),
    and `from_text` is the one place a stored value is read back as a credential.
    """

    client_id: str
    secret: str

    def as_text(self) -> str:
        """`PPL-R05`: the credential as the one encrypted column holds it."""
        return json.dumps({"client_id": self.client_id, "secret": self.secret})

    @classmethod
    def from_text(cls, text: str) -> PayPalCredential:
        """`PPL-R05`, `SYN-R43`: a stored credential read back, or the refusal to read it.

        A value this application did not write — a SimpleFIN Access URL, or anything else that
        reached the column — is not a credential, and reading it as one would send nonsense to
        PayPal rather than refuse the call.
        """
        try:
            held = json.loads(text)
            return cls(client_id=str(held["client_id"]), secret=str(held["secret"]))
        except (ValueError, TypeError, KeyError) as failure:
            raise CredentialUnreadable(
                "The stored PayPal credential is not a client ID and secret."
            ) from failure


def the_account_a_file_connection_reports(
    *, id: str, connection_id: str, at: datetime
) -> mapping.ReportedAccount:
    """`PPL-R04`: the one account a connection by file reports at once, as the row that holds it.

    A connection by file makes no request, so nothing will ever report its accounts: the one account
    is written when the connection is made, in the household's currency, and it is the account every
    row an import stores is put on (`PPL-R20`). Its source account id is the currency code, which is
    the key `PPL-R09` gives a balance's own account — so a connection by file and a connection by
    sync of the same household name their account the same way, and a mapping survives either.
    """
    currency = mapping.THE_HOUSEHOLDS_CURRENCY.value
    return mapping.new_reported_account(
        id=id,
        connection_id=connection_id,
        reported_at=at,
        source=mapping.SourceAccount(
            source_account_id=currency,
            conn_id="",
            name=DEFAULT_PAYPAL_NAME,
            currency=currency,
        ),
    )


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
