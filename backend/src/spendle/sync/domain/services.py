"""The services a connection can be made with (`SYN-R53`), and how many of each a household holds.

A connection records the service it was made with. The list is fixed — this version holds
`SIMPLEFIN`, `PAYPAL`, `VENMO` and `PLAID` — and a later specification adds one, which is why the
list is here rather than in the migration, in a response's facts or in a screen: the word a refusal
names a service with (`SYN-R06`), the number of that service's connections a household may hold,
the word its file's act carries (`SYN-R54`) and the check the row's own column carries are one
vocabulary rather than four that can drift apart.

**The number belongs to the service rather than to the household**, which is what the restated
`SYN-R06` changed: with more than one service, one service's connections would otherwise fill the
room of another's. Three services' number is five and Plaid's is ten (`PLD-R04`), so no household
gains or loses room in the three it already had.
"""

from __future__ import annotations

from enum import StrEnum


class Service(StrEnum):
    """`SYN-R53`: a service a connection may be made with, and no other in this version."""

    SIMPLEFIN = "SIMPLEFIN"
    PAYPAL = "PAYPAL"
    VENMO = "VENMO"
    PLAID = "PLAID"


#: `SYN-R53`, `SYN-R06`: the services this version knows, each with the number of its live
#: connections a household may hold. The list *is* this mapping's keys, so a service a later
#: specification adds arrives with its own number and there is no second list to keep in step. The
#: number is counted over a service's connections of *both* ways (`PPL-R01`), which is why the way
#: is not part of the count (`SYN-R58`).
LIMITS: dict[Service, int] = {
    Service.SIMPLEFIN: 5,
    Service.PAYPAL: 5,
    Service.VENMO: 5,
    # `PLD-R04`: ten, which is the number of Items Plaid's Trial plan allows a team (D73).
    Service.PLAID: 10,
}

#: `SYN-R53`, `SYN-R06`, `SYN-R55`: the word a service is named with, which is what a refusal and a
#: tile say rather than the code a client branches on.
WORDS: dict[Service, str] = {
    Service.SIMPLEFIN: "SimpleFIN",
    Service.PAYPAL: "PayPal",
    Service.VENMO: "Venmo",
    Service.PLAID: "Plaid",
}

#: `SYN-R54`: the word a connection by file's third act carries, which is the word **its own
#: service's file** has. PayPal's activity download is a *file* and Venmo's monthly statement is a
#: *statement*, so the two services name the same act differently — and the refusal a sync gets
#: names the act the member's own connection really has. A service that reads by sync alone has no
#: entry, because it has no third act of this kind at all.
FILE_ACT_WORDS: dict[Service, str] = {
    Service.PAYPAL: "Import file",
    Service.VENMO: "Import statement",
}

#: `SYN-R54`: what a service with no file of its own is named by. Only a connection by `FILE` ever
#: reads this word, and every service that offers that way has its own above, so this is the word a
#: row nobody meant to write would be refused with rather than a crash inside a run.
THE_FILE_ACT_OF_A_SERVICE_WITHOUT_ONE = "Import file"


#: `VNM-R02`, `PPL-R04`, `SYN-R15`: what a service's one reported account *is*, where it is not a
#: bank account the member types themselves. A payment service reports the household's balance kept
#: at that service, and a balance at a payment service is a `WALLET` by `ACC-R02`'s own definition —
#: *an account at a payment service that holds a balance and pays for purchases* — so its type is a
#: fact about the service rather than an answer a form gives. A service absent from this mapping is
#: one whose accounts a member types as they map them, which is every bank (`ACC-R02`).
#:
#: The word is written here as the type an account is created with rather than as
#: `spendle.accounts.domain.AccountType`: the accounts area applies `ACC-R02` when the account is
#: written, so this area names a type and creates nothing.
THE_BALANCE_TYPE: dict[Service, str] = {Service.PAYPAL: "WALLET", Service.VENMO: "WALLET"}


def limit_for(service: Service) -> int:
    """`SYN-R06`: the number of live connections of this service a household may hold."""
    return LIMITS[service]


def words_for(service: Service) -> str:
    """`SYN-R06`, `SYN-R55`: the service's own word, which a refusal names it with."""
    return WORDS[service]


def the_type_the_account_of(service: Service) -> str | None:
    """`VNM-R02`, `PPL-R04`, `SYN-R15`: the one type the account a mapping makes of this service's
    reported account has, or nothing for a service whose accounts the member types themselves.

    Read by the act that maps (`SYN-R15`) and by the form, so a refusal and a screen cannot disagree
    about it, and a later service that keeps a balance for its holder is one line here and no
    sentence written anywhere else. `SIMPLEFIN` answers nothing: a bank reports accounts of many
    kinds and only its holder knows which is which, so that answer stays the member's (`ACC-R02`).
    """
    return THE_BALANCE_TYPE.get(service)


def the_file_act_of(service: Service) -> str:
    """`SYN-R54`: the word the third act of this service's connection by file carries.

    It is read where a connection by file is refused a sync, so the refusal tells the member the act
    that is on their own row: **Import file** for a PayPal connection and **Import statement** for a
    Venmo one.
    """
    return FILE_ACT_WORDS.get(service, THE_FILE_ACT_OF_A_SERVICE_WITHOUT_ONE)
