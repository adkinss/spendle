"""The documentation an operator is owed: `OPS-R04`, `OPS-R05`, `OPS-R08` and `OPS-R01` (9.1, 9.2).

Four requirements in `009-operations.md` have a documentation half — "the documentation SHALL
explain how to put it behind a reverse proxy that terminates HTTPS" (`OPS-R04`), "the documentation
SHALL state that a deployment reachable from the internet needs HTTPS" (`OPS-R05`), "a downgrade
SHALL not be supported, and the documentation SHALL say so" (`OPS-R08`), and the one command a clean
checkout starts with (`OPS-R01`, `OPS-S01`). Phase 0 recorded them as this phase's to write
(`PLAN.md` section 7, slice 0.4's note: "`OPS-R04`, `R05` and `R08` each have a documentation half
... which belongs with `docs/operations.md` in the operations phase, not here").

`OPS-R08`'s half arrived with slice 9.2, which is the slice that built the migration step's record
and the application's own refusal over a revision it does not expect; the three below arrived with
9.1. The file's three other tests were not touched by it.

A requirement about a document can only be held against the document, exactly as `test_headers.py`
holds `docker/nginx.conf` to the headers the application sets and `test_compose.py` holds
`docker-compose.yml` to the settings a service needs. What is asserted below is deliberately the
smallest set of facts that would make the requirement true: the section exists, and the sentences
carry the thing the requirement names. Prose is not paraphrased, because a test that quoted the
document would fail every time the document was improved.
"""

from __future__ import annotations

from spendle.operations.adapters.environment import read_settings
from tests.support.environment import REPO_ROOT, environment_with

OPERATIONS = REPO_ROOT / "docs" / "operations.md"

#: `OPS-R01`: the one command a clean checkout starts with (`docker-compose.yml`'s `app` profile).
THE_ONE_COMMAND = "docker compose --profile app up -d"


def test_OPS_S01_the_documented_start_is_one_command_and_installs_nothing_on_the_host() -> None:
    """`OPS-S01`: the runbook names the one command, and says the host stays clean.

    The command is quoted exactly, because it is the thing an operator types: the `app` profile is
    what brings the instance up (`docker-compose.yml` starts nothing but the test database without
    it), and nothing of the toolchain is installed on the host (`SPD-R32`, `OPS-R01`).
    """
    written = OPERATIONS.read_text(encoding="utf-8")

    assert THE_ONE_COMMAND in written, f"docs/operations.md does not name `{THE_ONE_COMMAND}`"
    assert "nothing is installed on the host" in written.lower()


def test_OPS_S04_the_proxy_setup_is_documented_and_the_default_is_the_loopback_address() -> None:
    """`OPS-S04`: the default bind is the loopback address, and the reverse proxy is explained.

    `API_BIND` unset is `127.0.0.1` (`OPS-R04`), so an instance is reachable from its own machine
    until somebody says otherwise; the documentation is what tells an operator how to put a proxy in
    front of it and how the application learns that the request was secure (`X-Forwarded-Proto`).
    """
    assert read_settings(environment_with(API_BIND=None)).api_bind == "127.0.0.1"

    written = OPERATIONS.read_text(encoding="utf-8")
    lowered = written.lower()
    assert "reverse proxy" in lowered, "the runbook does not describe the reverse-proxy setup"
    assert "X-Forwarded-Proto" in written, "the runbook does not name X-Forwarded-Proto"
    assert "nginx" in lowered, "the runbook does not name the proxy it ships"


def test_OPS_S05_the_runbook_says_an_internet_reachable_instance_needs_https() -> None:
    """`OPS-S05`: the sentence an operator needs before exposing the instance (`OPS-R05`).

    The session cookie is `Secure` only when the request arrived over HTTPS (`IDN-R39`), so an
    instance reached over plain HTTP is one whose cookie a network could read; the runbook says so
    rather than leaving it to be discovered.
    """
    lowered = OPERATIONS.read_text(encoding="utf-8").lower()

    assert "https" in lowered, "the runbook does not mention HTTPS at all"
    assert "reachable from the internet" in lowered or "from the internet" in lowered, (
        "the runbook does not say what an internet-reachable deployment needs"
    )
    assert "needs https" in lowered or "use https" in lowered or "requires https" in lowered


def test_OPS_R08_the_runbook_says_how_to_upgrade_and_that_a_downgrade_is_not_supported() -> None:
    """`OPS-R08`: an upgrade is the three steps the requirement names, and a way back is not one.

    "An upgrade SHALL be: pull the new pinned images, run the migration step, start. A downgrade
    SHALL not be supported, and the documentation SHALL say so." Each assertion is the smallest fact
    that would make that true of the runbook: that it has an upgrade at all, that pulling comes
    before the migration step in it, that the step is named with the command an operator runs, and
    that the word "downgrade" is there saying it is not supported. Nothing here quotes a paragraph,
    so the prose can be improved without failing this.
    """
    written = OPERATIONS.read_text(encoding="utf-8")
    lowered = written.lower()

    assert "upgrading" in lowered or "upgrade" in lowered, "the runbook says nothing about upgrades"
    assert "pull" in lowered, "the runbook does not say to pull the new pinned images"
    assert "docker compose --profile app run --rm migrate" in written, (
        "the runbook does not name the migration step an upgrade runs"
    )
    # The two in the order the requirement gives them, read from where this runbook's own words
    # about upgrading begin — section 1 already says "the migration step" about the start, and a
    # test that compared those two phrases would be comparing the wrong paragraph.
    upgrade = lowered[lowered.index("upgrade") :]
    assert upgrade.index("pull") < upgrade.index("docker compose --profile app run --rm migrate"), (
        "the runbook runs the migration step before pulling the new images"
    )
    assert "downgrade" in lowered, "the runbook does not mention a downgrade"
    assert "not supported" in lowered, "the runbook does not say a downgrade is not supported"


def test_OPS_R21_the_runbook_says_where_the_key_a_backup_does_not_hold_must_be_kept() -> None:
    """`OPS-R21`, `OPS-S16`: the sentence an operator needs *before* they need it.

    A backup deliberately holds no encryption key (`OPS-R20`), so it cannot restore a connection's
    credential on its own — and the requirement asks the runbook to say so, to say what losing the
    key costs (the connection has to be attached again, `SYN-R33`), and to say where the key should
    be kept. Each assertion is the smallest fact that would make that true of the file.
    """
    written = OPERATIONS.read_text(encoding="utf-8")
    lowered = written.lower()

    assert "encryption" in lowered, "the runbook does not mention the encryption key"
    assert "re-attach" in lowered, "the runbook does not say what losing the key forces"
    assert "outside" in lowered, "the runbook does not say the key is kept outside the backup"
    assert "password manager" in lowered, "the runbook does not say where to keep the key"


def test_OPS_R37_the_runbook_says_where_the_log_is_read_and_what_never_reaches_it() -> None:
    """`OPS-R37`, `OPS-S29`: the operator's half — where the log is, and what a line never holds.

    `OPS-R37` is about the container's own output, so the runbook has to name the command that reads
    it and the two kinds of thing a line never carries: a credential, at every level, and a
    household's own figure at the normal one. Each assertion is the smallest fact that would make
    that true of the file rather than a quotation of it.
    """
    written = OPERATIONS.read_text(encoding="utf-8")
    lowered = written.lower()

    assert "docker compose" in lowered, "the runbook never reads the log"
    assert "logs" in lowered, "the runbook never reads the log"
    assert "redact" in lowered, "the runbook does not say credentials are redacted"
    for figure in ("amount", "description", "account name", "institution name"):
        assert figure in lowered, f"the runbook does not name {figure}, which a line never carries"


def test_OPS_R38_the_runbook_says_how_an_owner_raises_the_log_detail() -> None:
    """`OPS-R38`, `OPS-S30`: the switch, that turning it on is recorded, and what it cannot undo.

    A raise in detail is a household setting rather than an environment variable, so the runbook has
    to say where an Owner turns it on and that the act is recorded in the trail — and, because a
    debugging switch is exactly where a credential would leak, that the redaction is unchanged by
    it.
    """
    written = OPERATIONS.read_text(encoding="utf-8")
    lowered = written.lower()

    assert "detailed logging" in lowered, "the runbook does not name the switch an Owner turns on"
    assert "audit trail" in lowered, "the runbook does not say the change is recorded"
    assert "still redacted" in lowered, (
        "the runbook does not say credentials stay redacted once the detail is raised"
    )


def _the_section(heading: str) -> str:
    """One section of the runbook, from its heading to the next, so a claim is read in place."""
    written = OPERATIONS.read_text(encoding="utf-8")
    start = written.index(f"## {heading}")
    following = written.find("\n## ", start)
    return written[start:] if following == -1 else written[start:following]


def test_OPS_R20_the_runbook_says_a_backup_holds_every_credential_in_its_encrypted_form() -> None:
    """`OPS-R20` *(restated)*, `PPL-R05`: both credentials are in a backup, neither in the clear.

    `OPS-R20` was restated by `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`,
    which added the PayPal client ID and secret to the SimpleFIN Access URL — so the backup section
    names both, and says both are in the backup only as the database holds them. The section is read
    on its own, because *PayPal* is a word the rest of the runbook now uses for other things.
    """
    section = _the_section("4. Backing it up")
    # Read as one line: a sentence the runbook wraps is still one claim, and a phrase that straddles
    # two lines is not a missing one. (The first run of this test looked for `not in it at all` in
    # the wrapped text and reported a claim the section makes — a fault in the test, not the file.)
    lowered = " ".join(section.lower().split())

    assert "simplefin" in lowered, "the backup section does not name the SimpleFIN credential"
    assert "paypal" in lowered, "the backup section does not name the PayPal credential"
    assert "encrypted" in lowered, "the backup section does not say the credential is encrypted"
    assert "not in it at all" in lowered or "not in the backup" in lowered, (
        "the backup section does not say the key is not in the backup"
    )


def test_the_runbook_holds_the_manual_check_against_a_real_paypal_account() -> None:
    """`PPL-R03`, `specs/014-paypal.md` section 4: the step a fake cannot prove is written down.

    A real PayPal Business account and a real activity file are the outside world's facts, so the
    phase ends with a check of them that is a manual step, not a test. The runbook is where an
    operator reads it: the section says how a PayPal app is made and where a credential and an
    activity file come from, names the two settings that point Spendle at PayPal (`PPL-R03`), says
    the step is outside the automated gate, and says where its findings are recorded — which `014`
    fixes as `docs/research/paypal.md` section 4.
    """
    section = _the_section("12. The manual check against a real PayPal Business account")
    # Read as one line, for the reason the backup section's test gives: the runbook wraps its prose.
    lowered = " ".join(section.lower().split())

    assert "PAYPAL_API_BASE" in section, "the check does not name the setting that points at PayPal"
    assert "PAYPAL_ALLOW_LOCAL_ADDRESSES" in section, (
        "the check does not name the switch that is only for the tests"
    )
    assert "client id" in lowered, "the check does not say where the credential comes from"
    assert "secret" in lowered, "the check does not say where the credential comes from"
    assert "activity file" in lowered, "the check does not name the activity file it imports"
    assert "never part of the automated gate" in lowered, (
        "the check does not say the step is outside the gate"
    )
    assert "docs/research/paypal.md" in section, (
        "the check does not say where its findings are recorded"
    )


#: `VNM-R04`, slice 24.6: the runbook's section for the facts a fixture cannot prove.
SECTION_13 = "13. The manual check against a real Venmo statement"


def test_the_runbook_holds_the_manual_check_against_a_real_statement() -> None:
    """`VNM-R04`, `specs/015-venmo.md` section 4: the last outside facts are written down.

    A Venmo connection calls nothing at all (`VNM-R01`), so this phase has no fake and nothing to
    stand in for anything: the input is a statement the member already holds. What a fixture cannot
    prove is therefore a **real month's** facts, and they are items 7 to 13 of
    `docs/research/venmo.md` section 5 — the credit's amount form, the zone `Datetime` is written
    in, the other status and type words, whether transfers appear as rows, whether `Amount (total)`
    includes the tip, tax and fee, and whether a business or Teen statement carries the same
    columns. **Item 11, whether transfers appear as rows, was answered by the household's own
    import of 2026-12-14 and is struck out in that section**, whose finding is phase 25's; the
    other six are still open. The runbook is where an operator reads the check: the section says
    where the file comes from and that one file is one calendar month, names the act it goes
    through, names the four
    things the month must hold, says the step is outside the automated gate, and says where its
    findings are recorded — which `015` fixes as section 5 of that note. Each assertion below is the
    smallest fact that would make that true of the file, never a quotation of a paragraph.
    """
    written = OPERATIONS.read_text(encoding="utf-8")
    assert SECTION_13 in written, f"docs/operations.md has no section `{SECTION_13}`"
    section = _the_section(SECTION_13)
    # Read as one line, for the reason the backup section's test gives: the runbook wraps its prose.
    lowered = " ".join(section.lower().split())
    # The floor: a section that had been read as nothing at all can never pass as a green.
    assert len(section) >= 1200, f"the section read is only {len(section)} characters"

    assert "statements" in lowered, "the check does not say where the statement is downloaded"
    assert "download csv" in lowered, "the check does not name what the web page offers"
    assert "year" in lowered, "the check does not say which year is chosen"
    assert "month" in lowered, "the check does not say one file is one month"
    assert "import statement" in lowered, "the check does not name the act the file goes through"
    for word in ("received payment", "transfer", "refund", "purchase"):
        assert word in lowered, f"the check does not name the month's {word}"
    for column in ("Amount (total)", "Datetime", "Status", "Type"):
        assert column in section, f"the check does not name {column}, an open fact it settles"
    assert "ACC-R72" in section, "the check does not name the rule a transfer is paired by"
    assert "never part of the automated gate" in lowered, (
        "the check does not say the step is outside the gate"
    )
    assert "docs/research/venmo.md" in section, (
        "the check does not say where its findings are recorded"
    )
