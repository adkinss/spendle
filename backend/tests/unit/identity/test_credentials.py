"""Login names and passwords: `IDN-R14` to `IDN-R16` (`PLAN.md` slice 1.1).

These are the rules first-run setup, invitation acceptance and every other form share, so a refusal
reads the same wherever it is met. The messages are the approved copy of
`docs/mocks/phase-01-identity/setup.html`.

A login name holds ASCII letters only. `IDN-R14` says "letters" and does not say which, so the
reading is recorded in `PLAN.md`: comparing names without regard to case is then `lower()`, and a
name that only looks like another, such as one written with a Cyrillic "a", cannot be created.
"""

from __future__ import annotations

import unicodedata

import pytest

from spendle.identity.domain.credentials import (
    LOGIN_NAME_EMAIL_PROBLEM,
    LOGIN_NAME_PROBLEM,
    PASSWORD_LENGTH_PROBLEM,
    PASSWORD_REUSES_NAME_PROBLEM,
    check_display_name,
    check_login_name,
    check_password,
    login_key,
)
from spendle.identity.domain.errors import InvalidDisplayName, InvalidLoginName, InvalidPassword

# The names a password is checked against. Both are long enough that a password equal to them is
# refused by the name rule rather than the length rule, which the two must not be confused about.
LOGIN_NAME = "sam.smith.2026"
DISPLAY_NAME = "Samuel Smith"

ACCEPTED_LOGIN_NAMES = ["abc", "sam", "Sam", "sam.smith", "sam-smith", "sam_smith", "Sam42"]

REFUSED_LOGIN_NAMES = [
    "",  # nothing at all
    "ab",  # two characters
    "sam smith",  # a space
    " sam",  # a leading space: refused, never trimmed away silently
    "sam\u00a0smith",  # a non-breaking space
    "sam+smith",  # a plus
    "sam/smith",  # a slash
    "sam!",  # punctuation
    "zo\u00eb",  # a non-ASCII letter
    "s\u0430m",  # a Cyrillic "a", which looks like the ASCII one
]


@pytest.mark.parametrize("value", ACCEPTED_LOGIN_NAMES)
def test_IDN_R14_login_name_accepts_letters_digits_dot_dash_and_underscore(value: str) -> None:
    """`IDN-R14`: 3 to 64 characters, from five allowed kinds of character."""
    assert check_login_name(value) == value


def test_IDN_R14_login_name_is_three_to_sixty_four_characters() -> None:
    """`IDN-R14`: the shortest allowed name and the longest one, and one beyond refused."""
    assert check_login_name("a" * 64) == "a" * 64
    with pytest.raises(InvalidLoginName):
        check_login_name("a" * 65)


@pytest.mark.parametrize("value", REFUSED_LOGIN_NAMES)
def test_IDN_R14_login_name_refuses_everything_else(value: str) -> None:
    """`IDN-R14`: a name outside the allowed characters is refused, not repaired."""
    with pytest.raises(InvalidLoginName) as refusal:
        check_login_name(value)
    assert str(refusal.value) == LOGIN_NAME_PROBLEM


def test_IDN_R14_login_name_keeps_its_case_and_compares_without_it() -> None:
    """`IDN-R14`: uniqueness ignores case, and the name still prints as it was typed."""
    assert check_login_name("Sam.Smith") == "Sam.Smith"
    assert login_key("Sam.Smith") == "sam.smith"
    assert login_key("SAM.SMITH") == login_key("sam.smith")
    with pytest.raises(InvalidLoginName):
        login_key("ab")


@pytest.mark.parametrize("value", ["sam@example.com", "sam@localhost", "SAM@EXAMPLE.COM"])
def test_IDN_R15_login_name_that_is_an_email_address_is_refused_by_that_rule(value: str) -> None:
    """`IDN-R15`: an email address is refused as an email address, not as a stray character."""
    with pytest.raises(InvalidLoginName) as refusal:
        check_login_name(value)
    assert str(refusal.value) == LOGIN_NAME_EMAIL_PROBLEM


def test_IDN_R16_password_is_twelve_to_one_hundred_twenty_eight_characters() -> None:
    """`IDN-R16`: eleven characters are refused, twelve accepted, 128 accepted and 129 refused."""
    assert check_password("x" * 12, login_name=LOGIN_NAME, display_name=DISPLAY_NAME) == "x" * 12
    assert check_password("x" * 128, login_name=LOGIN_NAME, display_name=DISPLAY_NAME) == "x" * 128
    with pytest.raises(InvalidPassword) as refusal:
        check_password("x" * 11, login_name=LOGIN_NAME, display_name=DISPLAY_NAME)
    assert str(refusal.value) == PASSWORD_LENGTH_PROBLEM
    with pytest.raises(InvalidPassword):
        check_password("x" * 129, login_name=LOGIN_NAME, display_name=DISPLAY_NAME)


@pytest.mark.parametrize(
    "value",
    ["sam.smith.2026", "SAM.SMITH.2026", "Sam.Smith.2026", "samuel smith", "Samuel Smith"],
)
def test_IDN_R16_password_may_not_be_the_login_name_or_the_display_name(value: str) -> None:
    """`IDN-R16`: a password equal to either name, in any case, is refused."""
    with pytest.raises(InvalidPassword) as refusal:
        check_password(value, login_name=LOGIN_NAME, display_name=DISPLAY_NAME)
    assert str(refusal.value) == PASSWORD_REUSES_NAME_PROBLEM


def test_IDN_R16_password_is_measured_in_characters_not_bytes() -> None:
    """`IDN-R16`: 128 characters are 128 characters, however many bytes they take to write down."""
    accented = "\u00e9" * 128  # 256 bytes, but 128 characters
    assert check_password(accented, login_name=LOGIN_NAME, display_name=DISPLAY_NAME) == accented
    with pytest.raises(InvalidPassword):
        check_password("\u00e9" * 129, login_name=LOGIN_NAME, display_name=DISPLAY_NAME)


def test_IDN_R16_password_is_kept_in_nfc() -> None:
    """The same password typed on two keyboards is one password, so it is kept composed."""
    decomposed = "cafe\u0301" * 4
    kept = check_password(decomposed, login_name=LOGIN_NAME, display_name=DISPLAY_NAME)
    assert kept == unicodedata.normalize("NFC", decomposed)
    assert kept != decomposed
    assert len(kept) == 16


def test_IDN_R14_the_refusals_are_the_approved_copy() -> None:
    """The refusals are the sentences the setup mock approved, word for word."""
    with pytest.raises(InvalidLoginName) as too_short:
        check_login_name("ab")
    assert str(too_short.value) == (
        "A login name is 3 to 64 characters, using letters, digits, dot, dash or underscore."
    )
    with pytest.raises(InvalidLoginName) as an_email:
        check_login_name("sam@example.com")
    assert str(an_email.value) == "That looks like an email address, and a login name is not one."
    with pytest.raises(InvalidPassword) as short_password:
        check_password("x" * 11, login_name=LOGIN_NAME, display_name=DISPLAY_NAME)
    assert str(short_password.value) == "A password is 12 to 128 characters."


def test_IDN_R06_display_name_is_required_and_kept_trimmed() -> None:
    """`IDN-R06`: a member has a display name, and a blank one is refused."""
    assert check_display_name("  Sam  ") == "Sam"
    assert check_display_name("Sam Smith") == "Sam Smith"
    with pytest.raises(InvalidDisplayName) as refusal:
        check_display_name("   ")
    assert str(refusal.value) == "A display name is required."
