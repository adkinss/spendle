"""Where a refusal becomes a response: one translation for every area (`SPD-R27`, `IDN-R50`).

Every failure the application raises on purpose is a `SpendleError`, and each carries a stable code
and a message a member can read. This module is the only place that turns one into a status, so
a rule
never becomes an accidental 500 and no route has to remember which refusal means what.

The status is chosen from the kind of refusal: a value that cannot mean anything is 422, a request
with no valid identity behind it is 401, something the household cannot be asked for is 404, a role
that may not act is 403, a state that refuses the act is 409, and a system outside this application
that did not answer or answered something unusable is 502. Anything the layer does not recognise is
answered as a 500 rather than guessed at, which is what would happen without this handler at all.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from spendle.shared.domain.errors import (
    Conflict,
    ExternalFailure,
    Forbidden,
    NotFound,
    SpendleError,
    Unauthenticated,
    UnsafeRequest,
    ValidationFailed,
)

STATUS_BY_KIND: dict[type[SpendleError], int] = {
    ValidationFailed: 422,
    Unauthenticated: 401,
    NotFound: 404,
    Forbidden: 403,
    UnsafeRequest: 403,
    Conflict: 409,
    ExternalFailure: 502,
}
UNANSWERED = 500


def status_for(error: SpendleError) -> int:
    """The status of a refusal, read from the kind of failure it is."""
    return next(
        (STATUS_BY_KIND[kind] for kind in type(error).__mro__ if kind in STATUS_BY_KIND),
        UNANSWERED,
    )


def response_for(error: SpendleError) -> JSONResponse:
    """`SPD-R27`: the refusal, as one shape, with the code a client branches on."""
    return JSONResponse(error.as_body(), status_code=status_for(error))


async def translate_spendle_error(_request: Request, error: Exception) -> JSONResponse:
    """The handler the application registers for `SpendleError`."""
    if not isinstance(error, SpendleError):
        raise error
    return response_for(error)


def install_error_handlers(app: FastAPI) -> None:
    """Give the application its one translation of a domain refusal."""
    app.add_exception_handler(SpendleError, translate_spendle_error)
