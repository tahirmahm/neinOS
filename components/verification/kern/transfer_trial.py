#!/usr/bin/env python3
"""Measure a new linked Objective that reuses two independently synthesized calculations."""
import argparse
import json
from pathlib import Path
import random
import sys

from acceptance import equivalent, identities, write_new


def verify(record, label, wanted):
    output = identities(record["program"]["outputs"])[label.casefold()]
    if not equivalent(record["results"][output], wanted):
        raise ValueError(f"{label} displays {record['results'][output]!r}; expected {wanted!r}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("acquire", "reuse"))
    parser.add_argument("--runtime", type=Path, default=Path("/usr/share/neinos-kern"))
    parser.add_argument("--state", type=Path, required=True, help="new QA database for acquire; retained for reuse")
    parser.add_argument("--directory", type=Path, required=True, help="new evidence directory for acquire")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--reviewed-inputs", type=Path,
                        help="optional JSON map of source index to editable label/value corrections; reported as intervention")
    args = parser.parse_args()
    sys.path.insert(0, str(args.runtime))
    from store import Store
    from models import ModelManager
    if args.phase == "acquire":
        if args.state.exists():
            parser.error("acquire requires a new database")
        args.directory.mkdir(mode=0o700, exist_ok=False)
        from synthesis import synthesize
        rng = random.Random(args.seed)
        days, rate, price = rng.randint(2, 6), rng.randint(14, 28), rng.randint(3, 8)
        cases = [
            (f"Build a thesis reading planner with two editable numbers named Days and Pages per day. "
             f"Set Days to {days}, Pages per day to {rate}. Display their product under the label Weekly pages.",
             "Weekly pages", days * rate),
            (f"Build a photo exhibition budgeting workspace with editable Sheets (10) and Price per sheet ({price}). "
             f"Display a result named Printing budget equal to Sheets times Price per sheet.",
             "Printing budget", 10 * price),
        ]
        data = {"seed": args.seed, "model": ModelManager().selected(), "days": days, "rate": rate, "price": price, "sources": []}
        store = Store(args.state)
        for prompt, label, expected in cases:
            observation = {"prompt": prompt}
            try:
                program = synthesize(prompt)
                observation["program"] = program
                record = store.create(prompt, program)
                observation.update(id=record["id"], revision=record["revision"])
                output = verify(record, label, expected)
                observation.update(output=output, value=expected)
            except Exception as exc:
                observation["failure"] = str(exc)
            data["sources"].append(observation)
        write_new(args.directory / "acquired.json", data)
        if any("failure" in record for record in data["sources"]):
            raise ValueError("one or more required behaviors failed; see acquired.json")
        return
    if not args.state.is_file():
        parser.error("the acquisition database must exist")
    if ModelManager().selected() != "disabled":
        parser.error("disable synthesis before the separate reuse process")
    data = json.loads((args.directory / "acquired.json").read_text())
    store = Store(args.state)
    edits = json.loads(args.reviewed_inputs.read_text()) if args.reviewed_inputs else {}
    materials = []
    for index, (source, label, expected) in enumerate(zip(
            data["sources"], ("Weekly pages", "Printing budget"),
            (data["days"] * data["rate"], 10 * data["price"]))):
        corrections = edits.get(str(index), {})
        if "failure" in source and not corrections:
            raise ValueError(f"source {index} failed acquisition; no reviewed input corrections supplied")
        matches = [row for row in (store.get(summary["id"]) for summary in store.list())
                   if row["prompt"] == source["prompt"]]
        if len(matches) != 1:
            raise ValueError("the acquisition record is missing or ambiguous")
        record = matches[0]
        if record["program"] != source["program"]:
            raise ValueError("the acquired capability changed")
        if corrections:
            fields = identities(record["program"]["fields"])
            record = store.update(record["id"], {fields[k.casefold()]: v for k, v in corrections.items()}, record["revision"])
        out = verify(record, label, expected)
        materials.append({"id": record["id"], "revision": record["revision"], "output": out})
    reading, printing = materials
    fees = store.get(printing["id"])
    field = identities(fees["program"]["fields"])["sheets"]
    # New task: budget a student exhibition printing an entire week's reading.
    link = {"from_objective": reading["id"], "output": reading["output"],
            "to_objective": printing["id"], "field": field}
    joined = store.compose("Weekly exhibition print run", [reading["id"], printing["id"]], [link])
    verify(joined, "Printing budget", data["days"] * data["rate"] * data["price"])
    ports = identities(joined["program"]["fields"])
    if "sheets" in ports:
        raise ValueError("destination input remained independently editable after output-to-input linking")
    revised_days = data["days"] + 3
    changed = store.update(joined["id"], {ports["days"]: revised_days}, joined["revision"])
    verify(changed, "Printing budget", revised_days * data["rate"] * data["price"])
    if store.get(reading["id"])["revision"] != reading["revision"] or store.get(printing["id"])["revision"] != printing["revision"]:
        raise ValueError("editing the composed Objective unexpectedly modified a source")
    write_new(args.directory / "reused.json", {"initial": joined, "edited": changed, "link": link,
                                                "model": ModelManager().selected(), "reviewed_input_corrections": edits})
    print(json.dumps({"objective": joined["id"], "edited_budget": revised_days * data["rate"] * data["price"]}))


if __name__ == "__main__":
    main()
