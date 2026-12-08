#!/usr/bin/env python3
"""Materialize APT's ARM64 download plan using its signed Packages hashes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import re
import shlex
import subprocess
from urllib.parse import unquote, urlsplit


def packages(index_dir):
    records = {}
    for index in sorted(index_dir.glob("*_Packages")):
        for record in index.read_text().split("\n\n"):
            fields = {}
            for line in record.splitlines():
                if ": " in line and not line.startswith(" "):
                    key, content = line.split(": ", 1)
                    fields[key] = content
            if "Filename" in fields and "SHA256" in fields:
                records[fields["Filename"]] = (int(fields["Size"]), fields["SHA256"])
    return records


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(item, output_dir):
    url, filename, expected_size, expected_hash = item
    target = output_dir / filename
    if target.is_file() and target.stat().st_size == expected_size and digest(target) == expected_hash:
        return
    temporary = output_dir / f".{filename}.partial"
    try:
        subprocess.run(["curl", "--fail", "--location", "--silent", "--show-error",
                        "--retry", "2", "--max-time", "180", "--output", str(temporary), url],
                       check=True)
        if temporary.stat().st_size != expected_size or digest(temporary) != expected_hash:
            raise ValueError(f"Package differs from signed Packages metadata: {filename}")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print(filename, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("apt_indexes", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    metadata = packages(args.apt_indexes)
    targets = []
    for line in args.plan.read_text().splitlines():
        if not line.startswith("'https://"):
            continue
        url, _, plan_size, *_ = shlex.split(line)
        path = unquote(urlsplit(url).path)
        repository_path = path[path.index("/pool/") + 1:]
        actual_size, actual_hash = metadata[repository_path]
        filename = Path(repository_path).name
        if actual_size != int(plan_size) or not re.fullmatch(r"[A-Za-z0-9+_.~-]+\.deb", filename):
            raise ValueError(f"Malformed package record: {repository_path}")
        targets.append((url, filename, actual_size, actual_hash))
    if not targets:
        raise ValueError("APT selected no packages")
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda item: fetch(item, args.output), targets))


if __name__ == "__main__":
    main()
