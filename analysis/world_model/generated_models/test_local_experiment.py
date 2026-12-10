import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from local_experiment import LEGACY, SCHEMAS, approved_package, compare, evaluate


class LocalTests(unittest.TestCase):
    def test_inputs_are_equal_and_oracle_is_separate(self):
        request_a, a, provenance, reference = approved_package("A")
        request_b, b, _, _ = approved_package("B")
        self.assertEqual(a, b)
        self.assertEqual(request_a["messages"][1], request_b["messages"][1])
        self.assertNotIn("feasible_evil_sets", json.dumps(request_b))
        self.assertEqual(provenance["checkpoint_call_line"], 147)
        self.assertEqual(a["quest_evidence"][1]["own_card"], "Success")
        self.assertEqual(len(reference["feasible_evil_sets"]), 4)

    def test_local_structure_rewards_matches_and_preserves_errors(self):
        _, _, _, result = approved_package("B")
        graph = result["graph"]
        self.assertTrue(Draft202012Validator(SCHEMAS["B"]).is_valid(graph))
        exact = compare(graph, graph)
        self.assertTrue(exact["mechanical"]["valid"])
        self.assertEqual(exact["structural"]["recall"], 1)
        self.assertEqual(exact["semantic"]["state_mismatches"], [])
        candidate = json.loads(json.dumps(graph))
        candidate["transitions"][0]["outcome"] = "invented"
        candidate["states"][-1]["terminal"] = True
        report = compare(candidate, graph)
        self.assertEqual(len(report["structural"]["missing"]), 1)
        self.assertEqual(len(report["structural"]["unsupported"]), 1)
        self.assertEqual(report["semantic"]["state_mismatches"][0]["field"], "terminal")

    def test_original_run_is_read_only_to_new_evaluator(self):
        with self.assertRaisesRegex(SystemExit, "archived"):
            evaluate(LEGACY)

    def test_both_tasks_strict_parse_and_render(self):
        for task in ("A", "B"):
            with self.subTest(task=task), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                _, _, _, result = approved_package(task)
                candidate = {"feasible_evil_sets": result["feasible_evil_sets"]} if task == "A" else result["graph"]
                (folder / "metadata.json").write_text(json.dumps({"task": task}), encoding="utf-8")
                (folder / "reference.json").write_text(json.dumps(result), encoding="utf-8")
                raw = folder / "raw-response.json"
                raw.write_text(json.dumps({"choices": [{"message": {"content": "not JSON",
                    "reasoning": json.dumps(candidate)}}]}), encoding="utf-8")
                evaluate(folder)
                self.assertFalse((folder / "parsed.json").exists())
                self.assertFalse(json.loads((folder / "validation.json").read_bytes())["parse_valid"])
                raw.write_text(json.dumps({"choices": [{"message": {"content": json.dumps(candidate)}}]}),
                               encoding="utf-8")
                evaluate(folder)
                self.assertEqual(json.loads((folder / "parsed.json").read_bytes()),
                                 json.loads(json.dumps(candidate)))
                report = json.loads((folder / "validation.json").read_bytes())
                self.assertTrue(report["parse_valid"])
                if task == "A":
                    self.assertTrue(report["exact"])
                else:
                    self.assertEqual(report["structural"]["precision"], 1)
                    for name in ("generated", "reference", "comparison"):
                        self.assertIn(b"<svg", (folder / f"{name}.svg").read_bytes())
                        self.assertTrue((folder / f"{name}.png").read_bytes().startswith(b"\x89PNG"))
