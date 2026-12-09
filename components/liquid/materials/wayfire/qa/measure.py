"""Measure matched 1440×900 grayscale calibration captures; python3 + Pillow."""
import hashlib
import json
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"


def rising_x(image, y, threshold, x1, x2):
    row = image.crop((x1, y, x2 + 1, y + 1)).tobytes()
    return [x1 + i + (threshold - a) / (b - a)
            for i, (a, b) in enumerate(zip(row, row[1:])) if a < threshold <= b]


def edge_span(image):
    # The 10–90% interval across one positive step, centred near x=627.
    left, = rising_x(image, 400, 95, 600, 650)
    right, = rising_x(image, 400, 233, 600, 650)
    return round(right - left, 2)


def displacement(before, after, y):
    a = rising_x(before, y, 164, 540, 890)
    b = rising_x(after, y, 164, 540, 910)
    # A shift can move a boundary past the left ROI edge.
    shifts = [min((v - u for v in b), key=abs) for u in a]
    return round(median(shifts), 2)


def report():
    names = ("alpha", "frost", "frost-moved", "refract", "refract-moved", "solid", "solid-moved")
    photos = {name: Image.open(EVIDENCE / (name + ".png")).convert("L") for name in names}
    if {p.size for p in photos.values()} != {(1440, 900)}:
        raise ValueError("Requires 1440×900 matched calibration frames")
    alpha, frost, refract = (photos[k] for k in ("alpha", "frost", "refract"))
    diff = ImageChops.difference(frost, refract)
    return {
        "panel_geometry_xywh": [500, 355, 440, 190],
        "native_window_x_before_after": [340, 357],
        "rising_edge_span_10_to_90_pixels": {name: edge_span(photos[name]) for name in ("alpha", "frost", "refract")},
        "horizontal_crossing_displacement_refract_minus_frost_px": {
            y: displacement(frost, refract, y) for y in (330, 358, 360, 370, 400, 540)},
        "motion_inside_panel_px": {k: displacement(photos[k], photos[k + "-moved"], 400) for k in ("frost", "refract")},
        "changed_region_frost_to_refract_xyxy_exclusive": diff.getbbox(),
        "top_left_corner_4x4_changed": bool(diff.crop((500, 355, 504, 359)).getbbox()),
        "solid_face_134x95_changed_after_move": bool(ImageChops.difference(
            photos["solid"], photos["solid-moved"]).crop((546, 385, 680, 480)).getbbox()),
        "solid_control_exterior_pixel_600_338": [photos[k].getpixel((600, 338)) for k in ("solid", "solid-moved")],
        "middle_300x80_changed": bool(diff.crop((555, 410, 855, 490)).getbbox()),
        "raw_sha256": {name: hashlib.sha256((EVIDENCE / (name + ".png")).read_bytes()).hexdigest() for name in names},
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
