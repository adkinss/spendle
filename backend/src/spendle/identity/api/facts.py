"""What a response tells a client about a household and a member: `IDN-R02`, `IDN-R34`.

Both the setup route and the sign-in route answer with a member, and both answer the same way about
one: the facts of `IDN-R06`, with no password hash among them anywhere, and every instant written in
UTC so a client never has to guess a zone (`SPD-R05`).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member


class HouseholdFacts(BaseModel):
    """The household as the client is told about it."""

    id: str
    name: str
    currency: str
    time_zone: str
    created_at: str


class MemberFacts(BaseModel):
    """The member as the client is told about it. The password hash is not among these."""

    id: str
    login_name: str
    display_name: str
    role: str
    status: str
    created_at: str


def household_facts(household: Household) -> HouseholdFacts:
    """`IDN-R06`: the household's own facts, with its instant in UTC."""
    return HouseholdFacts(
        id=household.id,
        name=household.name,
        currency=household.currency,
        time_zone=household.time_zone,
        created_at=instant(household.created_at),
    )


def member_facts(member: Member) -> MemberFacts:
    """`IDN-R06`: the member's facts, and nothing about their password (`IDN-R17`)."""
    return MemberFacts(
        id=member.id,
        login_name=member.login_name,
        display_name=member.display_name,
        role=member.role.value,
        status=member.status.value,
        created_at=instant(member.created_at),
    )


def instant(value: datetime) -> str:
    """An instant as the client reads it: UTC, with the offset that says so (`SPD-R05`)."""
    return value.isoformat()
