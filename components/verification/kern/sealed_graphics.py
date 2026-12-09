"""Measure optical scanouts against a native moving backdrop and identify actual reference files."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat

from optical_review import median_peak_gradient, row_shift


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def changes(before, after, box):
    delta = ImageChops.difference(before, after).crop(box)
    histogram = delta.histogram()
    return {
        "box": box, "pixels": sum(histogram),
        "changed": sum(histogram[1:]), "changed_at_least_3": sum(histogram[3:]),
        "mean_absolute_luma_delta": round(sum(k * n for k, n in enumerate(histogram)) / sum(histogram), 3),
    }


def neutral_luma(frame, geometry):
    """Measure fixed text-free areas in the first Searchlight plate."""
    x0, y0, x1, y1 = geometry
    width, height = x1 - x0, y1 - y0
    values = {}
    boxes = {"header": (.50, .07, .87, .13), "entry": (.60, .21, .76, .29),
             "first_route": (.49, .43, .88, .54), "lower_routes": (.49, .80, .88, .93)}
    for name, (l, t, r, b) in boxes.items():
        area = (x0 + round(l * width), y0 + round(t * height),
                x0 + round(r * width), y0 + round(b * height))
        histogram = frame.crop(area).histogram()
        total = sum(histogram)
        percentiles = [next(i for i in range(256) if sum(histogram[:i+1]) >= total * fraction)
                       for fraction in (.05, .50, .95)]
        values[name] = {"box": area, "p5_p50_p95": percentiles}
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    parser.add_argument("captures", type=Path)
    args = parser.parse_args()
    reference = {}
    for line in (args.handoff / "SHA256SUMS").read_text().splitlines():
        checksum, relative = line.split(maxsplit=1)
        file = args.handoff / relative
        assert digest(file) == checksum
        with Image.open(file) as original:
            original.load()
            reference[file.name] = {"size": original.size, "sha256": checksum}
    assert len(reference) == 10
    files = sorted(args.captures.glob("*.png"))
    dimensions, frames = {}, {}
    for file in files:
        with Image.open(file) as image:
            dimensions[file.stem] = {"size": image.size, "sha256": digest(file)}
            frames[file.stem] = image.convert("L")
    saved = json.loads((args.captures / "results.json").read_bytes())
    repeat = json.loads((args.captures / "repeat.json").read_bytes())
    for name, receipt in {**saved["captures"], **repeat["captures"]}.items():
        assert dimensions[name]["sha256"] == receipt["sha256"]
        assert (args.captures / (name + ".png")).stat().st_size == receipt["bytes"]
    bounds = saved["calibration_geometry"]
    y = bounds["y"]
    assert (bounds["x"], bounds["width"], bounds["height"]) == (500, 440, 190)
    calibration = {}
    for name in ("translucent", "frost", "liquid"):
        first, moved = frames[name], frames[name + "-moved"]
        calibration[name] = {
            "median_peak_gradient_inside": median_peak_gradient(first, 558, y+44, 878, y+64),
            "median_peak_gradient_outside": median_peak_gradient(first, 558, y-38, 878, y-18),
            "moving_source_shift_px_center": row_shift(first, moved, y+82),
        }
    probes = (y-9, y+3, y+5, y+14, y+81, y+185, y+196)
    shifts = {row: row_shift(frames["frost"], frames["liquid"], row) for row in probes}
    rx = saved["native_control"]["geometry"]
    x, top = rx["x"], rx["y"]
    primary_box = (x+15, top+17, x+rx["width"]-17, top+rx["height"]-5)
    outside = (x-25, top+25, x-8, top+rx["height"]-12)
    native = {}
    for label, fn, moved in (("initial", "control-before", "control-after"),
                             ("settled", "settled-control", "settled-control-moved"),
                             ("live", "live-control", "live-control-moved")):
        if fn in frames and moved in frames:
            native[label] = {
                "panel_interior": changes(frames[fn], frames[moved], primary_box),
                "moving_background_outside": changes(frames[fn], frames[moved], outside),
            }
    if "real-dock" in frames and "real-dock-moved" in frames:
        geo = next(view["geometry"] for view in repeat["control_live"]["views"] if view["app-id"] == "neinos-dock")
        box = (geo["x"]+16, geo["y"]+40, geo["x"]+30, geo["y"]+66)
        native["dock"] = changes(frames["real-dock"], frames["real-dock-moved"], box)
    wallpaper = None
    if "native-desktop" in frames:
        with Image.open(args.handoff / "assets" / "06-default-wallpaper.png") as original:
            scaled = ImageOps.fit(original.convert("RGB"), (1440, 900), method=Image.Resampling.BILINEAR)
        with Image.open(args.captures / "native-desktop.png") as desktop:
            area = (12, 60, 1428, 780)
            delta = ImageChops.difference(scaled.crop(area), desktop.convert("RGB").crop(area))
        wallpaper = {"area": area, "mean_absolute_rgb_code_difference": sum(ImageStat.Stat(delta).mean) / 3}
    composition = json.loads((args.captures / "compositions.json").read_text())
    for name, record in composition.items():
        assert dimensions[name]["sha256"] == record["sha256"]
    with Image.open(args.handoff / "assets" / "08-desktop-searchlight.png") as original:
        plate = {"founder": neutral_luma(original.convert("L"), (368,157,1218,625))}
    scene = next(v for v in composition["clean-searchlight"]["views"] if v["app-id"] == "org.neinos.Searchlight")
    g = scene["geometry"]
    geometry = (g["x"], g["y"], g["x"]+g["width"], g["y"]+g["height"])
    plate["ec2"] = neutral_luma(frames["clean-searchlight"], geometry)
    print(json.dumps({"command_plate_luma": plate, "reference": reference, "raw_captures": dimensions, "wallpaper": wallpaper,
                      "calibration_geometry": bounds, "calibration": calibration,
                      "liquid_minus_frost_px": shifts, "controls_geometry": rx, "native": native}, indent=2))


if __name__ == "__main__":
    main()
