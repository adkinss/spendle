#!/usr/bin/env bash
# The mock sheet's ASD-STE100 check (phase 16, slice 16.1, second half). It reads the visible text of a
# mock folder -- the text of the page and the words of an accessible name or a tooltip -- and reports a
# sentence over the word limit, a contraction, an -ing word used as a noun, and the common shapes of the
# passive voice. The reading is `backend/tests/support/ste_text.py`, and this script is how a writer runs
# it over a folder of their own; the same reading is a pytest case over the one folder these rules were
# written for, so the gate holds it.
#
# Usage: scripts/check-ste-text.sh [folder]
#   With no argument, docs/mocks/phase-16-tags. With a folder, that folder's pages.
#   It exits 0 when it finds no problem, 1 when it finds any, and 2 for a folder that is not there.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

"$ROOT/scripts/tool.sh" backend uv run python -m tests.support.ste_text "$@"
