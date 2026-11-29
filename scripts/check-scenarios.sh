#!/usr/bin/env bash
# Scenario-coverage check (PLAN.md section 4): every scenario defined in /specs must have a test
# named after it, and no test may name a scenario that does not exist.
#
# Usage: scripts/check-scenarios.sh [PREFIX ...]
#   With no prefix, every spec must be fully covered. This is what the phase gate runs.
#   With prefixes, only those specs must be covered, for example: IDN ACC
#   A prefix that no spec defines fails the check, so a typo is never a pass.
#   A scenario PLAN.md lists as deferred to another spec (section 5) is not required until that spec
#   is part of the run; the list is read from the plan, so no flag here can forget it.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

"$ROOT/scripts/tool.sh" backend uv run python -m tests.support.scenarios "$@"
