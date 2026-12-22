"""
test_rpg_fusion.py: fusing two rank-11 evolutions into a new one. No model.

    py scripts\\test_rpg_fusion.py        (python3 scripts/test_rpg_fusion.py on Ubuntu)
"""

import unittest
import rpg_game as game
import rpg_rules as R


def maxed(*names, biomass=10 ** 9):
    st = game.new_game()
    st["player"]["biomass"] = biomass
    for n in names:
        for _ in range(11):
            game.t_evolve(st, n)
    return st


class TestFusion(unittest.TestCase):
    def test_needs_both_parents_at_11(self):
        st = maxed("efficient_digestion")
        for _ in range(10):
            game.t_evolve(st, "acid_spit")                      # only rank 10
        r = game.fuse(st, "corrosive_digestion")
        self.assertIn("acid_spit must be at rank 11", r["error"])
        self.assertEqual(st["player"]["evolutions"].count("efficient_digestion"), 11)

    def test_fusion_replaces_the_parents(self):
        st = maxed("efficient_digestion", "acid_spit")
        p = st["player"]
        bio, dmg, absorb = p["biomass"], R.damage_bonus(p), p["absorb_bonus"]
        r = game.fuse(st, "corrosive digestion")
        self.assertEqual((r["fused"], r["paid_bio_mass"]), ("corrosive_digestion", 500))
        self.assertEqual(p["biomass"], bio - 500)
        self.assertEqual(p["evolutions"], ["corrosive_digestion"])
        self.assertEqual(R.damage_bonus(p), dmg + 2)             # the parents' gains stay, rank 1 adds its own
        self.assertEqual(p["absorb_bonus"], absorb + 3)
        self.assertEqual([t["name"] for t in p["traits"]], ["Digestive Filter", "Corrosive Film"])   # rank traits stay
        self.assertIn("error", game.fuse(st, "corrosive_digestion"))          # once

    def test_result_ranks_up_with_its_own_traits(self):
        st = maxed("hardened_membrane", "dense_core")
        game.fuse(st, "armored_core")
        for _ in range(10):                                       # rank 2..11
            game.t_evolve(st, "armored_core")
        names = [t["name"] for t in st["player"]["traits"]]
        self.assertIn("Bastion Body", names)
        self.assertEqual(st["player"]["evolutions"].count("armored_core"), 11)

    def test_too_poor_changes_nothing(self):
        st = maxed("efficient_digestion", "acid_spit")
        st["player"]["biomass"] = 499
        self.assertIn("costs 500", game.fuse(st, "corrosive_digestion")["error"])
        self.assertEqual(st["player"]["evolutions"].count("acid_spit"), 11)

    def test_fused_only_cannot_be_bought_directly(self):
        st = game.new_game()
        st["player"]["biomass"] = 10 ** 6
        self.assertIn("fusion", game.t_evolve(st, "armored_core")["error"])
        self.assertNotIn("armored_core", game.t_evolve(st, "list")["available"])

    def test_unknown_name_and_options(self):
        st = maxed("hardened_membrane", "dense_core")
        self.assertIn("fusions", game.fuse(st, "nothing"))
        opts = {o["id"]: o for o in game.fusion_options(st)}
        self.assertTrue(opts["armored_core"]["ready"])
        self.assertFalse(opts["corrosive_digestion"]["ready"])

    def test_old_save_gets_the_recipes(self):
        st = game.new_game()
        st["world"].pop("fusions")
        st["world"]["evolutions"].pop("armored_core")
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_fusion_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        self.assertIn("armored_core", loaded["world"]["fusions"])
        self.assertIn("armored_core", loaded["world"]["evolutions"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
