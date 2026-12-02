"""Which accounts a member may read, as SQL: `ACC-R09`, `ACC-R11` — one place, and why.

Two of this area's adapters select transactions by the accounts a member may read: the rows an
application of a rule runs over (`CAT-R23`) and the rows the review queue holds (`CAT-R24`). The
condition is the same in both, and it is the rule `ACC-R11` states — a shared account, a private
account of the member's own, and a private account somebody granted them access to, and no exception
for an Owner — so it is written once here rather than twice: two copies of a visibility rule are two
chances to disagree about who may see what.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.accounts.adapters import tables
from spendle.accounts.domain.accounts import Visibility


def the_accounts_a_member_may_read(
    *, household_id: str, member_id: str
) -> tuple[sa.ColumnElement[bool], ...]:
    """`ACC-R09`, `ACC-R11`: the accounts of this household that this member may read.

    An Owner is not an exception (`ACC-R11`): a private account that is not theirs and was not
    granted to them is not among these, so a rule's application counts and changes nothing of it
    (`CAT-R23`) and the review queue holds no row of it (`CAT-R24`).
    """
    grants = tables.account_grants
    return (
        tables.accounts.c.household_id == household_id,
        sa.or_(
            tables.accounts.c.visibility == Visibility.SHARED.value,
            tables.accounts.c.owner_member_id == member_id,
            sa.exists(
                sa.select(grants.c.account_id).where(
                    grants.c.account_id == tables.accounts.c.id,
                    grants.c.member_id == member_id,
                )
            ),
        ),
    )
