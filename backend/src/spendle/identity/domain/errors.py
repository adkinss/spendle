"""The refusals of the identity area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Two are deliberate: `LinkRefused` carries
one fixed sentence and takes no argument at all, so no caller can say whether a link was unknown,
expired, revoked or already used (`IDN-R24`), and `SessionExpired` says only that a session ended.
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, SpendleError, ValidationFailed

LINK_REFUSED_MESSAGE = "This link cannot be used."
SESSION_ENDED_MESSAGE = "This session has ended. Sign in again."


class InvalidLoginName(ValidationFailed):
    """A login name that `IDN-R14` or `IDN-R15` refuses."""

    code = "invalid_login_name"


class InvalidPassword(ValidationFailed):
    """A password that `IDN-R16` refuses."""

    code = "invalid_password"


class InvalidDisplayName(ValidationFailed):
    """A display name that is empty (`IDN-R06`)."""

    code = "invalid_display_name"


class LastOwner(Conflict):
    """A change refused because it would leave the household without an active Owner (`IDN-R07`)."""

    code = "last_owner"


class SelfChange(Conflict):
    """A member changing their own role, or deactivating themselves (`IDN-R10`)."""

    code = "self_change"


class MemberLimit(Conflict):
    """A household that already holds its 25 members (`IDN-R08`)."""

    code = "member_limit"


class InvitationLimit(Conflict):
    """A household at 50 pending invitations, or already full (`IDN-R22`)."""

    code = "invitation_limit"


class InvitationRole(ValidationFailed):
    """An invitation carrying a role it may not carry (`IDN-R26`)."""

    code = "invitation_role"


class LinkRefused(SpendleError):
    """An invite or reset link that cannot be used: four causes, one sentence (`IDN-R24`)."""

    code = "link_refused"

    def __init__(self) -> None:
        super().__init__(LINK_REFUSED_MESSAGE)


class SessionExpired(SpendleError):
    """A session that has ended, by idleness or by age (`IDN-R40`)."""

    code = "session_expired"

    def __init__(self) -> None:
        super().__init__(SESSION_ENDED_MESSAGE)
