"""
test_rpg_mythical.py: Mythical Step (class feature at levels 11, 21...) and rank 21 traits. No model.

    py scripts\\test_rpg_mythical.py        (python3 scripts/test_rpg_mythical.py on Ubuntu)
"""

import random
import unittest
import rpg_game as game
import rpg_rules as R


def at_level(level, biomass=10 ** 6):
    st = game.new_game()
    st["player"]["xp"] = R.xp_for_level(level)
    game.level_up(st)
    st["player"]["biomass"] = biomass
    return st


class TestSteps(unittest.TestCase):
    def test_not_before_level_11(self):
        st = at_level(10)
        self.assertEqual([s["available"] for s in game.class_steps(st)], [False, False])
        self.assertIn("level 11", game.take_class_step(st)["error"])

    def test_success_gives_the_gains_and_charges(self):
        for seed in range(100):                              # find a seed where the save succeeds
            random.seed(seed)
            st2 = at_level(11)
            r = game.take_class_step(st2)
            if r["success"]:
                break
        self.assertTrue(r["success"])
        p = st2["player"]
        self.assertEqual(p["biomass"], 10 ** 6 - 1000)
        self.assertEqual(p["absorb_pct"], 50)
        self.assertEqual(p["offer_slots"], 1)
        self.assertEqual(p["feat_points"], R.feat_slots(11) + 1)       # the slots of levels 1-11, plus the step's
        self.assertEqual(p["steps_taken"], [11])
        self.assertIn("Mythical Step", [t["name"] for t in p["traits"]])
        self.assertIn("error", game.take_class_step(st2))    # level 21 not reached

    def test_failure_costs_a_quarter_and_needs_a_rest(self):
        for seed in range(200):
            random.seed(seed)
            st = at_level(11, 4000)
            st["player"]["abilities"]["CON"] = 1             # a hopeless save: only a natural 20 passes
            r = game.take_class_step(st)
            if not r["success"]:
                break
        self.assertEqual(r["lost_bio_mass"], 1000)
        self.assertEqual(st["player"]["biomass"], 3000)
        self.assertNotIn("steps_taken", st["player"])
        self.assertIn("rest", game.take_class_step(st)["error"])
        self.assertTrue(st["player"].get("step_failed"))
        game.t_rest(st)                                      # the Spawn Pool is safe
        self.assertNotIn("step_failed", st["player"])

    def test_too_poor(self):
        st = at_level(11, 999)
        self.assertIn("costs 1000", game.take_class_step(st)["error"])
        self.assertEqual(st["player"]["biomass"], 999)

    def test_repeats_at_21(self):
        random.seed(1)
        st = at_level(21, 10 ** 7)
        st["player"]["abilities"]["CON"] = 40                # make the saves safe
        a = game.take_class_step(st)
        b = game.take_class_step(st)
        self.assertEqual((a["step"], b["step"]), ("Mythical Step", "Mythical Step II"))
        self.assertEqual(st["player"]["steps_taken"], [11, 21])
        self.assertEqual(st["player"]["absorb_pct"], 100)
        self.assertEqual([s["taken"] for s in game.class_steps(st)], [True, True])

    def test_absorb_bonus_applies(self):
        st = game.new_game()
        st["player"]["absorb_pct"] = 50
        game.t_move(st, "mossy_path")
        st["enemies"]["mossy_path"]["ant"]["hp"] = 0
        base = st["world"]["locations"]["mossy_path"]["enemies"][0]["biomass"]
        r = game.t_absorb(st, "ant")
        self.assertEqual(r["biomass_gained"], base + base * 50 // 100)

    def test_old_save_gets_the_table(self):
        st = game.new_game()
        st["world"].pop("class_steps")
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_mythical_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        self.assertEqual(len(game.class_steps(loaded)), 2)


class TestRank21(unittest.TestCase):
    def test_every_evolution_has_traits_at_11_and_21(self):
        for k, e in game.new_game()["world"]["evolutions"].items():
            self.assertEqual(sorted(e["qualitative"]), ["11", "21"], k)

    def test_rank_21_trait(self):
        st = game.new_game()
        st["player"]["biomass"] = 10 ** 12
        names = []
        for _ in range(21):
            r = game.t_evolve(st, "acid_spit")
            if r["qualitative_trait"]:
                names.append(r["qualitative_trait"].split(" (")[0])
        self.assertEqual(names, ["Corrosive Film", "Dissolving Strike"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
