"""The version of the code that took a backup: `OPS-R17`.

`OPS-R17` asks a manifest to name "the spendle version", and the only version this repository has is
the one `backend/pyproject.toml` declares, which is what the installed distribution reports. That is
the honest answer rather than a string written into a module: it moves when the package moves, it is
the same value in the running image as in the toolchain container, and a release that pins an image
by version (D14) pins this with it.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

#: The distribution's own name, as `pyproject.toml` declares it.
PACKAGE = "spendle"
#: What is answered where the code is not installed as a package at all. It is not a version, and it
#: does not pretend to be one — a manifest naming it says plainly that the version was not known.
UNKNOWN = "unknown"


def the_version_of_spendle() -> str:
    """`OPS-R17`: the version of this application, as the installed package reports it."""
    try:
        return version(PACKAGE)
    except PackageNotFoundError:
        return UNKNOWN
