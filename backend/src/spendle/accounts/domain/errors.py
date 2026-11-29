"""The refusals of the accounts area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Three of them are the refusals `ACC-S02`
and `ACC-S04` name: a type that is not one of the six, a name another active account holds, and a
member who is not the account's owner trying to change what belongs to them.
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, ValidationFailed


class UnknownAccountType(ValidationFailed):
    """A type `ACC-R02` does not name, such as `WALLET` (`ACC-S02`)."""

    code = "unknown_account_type"
    field = "type"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no account type {value!r}")


class InvalidAccountName(ValidationFailed):
    """A name that is not one to 64 characters (`ACC-R03`)."""

    code = "invalid_account_name"
    field = "name"

    def __init__(self) -> None:
        super().__init__("An account name needs 1 to 64 characters.")


class DuplicateAccountName(Conflict):
    """A name one of the household's active accounts already holds (`ACC-R03`, `ACC-S02`).

    Only the active ones are counted, because `ACC-R06` keeps an archived account in the record
    without keeping its name in the way of a new one.
    """

    code = "duplicate_account_name"
    field = "name"

    def __init__(self, name: str) -> None:
        super().__init__(f"You already have an account named {name!r}.")


class NotAccountOwner(Conflict):
    """A member who does not own the account changing its visibility (`ACC-R04`, `ACC-R11`).

    An Owner of the household gets this refusal too: `ACC-R04` gives the act to the owning
    member and to nobody else, and `ACC-R11` says an Owner has no exception to a member's
    own account.
    """

    code = "not_account_owner"

    def __init__(self) -> None:
        super().__init__("Only the member who owns an account can change its visibility.")
