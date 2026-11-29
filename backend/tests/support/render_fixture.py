#!/usr/bin/env python3
"""A renderer that writes a real PNG, used by tests/unit/test_scripts.py (PLAN.md sections 4 and 6).

scripts/render-mocks.sh renders mock pages with headless Firefox in a container. The gates run
inside the toolchain container, which has no browser and no Docker socket, so the *browser* is the
one thing behind the script's renderer seam. This program stands where the browser stands: it takes
the same arguments and writes a genuine PNG of the requested size, so the test can prove the script
discovers every page, renders each capture at the right size, and names the files as the plan says.

It is not a stand-in for our own code: it encodes no rules of Spendle's. It does hold to the seam's
contract, though: `--input` and `--output` are absolute paths, as the script's own header says.
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def png_bytes(width: int, height: int) -> bytes:
    """A truecolor PNG of the given size, one filter byte and three bytes of colour per pixel."""
    rows = b"".join(b"\x00" + bytes((18, 24, 38)) * width for _ in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(rows))
        + _chunk(b"IEND", b"")
    )


def png_size(path: Path) -> tuple[int, int]:
    """The width and height recorded in a PNG's IHDR, read back from the file."""
    data = path.read_bytes()
    if data[:8] != PNG_SIGNATURE:
        raise ValueError(f"{path} is not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="write a PNG of the requested size")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--width", required=True, type=int)
    parser.add_argument("--height", required=True, type=int)
    options = parser.parse_args(argv)

    source = Path(options.input)
    output = Path(options.output)
    # The seam's contract is `--input ABS --output ABS`; a relative path is refused rather than
    # resolved against a working directory the script did not choose.
    for option, value, path in (
        ("--input", options.input, source),
        ("--output", options.output, output),
    ):
        if not path.is_absolute():
            print(f"render-fixture: {option} must be absolute: {value}", file=sys.stderr)
            return 2
    if not source.is_file():
        print(f"render-fixture: no such page: {source}", file=sys.stderr)
        return 2
    output.write_bytes(png_bytes(options.width, options.height))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
