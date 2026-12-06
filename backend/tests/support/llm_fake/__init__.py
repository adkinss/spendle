"""The model provider, faked: the local server the narration tests reach instead of a service.

`PLAN.md` section 4 names this fake and `010` section 3.5 says what it has to be able to do, and
nothing else uses it: the application has no path to this package, and a test reaches it through the
real client over a real socket. `server.py` holds the server and its knobs.
"""

from __future__ import annotations

from tests.support.llm_fake.server import FakeModel, Received

__all__ = ["FakeModel", "Received"]
