"""The bank, faked: the local SimpleFIN server the tests reach instead of the Bridge.

`PLAN.md` section 4 names this fake and `003` section 4 says what it has to be able to do, and
nothing else uses it: the application has no path to this package, and a test reaches it through the
real client over a real socket. `server.py` holds the server and its knobs;
`fixtures/account_set.json` is the Account Set it answers with.
"""

from __future__ import annotations

from tests.support.simplefin_fake.server import REDIRECTED_ACCOUNTS_PATH, FakeBank, Received

__all__ = ["REDIRECTED_ACCOUNTS_PATH", "FakeBank", "Received"]
