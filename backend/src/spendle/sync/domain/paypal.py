"""`PPL-R03`: the one base address PayPal is called at, and the values the setting may hold.

Unlike a SimpleFIN setup token, nothing a member pastes chooses the address Spendle calls: PayPal's
host is fixed, and `PAYPAL_API_BASE` is the deployment's one way to point a household at the
sandbox. The two allowed values are PayPal's live host and its sandbox host, and any other value is
refused, naming the setting, before a request is made. The one exception is the test-only setting of
section 4 of `specs/014-paypal.md`, which lets the tests reach a loopback fake and is off in every
deployment.

**This module is also where PayPal's own vocabulary lives.** The credential (`PPL-R02`, `R05`), the
default name a connection and its one reported account carry (`PPL-R04`), the words of a transaction
event code (`PPL-R13`), the fee row a row with a fee comes to (`PPL-R14`) and the funding credit
that is left out of reports (`PPL-R15`) are all facts about PayPal rather than about a sync or a
table, so they are here — beside the address, which is PayPal's too — rather than in the modules
that apply them.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from spendle.shared.domain.errors import CredentialUnreadable, InvalidMoney
from spendle.shared.domain.money import Money
from spendle.sync.domain import mapping
from spendle.sync.domain.errors import PayPalBaseNotAllowed
from spendle.sync.domain.reported import ReportedTransaction

#: `PPL-R03`: PayPal's live host, and the value the setting takes when it is not set at all.
LIVE_BASE = "https://api-m.paypal.com"
#: `PPL-R03`: PayPal's sandbox host, the setting's other allowed value.
SANDBOX_BASE = "https://api-m.sandbox.paypal.com"
#: `PPL-R03`: the two addresses Spendle will call, and no others.
ALLOWED_BASES: tuple[str, ...] = (LIVE_BASE, SANDBOX_BASE)
#: `PPL-R03`: the setting a refusal names.
SETTING = "PAYPAL_API_BASE"
#: `PPL-R18`, `PPL-R19`: PayPal's own name for the refusal it answers a `403` with when the app
#: behind the credential may not search transactions (`docs/research/paypal.md` section 2:
#: "`403 NOT_AUTHORIZED` — Authorization failed due to insufficient permissions"). The *name* is
#: what tells this refusal from any other `403`, and it is PayPal's vocabulary, so it is here beside
#: the address rather than in the client that reads a body.
NOT_AUTHORIZED = "NOT_AUTHORIZED"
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


# --- what a PayPal row becomes when a sync stores it (`PPL-R13` to `R15`) -------------------------

#: `PPL-R14`: the suffix a fee row's source id carries, and the words it is described by. The suffix
#: is what makes the pair two rows rather than one (`ACC-R25`), and the words are PayPal's own name
#: for what the fee is.
FEE_SUFFIX = ":fee"
THE_FEE_DESCRIPTION = "PayPal fee"
#: `PPL-R15`: the two event groups whose credit is the funding of a purchase rather than income. A
#: purchase paid from a linked card or bank shows as a debit *and* a funding credit of the same
#: size, so counting the credit would show every such purchase as income of its own size.
FUNDING_GROUPS: frozenset[str] = frozenset({"T03", "T07"})

#: `PPL-R13`: PayPal's own words for the codes its reference names, from the table of
#: `docs/research/paypal.md` section 2. A code the reference does not name is described by its
#: group's words below.
THE_WORDS_OF_A_CODE: dict[str, str] = {
    "T0006": "Express Checkout",
    "T0007": "Web checkout",
    "T0013": "Donation",
    "T0107": "Payment fee",
    "T0300": "Bank deposit to PayPal account",
    "T0303": "Electronic funds transfer funding",
    "T0400": "General withdrawal",
    "T0403": "Manual withdrawal",
    "T0500": "General PayPal debit card transaction",
    "T0700": "General credit card deposit",
    "T1106": "Payment reversal",
    "T1107": "Payment refund",
    "T1108": "Fee reversal",
    "T1201": "Chargeback",
    "T1202": "Chargeback reversal",
    "T1300": "General authorization",
    "T1302": "Void of authorizations",
    "T9800": "Display-only transaction row",
    "T9900": "Other",
}

#: `PPL-R13`: the words of a two-digit event group. PayPal's reference calls the group portion of a
#: T-code "sufficient for data reconciliation and report parsing", so a code it does not name on its
#: own is described by the group it belongs to.
THE_WORDS_OF_A_GROUP: dict[str, str] = {
    "T00": "Payments received and sent",
    "T01": "Fees",
    "T02": "Transfers",
    "T03": "Deposits: bank funding",
    "T04": "Withdrawals",
    "T05": "PayPal debit card",
    "T06": "Credit card withdrawal",
    "T07": "Credit card deposit",
    "T08": "Bonuses",
    "T09": "Redemptions",
    "T11": "Reversals",
    "T12": "Chargebacks",
    "T13": "Authorizations",
    "T15": "Holds",
    "T21": "Releases",
    "T97": "Payables and receivables",
    "T98": "Other, not balance-impacting",
    "T99": "Other",
}


def the_group_of(code: str) -> str:
    """`PPL-R15`: the two-digit event group of a T-code, which is the part the rule reads.

    A code is `T` and a group and a type, and it is the group that says what kind of movement the
    row is. A code the source did not give — or gave as something that is not a T-code at all — has
    no group, and the group is nothing rather than a guess.
    """
    return code[:3]


def the_words_of_a_t_code(code: str) -> str:
    """`PPL-R13`: PayPal's words for a transaction event code, or its group's, or nothing.

    Nothing is a real answer: a row PayPal gave no code for, and one it gave a code this application
    has no words for, has no third name — so a row with no other party and no subject is described
    by nothing at all, which the schema refuses (`description_is_not_blank`) and the run counts.
    """
    named = THE_WORDS_OF_A_CODE.get(code)
    if named is not None:
        return named
    return THE_WORDS_OF_A_GROUP.get(the_group_of(code), "")


def the_description_of(*values: str) -> str:
    """`PPL-R13`, `PPL-R23`: a row's description — the first of these that is not blank.

    PayPal gives a row three possible names, in the order the rule reads them: the other party's
    name, the subject the holder typed, and the words of the transaction's own T-code. A value of
    whitespace is not a name, and when none of the three is one the description is blank — which the
    schema refuses for every row, so the run counts the row rather than storing an empty one.
    """
    for value in values:
        if value.strip():
            return value
    return ""


def the_fee_row_of(row: ReportedTransaction) -> ReportedTransaction | None:
    """`PPL-R14`: the fee row a row's own fee comes to, or nothing when there is no fee to store.

    The fee row is the same transaction seen from the fee's side: the same account and the same
    date, the source id with `:fee` added, the fee's own amount, and PayPal's words for what it is.
    It carries the parent's status and T-code, because it belongs to the same transaction, and no
    payee, because a fee was paid to PayPal rather than to the other party of the row. The parent's
    own fee is cleared on it, so a fee has no fee of its own.

    A fee PayPal stated as zero — and one it did not state at all — makes no second row: the rule's
    own words are "a row whose `fee_amount` is not zero". Text that is not an amount raises
    `InvalidMoney` here, which the sync reads as the row being unstorable (`SYN-R36`).
    """
    if row.fee is None:
        return None
    if Money.parse(row.fee).is_zero:
        return None
    return replace(
        row,
        id=f"{row.id}{FEE_SUFFIX}",
        amount=row.fee,
        description=THE_FEE_DESCRIPTION,
        payee=None,
        fee=None,
    )


def leaves_out_of_reports(row: ReportedTransaction) -> bool:
    """`PPL-R15`: whether this row is the funding of a purchase rather than money that arrived.

    Both halves of the rule are read here: the T-code's group has to be a funding one (`T03` from a
    bank, `T07` from a card) *and* the amount has to be a credit, because a code says what kind of
    movement a row is and the sign of the amount says which way the money went. A `T07xx` row that
    is negative is the purchase itself, which is spending and is counted.

    An amount that is not a number is not judged at all — it is refused where every other unstorable
    amount is (`SYN-R36`) — and a row the source gave no code for is not judged either, so a source
    that states no code has no row left out of anything.
    """
    if the_group_of(row.event_code or "") not in FUNDING_GROUPS:
        return False
    try:
        amount = Money.parse(row.amount)
    except InvalidMoney:
        return False
    return is_a_funding_credit(event_code=row.event_code, amount=amount)


def is_a_funding_credit(*, event_code: str | None, amount: Money) -> bool:
    """`PPL-R15`: the same rule over the two facts it is about rather than over the text.

    A source's row arrives as the strings it sent and a file's row as the values its columns hold,
    so the rule itself is written once — here — and each reading of a row reaches it its own way.
    """
    if the_group_of(event_code or "") not in FUNDING_GROUPS:
        return False
    return amount.minor_units > 0


def the_sentence_about_other_currencies(*, rows: int, currencies: Sequence[str]) -> str:
    """`PPL-R16`: what a run's record says about the rows it passed over for their currency.

    The words are the approved drawing's (`docs/mocks/phase-23-paypal/view-paypal.html`): *1
    rejected: a row in EUR.* The count is the run's own, so the sentence and the count beside it
    never disagree, and every currency is named — a household with two foreign balances is told
    about both rather than about whichever came first.
    """
    thing = "a row" if rows == 1 else "rows"
    return f"{rows} rejected: {thing} in {_and_listed(currencies)}."


def _and_listed(currencies: Sequence[str]) -> str:
    """The currencies, each once and in the order they arrived, as English lists them."""
    seen: list[str] = []
    for currency in currencies:
        if currency not in seen:
            seen.append(currency)
    if len(seen) < 2:
        return seen[0] if seen else ""
    return f"{', '.join(seen[:-1])} and {seen[-1]}"
