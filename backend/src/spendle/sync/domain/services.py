"""The services a connection can be made with (`SYN-R53`), and how many of each a household holds.

A connection records the service it was made with. The list is fixed — this version holds
`SIMPLEFIN` alone — and a later specification adds one, which is why the list is here rather than in
the migration, in a response's facts or in a screen: the word a refusal names a service with
(`SYN-R06`), the number of that service's connections a household may hold, and the check the row's
own column carries are one vocabulary rather than three that can drift apart.

**The number belongs to the service rather than to the household**, which is what the restated
`SYN-R06` changed: with more than one service, one service's connections would otherwise fill the
room of another's. `SIMPLEFIN`'s number is five, so no household gains or loses room here.
"""

from __future__ import annotations

from enum import StrEnum


class Service(StrEnum):
    """`SYN-R53`: a service a connection may be made with, and no other in this version."""

    SIMPLEFIN = "SIMPLEFIN"
    PAYPAL = "PAYPAL"


#: `SYN-R53`, `SYN-R06`: the services this version knows, each with the number of its live
#: connections a household may hold. The list *is* this mapping's keys, so a service a later
#: specification adds arrives with its own number and there is no second list to keep in step. The
#: number is counted over a service's connections of *both* ways (`PPL-R01`), which is why the way
#: is not part of the count (`SYN-R58`).
LIMITS: dict[Service, int] = {Service.SIMPLEFIN: 5, Service.PAYPAL: 5}

#: `SYN-R53`, `SYN-R06`, `SYN-R55`: the word a service is named with, which is what a refusal and a
#: tile say rather than the code a client branches on.
WORDS: dict[Service, str] = {Service.SIMPLEFIN: "SimpleFIN", Service.PAYPAL: "PayPal"}


def limit_for(service: Service) -> int:
    """`SYN-R06`: the number of live connections of this service a household may hold."""
    return LIMITS[service]


def words_for(service: Service) -> str:
    """`SYN-R06`, `SYN-R55`: the service's own word, which a refusal names it with."""
    return WORDS[service]
