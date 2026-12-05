"""The operations tests that need a real stack, not a real process (`PLAN.md` section 4).

These are the tests a running instance is the only witness to: the one command of `OPS-R01`, the
backup and the restore round trip of `OPS-R26`, and the job lock of `OPS-R13`. They start their own
Compose project, under a name of their own, and they publish no port of the main stack's: the
`ops-tools` container runs them with the host's Docker socket mounted, which is why they are behind
the `docker_stack` marker and why the plain pytest run of the gate leaves that marker out.
"""
