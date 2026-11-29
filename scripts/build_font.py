"""Build the bundled web font from the official Figtree release (PLAN.md slice 0.5).

Called by `scripts/build-font.sh`, which pins the two downloads, their checksums and the two tools.
It fetches the variable font and the licence, refuses either if its SHA-256 is not the one given,
subset to Latin and Latin-extended with every layout feature kept, and writes one WOFF2 file and the
licence beside it into `frontend/public/fonts/`.

The build fails rather than warn when the tabular-figure feature (`tnum`) does not survive the
subset, because `SPD-R08` requires money to be rendered in tabular figures so columns align.
"""

from __future__ import annotations

import hashlib
import io
import sys
import urllib.request
from pathlib import Path

# fontTools ships no type information (no stubs and no py.typed), so mypy cannot read these imports.
from fontTools import subset  # type: ignore[import-untyped]
from fontTools.ttLib import TTFont  # type: ignore[import-untyped]

# Basic Latin and Latin-1, then the Latin Extended blocks, Latin Extended Additional (Vietnamese and
# the rest), general punctuation, currency and the few symbols a page of text uses.
LATIN = (
    "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2074,"
    "U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
)
LATIN_EXTENDED = (
    "U+0100-02AF,U+1E00-1EFF,U+2020,U+20A0-20AB,U+20AD-20CF,U+2113,U+2C60-2C7F,U+A720-A7FF"
)
NAME_IDS = [0, 1, 2, 3, 4, 5, 6, 13, 14]  # the copyright, the licence and its address stay


def download(url: str, expected_sha256: str) -> bytes:
    """Fetch a pinned file over https, and refuse anything whose bytes are not the pinned ones."""
    if not url.startswith("https://"):
        raise SystemExit("a pinned download must be fetched over https")
    # S310 warns that `urlopen` also opens `file:` and custom schemes. The check above allows only
    # https, and the bytes are refused below unless they match the pinned checksum.
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310
        data: bytes = response.read()
    found = hashlib.sha256(data).hexdigest()
    if found != expected_sha256:
        raise SystemExit(f"{url} does not match its checksum: {found}")
    return data


def build(font_bytes: bytes, license_bytes: bytes, out_dir: Path, name: str) -> None:
    """Subset the pinned font, write it and its licence, and check what must survive the subset."""
    # `recalcTimestamp=False` keeps the release's own date in the header, so the same inputs always
    # give the same bytes.
    font = TTFont(io.BytesIO(font_bytes), recalcTimestamp=False)
    axes = {axis.axisTag: (axis.minValue, axis.maxValue) for axis in font["fvar"].axes}
    options = subset.Options()
    options.flavor = "woff2"
    options.name_IDs = NAME_IDS
    options.layout_features = ["*"]  # every feature, so `tnum` and the stylistic sets survive
    options.notdef_outline = True
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=subset.parse_unicodes(f"{LATIN},{LATIN_EXTENDED}"))
    subsetter.subset(font)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / name
    subset.save_font(font, str(target), options)
    (out_dir / "OFL.txt").write_bytes(license_bytes)

    written = TTFont(str(target))
    features = set()
    for table in ("GSUB", "GPOS"):
        if table in written:
            features.update(record.FeatureTag for record in written[table].table.FeatureList.FeatureRecord)
    if "tnum" not in features:
        raise SystemExit("the subset lost the tabular-figure feature SPD-R08 needs")
    family = written["name"].getDebugName(16) or written["name"].getDebugName(1)
    print(f"{target}: {target.stat().st_size} bytes")
    print(f"  family={family} axes={axes} glyphs={len(written.getGlyphOrder())} tnum=yes")


def main(argv: list[str]) -> int:
    if len(argv) != 7:
        print(
            "usage: build_font.py FONT_URL FONT_SHA256 LICENSE_URL LICENSE_SHA256 OUT_DIR FILE_NAME",
            file=sys.stderr,
        )
        return 2
    _, font_url, font_sha, license_url, license_sha, out_dir, name = argv
    build(download(font_url, font_sha), download(license_url, license_sha), Path(out_dir), name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
