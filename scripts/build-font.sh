#!/usr/bin/env bash
# Rebuild the bundled web font (PLAN.md slice 0.5). Only needed to change the font; the result is
# committed under frontend/public/fonts/, so a normal build never runs it.
#
# The family is Figtree, self-hosted, one variable file covering weights 300 to 900, subset to Latin
# and Latin-extended with the tabular-figure feature kept, because `SPD-R08` renders money in tabular
# figures and `SPD-R35` forbids asking a third party for anything at runtime.
#
# The release is pinned by tag, by file and by the SHA-256 of each download, so a changed or tampered
# download is refused. fonttools and brotli do the subsetting. They run only here, inside the pinned
# Python container (as `--with`), and are in no lock file, so they are not dependencies of the app.
#
# Usage: scripts/build-font.sh
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

# The commit the tag v2.0.3 points at, so the two URLs name exactly the reviewed bytes.
FIGTREE_COMMIT="be6cb018f2f93a9b1195f3dfd077123f718c65f8"
FIGTREE_BASE="https://raw.githubusercontent.com/erikdkennedy/figtree/${FIGTREE_COMMIT}"
FIGTREE_FONT_URL="${FIGTREE_BASE}/fonts/variable/Figtree%5Bwght%5D.ttf"
FIGTREE_FONT_SHA256="6d7fb937ffd4ec82f3030857d910846c0d510eb1a0cb5b23f832a980de39c305"
FIGTREE_LICENSE_URL="${FIGTREE_BASE}/OFL.txt"
FIGTREE_LICENSE_SHA256="140d37233e7f3ce7313798befa9600893bcceaf41a55fa0fa5ad52f7f657a268"
FONT_FILE="figtree-2.0.3-variable.woff2"

"$ROOT/scripts/tool.sh" backend uv run --no-project \
  --with fonttools==4.66.1 --with brotli==1.2.0 \
  python ../scripts/build_font.py \
  "$FIGTREE_FONT_URL" "$FIGTREE_FONT_SHA256" \
  "$FIGTREE_LICENSE_URL" "$FIGTREE_LICENSE_SHA256" \
  ../frontend/public/fonts "$FONT_FILE"
