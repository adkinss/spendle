"""The stack's own configuration: `OPS-R01`, `OPS-R02` and `SYN-R21` (slice 3.8).

A container is given its settings by `docker-compose.yml` and by nothing else. Compose reads `.env`
for interpolation — which is what fills the values in — but it passes into a container only what the
service declares, so a service that runs the application needs every setting the reader requires
(`OPS-R02`), or it refuses to start naming the one it lacks. That is a fact about two files, so it
is held against the file itself, in the way `test_headers.py` holds `docker/nginx.conf` to the
headers the application sets.

The list below is not maintained by hand: the second test reads it out of the file, so a service
that runs the application cannot escape the check by being written under a name nobody thought of.
"""

from __future__ import annotations

import re

from spendle.operations.adapters.environment import MigrationSettings, Settings
from tests.support.environment import REPO_ROOT

COMPOSE = REPO_ROOT / "docker-compose.yml"
#: The two entrypoints that read the settings and hold the instance up: the API, and the worker.
APPLICATION_MODULES = ("spendle.entrypoints.api", "spendle.entrypoints.worker")
#: The command line the migration step runs, which is the third thing this file reads the settings
#: for (`OPS-R06`): it reads a smaller surface than the application, and it must be given it.
MIGRATION_MODULE = "spendle.entrypoints.cli"
#: A service begins at two spaces; a setting of a service's `environment:` at six.
_SERVICE = re.compile(r"^  ([a-z][a-z0-9-]*):\s*$", re.MULTILINE)
_SETTING = re.compile(r"^      ([A-Z][A-Z0-9_]*):", re.MULTILINE)
#: An image line, which is the only other way a service gets its contents (`OPS-R01`).
_IMAGE = re.compile(r"^\s*image:\s*(\S+)\s*$", re.MULTILINE)
#: `PPL-R03`: the two settings a household points Spendle at PayPal with, or the tests at the fake.
PAYPAL_SETTINGS = ("PAYPAL_API_BASE", "PAYPAL_ALLOW_LOCAL_ADDRESSES")
#: The switches of `SYN-R03` and `PPL-R03` that a container is given, the SimpleFIN one included
#: because it is the same promise about the same kind of setting and it is passed on the same way.
#: `PLD-R03`: the two settings a household points Spendle at Plaid with, or the tests at the fake.
PLAID_SETTINGS = ("PLAID_ENV", "PLAID_ALLOW_LOCAL_ADDRESSES", "PLAID_REDIRECT_URI")
LOCAL_ADDRESSES_SETTINGS = ("SIMPLEFIN_ALLOW_LOCAL_ADDRESSES", *PAYPAL_SETTINGS, *PLAID_SETTINGS)


def service_blocks() -> dict[str, str]:
    """Each service of `docker-compose.yml` and the lines that belong to it."""
    blocks: dict[str, str] = {}
    name: str | None = None
    lines: list[str] = []
    for line in COMPOSE.read_text(encoding="utf-8").splitlines():
        opening = _SERVICE.match(line)
        if opening is not None:
            if name is not None:
                blocks[name] = "\n".join(lines)
            name, lines = opening.group(1), []
            continue
        if name is not None:
            lines.append(line)
    if name is not None:
        blocks[name] = "\n".join(lines)
    return blocks


def the_service_environment(block: str) -> set[str]:
    """The settings one service declares, read from the block it holds."""
    return {found.group(1) for found in _SETTING.finditer(block)}


def test_the_services_that_run_the_application_are_the_ones_this_file_checks() -> None:
    """The list is the file's own: whatever runs `spendle.entrypoints.api` or `.worker`."""
    run_the_application = {
        name
        for name, block in service_blocks().items()
        if any(module in block for module in APPLICATION_MODULES)
    }

    assert run_the_application == {"api", "worker"}


def test_every_image_the_stack_runs_is_pinned() -> None:
    """`OPS-R01`, `D14`: nothing the instance runs floats on a tag that would move under it.

    A tag like `latest` would change what a household is running without a line of this repository
    changing, which is the opposite of the version an operator reads before upgrading (`OPS-R08`).
    Every image is named with a version, or by a digest, and a service that is built instead of
    pulled is named by `build:` and checked by its own Dockerfile's base images.
    """
    images = _IMAGE.findall(COMPOSE.read_text(encoding="utf-8"))

    assert images, "the stack names no image at all, which cannot be right"
    for image in images:
        _name, _, tag = image.rpartition(":")
        assert tag, f"{image} names no tag at all, which is `latest` by another name"
        assert tag != "latest", f"{image} floats on `latest`"
        assert "/" not in tag, f"{image} is named by something other than a version"


def test_the_migration_step_is_given_the_settings_its_command_reads() -> None:
    """`OPS-R06`, `OPS-S01`: the step that makes the schema can read its own two settings.

    `spendle migrate` reads a smaller surface than the application — the owner connection to migrate
    with, and the application's own address, whose role and password it creates and grants — and the
    settings are read out of the model rather than typed here, so a setting added to that command
    cannot be forgotten by this file.
    """
    running_the_cli = {
        name for name, block in service_blocks().items() if MIGRATION_MODULE in block
    }
    assert running_the_cli == {"migrate"}, (
        f"the services running the command line are {running_the_cli}, not one"
    )

    required = set(MigrationSettings.required_setting_names())
    block = service_blocks()["migrate"]
    missing = required - the_service_environment(block)
    assert not missing, f"migrate is not given {', '.join(sorted(missing))}"


def test_every_application_service_is_given_every_setting_the_reader_requires() -> None:
    """`OPS-R01`, `OPS-R02`: a container that runs the application can read all of its settings.

    The worker is the service this slice makes real (`SYN-R21`): it was declared in slice 0.1 with
    the API's address and key, and nothing else, so it would have refused to start for want of
    `SESSION_SECRET` and the three household defaults — the same three the API was missing. Every
    one of them is read by `read_settings` before anything else happens, so this is what a first
    start depends on, and it is checked rather than assumed.
    """
    required = set(Settings.required_setting_names())
    for name, block in sorted(service_blocks().items()):
        if not any(module in block for module in APPLICATION_MODULES):
            continue
        missing = required - the_service_environment(block)
        assert not missing, f"{name} is not given {', '.join(sorted(missing))}"


def test_the_application_services_are_given_the_settings_that_point_it_at_a_provider() -> None:
    """`PPL-R03`, `OPS-R02`, `OPS-R03`: a setting that changes what the application calls arrives.

    `PAYPAL_API_BASE` is the one way a household is pointed at PayPal's sandbox, and
    `PAYPAL_ALLOW_LOCAL_ADDRESSES` is the switch the tests reach the fake with (`PPL-R03`). Neither
    has a required value, so the test above cannot see them: a service that declared neither would
    start happily on PayPal's live host while `.env` said sandbox, and nothing would say so. Each is
    passed through from `.env` with the default `.env.example` documents (`OPS-R03`), which is the
    form the SimpleFIN switch is already given in — one rule for the three, and the two PayPal ones
    are the pair this slice adds.
    """
    for name, block in sorted(service_blocks().items()):
        if not any(module in block for module in APPLICATION_MODULES):
            continue
        missing = set(LOCAL_ADDRESSES_SETTINGS) - the_service_environment(block)
        assert not missing, f"{name} is not given {', '.join(sorted(missing))}"
        for setting in (*PAYPAL_SETTINGS, *PLAID_SETTINGS):
            taken_from_env = re.search(rf"^      {setting}: \$\{{{setting}:-", block, re.MULTILINE)
            assert taken_from_env is not None, f"{name} does not take {setting} from .env"

    api = service_blocks()["api"]
    # The empty value is PayPal's live host (`PPL-R03`), so the sandbox is only ever a setting.
    assert "PAYPAL_API_BASE: ${PAYPAL_API_BASE:-}" in api, (
        "the API's PAYPAL_API_BASE has a default other than the empty value"
    )
    assert "PAYPAL_ALLOW_LOCAL_ADDRESSES: ${PAYPAL_ALLOW_LOCAL_ADDRESSES:-0}" in api, (
        "the API's test-only switch does not default to off"
    )
    # `PLD-R03`: the same two promises for Plaid, whose empty environment is production.
    assert "PLAID_ENV: ${PLAID_ENV:-}" in api, "the API's PLAID_ENV has another default"
    assert "PLAID_ALLOW_LOCAL_ADDRESSES: ${PLAID_ALLOW_LOCAL_ADDRESSES:-0}" in api, (
        "the API's Plaid test-only switch does not default to off"
    )
    # `PLD-R06`: no redirect URI unless `.env` sets one.
    assert "PLAID_REDIRECT_URI: ${PLAID_REDIRECT_URI:-}" in api, (
        "the API's PLAID_REDIRECT_URI has a default other than the empty value"
    )
    # `PLD-R05`: the web server names the same Plaid host, from the same setting, and only it.
    web = service_blocks()["web"]
    assert the_service_environment(web) == {"PLAID_ENV"}, "the web server takes another setting"
    assert "PLAID_ENV: ${PLAID_ENV:-}" in web, "the web server's PLAID_ENV has another default"


def test_the_worker_is_told_where_a_backup_goes_and_has_somewhere_to_write_it() -> None:
    """`OPS-R17`, D26: the destination, and a volume mounted at it — two facts about one promise.

    The worker is the container that takes the daily backup, and the backup has to outlive it: a
    volume's mount point is what decides where a file lands inside the container, so a service told
    `BACKUP_DIR=/backups` with no volume there would write a backup into a directory that goes away
    with the container. The volume's name is the one the service mounts, and it is declared at the
    bottom of the file, so Compose creates it rather than the file naming something that exists
    nowhere.
    """
    worker = service_blocks()["worker"]
    declared = re.search(r"^      BACKUP_DIR: (\S+)\s*$", worker, re.MULTILINE)
    assert declared is not None, "the worker is not told where a backup goes"
    where = declared.group(1)
    mounted = re.search(r"^      - (\w+):(\S+)\s*$", worker, re.MULTILINE)
    assert mounted is not None, "the worker mounts no volume for the backups it takes"
    volume, mounted_at = mounted.group(1), mounted.group(2)

    assert mounted_at == where, f"the worker is told {where} and mounts a volume at {mounted_at}"
    assert mounted_at != "/", "the whole filesystem is not where a backup goes"
    written = COMPOSE.read_text(encoding="utf-8")
    declared_volumes = written[written.rindex("\nvolumes:") :]
    assert re.search(rf"^  {volume}:\s*$", declared_volumes, re.MULTILINE), (
        f"the `{volume}` volume the worker mounts is not declared, so Compose would not make it"
    )


def test_the_migration_step_can_read_the_backups_a_restore_is_made_from() -> None:
    """`OPS-R25`, `OPS-R26`, D26: the restore runs where the owner's address is, so the volume is
    there.

    `spendle restore` empties a schema and replays a dump into it, which are the owner's acts
    (`OPS-R06`), so it runs in the container the migration step runs in — the one service given
    `DATABASE_OWNER_URL`. The dump it replays is a backup, and a backup lives in the `backups`
    volume the worker writes to (D26), so that volume is mounted there as well: a command given a
    path inside a volume nobody mounted could not work at all. It is mounted read-only, because a
    restore reads a backup and never takes one.
    """
    migrate = service_blocks()["migrate"]

    mounted = re.search(r"^      - (backups):(\S+)\s*$", migrate, re.MULTILINE)

    assert mounted is not None, "the migration step mounts no volume for the backups it restores"
    assert mounted.group(2) == "/backups:ro", (
        f"the backups are mounted at {mounted.group(2)}, which is not the path read-only"
    )


def test_the_images_that_take_a_dump_install_the_pinned_postgresql_client() -> None:
    """`OPS-R17`, D20, D25: `pg_dump` is in the image that runs it *and* in the one that tests it.

    Two images, one promise. The backend image is what a deployment runs, so the client has to be
    there or `spendle backup` cannot work at all; the toolchain image is where the tests of
    `OPS-S14` and `OPS-S16` take a real dump, because a dump is the tool's output and there is
    nothing to double. Both install it from PostgreSQL's own repository, at the server's major
    version — Debian's own client is 15 and the server is 16, and a client older than the server
    cannot dump it.
    """
    for dockerfile in ("backend.Dockerfile", "backend-tools.Dockerfile"):
        written = (REPO_ROOT / "docker" / dockerfile).read_text(encoding="utf-8")
        assert "postgresql-client-16" in written, f"{dockerfile} does not install the client"
        assert "apt.postgresql.org" in written, f"{dockerfile} installs it from somewhere else"

    backend = (REPO_ROOT / "docker" / "backend.Dockerfile").read_text(encoding="utf-8")
    assert "/backups" in backend, "the backend image does not make the directory a backup lands in"
