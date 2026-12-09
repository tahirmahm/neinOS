#!/usr/bin/env python3
"""Verify physical reference files and pair lossless R2 and baseline native scenes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat


def metadata(path):
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        return {"file": path.name, "sha256": sha256(path.read_bytes()).hexdigest(), "size": list(image.size)}


def crop_mean(path, xy):
    x, y = xy
    with Image.open(path) as image:
        sample = image.convert("RGB").crop((x-2, y-2, x+3, y+3))
        return [round(x, 1) for x in ImageStat.Stat(sample).mean]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("new_output", type=Path)
    args = parser.parse_args()
    args.new_output.mkdir(mode=0o700, exist_ok=False)
    originals = args.handoff / "assets"
    ref = [metadata(p) for p in sorted(originals.glob("*.png"))]
    assert len(ref) == 10
    manifest = dict(line.split(maxsplit=1)[::-1] for line in (args.handoff/"SHA256SUMS").read_text().splitlines() if line.strip())
    assert all(manifest["assets/" + r["file"]] == r["sha256"] for r in ref)
    rows = (("07-desktop-idle.png", "desktop.png", "desktop.png"),
            ("10-desktop-files-and-controls.png", "files-control-large.png", "files-control.png"),
            ("05-settings-and-files.png", "files.png", "files.png"),
            ("09-desktop-control-centre.png", "control.png", "control.png"),
            ("02-floating-dock-system.png", "dock-hover.png", "dock-hover.png"),
            ("02-floating-dock-system.png", "dock-menu.png", "dock-menu.png"))
    sheet = Image.new("RGB", (1488, len(rows)*344), "white")
    draw = ImageDraw.Draw(sheet)
    pairs = []
    for index, row in enumerate(rows):
        comparison = {}
        for col, (name, root, filename) in enumerate(zip(("original", "before", "after"),
                                (originals, args.before, args.after), row, strict=True)):
            path = root / filename
            comparison[name] = metadata(path)
            if col:
                assert comparison[name]["size"] == [1440, 900]
            with Image.open(path) as image:
                thumbnail = ImageOps.contain(image.convert("RGB"), (480, 310))
            x, y = 8+col*496, index*344
            draw.text((x, y+5), f"{name}   {filename}", fill="black", font_size=16)
            sheet.paste(thumbnail, (x, y+29))
        pairs.append(comparison)

    tile_xy = (456, 817)
    color_region = (400,130,570,320)
    selections = {}
    for filename in ("files.png", "files-control.png"):
        with Image.open(args.after/filename) as image:
            region = image.convert("RGB").crop(color_region)
            colors = dict((rgb, n) for n, rgb in region.getcolors(region.width*region.height))
        selections[filename] = {str(rgb): colors.get(rgb, 0) for rgb in
                                [(255,210,0),(234,234,235),(53,132,228),(153,193,241)]}
    with Image.open(args.after/"desktop.png") as idle, Image.open(args.after/"dock-hover.png") as hover:
        # Mask small changes to reveal the rendered hover glyph and tooltip footprint.
        delta = ImageChops.difference(idle.convert("RGB"), hover.convert("RGB")).crop((0,780,1440,900))
        bounds = delta.point(lambda value: 255 if value > 12 else 0).getbbox()
    result = {"originals": ref, "scenes": pairs, "measurement": {
        "secondary_tile_center_xy": tile_xy, "mean_5x5_before": crop_mean(args.before/"desktop.png", tile_xy),
        "mean_5x5_after": crop_mean(args.after/"desktop.png", tile_xy),
        "selection_measurement_region_xyxy_exclusive": color_region, "selected_cell_exact_color_counts": selections,
        "hover_difference_bounds_xyxy_exclusive_lower_120px": [bounds[0], bounds[1]+780, bounds[2], bounds[3]+780]}}
    (args.new_output/"measurements.json").write_text(json.dumps(result, indent=2) + "\n")
    sheet.save(args.new_output/"private-reference-comparison.png")


if __name__ == "__main__":
    main()
