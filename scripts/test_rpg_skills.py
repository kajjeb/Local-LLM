"""
test_rpg_skills.py: skills bought with Bio-Mass (hybrid rules C). No model.

    py scripts\\test_rpg_skills.py        (python3 scripts/test_rpg_skills.py on Ubuntu)
"""

import unittest
import rpg_game as game
import rpg_rules as R


class TestSkills(unittest.TestCase):
    def test_new_character(self):
        p = game.new_game()["player"]
        self.assertEqual((p["biomass"], p["feat_points"]), (20, 0))
        self.assertNotIn("skill_points", p)

    def test_price_class_and_cross_class(self):
        p = game.new_game()["player"]
        self.assertTrue(R.is_class_skill(p, "Hide"))
        self.assertFalse(R.is_class_skill(p, "Bluff"))
        p["biomass"] = 1000
        paid = []
        for _ in range(5):
            paid.append(R.train(p, "hide")["paid_bio_mass"])
        self.assertEqual(paid, [2, 3, 5, 7, 10])                     # 2 x 1.5^n, rounded half up
        self.assertEqual(R.train(p, "bluff")["paid_bio_mass"], 4)     # cross-class: double

    def test_no_level_cap_and_too_poor(self):
        p = game.new_game()["player"]
        p["biomass"] = 10 ** 9
        for _ in range(15):
            self.assertNotIn("error", R.train(p, "Hide"))
        self.assertEqual(p["skill_ranks"]["Hide"], 15)               # level 1 would have capped at 4
        p["biomass"] = 1
        r = R.train(p, "Hide")
        self.assertIn("costs", r["error"])
        self.assertEqual(p["skill_ranks"]["Hide"], 15)
        self.assertIn("error", R.train(p, "nonsense"))

    def test_mastery_at_11_and_21(self):
        p = game.new_game()["player"]
        p["biomass"] = 10 ** 12
        totals = []
        for _ in range(21):
            totals.append(R.train(p, "Hide")["total"])
        self.assertEqual(totals[9], totals[0] + 9)                   # ranks 1..10: +1 each
        self.assertEqual(totals[10], totals[9] + 1 + 4)              # rank 11: +4 mastery
        self.assertEqual(totals[19], totals[10] + 9)
        self.assertEqual(totals[20], totals[19] + 1 + 4)             # rank 21: +4 again

    def test_trained_only_still_needs_a_rank(self):
        p = game.new_game()["player"]
        st = game.new_game()
        r = game.t_skill_check(st, "Open Lock", "average")
        self.assertFalse(r["success"])

    def test_level_up_gives_no_points(self):
        st = game.new_game()
        st["player"]["xp"] = R.xp_for_level(3)
        out = game.level_up(st)
        self.assertNotIn("new_skill_points", out)
        self.assertNotIn("skill_points", st["player"])

    def test_old_save_points_become_bio_mass(self):
        st = game.new_game()
        p = st["player"]
        p["skill_points"] = 5
        p["feat_points"] = 1
        p["biomass"] = 3
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_skills_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        q = loaded["player"]
        self.assertEqual(q["biomass"], 3 + 5 * 4 + 20)               # points x4, a feat slot 20
        self.assertEqual(q["feat_points"], 0)
        self.assertNotIn("skill_points", q)

    def test_old_half_rank_rounds_up(self):
        p = game.new_game()["player"]
        p["skill_ranks"]["Bluff"] = 0.5
        self.assertEqual(R.train(p, "Bluff")["ranks"], 1)

    def test_manual_train_prints_cost(self):
        p = game.new_game()["player"]
        self.assertIn("next rank", game.sheet_text(p))


if __name__ == "__main__":
    unittest.main(verbosity=2)
