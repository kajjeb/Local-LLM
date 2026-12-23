"""Mythical Step as the book's level-11 jump (ch 195-204): race + class phases, risk shown,
Harmonizer helps the save, Traits Extraction gives free ranks. No model needed."""
import sys, unittest
from unittest import mock
sys.path.insert(0, ".")
import rpg_game as game


def hero(level=11, bio=5000):
    st = game.new_game()
    st["player"].update(level=level, biomass=bio)
    return st


class TestStepNovel(unittest.TestCase):
    def test_step_has_two_phases_and_a_risk(self):
        s = game.class_steps(hero())[0]
        self.assertTrue(s["race"] and s["class"])
        self.assertTrue(0 < s["risk_percent"] <= 100)

    def test_harmonizer_lowers_the_risk(self):
        st = hero()
        before = game.class_steps(st)[0]["risk_percent"]
        st["player"]["evolutions"].append("harmonizer")
        game.R.apply_effect(st["player"], {"step_save": 2})
        self.assertLess(game.class_steps(st)[0]["risk_percent"], before)

    def test_success_reports_both_phases_and_gains(self):
        st = hero()
        with mock.patch("random.randint", return_value=20):
            r = game.take_class_step(st, "bulwark")
        self.assertTrue(r["success"])
        self.assertIn("phase_1_race", r)
        self.assertIn("phase_2_class", r)
        self.assertEqual(st["player"]["free_rank_chance"], 15)
        self.assertEqual(st["player"]["max_hp"] > 10, True)

    def test_free_rank_from_known_prey(self):
        st = hero()
        st["player"]["evolutions"].append("reinforced_exoskeleton")
        st["enemies"]["mossy_path"]["ant"]["hp"] = 0
        st["player"]["location"] = "mossy_path"
        with mock.patch("random.random", return_value=0.0):
            r = game.t_absorb(st, "giant ant")
        self.assertEqual(st["player"]["evolutions"].count("reinforced_exoskeleton"), 2)
        self.assertEqual(r["free_ranks"][0]["rank"], 2)

    def test_no_free_rank_after_15_of_a_species(self):
        st = hero()
        st["player"]["evolutions"].append("reinforced_exoskeleton")
        st["absorb_counts"] = {"ant": 15}
        st["enemies"]["mossy_path"]["ant"]["hp"] = 0
        st["player"]["location"] = "mossy_path"
        with mock.patch("random.random", return_value=0.0):
            r = game.t_absorb(st, "giant ant")
        self.assertNotIn("free_ranks", r)


if __name__ == "__main__":
    unittest.main()
