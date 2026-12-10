import json
import unittest

from experiment import HERE
from local_experiment import compare
from prepare_percival import build_request, score_graph
from structural_labels import normalize_action, structural_sensitivity
from ten_player import feasible_evil_sets, project_checkpoint, rules_reference, SEATS
from test_ten_player import fixture


class PercivalRequestTests(unittest.TestCase):
    def test_notation_rule_retains_concrete_arguments_and_other_actions(self):
        self.assertEqual(normalize_action("propose( Team )"), "propose")
        for label in ("propose(P1/P2/P3)", "propose(Team, P2)", "vote(Reject)", "say(Team)"):
            self.assertEqual(normalize_action(label), label)

    def test_published_scores_and_secondary_sensitivity(self):
        for slug, exact, normalized in (("gpt-4.1-mini", .2, .2), ("claude-opus-5.5", .8, 1)):
            root = HERE / "results" / slug
            model = json.loads((root / "model.json").read_bytes())
            reference = json.loads((root / "reference.json").read_bytes())["graph"]
            published = json.loads((root / "validation.json").read_bytes())
            self.assertEqual(compare(model, reference)["structural"]["precision"], exact)
            self.assertEqual(published["structural"]["recall"], exact)
            result = structural_sensitivity(model, reference)
            self.assertEqual((result["precision"], result["recall"]), (normalized, normalized))
            self.assertEqual(result["candidate_signatures_merged"], 0)

    def test_request_excludes_oracle_and_checkpoint_action(self):
        observation, _ = project_checkpoint(fixture())
        request = build_request(observation)
        self.assertEqual(request["provider"]["only"], ["anthropic"])
        self.assertFalse(request["provider"]["allow_fallbacks"])
        self.assertTrue(request["response_format"]["json_schema"]["strict"])
        user = json.loads(request["messages"][-1]["content"])
        self.assertEqual(set(user), {"seat", "current_role", "merlin_morgana_unordered",
                                     "observed_quests", "checkpoint", "checkpoint_briefing"})
        for marker in ("TARGET_BALLOT", "OTHER_CARD", "HIDDEN_DEAL", "FUTURE_EVENT", "PRIVATE_REASONING",
                       "feasible_evil_sets", "pass_zero"):
            self.assertNotIn(marker, repr(user))

    def test_ten_player_team_domain_is_parameterized(self):
        observation, _ = project_checkpoint(fixture())
        reference = rules_reference(observation, feasible_evil_sets(observation))
        candidate = {**reference, "proposal": {"size": 5, "eligible": list(SEATS), "distinct": True}}
        self.assertTrue(score_graph(candidate, reference)["semantic"]["proposal_domain_matches"])
        candidate["proposal"]["size"] = 3
        self.assertFalse(score_graph(candidate, reference)["semantic"]["proposal_domain_matches"])
