import unittest
from itertools import combinations

from ten_player import CALL_LINE, SEATS, ReplayError, feasible_evil_sets, project_checkpoint, rules_reference


def fixture():
    rows = [{"type": "unused"} for _ in range(CALL_LINE + 1)]
    rows[0] = {"type": "game_start", "deal": {"sentinel": "HIDDEN_DEAL"}}
    rows[1] = {"type": "session", "seat": "P1", "system": "OTHER_PRIVATE"}
    rows[8] = {"type": "session", "seat": "P8", "system":
               "You are P8. Your character in this game: Percival (Good). "
               "You know that Merlin and Morgana are P1 and P7, but not which of them is which."}
    observed = [(["P7", "P6", "P8"], 0), (["P8", "P6", "P7", "P9"], 1),
                (["P2", "P3", "P4", "P5"], 1)]
    for q, (team, fails) in enumerate(observed, 1):
        rows[10*q] = {"type": "event", "event": {"t": "quest", "quest": q, "team": team,
                       "fails": fails, "result": "Fail" if fails else "Success"}}
        result = "failed" if fails else "succeeded"
        rows[10*q+1] = {"type": "call", "seat": "P8", "briefing":
                         f"- Quest {q} result: {len(team)-fails} Success, {fails} Fail. The Quest {result}."}
    rows[100] = {"type": "event", "event": {"t": "card", "seat": "P1", "marker": "OTHER_CARD"}}
    team = ["P1", "P6", "P7", "P8", "P10"]
    rows[210] = {"type": "event", "event": {"t": "propose", "quest": 4, "attempt": 1,
                 "leader": "P10", "team": team}}
    rows[251] = {"type": "call", "seat": "P8", "request": {"kind": "vote", "quest": 4,
                 "leader": "P10", "team": team}, "reasoning": "PRIVATE_REASONING",
                 "toolCall": {"arguments": {"vote": "TARGET_BALLOT"}}, "outcome": "ok",
                 "briefing": "Vote on P10's proposed Team for Quest 4: P1, P6, P7, P8, P10."}
    rows[252] = {"type": "event", "event": {"t": "end", "marker": "FUTURE_EVENT"}}
    return rows


class TenPlayerTests(unittest.TestCase):
    def test_projection_does_not_read_analyst_or_future_information(self):
        rows = fixture()
        observation, provenance = project_checkpoint(rows)
        for marker in ("HIDDEN_DEAL", "OTHER_PRIVATE", "OTHER_CARD", "PRIVATE_REASONING",
                       "TARGET_BALLOT", "FUTURE_EVENT"):
            self.assertNotIn(marker, repr(observation))
        self.assertEqual(provenance["last_input_call_line"], 252)
        self.assertEqual(project_checkpoint(rows[:252]), (observation, provenance))

    def test_missing_delivered_tally_cannot_be_filled_from_log(self):
        rows = fixture()
        rows[21]["briefing"] = "No tally delivered"
        with self.assertRaisesRegex(ReplayError, "missing from delivered"):
            project_checkpoint(rows)

    def test_named_role_oracle_independently_confirms_side_projection(self):
        obs, _ = project_checkpoint(fixture())
        projected = {frozenset(evil) for evil in feasible_evil_sets(obs)}
        oracle = set()
        # Construct differently: assign named clue roles first, then Assassin
        # and two interchangeable Minions. Remaining seats fill Good roles.
        for merlin, morgana in [("P1", "P7"), ("P7", "P1")]:
            remaining = set(SEATS) - {merlin, morgana, "P8"}
            for assassin in remaining:
                for minions in combinations(remaining - {assassin}, 2):
                    evil = frozenset((morgana, assassin, *minions))
                    if all(len(evil.intersection(q["team"])) >= q["fails"] for q in obs["observed_quests"]):
                        oracle.add(evil)
        self.assertEqual(projected, oracle)
        self.assertEqual(len(projected), 58)
        self.assertTrue(all("P8" not in evil and len(evil & {"P1", "P7"}) == 1 for evil in projected))
        feasible_sabotage = [evil for evil in projected if len(evil.intersection(obs["checkpoint"]["team"])) >= 2]
        self.assertEqual(len(feasible_sabotage), 42)

    def test_reference_keeps_a_one_fail_success_and_delays_terminal(self):
        obs, _ = project_checkpoint(fixture())
        graph = rules_reference(obs, feasible_evil_sets(obs))
        states = {s["id"]: s for s in graph["states"]}
        self.assertEqual(states["pass_one"]["successes"], 2)
        self.assertEqual(states["fail"]["winner"], "Evil")
        self.assertFalse(states["fail"]["terminal"])
        self.assertTrue(states["evil_win"]["terminal"])
        self.assertEqual(states["retry"]["leader"], "P1")
        self.assertEqual(states["retry"]["rejections"], 1)
        self.assertIn(("cards", "pass_one", "Fail count = 1"),
                      [(e["source"], e["target"], e["guard"]) for e in graph["transitions"]])
        self.assertIn(("ballot", "cards", "approvals >= 6"),
                      [(e["source"], e["target"], e["guard"]) for e in graph["transitions"]])
        self.assertEqual([e["action"] for e in graph["transitions"] if e["target"] == "evil_win"], ["claim"])
        self.assertFalse(any(e["source"] == "evil_win" for e in graph["transitions"]))
        self.assertTrue(all(states[e["target"]]["depth"] == states[e["source"]]["depth"] + 1
                            for e in graph["transitions"]))
