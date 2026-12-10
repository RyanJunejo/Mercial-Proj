import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from experiment import HERE, package, reference
from evaluation import analyze, evaluate_saved, signatures


class ExperimentTests(unittest.TestCase):
    def test_conditions_exclude_new_actions_and_future_records(self):
        for condition, line in (("B", 143), ("C", 147)):
            request, obs, provenance, initial, pairs = package(condition)
            self.assertEqual(provenance["checkpoint_call_line"], line)
            self.assertLessEqual(max(provenance["briefing_lines"]), line)
            self.assertNotIn("own_accepted_action", obs["delivered_current_game_history"][-1])
            for item in obs["delivered_current_game_history"]:
                self.assertLessEqual(set(item), {"briefing", "own_accepted_action"})
                self.assertNotIn("Quest 4 result:", item["briefing"])
            self.assertEqual(set(json.loads(request["messages"][1]["content"])), set(obs))
            self.assertNotIn("feasible_evil_sets", obs)
            self.assertIn(initial, {"claim", "propose"})
            self.assertEqual(len(pairs), 2 if condition == "B" else 4)
        self.assertEqual(set(package("A")[1]), {"condition", "rules"})

    def test_structural_and_semantic_findings(self):
        _, _, _, phase, pairs = package("C")
        oracle = reference(phase, pairs)
        report = analyze(self.candidate(), oracle)
        self.assertTrue(report["mechanical"]["valid"])
        self.assertEqual(report["structural"]["matched"], [])
        self.assertEqual(len(report["structural"]["missing"]), len(signatures(oracle)))
        self.assertEqual(report["structural"]["unsupported"],
                         [("propose", "propose", "instant_win", "evil_win")])
        self.assertEqual(len(report["semantic"]["missing_evil_sets"]), 3)

    def test_invalid_transition_and_probabilities(self):
        candidate = self.candidate()
        original = candidate["transitions"][0]
        original.update(probability=.4)
        candidate["transitions"].append(dict(original, target="absent", probability=.4))
        report = analyze(candidate, reference("propose", None))
        self.assertFalse(report["mechanical"]["valid"])
        self.assertTrue(any("unnormalized" in e for e in report["mechanical"]["errors"]))
        self.assertTrue(any("Undefined" in e for e in report["mechanical"]["errors"]))
        invalid = copy.deepcopy(candidate)
        invalid.pop("observations")
        self.assertTrue(analyze(invalid, reference("propose", None))["mechanical"]["schema_errors"])

    def test_end_to_end_artifacts_and_strict_parse(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            _, _, _, initial, pairs = package("C")
            (folder / "reference.json").write_text(json.dumps(reference(initial, pairs)), encoding="utf-8")
            raw = folder / "raw-response.json"
            shutil.copyfile(HERE / "fixtures" / "sample-reply.json", raw)
            evaluate_saved(folder)
            for name in ("generated", "reference", "side-by-side"):
                self.assertIn(b"<svg", (folder / f"{name}.svg").read_bytes())
                self.assertTrue((folder / f"{name}.png").read_bytes().startswith(b"\x89PNG"))
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "reference.json").write_text(json.dumps(reference(initial, pairs)), encoding="utf-8")
            (folder / "raw-response.json").write_text(json.dumps(
                {"choices": [{"message": {"content": "```json\n{}\n```"}}]}), encoding="utf-8")
            evaluate_saved(folder)
            self.assertFalse(json.loads((folder / "validation.json").read_text())["parse_valid"])
            self.assertFalse((folder / "generated.svg").exists())
            (folder / "raw-response.json").write_text(json.dumps({
                "model": "synthetic-fixture", "usage": {"cost": .004},
                "choices": [{"finish_reason": "length", "message": {"content": None}}],
            }), encoding="utf-8")
            evaluate_saved(folder)
            self.assertEqual(json.loads((folder / "metadata.json").read_text())["usage"]["cost"], .004)
            self.assertEqual(json.loads((folder / "validation.json").read_text())["structural"]["status"],
                             "not scorable")

    @staticmethod
    def candidate():
        fixture = json.loads((HERE / "fixtures" / "sample-reply.json").read_text())
        return json.loads(fixture["choices"][0]["message"]["content"])
