"""Which role the application connects as, and what the migration step owes it (`OPS-R06`).

`docker-compose.yml` gives the application an address of its own — `DATABASE_URL` — so that the
process serving requests is not the role that owns the schema (`OPS-R06`'s "the migration step runs
as the owner role ... the application uses a role with only the rights the specs allow"). Nothing
else creates that role: it is not in a migration, because a migration runs as the owner *after* the
role would be needed to connect, and it is not something an operator types, because `OPS-S01` wants
one command to bring a clean checkout up. So the migration step creates it, and this file is the
decision that says which role that is.

**A pure function of the two addresses, and nothing else.** The decision is: the application's own
user name, its password, and whether there is a role to make at all — a household that runs
everything as one role is a legitimate configuration, and then this answers "nothing to do" rather
than creating a second role nobody uses. How the role is made, and what it is granted, is the
adapter's, so this file can be read and tested without a database.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from spendle.shared.domain.errors import InvalidSetting

#: `IDN-R52`: the one table the application may not rewrite, whatever else it is granted. Revision
#: 0001 puts a trigger on it as well; the grant is the second guard, not the only one.
APPEND_ONLY_TABLE = "audit_events"


@dataclass(frozen=True)
class Connection:
    """The parts of a database address the migration step acts on."""

    user: str
    password: str
    database: str


@dataclass(frozen=True)
class ApplicationRole:
    """The role the application connects as (`OPS-R06`), which is not the owner's own."""

    name: str
    password: str


def connection_of(url: str, *, setting: str) -> Connection:
    """The user, the password and the database of `url`, which the reader has already checked.

    `check_database_url` (`OPS-R06`'s rule) has refused anything that is not a PostgreSQL URL over
    asyncpg with a host, a password and a database by the time this runs. What it does not check is
    the user, because the application's own address has one by construction and this step is the
    only caller that needs the name of it — so an address with no user at all is refused here,
    naming the setting, rather than becoming a role with an empty name.
    """
    parsed = urlsplit(url)
    user = unquote(parsed.username or "")
    if not user:
        raise InvalidSetting(setting, "names no user to connect as")
    return Connection(
        user=user,
        password=unquote(parsed.password or ""),
        database=parsed.path.strip("/"),
    )


def the_role_to_make(owner: Connection, application: Connection) -> ApplicationRole | None:
    """`OPS-R06`: the application's own role, or nothing when the application runs as the owner.

    One household's choice, two shapes: separate roles, which is what `.env.example` ships and what
    lets the serving process be poorer than the schema's owner; or one role, in which case there is
    nothing to make and the step says so rather than failing on a role that already exists.
    """
    if application.user == owner.user:
        return None
    return ApplicationRole(name=application.user, password=application.password)
