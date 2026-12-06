"""The identity area's tables, and the constraints that make its rules impossible to break.

`PLAN.md` section 3 puts the SQLAlchemy tables in the area's adapters layer, and slice 1.2 asks for
the constraints that make `IDN-R07` and `IDN-R14` impossible to break. Two of them belong to the
schema rather than to a rule in Python:

- **`IDN-R14`**, a login name unique within the household without regard to case: `login_key` is a
  generated column and the unique index is over it, so a row whose key disagreed with its own name
  could not be written at all, and the shape of a name is a check constraint beside it. `IDN-R15`
  falls out of the same check, because an email address carries a character the shape forbids.
- **`IDN-R07`**, a household with at least one `ACTIVE` `OWNER` at all times: a constraint trigger,
  created by the migration (`migrations/versions/`) because a rule about *other* rows is not
  something a table constraint can express. It is deferred to the commit, so ownership moves inside
  one transaction and a commit that would leave nobody in charge is refused.

Every check here is written from the constants the domain already keeps — the shape and length of a
login name, the two session limits, the lifetime of an invitation and of a reset, the roles, the
states — so the schema and the rules cannot drift apart without one of them failing.

The migration is the schema's history and this module is the application's view of it, so the tables
are written twice. `tests/integration/identity/test_schema.py` writes its rows through this metadata
against a database the migration built, and fails loudly the moment the two disagree.
"""

from __future__ import annotations

from datetime import timedelta

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from spendle.identity.domain.credentials import LOGIN_NAME_MAX, LOGIN_NAME_MIN
from spendle.identity.domain.households import (
    CURRENCY,
    DEFAULT_BACKUP_HOUR,
    DEFAULT_DETAILED_LOGGING,
)
from spendle.identity.domain.links import (
    INVITATION_LIFETIME,
    RESET_LIFETIME,
    InvitationState,
)
from spendle.identity.domain.members import Status
from spendle.identity.domain.sessions import ABSOLUTE_LIMIT
from spendle.shared.domain.viewer import Role

#: `IDN-R04`: the index that admits one household, and the constraint a second setup trips.
ONE_HOUSEHOLD_INDEX = "uq_households_one_household"

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

LOGIN_NAME_SHAPE = f"login_name ~ '^[A-Za-z0-9._-]{{{LOGIN_NAME_MIN},{LOGIN_NAME_MAX}}}$'"
ROLE_IN = ", ".join(f"'{role.value}'" for role in Role)
STATUS_IN = ", ".join(f"'{state.value}'" for state in Status)
INVITATION_ROLE_IN = ", ".join(f"'{role.value}'" for role in Role if role is not Role.OWNER)
INVITATION_STATE_IN = ", ".join(f"'{state.value}'" for state in InvitationState)


def as_interval(span: timedelta) -> str:
    """A `timedelta` as the PostgreSQL interval a check below is written against."""
    total = int(span.total_seconds())
    days, rest = divmod(total, 24 * 60 * 60)
    hours, rest = divmod(rest, 60 * 60)
    minutes, seconds = divmod(rest, 60)
    parts = [
        f"{count} {name}" + ("" if count == 1 else "s")
        for count, name in (
            (days, "day"),
            (hours, "hour"),
            (minutes, "minute"),
            (seconds, "second"),
        )
        if count
    ]
    return "interval '" + " ".join(parts) + "'"


households = sa.Table(
    "households",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("currency", sa.Text, nullable=False, server_default=sa.text(f"'{CURRENCY}'")),
    sa.Column("time_zone", sa.Text, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `SYN-R21`: the hour of the household's own day the daily sync runs at. It has a server default
    # so that the migration can add it to a household that already exists without inventing a value
    # per row, and the check is the rule `IDN-R11` and `SYN-R21` write through.
    sa.Column("sync_hour", sa.Integer, nullable=False, server_default=sa.text("6")),
    # `OPS-R18`, `OPS-R32`: the hour of the household's own day the daily backup runs at. The sync
    # hour's own arrangement, for the same reasons: a server default, so the migration can add it to
    # a household that already exists, and the check that keeps it to a day.
    sa.Column(
        "backup_hour",
        sa.Integer,
        nullable=False,
        server_default=sa.text(str(DEFAULT_BACKUP_HOUR)),
    ),
    # `OPS-R38`, `OPS-R32`: whether the household's logs carry the extra detail `OPS-R37` leaves
    # out. Off is the normal level and the safe value, so the column has a server default of `false`
    # and a household that already exists is given it rather than a raise.
    sa.Column(
        "detailed_logging",
        sa.Boolean,
        nullable=False,
        server_default=sa.text(str(DEFAULT_DETAILED_LOGGING).lower()),
    ),
    sa.CheckConstraint("btrim(name) <> ''", name="name_is_not_blank"),
    sa.CheckConstraint("btrim(time_zone) <> ''", name="time_zone_is_not_blank"),
    sa.CheckConstraint(f"currency = '{CURRENCY}'", name="currency_is_usd"),
    sa.CheckConstraint("sync_hour BETWEEN 0 AND 23", name="sync_hour_is_an_hour_of_the_day"),
    sa.CheckConstraint("backup_hour BETWEEN 0 AND 23", name="backup_hour_is_an_hour_of_the_day"),
    # `IDN-R01`, `IDN-R04`: one household per instance, which the database settles and the
    # application cannot be talked out of. An index on a constant expression admits exactly one row.
    sa.Index(ONE_HOUSEHOLD_INDEX, sa.literal_column("(true)"), unique=True),
)

members = sa.Table(
    "members",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "household_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("households.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("login_name", sa.Text, nullable=False),
    # `IDN-R14`: the name as it is compared, generated so a row cannot disagree with its own name.
    sa.Column("login_key", sa.Text, sa.Computed("lower(login_name)", persisted=True)),
    sa.Column("display_name", sa.Text, nullable=False),
    # `IDN-R17`: a password is only ever an Argon2id hash, and this is where the plaintext would go.
    sa.Column("password_hash", sa.Text, nullable=False),
    sa.Column("role", sa.Text, nullable=False),
    sa.Column(
        "status",
        sa.Text,
        nullable=False,
        server_default=sa.text(f"'{Status.ACTIVE.value}'"),
    ),
    # `IDN-R13`, `IDN-R48`: a member's own display zone, and NULL means the household's.
    sa.Column("time_zone", sa.Text, nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `IDN-R44`, `IDN-R46`: deactivation is a status with the time it happened, not a deletion.
    sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(LOGIN_NAME_SHAPE, name="login_name_shape"),
    sa.CheckConstraint("btrim(display_name) <> ''", name="display_name_is_not_blank"),
    sa.CheckConstraint("password_hash LIKE '$argon2id$%'", name="password_is_an_argon2id_hash"),
    sa.CheckConstraint(f"role IN ({ROLE_IN})", name="role_is_one_of_three"),
    sa.CheckConstraint(f"status IN ({STATUS_IN})", name="status_is_one_of_two"),
    sa.CheckConstraint(
        f"(status = '{Status.DEACTIVATED.value}') = (deactivated_at IS NOT NULL)",
        name="deactivation_and_its_time_agree",
    ),
    sa.UniqueConstraint("household_id", "login_key", name="uq_members_household_login_key"),
)

sessions = sa.Table(
    "sessions",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "household_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("households.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "member_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `IDN-R38`: only a hash of the token is ever stored, and one token is one session.
    sa.Column("token_hash", sa.Text, nullable=False, unique=True),
    # `IDN-R41`: the per-session token a request that changes data must carry, hashed as well.
    sa.Column("csrf_hash", sa.Text, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    # `IDN-R40`: the total lifetime is a cap the row itself carries, so no code path can store an
    # expiry beyond it. The idle limit is deliberately *not* a check here: it is computed from
    # `last_seen_at` at every read (`spendle.identity.domain.sessions.has_ended`), so it is not a
    # property of a stored row, and a session made today with a 30-day expiry is exactly right.
    sa.CheckConstraint("last_seen_at >= created_at", name="a_use_is_not_before_creation"),
    sa.CheckConstraint("expires_at > created_at", name="a_session_expires_after_it_is_made"),
    sa.CheckConstraint(
        f"expires_at <= created_at + {as_interval(ABSOLUTE_LIMIT)}",
        name="a_session_never_outlives_its_total_lifetime",
    ),
)

invites = sa.Table(
    "invites",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "household_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("households.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `IDN-R20`: the hash and never the token. The one column beyond that rule's list is the
    # household, because every read is scoped by it (`IDN-R49`).
    sa.Column("token_hash", sa.Text, nullable=False, unique=True),
    sa.Column("role", sa.Text, nullable=False),
    sa.Column(
        "created_by_member_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column(
        "state",
        sa.Text,
        nullable=False,
        server_default=sa.text(f"'{InvitationState.PENDING.value}'"),
    ),
    # `IDN-R23`: the invitation's own record of when it was accepted, and `IDN-R20`'s four states
    # are the states only one of which has such a time.
    sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(f"role IN ({INVITATION_ROLE_IN})", name="an_invitation_is_not_ownership"),
    sa.CheckConstraint(f"state IN ({INVITATION_STATE_IN})", name="state_is_one_of_four"),
    sa.CheckConstraint(
        f"(state = '{InvitationState.ACCEPTED.value}') = (accepted_at IS NOT NULL)",
        name="acceptance_and_its_time_agree",
    ),
    sa.CheckConstraint(
        f"expires_at = created_at + {as_interval(INVITATION_LIFETIME)}",
        name="an_invitation_expires_in_seven_days",
    ),
)

resets = sa.Table(
    "resets",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "household_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("households.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "member_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `IDN-R32`, `IDN-R33`: the recovery command has no session and no member behind it, so the
    # reset it prints names no creator. An Owner creating one names themselves.
    sa.Column(
        "created_by_member_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    sa.Column("token_hash", sa.Text, nullable=False, unique=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    # `IDN-R30`: a reset link is single use, and the time it was used is the record of that.
    sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(
        f"expires_at = created_at + {as_interval(RESET_LIFETIME)}",
        name="a_reset_expires_in_an_hour",
    ),
    sa.CheckConstraint(
        "used_at IS NULL OR used_at >= created_at", name="a_reset_is_used_after_it_is_made"
    ),
)

# The failures `IDN-R35` counts, added by slice 1.4's revision. There is deliberately no member and
# no household here: what is kept is the login name that was *typed*, which need not belong to
# anybody, and the address the attempt came from. `S32`'s lockout is five attempts on names nobody
# holds, so a foreign key would make the rule untestable.
sign_in_attempts = sa.Table(
    "sign_in_attempts",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("login_key", sa.Text, nullable=False),
    sa.Column("client_address", sa.Text, nullable=False),
    sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("btrim(login_key) <> ''", name="login_key_is_not_blank"),
    sa.CheckConstraint("btrim(client_address) <> ''", name="client_address_is_not_blank"),
    # The two questions the lockout asks — five failures for this name, five from this address —
    # each answered by one index rather than by reading a table that only ever grows.
    sa.Index("ix_sign_in_attempts_login_key_at", "login_key", "at"),
    sa.Index("ix_sign_in_attempts_client_address_at", "client_address", "at"),
)

# The asks `IDN-R31` counts, added by slice 1.7's revision. Like the failed sign-ins of `IDN-R35`
# and for the same reason, there is deliberately no member and no household here: what is kept is
# that this address asked, so that the limit can be counted without the count answering which login
# names were asked about — which is what the identical answer of `IDN-R31` promises.
reset_asks = sa.Table(
    "reset_asks",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("client_address", sa.Text, nullable=False),
    sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("btrim(client_address) <> ''", name="client_address_is_not_blank"),
    # The one question the limit asks — how many asks this address made inside the hour — is
    # answered by one index rather than by reading a table that only ever grows.
    sa.Index("ix_reset_asks_client_address_requested_at", "client_address", "requested_at"),
)

# The requests an Owner sees and acts on: one per member, pending until an Owner turns it into a
# link (`IDN-R31`). Unlike the asks, this names the member, because it is the member and their
# display name that the Owner's screen shows, and it is the member a link is then made for.
reset_requests = sa.Table(
    "reset_requests",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "household_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("households.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "member_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(
        "fulfilled_at IS NULL OR fulfilled_at >= requested_at",
        name="a_request_is_answered_after_it_is_made",
    ),
    # One *pending* request per member, and no more: the Owner's screen shows an ask rather than a
    # count of them, so a second pending row for one member is not a state the application should
    # be able to reach. Answered rows stay, and a partial index is what lets a member ask again.
    sa.Index(
        "uq_reset_requests_one_pending_request_for_a_member",
        "member_id",
        unique=True,
        postgresql_where=sa.text("fulfilled_at IS NULL"),
    ),
)

audit_events = sa.Table(
    "audit_events",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "household_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("households.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `IDN-R33`: an act with no member behind it — the recovery command — names no acting member.
    sa.Column(
        "acting_member_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    # `IDN-R51`: the kind of act, the time, and whatever the act needs to be read back. The kind is
    # free text rather than a check: `IDN-R51`'s list is the identity area's, and the later areas
    # append their own acts to this one trail.
    sa.Column("kind", sa.Text, nullable=False),
    sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("details", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
)
