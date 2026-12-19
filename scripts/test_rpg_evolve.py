"""
test_rpg_evolve.py: tests for evolution ranks (taking the same evolution again). No model.

    py scripts\\test_rpg_evolve.py        (python3 scripts/test_rpg_evolve.py on Ubuntu)
"""

import unittest
import rpg_game as game


def player_with(biomass):
    st = game.new_game()
    st["player"]["biomass"] = biomass
    return st


class TestRanks(unittest.TestCase):
    def test_cost_grows_with_rank(self):
        st = player_with(100)
        base = st["world"]["evolutions"]["efficient_digestion"]["cost"]          # 5
        for rank in (1, 2, 3):
            before = st["player"]["biomass"]
            r = game.t_evolve(st, "efficient_digestion")
            self.assertEqual(r["rank"], f"{rank} of 3")
            self.assertEqual(r["paid_bio_mass"], base * rank)
            self.assertEqual(before - st["player"]["biomass"], base * rank)

    def test_gain_stacks(self):
        st = player_with(100)
        ac0 = game.R.ac(st["player"])
        for _ in range(3):
            game.t_evolve(st, "hardened_membrane")
        self.assertEqual(game.R.ac(st["player"]), ac0 + 6)         # +2 AC each rank
        self.assertEqual(st["player"]["max_hp"], 10 + 12)          # +4 max HP each rank

    def test_max_rank(self):
        st = player_with(500)
        for _ in range(3):
            game.t_evolve(st, "acid_spit")
        r = game.t_evolve(st, "acid_spit")
        self.assertIn("error", r)
        self.assertEqual(st["player"]["evolutions"].count("acid_spit"), 3)

    def test_too_poor_for_next_rank(self):
        st = player_with(12)                                       # rank 1 costs 5, rank 2 costs 10
        game.t_evolve(st, "efficient_digestion")
        r = game.t_evolve(st, "efficient_digestion")
        self.assertIn("error", r)
        self.assertEqual(st["player"]["biomass"], 7)               # nothing was taken

    def test_list_shows_next_rank_price(self):
        st = player_with(100)
        game.t_evolve(st, "dense_core")
        menu = game.t_evolve(st, "list")["available"]
        self.assertIn("24 Bio-Mass for rank 2", menu["dense_core"])
        self.assertIn("5 Bio-Mass for rank 1", menu["efficient_digestion"])

    def test_old_save_counts_as_rank_one(self):                    # old saves list each evolution once
        st = player_with(100)
        st["player"]["evolutions"] = ["acid_spit"]
        self.assertEqual(game.t_evolve(st, "acid_spit")["rank"], "2 of 3")


    def test_result_gives_the_total_for_the_model(self):       # the model said "two extra units" at rank 3
        st = player_with(100)
        for _ in range(3):
            r = game.t_evolve(st, "efficient_digestion")
        self.assertEqual(r["all_ranks_together"], {"absorb_bonus": 6})
        self.assertEqual(r["next_rank_costs"], "none, max rank")
        r = game.t_evolve(player_with(100), "hardened_membrane")
        self.assertEqual(r["all_ranks_together"], {"natural_armor": 2, "max_hp": 4})
        self.assertEqual(r["next_rank_costs"], 16)


if __name__ == "__main__":
    unittest.main(verbosity=2)
