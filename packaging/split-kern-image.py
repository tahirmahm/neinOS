#!/usr/bin/env python3
"""Split a verified engineering/release image into ordinary GitHub-sized assets."""
import argparse
import hashlib
from pathlib import Path
import tempfile

PART_BYTES = 1900 * 1024 * 1024
BLOCK_BYTES = 1024 * 1024


def split_image(source, expected, destination):
    if destination.exists() or destination.is_symlink():
        raise ValueError("Choose a new parts directory.")
    if not source.name.endswith(".qcow2") or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for c in source.name):
        raise ValueError("Choose a .qcow2 image with a portable filename.")
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("Provide the original verified lowercase SHA-256.")
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "parts"
        stage.mkdir()
        whole = hashlib.sha256()
        entries = []
        with source.open("rb") as stream:
            block = stream.read(BLOCK_BYTES)
            while block:
                name = f"{source.name}.part-{len(entries):04}"
                part = hashlib.sha256()
                count = 0
                with (stage / name).open("xb") as out:
                    while block and count < PART_BYTES:
                        out.write(block)
                        whole.update(block)
                        part.update(block)
                        count += len(block)
                        block = stream.read(BLOCK_BYTES)
                entries.append(f"{part.hexdigest()}  {name}\n")
        if not entries or whole.hexdigest() != expected:
            raise ValueError("Input image is empty or differs from the verified SHA-256.")
        (stage / "PARTS.sha256").write_text("".join(entries), encoding="ascii")
        (stage / f"{source.name}.sha256").write_text(f"{expected}  {source.name}\n", encoding="ascii")
        stage.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("new_directory", type=Path)
    args = parser.parse_args()
    split_image(args.image, args.sha256, args.new_directory)
