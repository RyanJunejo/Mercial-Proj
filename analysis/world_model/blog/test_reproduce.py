import unittest

from reproduce import collect


class PublicEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = collect()

    def test_model_and_repeats(self):
        s = self.data["structure"]
        self.assertEqual((s["projected_matched"], s["state_aware_matched"]), (7, 8))
        r = self.data["repeats"]
        self.assertEqual(r["n"], 10)
        self.assertEqual(r["counts"], {"structured":10,"full_state_match":9,"impossible":8,
                                     "both":7,"coarsening":9,"frozen_abstention":10})
        self.assertEqual(r["cost"], "0.67360")
        self.assertEqual(r["attempts"][7]["score"]["state_aware_matched"], 1)

    def test_guard_and_planner(self):
        d = self.data
        self.assertEqual((d["evil_sets"],d["legal_deal_card_inputs"],d["coarsened_observations"]), (58,232,66))
        self.assertEqual(d["archived_guard_pilot"]["extra_counts"],[4,5])
        self.assertEqual(d["archived_guard_pilot"]["legal_execution_differences"],{})
        p = d["threshold"]["pivotal"]
        self.assertEqual((p["reference_action"],p["candidate_action"],p["reference_regret"]),
                         ("Approve","Reject","73/580"))
        self.assertEqual(sum(c["reference_vote"]!=c["mutant_vote"] for c in d["grid"]),3)

    def test_public_quest5_projection(self):
        d = self.data["quest5"]
        self.assertEqual([(v["exact"]["world_count"],v["candidate"]["world_count"])
                          for v in d["primary"].values()],[(45,46),(30,30),(101,101),(106,106),(106,106)])
        self.assertTrue(all(v["reference_regret"]=="0" and v["exact"]["vote"]==v["candidate"]["vote"]=="Approve"
                            for v in d["primary"].values()))
        all_cells = [row for settings in d["sensitivity"].values() for row in settings]
        self.assertEqual(len(all_cells),20)
        self.assertTrue(all(c["same_vote"] and c["regret"]=="0" for c in all_cells))


if __name__ == "__main__":
    unittest.main()
