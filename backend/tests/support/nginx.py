"""The web server's own policy, rendered the way its image renders it (`PLD-R05`, `OPS-R39`).

The browser takes its Content Security Policy from the shell's server, and that policy names the
API host of `PLAID_ENV`. So `docker/nginx.conf` is a template: the image runs
`docker/05-plaid-host.envsh` at start, which turns `PLAID_ENV` into `PLAID_API_HOST`, and then
fills the one `${PLAID_API_HOST}` of the template in. This module does the same two steps with the
same script, so a test reads the headers that a container would send.
"""

from __future__ import annotations

import re
import subprocess

from tests.support.environment import REPO_ROOT

TEMPLATE = REPO_ROOT / "docker/nginx.conf"
HOST_SCRIPT = REPO_ROOT / "docker/05-plaid-host.envsh"
VARIABLE = "PLAID_API_HOST"


def host_for(plaid_env: str | None) -> subprocess.CompletedProcess[str]:
    """Run the image's own script with `PLAID_ENV` set, and read the host it exports."""
    environment = {"PATH": "/usr/bin:/bin"}
    if plaid_env is not None:
        environment["PLAID_ENV"] = plaid_env
    return subprocess.run(
        ["sh", "-c", f'. "{HOST_SCRIPT}" && printf %s "${VARIABLE}"'],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def rendered_headers(plaid_env: str | None) -> dict[str, str]:
    """The four `add_header` lines the server would send for this `PLAID_ENV`."""
    ran = host_for(plaid_env)
    assert ran.returncode == 0, ran.stderr
    text = TEMPLATE.read_text().replace("${" + VARIABLE + "}", ran.stdout)
    return dict(re.findall(r'add_header\s+(\S+)\s+"([^"]*)"', text))
