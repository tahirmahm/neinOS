#!/usr/bin/env python3
"""Offline tests for exact-lock and installed-package SBOM generation."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("generate_sbom", Path(__file__).with_name("generate-sbom.py"))
SBOM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SBOM)

LOCK = b"""
version = 4

[[package]]
name = "app"
version = "1.0.0"
dependencies = ["example 2.0.0", "example 3.0.0"]

[[package]]
name = "example"
version = "2.0.0"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

[[package]]
name = "example"
version = "3.0.0"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
"""

DPKG = b"""libfixture:arm64\t2:1.0+deb13u1+b1\tarm64\tfixture\t2:1.0+deb13u1\tinstalled
obsolete\t1.0-1\tall\tobsolete\t1.0-1\tconfig-files
"""


class SbomTests(unittest.TestCase):
    def test_exact_hashes_and_resolved_graph(self):
        bom = SBOM.make_bom(LOCK, "0.2.0-delta", "a" * 40)
        self.assertEqual(bom["specVersion"], "1.6")
        self.assertEqual(len(bom["components"]), 3)
        app, first, second = bom["components"]
        self.assertEqual(first["hashes"], [{"alg": "SHA-256", "content": "a" * 64}])
        self.assertEqual(first["purl"], "pkg:cargo/example@2.0.0")
        edges = {row["ref"]: row["dependsOn"] for row in bom["dependencies"]}
        self.assertEqual(set(edges[app["bom-ref"]]), {first["bom-ref"], second["bom-ref"]})
        self.assertEqual(edges[first["bom-ref"]], [])
        properties = {entry["name"]: entry["value"] for entry in bom["metadata"]["properties"]}
        self.assertEqual(properties["neinos:cargo-lock:sha256"], SBOM.digest(LOCK))
        self.assertEqual(properties["neinos:debian:inventory"], "absent")

    def test_dpkg_only_emits_installed_packages_with_source_version(self):
        bom = SBOM.make_bom(LOCK, "0.2.0-delta", None, DPKG)
        rows = [row for row in bom["components"] if (row.get("purl") or "").startswith("pkg:deb")]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["purl"], "pkg:deb/debian/libfixture@2%3A1.0%2Bdeb13u1%2Bb1?arch=arm64")
        properties = {entry["name"]: entry["value"] for entry in rows[0]["properties"]}
        self.assertEqual(properties["neinos:debian:source"], "fixture")
        self.assertEqual(properties["neinos:debian:source-version"], "2:1.0+deb13u1")

    def test_rejects_malformed_or_ambiguous_source_data(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            SBOM.make_bom(LOCK.replace(b'"example 2.0.0", "example 3.0.0"', b'"example"'), "delta", None)
        with self.assertRaisesRegex(ValueError, "checksum"):
            SBOM.make_bom(LOCK.replace(b"a" * 64, b"a" * 63), "delta", None)
        with self.assertRaisesRegex(ValueError, "credentials"):
            SBOM.make_bom(LOCK.replace(b"registry+https://", b"registry+https://secret@"), "delta", None)
        with self.assertRaisesRegex(ValueError, "column count"):
            SBOM.make_bom(LOCK, "delta", None, b"wrong\tsnapshot")
        with self.assertRaisesRegex(ValueError, "no installed"):
            SBOM.make_bom(LOCK, "delta", None, DPKG.splitlines()[1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            SBOM.make_bom(LOCK, "delta", None, DPKG + DPKG)

    def test_cli_writes_reproducible_json(self):
        from subprocess import run
        import sys

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            lock = directory / "Cargo.lock"
            output = directory / "bom.json"
            lock.write_bytes(LOCK)
            command = [
                sys.executable, SPEC.origin, "--cargo-lock", str(lock),
                "--release", "delta", "--output", str(output),
            ]
            run(command, check=True, capture_output=True)
            generated = output.read_bytes()
            run(command, check=True, capture_output=True)
            self.assertEqual(generated, output.read_bytes())
            self.assertEqual(json.loads(generated)["bomFormat"], "CycloneDX")


if __name__ == "__main__":
    unittest.main()
