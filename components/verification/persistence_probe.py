#!/usr/bin/env python3
"""Check an installed image before shutdown and after a real reboot."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from runtime_checks import await_state, succeeds


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def current_boot(socket_path, settings, term, document):
    root_mount = subprocess.run(
        ["findmnt", "--json", "--target", "/", "--output", "SOURCE,FSTYPE"],
        text=True,
        check=True,
        capture_output=True,
        timeout=4,
    )
    root = json.loads(root_mount.stdout)["filesystems"][0]
    if root["fstype"] in {"overlay", "tmpfs", "ramfs", "squashfs"}:
        raise RuntimeError(f"probe requires installed writable root, got {root['fstype']}")
    response = succeeds(socket_path, "memory.search", query=term, limit=8)
    if not any(Path(hit["path"]).name == document for hit in response["hits"]):
        raise RuntimeError("approved memory fixture missing; verify scope and index readiness")
    return {
        "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "root": root,
        "architecture": os.uname().machine,
        "kernel": os.uname().release,
        "systemd_session": os.environ.get("XDG_SESSION_TYPE"),
        "settings_sha256": sha256(settings),
        "memory_hit": document,
        "fixture_term": term,
    }


def run(args):
    control_socket = Path(os.environ["XDG_RUNTIME_DIR"]) / "neinos/core.sock"
    state_path = args.record.absolute()
    snapshot = current_boot(control_socket, args.settings, args.memory_term, args.memory_document)
    if args.phase == "before":
        # Ensure the record cannot overwrite a user's existing file.
        with state_path.open("x", encoding="utf-8") as record:
            original = succeeds(control_socket, "workflow.submit", steps=[
                {"method": "system.ping", "params": {}},
            ])
            await_state(control_socket, "workflow.status", original["id"], "succeeded")
            snapshot["workflow_id"] = original["id"]
            record.write(json.dumps(snapshot, sort_keys=True) + "\n")
            record.flush()
            os.fsync(record.fileno())
        print(json.dumps({"phase": "before", **snapshot}, indent=2))
    else:
        original = json.loads(state_path.read_text(encoding="utf-8"))
        if snapshot["boot_id"] == original["boot_id"]:
            raise RuntimeError("same Linux boot ID; reboot rather than restarting the shell")
        for field in ("root", "architecture", "settings_sha256", "memory_hit", "fixture_term"):
            if original[field] != snapshot[field]:
                raise RuntimeError(f"persistent field changed: {field}")
        state = await_state(control_socket, "workflow.status", original["workflow_id"], "succeeded")
        replay = succeeds(control_socket, "workflow.replay", id=original["workflow_id"])
        await_state(control_socket, "workflow.status", replay["id"], "succeeded")
        print(json.dumps({"phase": "after", **snapshot, "previous_boot_id": original["boot_id"],
                          "restored_workflow": state["id"], "replayed_workflow": replay["id"]},
                         indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("before", "after"))
    parser.add_argument("--record", type=Path, required=True,
                        help="new authorized fixture evidence file on persistent storage")
    parser.add_argument("--settings", type=Path, required=True,
                        help="real user settings file changed through the desktop")
    parser.add_argument("--memory-term", required=True, help="known synthetic indexed term")
    parser.add_argument("--memory-document", required=True, help="expected indexed file basename")
    run(parser.parse_args())
