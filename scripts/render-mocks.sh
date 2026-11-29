#!/usr/bin/env bash
# Render the mock pages of a phase to PNG (the deliverable of PLAN.md section 7). Each page is
# captured three ways, because that is what a review needs to see:
#   <name>.png         the page alone at 1440x900
#   <name>.frame.png   the page at 1440x900 inside a browser-window frame
#   <name>.phone.png   the page alone at a narrow phone width
#
# Headless Firefox does the rendering, in a throwaway container, so nothing is installed on the host
# (OPS-R01). The renderer is behind a seam: set MOCK_RENDERER to an executable that accepts
# `--input ABS --output ABS --width N --height N` to render without the container. That seam exists
# because the gates run inside the toolchain container, which has neither a browser nor a Docker
# socket, so tests/unit/test_scripts.py drives this script through it.
#
# Usage: scripts/render-mocks.sh [docs/mocks/phase-NN-<name> ...]
#   With no argument, every phase folder under docs/mocks is rendered.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

# The renderer is pinned by digest, not by tag: `latest` moves, and a moved release would change what
# a mock shows without a line of ours changing. The digest is browserless 2.64.4, the Playwright build
# whose Firefox (build 1572) rendered the Phase 0 mocks; the tag it was pulled under was `latest`.
FIREFOX_IMAGE="ghcr.io/browserless/firefox@sha256:6ce63246fd22074e9f946e983d943f7301356f45ed69ffe3c6a0701718c8c7f5"

# Render one page to one PNG: through the seam when MOCK_RENDERER is set, otherwise in the container.
render_page() {
  local input="$1" output="$2" width="$3" height="$4"
  if [[ -n "${MOCK_RENDERER:-}" ]]; then
    "$MOCK_RENDERER" --input "$input" --output "$output" --width "$width" --height "$height"
    return
  fi
  local in_rel="${input#"$ROOT"/}" out_rel="${output#"$ROOT"/}"
  if [[ "$in_rel" == "$input" || "$out_rel" == "$output" ]]; then
    echo "render-mocks: '$input' is outside the repository; the container cannot see it" >&2
    exit 2
  fi
  # Three things about this image are not what an unqualified `docker run firefox` would expect, and
  # each is handled here rather than in a note:
  #   - it is the Playwright build, which puts no `firefox` on the PATH and keeps its browser under a
  #     build-numbered directory, so the binary is resolved at run time instead of named;
  #   - it runs as its own unprivileged user, who cannot write into the mounted repository, so the
  #     renderer runs as the invoking user and the PNG belongs to them;
  #   - Firefox wants a home directory, which the image does not give that user.
  docker run --rm --network none \
    --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$ROOT:/work" -w /work "$FIREFOX_IMAGE" \
    sh -lc 'ff=$(ls -d /usr/local/bin/playwright-browsers/firefox-*/firefox/firefox 2>/dev/null | head -1);
            [ -x "$ff" ] || ff=firefox;
            mkdir -p /tmp/ff-profile;
            exec "$ff" "$@"' sh \
    --headless --new-instance --no-remote --profile /tmp/ff-profile \
    --window-size="${width},${height}" --screenshot="/work/$out_rel" "file:///work/$in_rel"
  if [[ ! -f "$output" ]]; then
    echo "render-mocks: the renderer wrote no $out_rel" >&2
    exit 1
  fi
}

# The wrapper that puts a page inside a browser window, so the capture shows what a browser shows.
# It is written beside the page as a hidden file, rendered, and removed again.
write_frame() {
  local page="$1" frame="$2" url="$3"
  cat >"$frame" <<HTML
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Spendle</title>
    <style>
      html, body { margin: 0; height: 100%; background: #202124; }
      .window { display: flex; flex-direction: column; height: 100%; }
      .bar { display: flex; align-items: center; gap: 14px; height: 44px; padding: 0 16px;
             background: #35363a; color: #e8eaed; font: 13px system-ui, sans-serif; }
      .dots { display: flex; gap: 8px; }
      .dot { width: 12px; height: 12px; border-radius: 50%; }
      .dot.r { background: #ff5f57; }
      .dot.y { background: #febc2e; }
      .dot.g { background: #28c840; }
      .url { flex: 1; padding: 6px 14px; border-radius: 14px; background: #202124; color: #9aa0a6; }
      iframe { flex: 1; width: 100%; border: 0; background: #ffffff; }
    </style>
  </head>
  <body>
    <div class="window">
      <div class="bar">
        <span class="dots">
          <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
        </span>
        <span class="url">$url</span>
      </div>
      <iframe src="$page" title="Spendle"></iframe>
    </div>
  </body>
</html>
HTML
}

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

for given in "${folders[@]}"; do
  if [[ ! -d "$given" ]]; then
    echo "not a folder: $given" >&2
    exit 2
  fi
  # The seam's contract is `--input ABS --output ABS`, and the container branch compares the paths
  # against the repository root, so a folder named relative to the working directory is resolved here.
  folder="$(cd "$given" && pwd)"
  shopt -s nullglob
  pages=("$folder"/*.html)
  shopt -u nullglob
  for page in "${pages[@]}"; do
    name="$(basename "${page%.html}")"
    relative="${page#"$ROOT"/}"
    echo "==> rendering $relative"
    render_page "$page" "${page%.html}.png" 1440 900
    frame="${folder}/.${name}.frame.html"
    write_frame "$(basename "$page")" "$frame" "file:///${relative}"
    render_page "$frame" "${page%.html}.frame.png" 1440 900
    rm -f "$frame"
    render_page "$page" "${page%.html}.phone.png" 390 844
  done
done
