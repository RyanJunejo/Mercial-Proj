import copy
import tempfile
import unittest
from pathlib import Path

from decision_analysis import (
    ROLES, SEATS, SOURCE, QuestEvidence, ReplayError, compare_teams, completed_trace,
    decision, delivered_information, evil_sets, feasible_assignments, read_log,
)


class DecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_log(SOURCE)
        cls.a = decision(cls.rows, "P2", "claim", 3)
        cls.b = decision(cls.rows, "P3", "propose", 4)

    def test_public_and_private_sets(self):
        public = (("P1", "P2"), ("P1", "P3"), ("P1", "P5"),
                  ("P2", "P3"), ("P2", "P4"), ("P2", "P5"))
        self.assertEqual(self.a[3], public)
        self.assertEqual(self.b[3], public)
        self.assertEqual(self.a[4], (("P1", "P3"), ("P1", "P5")))
        self.assertEqual(self.b[4], (("P1", "P2"), ("P1", "P5"), ("P2", "P4"), ("P2", "P5")))

    def test_role_knowledge_from_actual_session(self):
        i = next(i for i, row in enumerate(self.rows)
                 if row["type"] == "call" and row["seat"] == "P4")
        info = delivered_information(self.rows, i)
        self.assertEqual(info.role, "Merlin")
        self.assertEqual(info.known_evil, {"P1", "P5"})
        options = feasible_assignments(SEATS, ROLES, info.quests, seat=info.seat,
                                       role=info.role, known_evil=info.known_evil)
        self.assertEqual(evil_sets(options), (("P1", "P5"),))

    def test_tally_and_own_success_constraints(self):
        evidence = (QuestEvidence(("P1", "P2"), 1, "Success"),)
        options = evil_sets(feasible_assignments(SEATS, ROLES, evidence, seat="P2"))
        self.assertTrue(options)
        self.assertTrue(all("P1" in pair for pair in options))
        self.assertIn(("P1", "P2"), options)
        zero = (QuestEvidence(("P1", "P2"), 0),)
        self.assertEqual(len(evil_sets(feasible_assignments(SEATS, ROLES, zero))), 10)
        two = (QuestEvidence(("P1", "P2"), 2),)
        self.assertEqual(evil_sets(feasible_assignments(SEATS, ROLES, two)), (("P1", "P2"),))

    def test_decision_time_and_claim_wording(self):
        self.assertEqual(self.a[:2], (143, 144))
        self.assertEqual(self.b[:2], (147, 148))
        self.assertEqual(self.a[-1]["message"],
                         "I played Success, so P1 played the Fail and is evil; "
                         "the other evil is P3 or P5, and P4 and I are clean.")
        self.assertNotIn(("P2", self.a[-1]["message"]), self.a[2].received_claims)
        self.assertNotIn(("P1", self.rows[145]["event"]["message"]), self.a[2].received_claims)
        self.assertEqual(self.b[2].received_claims[-2:], (
            ("P2", self.a[-1]["message"]), ("P1", self.rows[145]["event"]["message"]),
        ))
        self.assertEqual([e.own_card for e in self.b[2].quests], [None, "Success", None])

    def test_analyst_deal_and_future_events_do_not_leak(self):
        rows = copy.deepcopy(self.rows[:148])
        rows[0]["deal"]["characters"] = {}
        self.assertEqual(decision(rows, "P3", "propose", 4), self.b)

    def test_exhaustive_team_comparison(self):
        result = compare_teams(SEATS, 3, self.b[4])
        self.assertEqual(len(result), 10)
        groups = {count: {"/".join(team) for team, flags in result if sum(flags) == count}
                  for count in (3, 4)}
        self.assertEqual(groups[3], {"P1/P3/P4", "P1/P3/P5", "P2/P3/P4", "P3/P4/P5"})
        self.assertEqual(groups[4], {"P1/P2/P3", "P1/P2/P4", "P1/P2/P5",
                                     "P1/P4/P5", "P2/P3/P5", "P2/P4/P5"})
        chosen = "/".join(sorted(self.b[-1]["team"]))
        self.assertIn(chosen, groups[min(sum(flags) for _, flags in result)])

    def test_missing_briefing_and_uncommitted_action(self):
        rows = copy.deepcopy(self.rows)
        rows[146]["briefing"] = ""
        with self.assertRaisesRegex(ReplayError, "delivered Quest tallies"):
            decision(rows, "P3", "propose", 4)
        with self.assertRaisesRegex(ReplayError, "No committed"):
            decision(self.rows[:147], "P3", "propose", 4)

    def test_incomplete_trace(self):
        with self.assertRaisesRegex(ReplayError, "Incomplete"):
            completed_trace(self.rows[:148])
        missing_vote = self.rows[:34] + self.rows[35:]
        with self.assertRaisesRegex(ReplayError, "vote reveal"):
            completed_trace(missing_vote)

    def test_committed_trace(self):
        start, attempts, end = completed_trace(self.rows)
        self.assertEqual(start["leader"], "P4")
        self.assertEqual(len(attempts), 6)
        self.assertEqual(sum(not attempt[1]["approved"] for attempt in attempts), 2)
        self.assertEqual([e["result"] for attempt in attempts for e in attempt if e["t"] == "quest"],
                         ["Success", "Fail", "Fail", "Fail"])
        self.assertEqual((end["winner"], end["reason"]), ("Evil", "three_fails"))

    def test_malformed_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.jsonl"
            path.write_text('{"type": "game_start"}\n{"type":', encoding="utf-8")
            with self.assertRaisesRegex(ReplayError, "line 2"):
                read_log(path)


if __name__ == "__main__":
    unittest.main()
