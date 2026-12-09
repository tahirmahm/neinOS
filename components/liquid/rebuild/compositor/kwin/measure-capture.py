#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Measure the gold line and affected bounds in a native probe capture set."""

import hashlib
import sys
from pathlib import Path

from PIL import Image, ImageChops


CAPTURE_SIZE = (1280, 800)
PANEL = (400, 286, 880, 514)
CENTER = (424, 310, 856, 491)
NAMES = ('effect-off', 'frost', 'liquid-trial')


def gold_centroid(image, row):
    # This projection suppresses the sampled pair of background blues. It
    # emphasizes the independent gold line even when that line crosses a stripe.
    start = row + 200
    pixels = image.load()
    samples = [176 * red - 147 * blue
               for red, _, blue in (pixels[column, row] for column in range(start, start + 80))]
    baseline = sorted(samples)[len(samples) // 4]
    weights = [max(0, sample - baseline - 300) for sample in samples]
    return sum((start + index) * weight for index, weight in enumerate(weights)) / sum(weights)


def measure(directory):
    captures = []
    for name in NAMES:
        filename = directory / f'{name}.png'
        image = Image.open(filename).convert('RGB')
        if image.size != CAPTURE_SIZE:
            raise ValueError(f'{filename} must be a {CAPTURE_SIZE[0]}×{CAPTURE_SIZE[1]} capture')
        checksum = hashlib.sha256(filename.read_bytes()).hexdigest()
        print(f'{checksum}  {filename.name}')
        captures.append(image)

    print('Gold line centroid by row (Off / Frost / Liquid)')
    for row in (292, 321, 507):
        positions = [gold_centroid(capture, row) for capture in captures]
        printed = ' / '.join(f'{position:.2f}' for position in positions)
        print(f'y={row:3}  [{printed}]  Liquid − Frost = {positions[2] - positions[1]:+.2f}px')

    for first, second, before, after in zip(NAMES, NAMES[1:], captures, captures[1:]):
        difference = ImageChops.difference(before, after)
        center = difference.crop(CENTER)
        bounds = difference.getbbox()
        print(f'{first} to {second}, changed region {bounds}, center max Δ {max(high for _, high in center.getextrema())}')
        if bounds is None or any(bounds[i] < PANEL[i] for i in (0, 1)) \
                or any(bounds[i] > PANEL[i] for i in (2, 3)):
            raise ValueError('Expected visible changes restricted to the test pane')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: measure-capture.py CAPTURE_DIRECTORY')
    measure(Path(sys.argv[1]))
