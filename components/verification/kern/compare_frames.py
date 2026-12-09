#!/usr/bin/env python3
"""Pair actual native desktop captures with checksum-verified founder originals for private review."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

PAIRS = (
    ("07-desktop-idle.png", "desktop.png"),
    ("08-desktop-searchlight.png", "searchlight.png"),
    ("09-desktop-control-centre.png", "control.png"),
    ("10-desktop-files-and-controls.png", "files-control.png"),
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path, help="directory containing SHA256SUMS and assets/")
    parser.add_argument("captures", type=Path, help="directory with real full frame PNGs")
    parser.add_argument("new_output", type=Path, help="new private directory for comparisons")
    parser.add_argument("--diagnostic-size", action="store_true",
                        help="include non-16:10 captures for diagnosis outside the visual gate")
    args = parser.parse_args()
    checksums = {}
    for line in (args.originals / "SHA256SUMS").read_text().splitlines():
        checksum, name = line.split(maxsplit=1)
        checksums[name] = checksum
    tile_width = 700
    sheet = Image.new("RGB", (tile_width * 2 + 24, 4 * (44 + 438)), "#f2f2f4")
    draw = ImageDraw.Draw(sheet)
    records = []
    for row, (original, actual) in enumerate(PAIRS):
        ref = args.originals / "assets" / original
        live = args.captures / actual
        reference_hash = sha(ref)
        if reference_hash != checksums["assets/" + original]:
            raise ValueError(f"{original} differs from its manifest")
        record = {"reference": original, "reference_sha256": reference_hash,
                  "capture": actual, "capture_sha256": sha(live)}
        for column, path in enumerate((ref, live)):
            with Image.open(path) as image:
                if column and image.width * 10 != image.height * 16:
                    if not args.diagnostic_size:
                        raise ValueError(f"{actual} needs a full 16:10 capture for reference review")
                    record["diagnostic_frame_size"] = True
                record["capture_size" if column else "reference_size"] = list(image.size)
                preview = ImageOps.contain(image.convert("RGB"), (tile_width, 438), Image.Resampling.LANCZOS)
                x = 8 + column * (tile_width + 8)
                y = row * 482
                draw.text((x, y + 10), ("Native capture   " if column else "Founder reference   ") + path.stem,
                          fill="#171717", font_size=16)
                sheet.paste(preview, (x, y + 37))
        records.append(record)
    args.new_output.mkdir(mode=0o700, exist_ok=False)
    sheet.save(args.new_output / "comparison.png")
    (args.new_output / "frames.json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
