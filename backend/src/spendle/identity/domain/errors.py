"""The refusals of the identity area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Two are deliberate: `LinkRefused` carries
one fixed sentence and takes no argument at all, so no caller can say whether a link was unknown,
expired, revoked or already used (`IDN-R24`), and `SessionExpired` says only that a session ended.
"""

from __future__ import annotations

from spendle.shared.domain.errors import (
    Conflict,
    NotFound,
    Unauthenticated,
    UnsafeRequest,
    ValidationFailed,
)

LINK_REFUSED_MESSAGE = "This link cannot be used."
SESSION_ENDED_MESSAGE = "This session has ended. Sign in again."
# `IDN-R01`: `SPD-R31`'s two sentences about a household that is not there yet, said about Spendle
# rather than about "this instance" (section 6 of the plain-words amendment, section 2 of it).
SETUP_REQUIRED_MESSAGE = "Spendle has not been set up yet."
ALREADY_SET_UP_MESSAGE = "Spendle has already been set up."
CROSS_SITE_REFUSED_MESSAGE = "This request did not come from the Spendle page."
# `IDN-R34`: the one sentence an unknown login name, a wrong password, a deactivated member and a
# locked attempt all get. It is word for word what the approved `sign-in.html` shows.
SIGN_IN_REFUSED_MESSAGE = (
    "Those details did not work. The login name or the password did not match, or that member is"
    " not active. Nothing was changed."
)
# `IDN-R32`: the command recovers a named `ACTIVE` Owner, and says no more than that it did not.
RECOVERY_REFUSED_MESSAGE = "There is no active Owner with that login name."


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


class InvalidSyncHour(ValidationFailed):
    """`SYN-R21`: a sync hour that is not an hour of a day.

    An hour is 0 to 23 on the household's own clock, and `SYN-R46` keeps it the server's: a value
    outside that range cannot be stored at all, so it is refused where it is written — at setup and
    when an Owner changes it — rather than at the job that would have to guess what it meant.
    """

    code = "invalid_sync_hour"
    field = "sync_hour"

    def __init__(self, value: int) -> None:
        super().__init__(
            f"A sync hour is an hour of the day, from 0 to 23, and this one is {value}."
        )
        self.value = value


class InvalidBackupHour(ValidationFailed):
    """`OPS-R18`, `OPS-R32`: a backup hour that is not an hour of a day.

    The sync hour's rule in the backup's own words (`InvalidSyncHour`), because the refusal names
    the setting an operator goes and fixes, and a household has two hours rather than one.
    """

    code = "invalid_backup_hour"
    field = "backup_hour"

    def __init__(self, value: int) -> None:
        super().__init__(
            f"A backup hour is an hour of the day, from 0 to 23, and this one is {value}."
        )
        self.value = value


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


class LinkRefused(NotFound):
    """An invite or reset link that cannot be used: four causes, one sentence (`IDN-R24`).

    A kind of `NotFound` because that is what it is: the household cannot be asked for that link.
    Whether it never existed, has expired, was revoked or has been used is deliberately not said.
    """

    code = "link_refused"

    def __init__(self) -> None:
        super().__init__(LINK_REFUSED_MESSAGE)


class InviteNotFound(NotFound):
    """An invitation id that names nobody in this household (`IDN-R21`)."""

    code = "invite_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such invitation.")


class ResetRequestNotFound(NotFound):
    """A reset request id that names nothing pending in this household (`IDN-R31`)."""

    code = "reset_request_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such reset request.")


class RecoveryRefused(NotFound):
    """A recovery command asked for a login name that is not an `ACTIVE` Owner (`IDN-R32`).

    A kind of `NotFound` for the reason `MemberNotFound` is: the household cannot be asked for that
    member. The command prints this sentence and stops; nothing is written.
    """

    code = "recovery_refused"

    def __init__(self) -> None:
        super().__init__(RECOVERY_REFUSED_MESSAGE)


class SessionExpired(Unauthenticated):
    """A session that has ended, by idleness or by age (`IDN-R40`).

    It is a kind of `Unauthenticated` rather than the root error, because that is what it is: the
    request carries no identity any more, and the client's answer is the same as for a sign-in that
    was not granted — ask the member to sign in again.
    """

    code = "session_expired"

    def __init__(self) -> None:
        super().__init__(SESSION_ENDED_MESSAGE)


class SignInRefused(Unauthenticated):
    """Sign-in not granted (`IDN-R34`, `IDN-R35`).

    One refusal covers four causes — an unknown login name, a wrong password, a deactivated member
    and a locked attempt — and it deliberately does not say which one it was. That is the whole
    point of `IDN-R34`, and `IDN-R35` sends a locked attempt down the same path so that a lock
    cannot be used to learn whether a login name exists.
    """

    code = "sign_in_refused"

    def __init__(self) -> None:
        super().__init__(SIGN_IN_REFUSED_MESSAGE)


class MemberNotFound(NotFound):
    """A member id that names nobody in this household (`IDN-R09`, `IDN-R44`)."""

    code = "member_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such member.")


class HouseholdNotFound(NotFound):
    """A household id that names no row (`SPD-R06`, `SYN-R23`).

    A household is a singleton (`IDN-R04`) and a viewer's session points at the one there is, so
    nothing in this area can reach this state. It exists for the ports another area reads the
    household's own zone through (`spendle.sync.application.ports.Households`), because a reader
    that answered with a zone nobody declared would be inventing one rather than refusing.
    """

    code = "household_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such household.")


class SessionNotFound(NotFound):
    """A session id that is not one of the member's own (`IDN-R43`)."""

    code = "session_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such session.")


class CurrentSession(Conflict):
    """Ending the session in use, which signing out is for (`IDN-R36`, `IDN-R43`)."""

    code = "current_session"

    def __init__(self) -> None:
        super().__init__("This is the session you are using. Sign out to end it.")


class AlreadyDeactivated(Conflict):
    """A member who is already deactivated (`IDN-R44`).

    The act is refused rather than repeated, because a second deactivation would move the instant
    the member stopped being able to sign in, and the first one is the truthful answer.
    """

    code = "already_deactivated"

    def __init__(self) -> None:
        super().__init__("That member is already deactivated.")


class AlreadyActive(Conflict):
    """A member who is already active (`IDN-R46`).

    The mirror of `AlreadyDeactivated`: there is nothing to restore, so the act is refused rather
    than repeated.
    """

    code = "already_active"

    def __init__(self) -> None:
        super().__init__("That member is already active.")


class InvalidCurrentPassword(ValidationFailed):
    """A password change that did not bring the current password (`IDN-R18`)."""

    code = "invalid_current_password"
    field = "current_password"

    def __init__(self) -> None:
        super().__init__("That is not your current password.")


class ConfirmationRequired(Conflict):
    """`OPS-R33`: a display time zone change that was not confirmed on its own.

    A kind of `Conflict` because the state is the problem rather than the value: the change is two
    steps, the request reached the second without the first, and nothing has been written. The field
    is the one the confirmation arrives in, so a form marks the control `OPS-R33` asks for.
    """

    code = "confirmation_required"
    field = "confirm_time_zone_change"

    def __init__(self) -> None:
        super().__init__(
            "Changing the display time zone has to be confirmed separately. What will move is shown"
            " first, and the change is saved only when it is confirmed."
        )
