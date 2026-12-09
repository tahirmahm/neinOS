"""Re-run the two real extension regressions on the retained initial generation."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from models import ModelManager
from store import Store
from synthesis import synthesize_patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", required=True, type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    args = parser.parse_args()
    evidence = Path(__file__).resolve().parent
    original = json.loads((evidence / "formula-x64-qwen3.5-2b.json").read_text())["cases"][0]
    with tempfile.TemporaryDirectory() as home:
        manager = ModelManager(home=home, bundled=args.models.resolve(), runtime=args.runtime.resolve())
        manager.select("qwen3.5-2b")
        db = Path(home) / "trial.sqlite"
        store = Store(db)
        row = store.create(original["prompt"], original["program"])
        row = store.update(row["id"], {"in_crates": 9}, row["revision"])
        for capture, expected in (("x64-patch.json", 103), ("x64-second-patch.json", 334.75)):
            request = json.loads((evidence / capture).read_text())["request"]
            stats = {}
            patch = synthesize_patch(request, row["program"], manager=manager, metrics=stats)
            row = store.apply_patch(row["id"], patch, row["revision"])
            if row["values"]["in_crates"] != 9 or expected not in row["results"].values():
                raise RuntimeError(f"Incorrect resulting worksheet: {row['results']}")
            print(json.dumps({"request": request, "patch": patch, "results": row["results"], "metrics": stats}))
        manager.disable()
        reopened = Store(db).get(row["id"])
        price = next(f["id"] for f in reopened["program"]["fields"] if f["default"] == 3.25)
        row = store.update(row["id"], {price: 4}, reopened["revision"])
        if 412 not in row["results"].values():
            raise RuntimeError(f"Disabled-model edit was incorrect: {row['results']}")
        print(json.dumps({"selected": manager.selected(), "results": row["results"]}))


if __name__ == "__main__":
    main()
