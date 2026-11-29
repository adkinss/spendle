"""Login names and passwords: `IDN-R14` to `IDN-R16`.

A login name is 3 to 64 characters built from ASCII letters, digits, dot, dash or underscore. It is
compared without regard to case, which `login_key` is for, and it is never an email address. That
"letters" means ASCII is the reading recorded in `PLAN.md`: the comparison is then a plain
`lower()`, and a name that only looks like another, written with a Cyrillic "a", cannot exist.

A password is 12 to 128 characters, is not the login name or the display name, and is kept composed
(NFC) so that the same password typed on two keyboards is one password. Its length is counted in
characters, not bytes.
"""

from __future__ import annotations

import re
import unicodedata

from spendle.identity.domain.errors import InvalidDisplayName, InvalidLoginName, InvalidPassword

LOGIN_NAME_MIN = 3
LOGIN_NAME_MAX = 64
PASSWORD_MIN = 12
PASSWORD_MAX = 128

LOGIN_NAME_PROBLEM = (
    f"A login name is {LOGIN_NAME_MIN} to {LOGIN_NAME_MAX} characters, using letters, digits,"
    " dot, dash or underscore."
)
LOGIN_NAME_EMAIL_PROBLEM = "That looks like an email address, and a login name is not one."
LOGIN_NAME_TAKEN_PROBLEM = "That login name is already in use in this household."
PASSWORD_LENGTH_PROBLEM = f"A password is {PASSWORD_MIN} to {PASSWORD_MAX} characters."
PASSWORD_REUSES_NAME_PROBLEM = "A password cannot be your login name or display name."
DISPLAY_NAME_REQUIRED_PROBLEM = "A display name is required."

_LOGIN_NAME_RE = re.compile(rf"[A-Za-z0-9._-]{{{LOGIN_NAME_MIN},{LOGIN_NAME_MAX}}}\Z")


def check_login_name(value: str) -> str:
    """`IDN-R14`, `IDN-R15`: the name as it was typed, or a refusal that says what is wrong."""
    if _is_an_email_address(value):
        raise InvalidLoginName(LOGIN_NAME_EMAIL_PROBLEM)
    if _LOGIN_NAME_RE.match(value) is None:
        raise InvalidLoginName(LOGIN_NAME_PROBLEM)
    return value


def compared_name(value: str) -> str:
    """`IDN-R14`: what two login names are compared in, so `Sam` and `sam` are one name.

    It is the comparison on its own, without judging the name, because `IDN-R31`'s ask must answer
    the same thing whether a login name is malformed, unknown or held: the ask looks a name up by
    this, and never asks whether what it was given was a name at all.
    """
    return value.lower()


def login_key(value: str) -> str:
    """`IDN-R14`: the same comparison, of a name that has been checked as a name."""
    return compared_name(check_login_name(value))


def check_password(password: str, *, login_name: str, display_name: str) -> str:
    """`IDN-R16`: the password to store, composed, or a refusal."""
    kept = _composed(password)
    if not PASSWORD_MIN <= len(kept) <= PASSWORD_MAX:
        raise InvalidPassword(PASSWORD_LENGTH_PROBLEM)
    other_names = {_composed(login_name).casefold(), _composed(display_name).casefold()}
    if kept.casefold() in other_names:
        raise InvalidPassword(PASSWORD_REUSES_NAME_PROBLEM)
    return kept


def check_display_name(value: str) -> str:
    """`IDN-R06`: a display name is required, and surrounding space is not part of it."""
    trimmed = _composed(value).strip()
    if not trimmed:
        raise InvalidDisplayName(DISPLAY_NAME_REQUIRED_PROBLEM)
    return trimmed


def _is_an_email_address(value: str) -> bool:
    """Anything shaped like `local@domain`, which `IDN-R15` refuses as an email address."""
    local, at, domain = value.partition("@")
    return bool(at) and bool(local.strip()) and bool(domain.strip())


def _composed(value: str) -> str:
    """Text in NFC, so two spellings of one accented character are one string."""
    return unicodedata.normalize("NFC", value)
