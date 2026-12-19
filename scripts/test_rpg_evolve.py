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
    def test_cost_grows_1_5_times_per_rank(self):
        st = player_with(1000)
        self.assertEqual(st["world"]["evolutions"]["hardened_membrane"]["cost"], 8)
        paid = []
        for rank in range(1, 9):
            r = game.t_evolve(st, "hardened_membrane")
            self.assertEqual(r["rank"], rank)
            paid.append(r["paid_bio_mass"])
        self.assertEqual(paid, [8, 12, 18, 27, 41, 61, 91, 137])        # 8 x 1.5^(rank-1), rounded half up
        self.assertEqual(1000 - st["player"]["biomass"], sum(paid))

    def test_own_growth_in_the_world_file(self):
        self.assertEqual([game.rank_cost({"cost": 10, "growth": 2}, r) for r in (1, 2, 3, 4)], [10, 20, 40, 80])

    def test_gain_stacks(self):
        st = player_with(100)
        ac0 = game.R.ac(st["player"])
        for _ in range(3):
            game.t_evolve(st, "hardened_membrane")
        self.assertEqual(game.R.ac(st["player"]), ac0 + 6)         # +2 AC each rank
        self.assertEqual(st["player"]["max_hp"], 10 + 12)          # +4 max HP each rank

    def test_no_upper_limit(self):
        st = player_with(10 ** 7)
        for _ in range(15):
            self.assertNotIn("error", game.t_evolve(st, "acid_spit"))
        self.assertEqual(st["player"]["evolutions"].count("acid_spit"), 15)
        self.assertEqual(game.t_evolve(st, "list")["available"]["acid_spit"].split()[0],
                         str(game.rank_cost({"cost": 10}, 16)))

    def test_too_poor_for_next_rank(self):
        st = player_with(12)                                       # rank 1 costs 5, rank 2 costs 8
        game.t_evolve(st, "efficient_digestion")
        r = game.t_evolve(st, "efficient_digestion")
        self.assertIn("error", r)
        self.assertEqual(st["player"]["biomass"], 7)               # nothing was taken

    def test_list_shows_next_rank_price(self):
        st = player_with(100)
        game.t_evolve(st, "dense_core")
        menu = game.t_evolve(st, "list")["available"]
        self.assertIn("18 Bio-Mass for rank 2", menu["dense_core"])
        self.assertIn("5 Bio-Mass for rank 1", menu["efficient_digestion"])

    def test_old_save_counts_as_rank_one(self):                    # old saves list each evolution once
        st = player_with(100)
        st["player"]["evolutions"] = ["acid_spit"]
        self.assertEqual(game.t_evolve(st, "acid_spit")["rank"], 2)


    def test_result_gives_the_total_for_the_model(self):       # the model said "two extra units" at rank 3
        st = player_with(100)
        for _ in range(3):
            r = game.t_evolve(st, "efficient_digestion")
        self.assertEqual(r["all_ranks_together"], {"absorb_bonus": 6})
        self.assertEqual(r["next_rank_costs"], 17)                      # 5 x 1.5^3 = 16.9
        r = game.t_evolve(player_with(100), "hardened_membrane")
        self.assertEqual(r["all_ranks_together"], {"natural_armor": 2, "max_hp": 4})
        self.assertEqual(r["next_rank_costs"], 12)

    def test_rank_11_gives_a_trait(self):
        st = player_with(10 ** 7)
        p = st["player"]
        for rank in range(1, 11):
            r = game.t_evolve(st, "hardened_membrane")
            self.assertIsNone(r["qualitative_trait"], rank)       # nothing special before rank 11
        self.assertEqual(p["traits"], [])
        ac = game.R.ac(p)
        r = game.t_evolve(st, "hardened_membrane")                # the 11th rank
        self.assertIn("Non-Newtonian Resilience", r["qualitative_trait"])
        self.assertEqual([t["name"] for t in p["traits"]], ["Non-Newtonian Resilience"])
        self.assertEqual(game.R.ac(p), ac + 2 + 2)                # the rank's +2 and the trait's +2
        r = game.t_evolve(st, "hardened_membrane")                # rank 12: no second trait
        self.assertIsNone(r["qualitative_trait"])
        self.assertEqual(len(p["traits"]), 1)

    def test_other_rank_traits_by_data(self):                     # any rank can have one, in the world file
        st = player_with(10 ** 9)
        st["world"]["evolutions"]["acid_spit"]["qualitative"]["21"] = {
            "name": "Test Trait", "text": "x", "effect": {"damage_bonus": 1}}
        for _ in range(20):
            game.t_evolve(st, "acid_spit")
        self.assertEqual([t["name"] for t in st["player"]["traits"]], ["Corrosive Film"])
        self.assertIn("Test Trait", game.t_evolve(st, "acid_spit")["qualitative_trait"])

    def test_report_line(self):
        st = player_with(10 ** 6)
        for _ in range(10):
            game.t_evolve(st, "dense_core")
        r = game.t_evolve(st, "dense_core")
        text = game.dice_report([("evolve", {"name": "dense_core"}, r)])
        self.assertIn("QUALITATIVE EVOLUTION", text)
        self.assertIn("Heavy Core", text)

    def test_old_save_gets_the_traits(self):
        st = player_with(10)
        for e in st["world"]["evolutions"].values():
            e.pop("qualitative")
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_evolve_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        self.assertIn("11", loaded["world"]["evolutions"]["acid_spit"]["qualitative"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
