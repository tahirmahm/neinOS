import copy
import unittest

import engine


def field(name, kind, value):
    return {"id": name, "label": name.capitalize(), "kind": kind, "default": value}


def output(name, op, *args):
    return {"id": name, "label": name.capitalize(), "op": op, "args": list(args)}


def stage_program():
    # Held out from the material estimate in the contract. Forward references,
    # repeated operands, all three value types, two independent output branches.
    return {
        "version": 1, "title": "Rehearsal desk",
        "fields": [field("minutes", "number", 19), field("interval", "number", 4),
                   field("stage", "text", "B"), field("prefix", "text", "Stage "),
                   field("rehearsing", "boolean", True)],
        "outputs": [output("display", "select", "rehearsing", "location", "prefix"),
                    output("running", "add", "double", "interval"),
                    output("double", "add", "minutes", "minutes"),
                    output("location", "concat", "prefix", "stage"),
                    output("matches", "equals", "minutes", "double")],
    }


class SemanticEngineTests(unittest.TestCase):
    def test_novel_program_and_presentation_order(self):
        p = stage_program()
        self.assertEqual(p, engine.validate(p))
        result = engine.evaluate(p, {"minutes": 21, "stage": "North"})
        self.assertEqual(list(result), [node["id"] for node in p["outputs"]])
        self.assertEqual(result, {"display": "Stage North", "running": 46, "double": 42,
                                  "location": "Stage North", "matches": False})

    def test_all_numeric_operations_and_typed_branches(self):
        p = {"version": 1, "title": "Numbers",
             "fields": [field("a", "number", 8), field("b", "number", 2)],
             "outputs": [output(op, op, "a", "b") for op in engine.NUMERIC]}
        p["outputs"] += [output("same", "equals", "b", "min"),
                         output("chosen", "select", "same", "subtract", "divide")]
        self.assertEqual(engine.evaluate(p, {}), {
            "add": 10, "subtract": 6, "multiply": 16, "divide": 4,
            "min": 2, "max": 8, "same": True, "chosen": 6,
        })

    def test_closed_schema_and_invalid_graphs(self):
        mutations = [
            lambda p: p.update(extra=1), lambda p: p.update(version=True),
            lambda p: p.update(version=2), lambda p: p.update(outputs=[]),
            lambda p: p.update(fields=[]), lambda p: p.update(title="\n"),
            lambda p: p["fields"][0].update(label="漢"*44),
            lambda p: p["fields"][0].update(metadata={}),
            lambda p: p["fields"][0].update(id="a"*33),
            lambda p: p["fields"][0].update(id="minutes\n"),
            lambda p: p["fields"][1].update(id="minutes"),
            lambda p: p["fields"][0].update(kind={"bogus": 1}),
            lambda p: p["outputs"][0].update(id="stage"),
            lambda p: p["outputs"][0].update(args=["rehearsing"]),
            lambda p: p["outputs"][0].update(args=["rehearsing", "location", "double"]),
            lambda p: p["outputs"][0].update(args=["minutes", "location", "prefix"]),
            lambda p: p["outputs"][1].update(args=["missing", "interval"]),
            lambda p: p["outputs"][1].update(args=["stage", "interval"]),
            lambda p: p["outputs"][1].update(args=["running", "interval"]),
            lambda p: p["outputs"][2].update(args=["running", "minutes"]),
            lambda p: p["outputs"][3].update(args=["stage", "minutes"]),
            lambda p: p["outputs"][4].update(args=["stage", "minutes"]),
            lambda p: p["outputs"][0].update(op="external"),
        ]
        for change in mutations:
            p = stage_program()
            change(p)
            with self.subTest(p=p), self.assertRaises(ValueError):
                engine.validate(p)

    def test_field_and_intermediate_resource_limits(self):
        p = stage_program()
        for value in (float("nan"), float("inf"), -float("inf"), True, 2**53, [], None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                engine.evaluate(p, {"minutes": value})
        for patch in ({"other": 1}, {"stage": "\udfff"}, {"stage": "é"*513},
                      {"rehearsing": 1}, {"stage": "c"*1024}, {"minutes": 2**52}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                engine.evaluate(p, patch)
        p["outputs"] = [output("result", "divide", "minutes", "interval")]
        with self.assertRaises(ValueError):
            engine.evaluate(p, {"interval": 0})
        p["outputs"] = [output("result", "multiply", "minutes", "minutes")]
        with self.assertRaises(ValueError):
            engine.evaluate(p, {"minutes": 1e308})
        p["outputs"] = [output("a"+str(i), "add", "minutes", "minutes")
                        for i in range(engine.MAX_NODES-len(p["fields"]))]
        self.assertEqual(len(engine.evaluate(p, {})), len(p["outputs"]))
        p["outputs"].append(copy.deepcopy(p["outputs"][0]))
        with self.assertRaisesRegex(ValueError, "at most"):
            engine.validate(p)
