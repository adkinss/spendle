"""The refusals of the identity area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Two are deliberate: `LinkRefused` carries
one fixed sentence and takes no argument at all, so no caller can say whether a link was unknown,
expired, revoked or already used (`IDN-R24`), and `SessionExpired` says only that a session ended.
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, SpendleError, UnsafeRequest, ValidationFailed

LINK_REFUSED_MESSAGE = "This link cannot be used."
SESSION_ENDED_MESSAGE = "This session has ended. Sign in again."
SETUP_REQUIRED_MESSAGE = "This instance has not been set up yet."
ALREADY_SET_UP_MESSAGE = "This instance has already been set up."
CROSS_SITE_REFUSED_MESSAGE = "This request did not come from the Spendle page."


class InvalidLoginName(ValidationFailed):
    """A login name that `IDN-R14` or `IDN-R15` refuses."""

    code = "invalid_login_name"
    field = "login_name"


class InvalidPassword(ValidationFailed):
    """A password that `IDN-R16` refuses."""

    code = "invalid_password"
    field = "password"


class InvalidDisplayName(ValidationFailed):
    """A display name that is empty (`IDN-R06`)."""

    code = "invalid_display_name"
    field = "display_name"


class InvalidHouseholdName(ValidationFailed):
    """A household name that is empty (`IDN-R02`)."""

    code = "invalid_household_name"
    field = "household_name"


class SetupRequired(Conflict):
    """A request refused because no household exists yet (`IDN-R01`)."""

    code = "setup_required"

    def __init__(self) -> None:
        super().__init__(SETUP_REQUIRED_MESSAGE)


class AlreadySetUp(Conflict):
    """Setup asked for a second time, which is refused permanently (`IDN-R01`)."""

    code = "setup_already_done"

    def __init__(self) -> None:
        super().__init__(ALREADY_SET_UP_MESSAGE)


class CrossSiteRefused(UnsafeRequest):
    """A request that changes data without the token of the page that served it (`IDN-R41`)."""

    code = "cross_site_refused"

    def __init__(self) -> None:
        super().__init__(CROSS_SITE_REFUSED_MESSAGE)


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
