"""The error types every area raises, each with a stable code a client can branch on.

The API layer translates these in one place, so a domain failure never becomes an accidental 500
(`SPD-R27`, `IDN-R50`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from spendle.shared.domain.viewer import Role


class SpendleError(Exception):
    """The root of every failure this application raises on purpose."""

    code: str = "error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationFailed(SpendleError):
    """The input cannot mean anything, and the message says what was wrong with it."""

    code = "validation_failed"


class InvalidMoney(ValidationFailed):
    """Text that is not an amount, or a value that is not minor units (`SPD-R01`, `SPD-R02`)."""

    code = "invalid_money"


class InvalidTimeZone(ValidationFailed):
    """A zone name that no zone answers to (`SPD-R07`)."""

    code = "invalid_time_zone"


class InvalidInstant(ValidationFailed):
    """An instant with no zone, which cannot be stored or rendered (`SPD-R05`)."""

    code = "invalid_instant"


class InvalidDate(ValidationFailed):
    """A calendar date or month that does not exist (`SPD-R04`)."""

    code = "invalid_date"


class InvalidSetting(ValidationFailed):
    """A setting is missing or unusable, and the refusal names it (`OPS-R02`).

    The message reads `SETTING: what is wrong with it`, because a start that refuses has to say
    which setting to go and fix.
    """

    code = "invalid_setting"

    def __init__(self, setting: str, problem: str) -> None:
        super().__init__(f"{setting}: {problem}")
        self.setting = setting
        self.problem = problem


class NotFound(SpendleError):
    """The thing asked for is not there, or the viewer may not know that it is (`ACC-R12`)."""

    code = "not_found"


class Conflict(SpendleError):
    """The act cannot be done in the state the household is in."""

    code = "conflict"


class Forbidden(SpendleError):
    """The viewer's role may not do this, and the refusal names the role (`IDN-R50`)."""

    code = "forbidden"

    def __init__(self, message: str, role: Role) -> None:
        super().__init__(message)
        self.role = role
