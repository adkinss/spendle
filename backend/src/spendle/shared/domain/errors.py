"""The error types every area raises, each with a stable code a client can branch on.

The API layer translates these in one place, so a domain failure never becomes an accidental 500
(`SPD-R27`, `IDN-R50`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from spendle.shared.domain.viewer import Role


class SpendleError(Exception):
    """The root of every failure this application raises on purpose."""

    code: str = "error"
    #: The form field a refusal is about, where the refusal came from one (`IDN-S05` to `S07`). A
    #: refusal that belongs to no field leaves this `None`.
    field: str | None = None

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def details(self) -> dict[str, object]:
        """The facts a client branches on, beside the code and the sentence (`SPD-R27`).

        Empty for every refusal whose whole content is its sentence, which is nearly all of them. A
        refusal that names a moment — a sync's next allowed time (`SYN-R22`) — adds it here, so a
        screen can render it in the household's own zone (`SPD-R05`) instead of reading a time out
        of the prose it prints.
        """
        return {}

    def as_body(self) -> dict[str, dict[str, object]]:
        """How this refusal reads as a response body; the API layer decides its status.

        One shape for every refusal in the application, so a client branches on `code` and a form
        marks `field`, and the API layer never has to invent a second way to say no (`SPD-R27`).
        """
        error: dict[str, object] = {"code": self.code, "message": self.message, **self.details()}
        if self.field is not None:
            error["field"] = self.field
        return {"error": error}


class ValidationFailed(SpendleError):
    """The input cannot mean anything, and the message says what was wrong with it."""

    code = "validation_failed"


class UnknownPageSize(ValidationFailed):
    """`ACC-R35`, `ACC-R57`: a page size a read does not offer.

    The sizes a read offers are its own — a list of rows chooses differently from a list of pairs —
    and they travel in the sentence, so a client that reads it can fix its request without another
    round trip. A size outside them is a request that cannot be obeyed rather than a page that
    happens to be smaller or larger, because the wrong window is worse than a refusal (`SPD-R26`).
    """

    code = "unknown_page_size"
    field = "per_page"

    def __init__(self, per_page: int, *, offered: Sequence[int]) -> None:
        sizes = ", ".join(str(size) for size in offered[:-1])
        super().__init__(f"a page is read at {sizes} or {offered[-1]}, and not at {per_page}")


class InvalidPageNumber(ValidationFailed):
    """`ACC-R35`, `CAT-R38`: a page below the first, which is not a page a paged read holds.

    A read is counted from one, so nought and anything below it are a request that cannot be obeyed
    rather than a page that happens to be empty — the difference every paged read keeps between a
    page past the end, which is answered, and a page that is not a page.

    It is here rather than in one area's errors because two reads earn it, the transaction list's
    and the review queue's, and because a member meeting it should meet one sentence rather than
    two.
    """

    code = "invalid_page_number"
    field = "page"

    def __init__(self, page: int) -> None:
        super().__init__(f"pages are counted from 1, and {page} is not one")


class ContradictoryFilters(ValidationFailed):
    """`ACC-R36`, `CAT-R39`: filters that cannot stand together, with the field a form points at.

    A range that ends before it starts and an amount range whose ends are the wrong way round are
    one kind of mistake: the request names two things that cannot both be true, and what it would
    match is not a list anybody asked for. The list has a third of its own — a month beside a range
    — and it is the list's because the queue offers no month at all (`ACC-R36`, `CAT-R39`).
    """

    code = "contradictory_filters"

    def __init__(self, message: str, *, field: str) -> None:
        super().__init__(message)
        self.field = field


class UnknownTransactionOrigin(ValidationFailed):
    """`ACC-R36`, `CAT-R39` with `SPD-R16`: a source that is not one of the three, such as `BANK`.

    Every transaction records an origin — synced from a connection, imported from a file, or entered
    by hand (`SPD-R16`) — and both reads may be narrowed by it, so the refusal the two requests
    raise is one refusal rather than one each states for itself.
    """

    code = "unknown_transaction_origin"
    field = "origin"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no transaction origin {value!r}")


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


class ExternalFailure(SpendleError):
    """An outside system did not answer, or answered something this application cannot use.

    It is here rather than in one area's errors because every area that calls a system it does not
    control meets it: the bank (`SYN-R42`, `SYN-R43`), the model provider of `010`, and whatever a
    later spec puts behind the same kind of port. The API layer answers it as a `502`, because the
    failure is the other side's rather than this household's (`SPD-R27`).
    """

    code = "external_failure"


class CredentialUnreadable(SpendleError):
    """A stored credential cannot be read with this instance's key (`SYN-R09`, `SPD-R30`).

    Neither the value nor the key is quoted into the message, and that is the point of the refusal
    existing here: a credential is stored encrypted so that it appears nowhere it could be read
    (`SYN-R11`), and a refusal that repeated it would be the one place it did. It is answered as a
    `500`, because a key that does not open a stored credential is this instance's own fault rather
    than the request's.
    """

    code = "credential_unreadable"


class Unauthenticated(SpendleError):
    """No valid identity is behind this request (`IDN-R34`, `IDN-R40`).

    It is here rather than in one area's errors because it is about the request rather than about a
    household: a sign-in that cannot be granted and a session that has ended are both answered this
    way, and a client treats both by sending the member back to sign in.
    """

    code = "unauthenticated"


class Forbidden(SpendleError):
    """The viewer's role may not do this, and the refusal names the role (`IDN-R50`)."""

    code = "forbidden"

    def __init__(self, message: str, role: Role) -> None:
        super().__init__(message)
        self.role = role


class UnsafeRequest(SpendleError):
    """A request that changes data and did not prove it came from this application (`IDN-R41`).

    It is here rather than in one area's errors because every area with a write route meets it, and
    the refusal is the same wherever it is met: the page that served the form issues a token, and
    the submission must bring that token back, so a page on another origin cannot make the change.
    """

    code = "unsafe_request"
