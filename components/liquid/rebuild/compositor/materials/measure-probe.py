#!/usr/bin/env python3
"""Measure the owned-input optical probe's two diagnostic edges."""

import json
import sys
from pathlib import Path
from statistics import mean


def read_frame(path):
    magic, dimensions, max_value, pixels = path.read_bytes().split(b"\n", 3)
    if magic != b"P6" or dimensions != b"960 600" or max_value != b"255" or len(pixels) != 960 * 600 * 3:
        raise ValueError(f"Unexpected probe frame: {path}")
    return pixels


def red(frame, x, y):
    return frame[3 * (y * 960 + x)]


def rising_crossing(profile, threshold, start):
    for i, (left, right) in enumerate(zip(profile, profile[1:])):
        if left <= threshold < right:
            return start + i + (threshold - left) / (right - left)
    raise ValueError("The reference feature has no rising threshold crossing")


def spread(profile, start):
    low, high = profile[0], profile[-1]
    return rising_crossing(profile, low + (high - low) * 0.9, start) - rising_crossing(
        profile, low + (high - low) * 0.1, start
    )


def measure(directory):
    frames = {name: read_frame(directory / f"{name}.ppm") for name in ("source", "frost", "liquid")}
    center = {
        name: [mean(red(frame, x, y) for x in range(471, 488)) for y in range(287, 314)]
        for name, frame in frames.items()
    }
    bevel = {
        name: [mean(red(frame, x, y) for y in range(292, 308)) for x in range(718, 739)]
        for name, frame in frames.items()
    }
    threshold = (bevel["frost"][0] + bevel["frost"][-1]) / 2
    midpoint = {name: rising_crossing(profile, threshold, 718) for name, profile in bevel.items()}

    source_width = spread(center["source"], 287)
    frost_width = spread(center["frost"], 287)
    shift = midpoint["liquid"] - midpoint["frost"]
    # The superellipse's bounding rectangle corners must still sample the original image.
    outside = ((222, 162), (737, 162), (222, 437), (737, 437), (100, 100))
    outside_unchanged = all(
        frame[3 * (y * 960 + x) : 3 * (y * 960 + x) + 3]
        == frames["source"][3 * (y * 960 + x) : 3 * (y * 960 + x) + 3]
        for frame in frames.values()
        for x, y in outside
    )
    if frost_width < 2 * source_width or shift < 1 or center["frost"] != center["liquid"] or not outside_unchanged:
        raise ValueError("Optics did not separate blur, local displacement and the outer mask")

    return {
        "dimensions": [960, 600],
        "center_edge_source_10_90_px": round(source_width, 3),
        "center_edge_frost_10_90_px": round(frost_width, 3),
        "bevel_edge_midpoint_px": {name: round(value, 3) for name, value in midpoint.items()},
        "liquid_bevel_shift_from_frost_px": round(shift, 3),
        "liquid_and_frost_center_profiles_equal": True,
        "outer_samples_equal_to_source": True,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: measure-probe.py FRAME_DIRECTORY")
    print(json.dumps(measure(Path(sys.argv[1])), indent=2))
