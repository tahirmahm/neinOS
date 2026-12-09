"""Verify the guest-born Objective and its offline replay from the closed evidence files."""
import hashlib
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_bytes())


def snapshots(database):
    uri = (HERE / database).as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM objective").fetchone() == (1,)
        rows = db.execute(
            "SELECT owner, revision, sha256, record FROM objective_snapshot ORDER BY revision"
        ).fetchall()
        current = db.execute("SELECT id, revision, sha256, record FROM objective").fetchone()
        assert rows[-1] == current
    return rows


def main():
    before = snapshots("first.sqlite3")
    after = snapshots("cold.sqlite3")
    assert len(before) == 2 and len(after) == 3 and before == after[:2]
    oracle = read("preregistration.json")["primary"]
    assert hashlib.sha256(oracle["prompt"].encode()).hexdigest() == oracle["sha256"]
    program = json.loads(after[0][-1])["program"]
    fields = {field["label"]: field["id"] for field in program["fields"]}
    inputs = [fields["Returned Packets"], fields["Donated Packets"]]
    result = next(node for node in program["outputs"] if node["label"] == "Total Packets Arrived")
    assert result["op"] == "add" and set(result["args"]) == set(inputs)
    for number, (row, point) in enumerate(zip(after, oracle["points"], strict=True), start=1):
        owner, revision, digest, blob = row
        record = json.loads(blob)
        assert hashlib.sha256(blob).hexdigest() == digest
        assert record["id"] == owner == after[0][0]
        assert record["revision"] == revision == number
        assert record["program"] == program and record["prompt"] == oracle["prompt"]
        assert [record["values"][field] for field in inputs] == point[:2]
        assert record["results"] == {result["id"]: point[2]}
        assert record["trace"]["dispatches"] == 1
        print(f"Revision {revision}: {point[0]} + {point[1]} = {point[2]} [{digest}]")
    assert (HERE / "first-boot-id").read_text() != (HERE / "cold-boot-id").read_text()
    assert read("first-model.json")["selected"] == "qwen3.5-2b"
    assert read("cold-model.json")["selected"] == "disabled"
    assert (HERE / "cold-model-preference").read_text().strip() == "disabled"
    for path in ("first-nics", "cold-nics"):
        assert (HERE / path).read_text().splitlines() == ["lo"]
    assert (HERE / "cold-model-pids").read_bytes() == b""
    for path in ("first-qemu.json", "second-qemu.json"):
        qemu = read(path)
        argv = qemu["argv"]
        assert argv[argv.index("-nic") + 1] == "none"
        assert "-kernel" not in argv and "-netdev" not in argv
        assert qemu["qmp"]["memory"]["base-memory"] == 4 * 1024**3
        assert len(qemu["qmp"]["cpus"]) == 4
        assert len(qemu["qmp"]["block"]) == 1
    print("Sole system disk, no NIC, distinct boots, bundled 2B then disabled.")


if __name__ == "__main__":
    main()
