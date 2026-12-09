"""Generate paired, model-masked candidates. Only the prompt is passed to synthesize."""
import hashlib
import json
import os
from pathlib import Path
import random
import socket
import tempfile

from models import ModelManager
from synthesis import synthesize

out = Path(os.environ["PAIR_OUT"])
cache = Path(os.environ["MODEL_CACHE"])
if {name for _, name in socket.if_nameindex()} != {"lo"}:
    raise RuntimeError("Run inside a fresh offline network namespace")
oracle = (out / "oracle.json").read_bytes()
cases = json.loads(oracle)["cases"]
seed = int(hashlib.sha256(oracle).hexdigest()[:16], 16)
rng = random.Random(seed)
rng.shuffle(cases)
models = ["qwen3.5-2b", "qwen3.5-0.8b"]
rng.shuffle(models)
aliases = dict(zip(("X", "Y"), models))
(out / "unblind.json").write_text(json.dumps(aliases) + "\n")
# The separately preregistered case remains last; resuming preserves both the
# original oracle's randomization and paired order.
extra = out / "oracle-extra.json"
if extra.is_file():
    cases += json.loads(extra.read_text())["cases"]
record = out / "anonymous.jsonl"
finished = {(r["case"], r["alias"]) for r in map(json.loads, record.read_text().splitlines())} if record.exists() else set()
for index, case in enumerate(cases):
    order = ("X", "Y") if index % 2 == 0 else ("Y", "X")
    for alias in order:
        if (case["id"], alias) in finished:
            continue
        stats = {}
        row = {"case": case["id"], "alias": alias}
        with tempfile.TemporaryDirectory() as home:
            manager = ModelManager(home=home, bundled=cache, runtime=cache / "x64/llama-b13077/llama-server")
            manager.select(aliases[alias])
            try:
                row["program"] = synthesize(case["prompt"], manager=manager, metrics=stats)
            except Exception as exc:
                row["error"] = str(exc)
        with (out / "anonymous.jsonl").open("a") as sink:
            sink.write(json.dumps(row) + "\n")
        with (out / "measurements.jsonl").open("a") as sink:
            sink.write(json.dumps({"case": case["id"], "alias": alias, "stats": stats}) + "\n")
        print(f"Finished {case['id']} {alias}", flush=True)
