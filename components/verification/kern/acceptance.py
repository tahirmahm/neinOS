#!/usr/bin/env python3
"""Exercise generated SIS through the synthesis API or observe real Searchlight saves across boots."""
import argparse
import hashlib
import json
import math
import os
import platform
import random
import resource
import secrets
import subprocess
import sys
import time
from pathlib import Path


FAMILIES = ("printing", "reservoir", "diversion")


def challenge(family, seed):
    rng = random.Random(seed)
    a, b, c = rng.sample(range(3, 32), 3)
    # Choose distinct defaults and perturb every editable field after reboot.
    if family == "printing":
        labels = ["Sheets", "Copies", "Spoilage"]
        original = [a, b, c]
        edited = [a + 11, b + 3, 1]
        output = "Usable impressions"
        request = "multiply Sheets by Copies, then subtract Spoilage"
    elif family == "reservoir":
        labels = ["Inlet", "Pump", "Draw"]
        original = [a, b, c]
        edited = [b + 17, min(a, b) - 1, c + 6]
        output = "Net flow"
        request = "take the smaller of Inlet and Pump, then subtract Draw"
    elif family == "diversion":
        labels = ["Diverted", "North", "South"]
        original = [False, a, b]
        edited = [True, a + 8, b - 2]
        output = "Route capacity"
        request = "use North when Diverted is true and South when it is false"
    else:
        raise ValueError(f"unknown prompt family {family}")
    defaults = [f'{label} (initially {json.dumps(value)})' for label, value in zip(labels, original)]
    prompt = (f'Create an interactive workspace called "Trial {seed:x}". '
              f'The editable fields are {", ".join(defaults)}. '
              f'Display a result labeled "{output}": {request}. '
              'Use the requested field and result labels.')
    return {"family": family, "seed": seed, "prompt": prompt, "output": output,
            "original": dict(zip(labels, original)), "edited": dict(zip(labels, edited))}


def expected(family, values):
    if family == "printing":
        return values["Sheets"] * values["Copies"] - values["Spoilage"]
    if family == "reservoir":
        return min(values["Inlet"], values["Pump"]) - values["Draw"]
    return values["North"] if values["Diverted"] else values["South"]


def identities(nodes):
    labels = {}
    for node in nodes:
        key = node["label"].strip().casefold()
        if key in labels:
            raise ValueError(f"ambiguous control label {key}")
        labels[key] = node["id"]
    return labels


def equivalent(actual, wanted):
    if isinstance(wanted, bool):
        return type(actual) is bool and actual == wanted
    return type(actual) in (float, int) and math.isclose(actual, wanted, rel_tol=1e-10, abs_tol=1e-10)


def inspect_record(case, record, state):
    fields = identities(record["program"]["fields"])
    outputs = identities(record["program"]["outputs"])
    for label, wanted in case[state].items():
        actual = record["values"][fields[label.casefold()]]
        if not equivalent(actual, wanted):
            raise ValueError(f"{label} displays {actual!r}, expected {wanted!r}")
    actual = record["results"][outputs[case["output"].casefold()]]
    wanted = expected(case["family"], case[state])
    if not equivalent(actual, wanted):
        raise ValueError(f'{case["output"]} displays {actual!r}, expected {wanted!r}')
    return actual


def api_trial(args, case):
    from store import Store
    from synthesis import synthesize

    store = Store(args.state)
    started = time.monotonic()
    evidence = {"mode": "synthesis-api", "architecture": os.uname().machine, "case": case}
    try:
        program = synthesize(case["prompt"])
        evidence["program"] = program
        initial = store.create(case["prompt"], program)
        evidence["objective_id"] = initial["id"]
        evidence["initial_result"] = inspect_record(case, initial, "original")
        fields = identities(program["fields"])
        values = {fields[label.casefold()]: value for label, value in case["edited"].items()}
        changed = store.update(initial["id"], values, initial["revision"])
        evidence["edited_result"] = inspect_record(case, changed, "edited")
        evidence["outcome"] = "passed"
    except Exception as exc:
        evidence.update(outcome="failed", failure=f"{type(exc).__name__}: {exc}")
    evidence["elapsed_seconds"] = round(time.monotonic() - started, 3)
    evidence["child_max_rss_kib"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return evidence


def write_new(path, data):
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())


def guest_profile():
    nics = sorted(os.listdir("/sys/class/net"))
    if nics != ["lo"]:
        raise ValueError(f"remove all guest NICs for this test: {nics}")
    arch = platform.machine()
    if arch != "aarch64":
        raise ValueError(f"packaged ARM64 guest required: {arch}")
    lines = Path("/proc/meminfo").read_text().splitlines()
    memory = int(next(line.split()[1] for line in lines if line.startswith("MemTotal:")))
    if not 3600 * 1024 <= memory <= 4096 * 1024:
        raise ValueError(f"expected a 4 GiB VM, observed MemTotal {memory} KiB")
    mount = subprocess.check_output(["findmnt", "-n", "-o", "SOURCE,FSTYPE", "/"], text=True).strip()
    if len(mount.split()) != 2 or mount.split()[1] != "ext4":
        raise ValueError(f"expected installed ext4 root, found {mount}")
    return {"interfaces": nics, "machine": arch, "mem_total_kib": memory,
            "root": mount, "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip()}


def guest_trial(args):
    from store import Store

    profile = guest_profile()
    directory = args.evidence
    if args.phase == "issue":
        directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        case = challenge(args.family, secrets.randbits(32))
        write_new(directory / "challenge.json", {"profile": profile, "case": case})
        print(case["prompt"])
        return
    issued = json.loads((directory / "challenge.json").read_text())
    case = issued["case"]
    store = Store()
    if args.phase == "observe":
        if issued["profile"]["boot"] != profile["boot"]:
            raise ValueError("record the generated Objective during the issuing boot")
        records = (store.get(row["id"]) for row in store.list())
        matches = [record for record in records if record["prompt"] == case["prompt"]]
        if len(matches) != 1:
            raise ValueError(f"expected one Objective saved from this exact Searchlight prompt, found {len(matches)}")
        record = matches[0]
        inspect_record(case, record, "original")
        write_new(directory / "first-boot.json", {"profile": profile, "record": record})
        print("On the next cold boot open the saved workspace and apply these inputs:")
        print(json.dumps(case["edited"], ensure_ascii=False))
        return
    previous = json.loads((directory / "first-boot.json").read_text())
    if previous["profile"]["boot"] == profile["boot"]:
        raise ValueError("same kernel boot ID")
    if previous["profile"]["root"] != profile["root"]:
        raise ValueError("root filesystem source changed")
    old = previous["record"]
    record = store.get(old["id"])
    if old["program"] != record["program"] or old["prompt"] != record["prompt"]:
        raise ValueError("stored program or original intent changed")
    # Inspect the real configured model state rather than a boolean supplied by the tester.
    from models import ModelManager
    model_state = ModelManager().status()
    if model_state.get("selected") != "disabled":
        raise ValueError(f"disable synthesis before replay; selected={model_state.get('selected')!r}")
    processes = []
    for process in Path("/proc").glob("[0-9]*/comm"):
        try:
            if "llama-server" in process.read_text().strip():
                processes.append(process.parent.name)
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    if processes:
        raise ValueError(f"unexpected running llama-server: {processes}")
    if args.phase == "reopen":
        if record["revision"] != old["revision"]:
            raise ValueError("the saved revision changed before the cold-boot check")
        inspect_record(case, record, "original")
        write_new(directory / "second-boot.json", {"profile": profile, "id": record["id"],
                                                  "model": model_state["selected"]})
        print("Apply the following edits through Searchlight, then run replay:")
        print(json.dumps(case["edited"], ensure_ascii=False))
        return
    reopened = json.loads((directory / "second-boot.json").read_text())
    if reopened["profile"]["boot"] != profile["boot"] or reopened["id"] != old["id"]:
        raise ValueError("wrong boot or Objective for the edit")
    if record["revision"] <= old["revision"]:
        raise ValueError("the updated inputs were never committed")
    value = inspect_record(case, record, "edited")
    result = {"profile": profile, "previous_boot": previous["profile"]["boot"],
              "id": record["id"], "revision": record["revision"], "result": value,
              "program_sha256": hashlib.sha256(json.dumps(record["program"], sort_keys=True).encode()).hexdigest(),
              "model_state": model_state}
    write_new(directory / "replay.json", result)
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    api = commands.add_parser("api", help="real model + evaluator in this host or guest; no GUI claims")
    api.add_argument("--runtime", required=True, type=Path)
    api.add_argument("--seed", type=int, required=True, help="use the same held-out seed for both models")
    api.add_argument("--family", choices=FAMILIES, required=True)
    api.add_argument("--state", type=Path, required=True, help="new QA Objective database")
    api.add_argument("--evidence", type=Path, required=True, help="new JSON output, including failed cases")
    guest = commands.add_parser("guest", help="read-only observations of normal-release GUI actions")
    guest.add_argument("phase", choices=("issue", "observe", "reopen", "replay"))
    guest.add_argument("--family", choices=FAMILIES, default="printing")
    guest.add_argument("--evidence", type=Path, required=True, help="new private directory for issue")
    args = parser.parse_args()
    if args.mode == "guest":
        sys.path.insert(0, "/usr/share/neinos-kern")
        guest_trial(args)
    else:
        if args.state.exists() or args.evidence.exists():
            parser.error("state and evidence destinations must both be new")
        sys.path.insert(0, str(args.runtime.resolve(strict=True)))
        result = api_trial(args, challenge(args.family, args.seed))
        write_new(args.evidence, result)
        print(json.dumps(result, indent=2))
        return int(result["outcome"] != "passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
