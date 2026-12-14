"""Venmo's own vocabulary: the name a connection falls back to, and the balance it reports.

There is no address here, and no credential, because a Venmo connection makes no request and holds
no secret (`VNM-R01`): Venmo publishes no API for a consumer account (`docs/research/venmo.md`
section 1), so the only thing this service has is the account statement a member downloads, and the
only things its domain owns are the words a Venmo connection is named with and the one account it
reports.

**The one account is written when the connection is made**, as `PPL-R04` writes a PayPal connection
by file's: a connection by file makes no request, so nothing will ever report its accounts, and the
account every row an import stores is put on (`VNM-R02`, `VNM-R12`) has to exist before the first
import. Its source account id is the currency code, which is the key `PPL-R09` gives a PayPal
balance's own account — so a by-file connection of either service names its account the same way and
a mapping survives either.
"""

from __future__ import annotations

from datetime import datetime

from spendle.sync.domain import mapping

#: `VNM-R01`: the word a Venmo connection is named when the form left its name empty, which is what
#: the approved page says (`docs/mocks/phase-24-venmo/add-venmo.html`: *You can leave this empty.
#: Then Spendle uses the name Venmo.*).
DEFAULT_VENMO_NAME = "Venmo"

#: `VNM-R02`: what the one account a Venmo connection reports is called. It is the balance the
#: holder keeps at Venmo (`docs/research/venmo.md` section 4), and the approved Edit page draws the
#: reported row with exactly these words (`docs/mocks/phase-24-venmo/edit-venmo.html`). It is
#: deliberately not `DEFAULT_VENMO_NAME`: the connection is *Alex's Venmo* and the account it feeds
#: is the balance, so one word for both would name two different things the same way.
THE_BALANCE_NAME = "Venmo balance"


def the_account_a_file_connection_reports(
    *, id: str, connection_id: str, at: datetime
) -> mapping.ReportedAccount:
    """`VNM-R02`: the one account a Venmo connection reports at once, as the row that holds it.

    It is the Venmo balance in the household's currency, which the Owner maps or ignores as any
    reported account (`SYN-R15`) — and the type it is mapped *as* is the Owner's own choice on the
    form, which is where the drawing shows a **wallet** (`ACC-R02`), so the account Spendle creates
    for it is one the rules of phase 22 already pair with the bank's own row (`ACC-R72` to
    `ACC-R77`).
    """
    currency = mapping.THE_HOUSEHOLDS_CURRENCY.value
    return mapping.new_reported_account(
        id=id,
        connection_id=connection_id,
        reported_at=at,
        source=mapping.SourceAccount(
            source_account_id=currency,
            conn_id="",
            name=THE_BALANCE_NAME,
            currency=currency,
        ),
    )
