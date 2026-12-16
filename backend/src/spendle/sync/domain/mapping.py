"""A reported account, and what the Owner decided about it: `SYN-R14` to `SYN-R20`. A connection's
bank reports accounts; this is what Spendle stores of each one (`SYN-R14`) and the one decision an
Owner makes about it — map it to a new linked account, or ignore it (`SYN-R15`, `R16`). Nothing here
talks to the bank or to a database: a reported account is a record, the three refusals are rules
about records, and the counts the screen draws are arithmetic over them. Two things belong here
rather than in the act that applies them, because both are rules and not plumbing.
`THE_HOUSEHOLDS_CURRENCY` is `SPD-R07`'s one currency, read where the mapping judges a reported
account's own (`SYN-R17`), and the duplicate rule is a fact about a *pair* of connections —
`SYN-R19` — so it is decided from the household's mappings rather than from the row in hand. **"No
longer reported" is a comparison, not a column** (`SYN-R45`). `reported_at` is the source's last
word on an account and `last_successful_sync_at` is the last time the source was believed, so an
account the source stopped naming is one whose last word is older than that. Nothing has to be
written when it happens, and the row keeps everything it had.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from spendle.shared.domain.money import Currency
from spendle.sync.domain.errors import (
    DuplicateReportedAccount,
    ReportedAccountAlreadyMapped,
    ReportedAccountCurrencyIsNotTheHouseholds,
    ReportedAccountIsNotMappable,
    ReportedAccountIsNotMapped,
    ReportedAccountTypeIsNotTheServices,
)
from spendle.sync.domain.plaid import INVESTMENT_KIND, THE_INVESTMENT_SENTENCE
from spendle.sync.domain.services import Service, the_type_the_account_of

#: `SYN-R17` with `SPD-R07`: the one currency a household keeps its money in (`IDN-R03`).
#:
#: Read as a constant rather than as a row, exactly as `spendle.accounts.domain.ofx` reads it: this
#: version has one currency and setup is offered no choice of another, so nothing is looked up to
#: know what a household's money is in.
THE_HOUSEHOLDS_CURRENCY = Currency.USD


class ReportedAccountState(StrEnum):
    """`SYN-R15`, `SYN-R16`: what the Owner has decided about a reported account, and no fourth. "No
    longer reported by the source" (`SYN-R45`) and "a duplicate two connections share" (`SYN-R19`)
    are deliberately not among them: the first is a comparison of two times and the second is a fact
    about a pair of rows, so neither is a state one row can be in.
    """

    UNMAPPED = "UNMAPPED"
    MAPPED = "MAPPED"
    IGNORED = "IGNORED"


@dataclass(frozen=True)
class SourceAccount:
    """`SYN-R14`: one account as the answer reported it — the four facts the rule names. The name is
    the source's own word, which is why it may be nothing: what a Spendle account is called is
    chosen when it is mapped (`SYN-R15`), and the bank's name is the suggestion a form is filled in
    with rather than the name that is stored.
    """

    source_account_id: str
    conn_id: str
    name: str
    currency: str
    institution: str | None = None
    mask: str | None = None
    kind: str | None = None
    subtype: str | None = None


@dataclass(frozen=True)
class ReportedAccount:
    """`SYN-R14`, `SYN-R15`: one reported account as the database holds it."""

    id: str
    connection_id: str
    source_account_id: str
    conn_id: str
    name: str
    currency: str
    state: ReportedAccountState
    reported_at: datetime
    #: `SYN-R15`: the linked account an Owner mapped it to, or nothing while it is unmapped or
    #: ignored. The two are one fact, which is what makes the row's own check refuse a half of it.
    spendle_account_id: str | None = None
    #: `PLD-R12`: the facts a service gives of an account beyond the four of `SYN-R14`, which
    #: `SYN-R19`'s twin rule reads. Nothing for a service that gives none.
    institution: str | None = None
    mask: str | None = None
    kind: str | None = None
    subtype: str | None = None
    #: `SYN-R62`: the newest posted date the account held when this mapping was made onto it, or
    #: nothing for a mapping that made the account or an account with no rows. A sync of the
    #: mapping stores no row dated on or before it.
    switch_over_date: date | None = None
    #: `SYN-R62`: the connection that fed the account before, which the account's page names.
    switched_from_connection_id: str | None = None

    @property
    def is_synced(self) -> bool:
        """`SYN-R15`: only a reported account the Owner has mapped is synced."""
        return self.state is ReportedAccountState.MAPPED


@dataclass(frozen=True)
class ReportedAccountsSummary:
    """The five counts the Map accounts screen draws (`SYN-R14`, `R15`, `R19`)."""

    reported: int
    mapped: int
    ignored: int
    not_tracked: int
    duplicates: int


def require_mappable(account: ReportedAccount) -> None:
    """`SYN-R18`, `SYN-R16`: what the Owner has decided about this account, and whether it may
    change. An account nothing has been decided about and one that was ignored may both be mapped —
    ignoring is a decision about tracking, not a deletion, which is what makes an ignored account
    re-offerable (`SYN-R16`). One that is already mapped may not: it maps to exactly one Spendle
    account, and the way to map it elsewhere is to unmap it first (`SYN-R20`).
    """
    if account.state is ReportedAccountState.MAPPED:
        raise ReportedAccountAlreadyMapped(account.source_account_id)


def why_not_mappable(account: ReportedAccount) -> str | None:
    """`PLD-R12`: the sentence that says why an account cannot be mapped, or nothing when it can.

    An investment account is reported, so the Owner sees that Plaid knows it, and it is not
    mappable, because Spendle keeps no holdings. One function for the form and for the refusal.
    """
    if (account.kind or "").strip().lower() == INVESTMENT_KIND:
        return THE_INVESTMENT_SENTENCE
    return None


def require_a_kind_that_maps(account: ReportedAccount) -> None:
    """`PLD-R12`: the refusal of an account `why_not_mappable` names a reason for."""
    why = why_not_mappable(account)
    if why is not None:
        raise ReportedAccountIsNotMappable(why)


def require_a_mapping_to_remove(account: ReportedAccount) -> None:
    """`SYN-R20`: the account a member is unmapping is one that is mapped."""
    if account.state is not ReportedAccountState.MAPPED:
        raise ReportedAccountIsNotMapped()


def is_the_households_currency(currency: str) -> bool:
    """`SYN-R17`, `SPD-R07`: whether a source's own word names the one currency a household keeps.

    The source's word is read as the code it is, so `usd` is `USD`, and nothing is converted. Both
    rules about a currency read it: `SYN-R17` refuses an *account* the household cannot map, and
    `PPL-R16` refuses a *row* whose currency is not the household's — one comparison, so the two
    cannot disagree about what the household's money is in.
    """
    return currency.strip().upper() == THE_HOUSEHOLDS_CURRENCY.value


def require_the_households_currency(account: ReportedAccount) -> None:
    """`SYN-R17` with `SPD-R07`: the account's own currency, refused unless it is the household's.
    The source's word is read as the code it is, so `usd` is `USD`, and nothing is converted: an
    account in another currency is refused with nothing mapped, which is the whole of the rule.
    """
    if not is_the_households_currency(account.currency):
        raise ReportedAccountCurrencyIsNotTheHouseholds(
            currency=account.currency, household_currency=THE_HOUSEHOLDS_CURRENCY.value
        )


def mapping_of(account: ReportedAccount, *, mapped_by_source: Mapping[str, str]) -> str | None:
    """`SYN-R19`: the connection that already maps this source account, if it is another one.
    `mapped_by_source` is the household's mappings keyed by source account id, and it holds the
    connection each mapping belongs to. A mapping of this very connection is not a duplicate of
    itself, which is why the two are compared rather than the key alone being read.
    """
    holder = mapped_by_source.get(account.source_account_id)
    if holder is None or holder == account.connection_id:
        return None
    return holder


def require_no_duplicate(account: ReportedAccount, *, mapped_by_source: Mapping[str, str]) -> None:
    """`SYN-R19`: two connections reporting one account is a duplicate, and only the first maps. The
    first mapping wins and only it syncs; the second is refused and told which connection holds it,
    and unmapping that one frees the account to be mapped by the other — which is how an account
    moves from one connection to another without losing a single transaction.
    """
    holder = mapping_of(account, mapped_by_source=mapped_by_source)
    if holder is not None:
        raise DuplicateReportedAccount(
            source_account_id=account.source_account_id, mapped_by_connection_id=holder
        )


def require_the_services_type(*, named: str, service: Service) -> str:
    """`SYN-R15`, `VNM-R02`, `PPL-R04`: the type the account a mapping makes is created with,
    refused unless a mapping named the one type the service's own account has.

    A payment service reports one account — the household's balance kept at it — and that balance
    is a `WALLET` by `ACC-R02`'s own definition, so its type is a fact about the service rather than
    the member's answer (`the_type_the_account_of`). **A bank is not one of those services**: it
    reports accounts of many kinds and only its holder knows which is which, so the named type is
    the type, and the fact staying in one place is what keeps `SIMPLEFIN` untouched. The word is
    read as the type it is, the way `is_the_households_currency` reads the source's currency, so
    `wallet` names `WALLET` and nothing else passes for one. The decided type is returned rather
    than only judged, because the account is created with it: what a client sends is a name for the
    type, and the row holds the one spelling the rule states.
    """
    the_services_type = the_type_the_account_of(service)
    if the_services_type is None:
        return named
    if named.strip().upper() != the_services_type:
        raise ReportedAccountTypeIsNotTheServices(service=service)
    return the_services_type


def is_no_longer_reported(
    account: ReportedAccount, *, last_successful_sync_at: datetime | None
) -> bool:
    """`SYN-R45`: the source's last word on this account is older than its last successful answer. A
    connection that has never succeeded has no time to compare with, so nothing is marked by
    comparison with something that has not happened: an account is "no longer reported" only once a
    later answer that worked left it out.
    """
    if last_successful_sync_at is None:
        return False
    return account.reported_at < last_successful_sync_at


def summarize(
    accounts: Sequence[ReportedAccount], *, mapped_by_source: Mapping[str, str]
) -> ReportedAccountsSummary:
    """`SYN-R14`, `R15`, `R19`: the counts the screen draws, read from the rows themselves."""
    return ReportedAccountsSummary(
        reported=len(accounts),
        mapped=sum(1 for one in accounts if one.state is ReportedAccountState.MAPPED),
        ignored=sum(1 for one in accounts if one.state is ReportedAccountState.IGNORED),
        not_tracked=sum(1 for one in accounts if one.state is ReportedAccountState.UNMAPPED),
        duplicates=sum(
            1 for one in accounts if mapping_of(one, mapped_by_source=mapped_by_source) is not None
        ),
    )


def last_word_of(accounts: Sequence[ReportedAccount]) -> datetime | None:
    """`SYN-R14`: when the source last reported any of these, or nothing if it never did."""
    if not accounts:
        return None
    return max(one.reported_at for one in accounts)


def new_reported_account(
    *, id: str, connection_id: str, source: SourceAccount, reported_at: datetime
) -> ReportedAccount:
    """`SYN-R14`: one reported account as the call that reported it writes one down. It arrives
    `UNMAPPED` and names no Spendle account, because the answer says what the source holds and only
    an Owner decides what Spendle tracks (`SYN-R15`). The four facts are the source's own, with the
    name as the bank spells it and the currency it keeps the account in.
    """
    return ReportedAccount(
        id=id,
        connection_id=connection_id,
        source_account_id=source.source_account_id,
        conn_id=source.conn_id,
        name=source.name,
        currency=source.currency,
        state=ReportedAccountState.UNMAPPED,
        reported_at=reported_at,
        institution=source.institution,
        mask=source.mask,
        kind=source.kind,
        subtype=source.subtype,
    )
