#!/usr/bin/env python3
"""Exercise the standalone Fabric catalog via separately launched clients."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def run(cli, manifest):
    with tempfile.TemporaryDirectory(prefix="neinos-fabric-verify-") as directory:
        database = Path(directory) / "catalog.db"
        manifest_data = manifest.read_bytes()
        plugin = json.loads(manifest_data)["id"]
        results = []

        def call(label, op, *args, data=b"", denied=False):
            process = subprocess.run(
                [str(cli), str(database), op, *args], input=data, capture_output=True, timeout=8,
            )
            if (process.returncode != 0) != denied:
                raise RuntimeError(f"{label} exited unexpectedly with status {process.returncode}")
            results.append({
                "check": label, "exit": process.returncode,
                "stdout": process.stdout.decode().strip(),
                "stderr": process.stderr.decode().strip(),
            })
            return json.loads(process.stdout) if not denied and process.stdout.strip() else None

        text = b"  Independent   synthetic\n documents.  "
        call("install_manifest", "install", data=manifest_data)
        call("reject_inactive_plugin", "invoke", plugin, data=text, denied=True)
        call("activate_plugin", "activate", plugin)
        output = call("invoke_active_plugin", "invoke", plugin, data=text)
        if output["output"] != {"kind": "text", "text": "Independent synthetic documents."}:
            raise RuntimeError("active plugin produced the wrong transformed text")
        call("revoke_plugin", "untrust", plugin)
        call("reject_revoked_plugin", "invoke", plugin, data=text, denied=True)
        call("reject_reactivation", "activate", plugin, denied=True)
        call("remove_plugin", "remove", plugin)
        call("reject_removed_plugin", "invoke", plugin, data=text, denied=True)
        print(json.dumps({
            "kind": "standalone Fabric catalog lifecycle, no daemon or agent dispatch",
            "model_calls": 0,
            "manifest_sha256": hashlib.sha256(manifest_data).hexdigest(),
            "steps": results,
        }, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument("manifest", type=Path,
                        help="normalizer declaration, such as the Fabric reference example")
    args = parser.parse_args()
    run(args.cli.resolve(strict=True), args.manifest.resolve(strict=True))
