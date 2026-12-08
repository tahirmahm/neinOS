#!/usr/bin/env python3
"""Generate a deterministic CycloneDX 1.6 inventory from locked release inputs."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import tomllib
from urllib.parse import quote, urlsplit

SCHEMA = "http://cyclonedx.org/schema/bom-1.6.schema.json"
CRATES_IO = {
    "registry+https://github.com/rust-lang/crates.io-index",
    "sparse+https://index.crates.io/",
}
DEB_NAME = re.compile(r"[a-z0-9][a-z0-9+.-]+")
DEB_ARCH = re.compile(r"[a-z0-9][a-z0-9-]*")
DEB_VERSION = re.compile(r"[0-9][A-Za-z0-9.+:\x7e-]*")
HEX_SHA256 = re.compile(r"[a-f0-9]{64}")
CARGO_DEP = re.compile(r"([^\s]+)(?: ([^\s]+)(?: \((.+)\))?)?")


def property_entry(name, value):
    return {"name": f"neinos:{name}", "value": str(value)}


def digest(data):
    return sha256(data).hexdigest()


def source_url(value):
    """Reject sources containing credentials or channels that cannot be recorded safely."""
    url = urlsplit(value.split("+", 1)[-1])
    if url.scheme not in {"https", "http", "ssh"} or not url.netloc:
        raise ValueError(f"unsupported Cargo source scheme: {url.scheme!r}")
    if url.username or url.password or url.query:
        raise ValueError("Cargo sources with credentials or query values are unsupported")
    return value


def cargo_components(lock):
    table = tomllib.loads(lock.decode("utf-8"))
    packages = table["package"]
    if table["version"] not in {3, 4} or not packages:
        raise ValueError("expected a nonempty Cargo.lock version 3 or 4")
    components = {}
    packages_by_name = defaultdict(list)

    for package in packages:
        name, version = package["name"], package["version"]
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError("invalid Cargo package name")
        if not isinstance(version, str) or not re.fullmatch(r"[0-9][A-Za-z0-9.+-]*", version):
            raise ValueError("invalid Cargo package version")
        raw_source = package.get("source")
        source = source_url(raw_source) if raw_source else None
        identity = (name, version, source)
        if identity in components:
            raise ValueError(f"duplicate Cargo package: {name} {version}")
        component = {
            "type": "library",
            "bom-ref": "neinos:cargo:" + digest(json.dumps(identity).encode()),
            "name": name,
            "version": version,
            "properties": [property_entry("inventory", "cargo-lock")],
        }
        if source:
            component["properties"].append(property_entry("cargo:source", source))
        checksum = package.get("checksum")
        if checksum:
            if not HEX_SHA256.fullmatch(checksum):
                raise ValueError(f"invalid Cargo checksum for {name} {version}")
            component["hashes"] = [{"alg": "SHA-256", "content": checksum}]
        if source in CRATES_IO:
            if not checksum:
                raise ValueError(f"missing published crate checksum for {name} {version}")
            component["purl"] = f"pkg:cargo/{quote(name, safe='')}@{quote(version, safe='')}"
        components[identity] = component
        packages_by_name[name].append(identity)

    dependencies = []
    for package in packages:
        identity = (package["name"], package["version"], package.get("source"))
        children = set()
        for reference in package.get("dependencies", []):
            match = CARGO_DEP.fullmatch(reference)
            if match is None:
                raise ValueError("unrecognized Cargo.lock dependency reference")
            name, version, source = match.groups()
            matches = [
                candidate
                for candidate in packages_by_name[name]
                if (version is None or candidate[1] == version)
                and (source is None or candidate[2] == source)
            ]
            if len(matches) != 1:
                raise ValueError(f"unresolved or ambiguous Cargo dependency: {name}")
            children.add(components[matches[0]]["bom-ref"])
        dependencies.append({
            "ref": components[identity]["bom-ref"],
            "dependsOn": sorted(children),
        })
    return list(components.values()), dependencies


def debian_components(inventory):
    components = {}
    for number, line in enumerate(inventory.decode("utf-8").splitlines(), start=1):
        if not line:
            continue
        fields = line.split("\t")
        if len(fields) != 6:
            raise ValueError(f"invalid dpkg TSV column count at line {number}")
        package, version, arch, source, source_version, status = fields
        if status != "installed":
            if status not in {
                "not-installed", "config-files", "half-installed", "unpacked",
                "half-configured", "triggers-awaited", "triggers-pending",
            }:
                raise ValueError(f"unrecognized dpkg status at line {number}")
            continue
        name, sep, qualifier = package.partition(":")
        if (
            not DEB_NAME.fullmatch(name)
            or not DEB_NAME.fullmatch(source)
            or not DEB_ARCH.fullmatch(arch)
            or (sep and qualifier != arch)
            or not DEB_VERSION.fullmatch(version)
            or not DEB_VERSION.fullmatch(source_version)
        ):
            raise ValueError(f"invalid dpkg package metadata at line {number}")
        purl = f"pkg:deb/debian/{quote(name, safe='')}@{quote(version, safe='')}?arch={arch}"
        if purl in components:
            raise ValueError(f"duplicate dpkg package at line {number}")
        components[purl] = {
            "type": "library",
            "bom-ref": purl,
            "name": name,
            "version": version,
            "purl": purl,
            "properties": [
                property_entry("inventory", "debian-dpkg"),
                property_entry("debian:architecture", arch),
                property_entry("debian:source", source),
                property_entry("debian:source-version", source_version),
            ],
        }
    if not components:
        raise ValueError("dpkg inventory contains no installed packages")
    return list(components.values())


def make_bom(lock, release, revision, inventory=None):
    if not release or not re.fullmatch(r"[A-Za-z0-9.+_-]+", release):
        raise ValueError("invalid release identifier")
    if revision and not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", revision):
        raise ValueError("expected a full source commit ID")

    components, dependencies = cargo_components(lock)
    properties = [
        property_entry("cargo-lock:sha256", digest(lock)),
        property_entry("cargo-lock:coverage", "all locked packages and dependency edges"),
        property_entry("debian:inventory", "provided" if inventory is not None else "absent"),
    ]
    if revision:
        properties.append(property_entry("source:revision", revision))
    if inventory is not None:
        components.extend(debian_components(inventory))
        properties.append(property_entry("debian:inventory-sha256", digest(inventory)))
        properties.append(property_entry("debian:coverage", "installed binary packages; no edges"))

    return {
        "$schema": SCHEMA,
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {"type": "application", "name": "neinOS", "version": release},
            "properties": properties,
        },
        "components": sorted(components, key=lambda row: (row["name"], row["version"], row["bom-ref"])),
        "dependencies": sorted(dependencies, key=lambda row: row["ref"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cargo-lock", type=Path, default=Path("integration/Cargo.lock"))
    parser.add_argument("--release", required=True, help="release identifier recorded as component version")
    parser.add_argument("--revision", help="full source commit ID")
    parser.add_argument("--dpkg-list", type=Path, help="optional installed guest dpkg-query TSV")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        lock = args.cargo_lock.read_bytes()
        inventory = args.dpkg_list.read_bytes() if args.dpkg_list is not None else None
        bom = make_bom(lock, args.release, args.revision, inventory)
        output = json.dumps(bom, ensure_ascii=False, indent=2) + "\n"
        args.output.write_text(output, encoding="utf-8", newline="\n")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")
    print(f"Wrote {len(bom['components'])} components to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
