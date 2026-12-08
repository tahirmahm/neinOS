#!/usr/bin/env python3
"""Collect upstream notice text for the locked, target-specific Cargo graph."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


NOTICE_NAME = re.compile(
    r"^(?:licen[cs]es?|copying|copyright|notices?)(?:[._ -].*)?$", re.IGNORECASE
)


def cargo_metadata(manifest, target):
    command = [
        "cargo", "metadata", "--locked", "--format-version", "1",
        "--manifest-path", str(manifest), "--filter-platform", target,
    ]
    completed = subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE)
    return json.loads(completed.stdout)


def dependency_ids(metadata):
    graph = {node["id"]: node["deps"] for node in metadata["resolve"]["nodes"]}
    pending = list(metadata["workspace_members"])
    visited = set()
    while pending:
        package_id = pending.pop()
        if package_id in visited:
            continue
        visited.add(package_id)
        for dependency in graph[package_id]:
            if any(kind["kind"] != "dev" for kind in dependency["dep_kinds"]):
                pending.append(dependency["pkg"])
    return visited


def notice_paths(package):
    root = Path(package["manifest_path"]).parent
    paths = {
        path
        for path in root.rglob("*")
        if path.is_file() and any(
            NOTICE_NAME.fullmatch(part) for part in path.relative_to(root).parts
        )
    }
    if package["license_file"]:
        license_file = root / package["license_file"]
        if license_file.is_file():
            paths.add(license_file)
    return sorted(paths)


def collect(manifest, targets):
    packages = {}
    membership = {}
    for target in targets:
        metadata = cargo_metadata(manifest, target)
        selected = dependency_ids(metadata)
        for package in metadata["packages"]:
            package_id = package["id"]
            if package_id in selected and package["source"]:
                packages[package_id] = package
                membership.setdefault(package_id, set()).add(target)
    return packages, membership


def write_notices(output, packages, membership, lock_hash):
    missing = []
    with output.open("w", encoding="utf-8", newline="\n") as report:
        print(
            "neinOS runtime third-party notices\n"
            "Generated from locked Cargo metadata. This combines runtime and build dependencies.\n"
            "Toolchain runtimes and distribution dependencies have separate notices.",
            file=report,
        )
        print(f"Cargo.lock SHA-256: {lock_hash}\n", file=report)
        for package_id, package in sorted(
            packages.items(), key=lambda item: (item[1]["name"], item[1]["version"], item[0])
        ):
            name = package["name"]
            version = package["version"]
            root = Path(package["manifest_path"]).parent
            print(f"\n=== {name} {version} ===", file=report)
            print(f"Source: {package['source']}", file=report)
            print(f"License metadata: {package['license'] or 'see upstream license file'}", file=report)
            print("Targets: " + ", ".join(sorted(membership[package_id])), file=report)
            paths = notice_paths(package)
            if not paths:
                missing.append(f"{name} {version}")
                print("No notice text found in the crate archive. Consult the upstream source.", file=report)
            for path in paths:
                print(f"\n--- {path.relative_to(root)} ---", file=report)
                original = path.read_text(encoding="utf-8")
                notice = "\n".join(line.rstrip() for line in original.splitlines())
                print(notice.rstrip("\n"), file=report)
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("integration/Cargo.toml"))
    parser.add_argument("--target", action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    lock_hash = hashlib.sha256(args.manifest.with_name("Cargo.lock").read_bytes()).hexdigest()
    packages, membership = collect(args.manifest, args.target)
    missing = write_notices(args.output, packages, membership, lock_hash)
    print(f"Wrote notices for {len(packages)} dependencies to {args.output}")
    if missing:
        print("Review upstream notice text for: " + ", ".join(missing), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
