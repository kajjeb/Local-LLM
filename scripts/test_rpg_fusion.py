"""
test_rpg_fusion.py: fusing two rank-11 evolutions into a new one. No model.

    py scripts\\test_rpg_fusion.py        (python3 scripts/test_rpg_fusion.py on Ubuntu)
"""

import copy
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

    def test_fusion_keeps_the_parents(self):
        st = maxed("efficient_digestion", "acid_spit")
        p = st["player"]
        bio, dmg, absorb = p["biomass"], R.damage_bonus(p), p["absorb_bonus"]
        r = game.fuse(st, "corrosive digestion")
        self.assertEqual((r["fused"], r["paid_bio_mass"]), ("corrosive_digestion", 500))
        self.assertEqual(p["biomass"], bio - 500)
        self.assertEqual({k: p["evolutions"].count(k) for k in set(p["evolutions"])},
                         {"efficient_digestion": 11, "acid_spit": 11, "corrosive_digestion": 1})
        next_rank = game.rank_cost(st["world"]["evolutions"]["acid_spit"], 12)
        self.assertEqual(game.t_evolve(st, "list")["available"]["acid_spit"].split()[0], str(next_rank))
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

    def load_after_old_fusion(self, st, parents):
        """Fuse, take the parents off as fusing used to, then save and load."""
        p = st["player"]
        p["evolutions"] = [e for e in p["evolutions"] if e not in parents]
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_fusion_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
            game.save_game(loaded)
            again = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        self.assertEqual(again["player"], loaded["player"])          # once only
        return loaded["player"]

    def test_old_fused_save_gets_the_parents_back_without_new_stats(self):
        st = maxed("efficient_digestion", "acid_spit")
        game.t_evolve(st, "acid_spit")                               # rank 12: the log remembers it
        game.fuse(st, "corrosive_digestion")
        before = copy.deepcopy(st["player"])
        p = self.load_after_old_fusion(st, ["efficient_digestion", "acid_spit"])
        self.assertEqual(p["evolutions"].count("efficient_digestion"), 11)
        self.assertEqual(p["evolutions"].count("acid_spit"), 1)   # weakened: only rank 1 comes back
        self.assertEqual(p["evolutions"].count("corrosive_digestion"), 1)
        for k in ("absorb_bonus", "biomass", "max_hp", "traits"):
            self.assertEqual(p.get(k), before.get(k), k)
        self.assertEqual(R.damage_bonus(p), R.damage_bonus(before))

    def test_old_fused_save_with_a_short_log_and_a_parent_bought_again(self):
        st = maxed("efficient_digestion", "acid_spit")
        game.fuse(st, "corrosive_digestion")
        st["player"]["evolutions"] = ["corrosive_digestion"]
        game.t_evolve(st, "acid_spit")                               # bought again from rank 1
        st["log"] = []
        p = self.load_after_old_fusion(st, ["efficient_digestion"])
        self.assertEqual(p["evolutions"].count("efficient_digestion"), 11)
        self.assertEqual(p["evolutions"].count("acid_spit"), 1)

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
