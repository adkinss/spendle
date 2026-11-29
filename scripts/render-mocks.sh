#!/usr/bin/env bash
# Render the mock pages of a phase to PNG with headless Firefox (PLAN.md section 7 deliverable).
# It renders every *.html under a mocks folder at 1440x900 and at a narrow phone width, each time
# plainly and inside a browser-window frame, so the review sees what a browser shows.
#
# Usage: scripts/render-mocks.sh [docs/mocks/phase-NN-<name> ...]
#   With no argument, every phase folder under docs/mocks is rendered.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

folders=("$@")
if [[ ${#folders[@]} -eq 0 ]]; then
  shopt -s nullglob
  folders=("$ROOT"/docs/mocks/phase-*)
  shopt -u nullglob
fi

if [[ ${#folders[@]} -eq 0 ]]; then
  echo "no mock folders under docs/mocks" >&2
  exit 1
fi

render() {
  local input="$1" output="$2"
  local width="$3" height="$4"
  docker run --rm --network none \
    -v "$ROOT:/work" -w /work \
    ghcr.io/browserless/firefox:latest \
    firefox --headless --window-size="${width},${height}" --screenshot="$output" "file://$input"
}

for folder in "${folders[@]}"; do
  [[ -d "$folder" ]] || {
    echo "not a folder: $folder" >&2
    exit 2
  }
  for page in "$folder"/*.html; do
    [[ -e "$page" ]] || continue
    name="$(basename "${page%.html}")"
    relative="${page#"$ROOT"/}"
    echo "==> rendering $relative"
    render "$relative" "${relative%.html}.png" 1440 900
    render "$relative" "${relative%.html}.phone.png" 390 844
  done
done
