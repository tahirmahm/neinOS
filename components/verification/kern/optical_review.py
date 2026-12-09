#!/usr/bin/env python3
"""Independent, image-only measurements of native Wayfire calibration frames."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops


def row_shift(before, after, y):
    """Fit after[x] to linearly interpolated before[x - d] for whole stripe periods."""
    x0, x1 = 560, 880
    first = before.crop((0, y, before.width, y + 1)).tobytes()
    second = after.crop((0, y, after.width, y + 1)).tobytes()
    def error(offset):
        pixels, sub = divmod(offset, 8)
        return sum((second[x] - ((8 - sub) * first[x - pixels] + sub * first[x - pixels - 1]) / 8) ** 2
                   for x in range(x0, x1))
    return min(range(-21 * 8, 21 * 8 + 1), key=error) / 8


def median_peak_gradient(image, x0, y0, x1, y1):
    """Median, over rows, of the strongest local horizontal step in code values per pixel."""
    peaks = []
    for row in range(y0, y1):
        values = image.crop((x0, row, x1, row + 1)).tobytes()
        peaks.append(max(abs(second - first) for first, second in zip(values, values[1:])))
    return median(peaks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    args = parser.parse_args()
    names = ("alpha", "frost", "frost-moved", "refract", "refract-moved")
    paths = {name: args.captures / (name + ".png") for name in names}
    frames = {name: Image.open(path).convert("L") for name, path in paths.items()}
    if {im.size for im in frames.values()} != {(1440, 900)}:
        parser.error("requires matched full 1440×900 stripe calibration frames")
    frost, refract = frames["frost"], frames["refract"]
    diff = ImageChops.difference(frost, refract)
    report = {
        "digests": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in paths.items()},
        "edge_peak_interior_558_385_to_878_405": {
            name: median_peak_gradient(frames[name], 558, 385, 878, 405) for name in ("alpha", "frost", "refract")},
        "edge_peak_exterior_558_310_to_878_330": {
            name: median_peak_gradient(frames[name], 558, 310, 878, 330) for name in ("alpha", "frost", "refract")},
        "refract_minus_frost_fit_px_by_row": {y: row_shift(frost, refract, y) for y in (330, 358, 360, 370, 400, 540, 560)},
        "source_motion_fit_across_320_columns_px": {
            name: row_shift(frames[name], frames[name + "-moved"], 400) for name in ("frost", "refract")},
        "changed_bounds_refract_vs_frost_exclusive": diff.getbbox(),
        "changed_pixels": sum(diff.histogram()[1:]),
        "unchanged_center": diff.crop((560, 405, 880, 495)).getbbox() is None,
    }
    solid_paths = [args.captures / (name + ".png") for name in ("solid", "solid-moved")]
    if all(path.is_file() for path in solid_paths):
        solid_frames = [Image.open(path).convert("L") for path in solid_paths]
        movement = ImageChops.difference(*solid_frames)
        report["solid_moving_source"] = {
            "center_320x90_changed": movement.crop((560, 405, 880, 495)).getbbox() is not None,
            "exterior_320x20_changed": movement.crop((560, 310, 880, 330)).getbbox() is not None,
            "digests": [hashlib.sha256(path.read_bytes()).hexdigest() for path in solid_paths],
        }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
