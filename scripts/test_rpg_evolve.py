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
    def test_cost_grows_by_the_evolutions_own_growth(self):
        st = player_with(1000)
        self.assertEqual(st["world"]["evolutions"]["hardened_membrane"]["cost"], 8)
        paid = []
        for rank in range(1, 9):
            r = game.t_evolve(st, "hardened_membrane")
            self.assertEqual(r["rank"], rank)
            paid.append(r["paid_bio_mass"])
        self.assertEqual(paid, [8, 10, 13, 16, 20, 24, 31, 38])        # Hardened Membrane is a basic evolution: 8 x 1.25^(rank-1), rounded half up (novel: about 1.25)
        self.assertEqual(1000 - st["player"]["biomass"], sum(paid))

    def test_soft_cap_later_ranks_add_less(self):
        self.assertEqual([game.rank_weight(r) for r in (1, 3, 4, 10, 11, 20, 21, 30)], [1, 3, 3.5, 6.5, 6.75, 9.0, 9.1, 10.0])
        st = player_with(10 ** 9)
        gains = []
        for rank in range(1, 13):
            before = st["player"]["max_hp"]
            r = game.t_evolve(st, "mass_expansion")                 # +6 max HP per full rank
            gains.append(st["player"]["max_hp"] - before)
            self.assertEqual(r["this_rank_adds"], {"max_hp": gains[-1] - (10 if rank == 11 else 0)})   # rank 11 also gives its trait
        self.assertEqual(gains[:3], [6, 6, 6])                      # ranks 1-3 in full
        self.assertEqual(gains[3:6], [3, 3, 3])                     # ranks 4-10 half
        self.assertEqual(st["player"]["max_hp"], 10 + game.effect_total({"max_hp": 6}, 12)["max_hp"] + 10)   # start + 12 soft-capped ranks + the rank-11 trait

    def test_totals_never_drift_from_the_weights(self):
        st = player_with(10 ** 9)
        for rank in range(1, 31):
            game.t_evolve(st, "acid_spit")                          # damage +0.5 per full rank
            expect = game.effect_total({"damage_bonus": 0.5}, rank)["damage_bonus"]
            traits = (1 if rank >= 11 else 0) + (2 if rank >= 21 else 0)      # Corrosive Film, Dissolving Strike
            self.assertEqual(st["player"]["damage_bonus"], expect + traits, rank)

    def test_growth_sits_in_the_novels_range_and_default_is_1_5(self):
        w = player_with(1)["world"]["evolutions"]
        self.assertEqual(game.PRICE_GROWTH, 1.5)                                               # Karl's default
        for k, v in w.items():
            self.assertTrue(1.25 <= v.get("growth", game.PRICE_GROWTH) <= 1.5 or v.get("linear"), k)
        self.assertEqual([w[k].get("growth") for k in ("efficient_digestion", "magic_core", "weaver_mother")], [1.25, 1.4, 1.5])

    def test_linear_price_for_a_weak_source(self):
        w = player_with(1)["world"]["evolutions"]["sharpened_instinct"]
        self.assertEqual([game.rank_cost(w, r) for r in (1, 2, 3, 6)], [14, 34, 54, 114])

    def test_rank_21_traits_are_marked_as_our_design(self):
        w = player_with(1)["world"]["evolutions"]
        for k, v in w.items():
            self.assertTrue(v["qualitative"]["21"].get("ours"), k)
            self.assertFalse(v["qualitative"]["11"].get("ours"), k)

    def test_natural_armor_is_capped(self):
        st = player_with(1)
        st["player"]["natural_armor"] = 50
        self.assertEqual(game.R.ac(st["player"]), 10 + 1 + game.R.NATURAL_ARMOR_CAP)

    def test_weaver_mother_is_dearer_like_the_book(self):
        w = player_with(1)["world"]["evolutions"]
        self.assertEqual([game.rank_cost(w["weaver_mother"], r) for r in (1, 2)], [24, 36])      # 1.5x (ch 118)
        self.assertEqual(game.rank_cost(w["armored_core"], 2), 24)                               # 16 x 1.5 (a rare fusion)

    def test_own_growth_in_the_world_file(self):
        self.assertEqual([game.rank_cost({"cost": 10, "growth": 2}, r) for r in (1, 2, 3, 4)], [10, 20, 40, 80])

    def test_gain_stacks(self):
        st = player_with(100)
        ac0 = game.R.ac(st["player"])
        for _ in range(3):
            game.t_evolve(st, "hardened_membrane")
        self.assertEqual(game.R.ac(st["player"]), ac0 + 3)         # +1 AC each rank (ranks 1-3 count in full)
        self.assertEqual(st["player"]["max_hp"], 10 + 12)          # +4 max HP each rank

    def test_no_upper_limit(self):
        st = player_with(10 ** 7)
        for _ in range(15):
            self.assertNotIn("error", game.t_evolve(st, "acid_spit"))
        self.assertEqual(st["player"]["evolutions"].count("acid_spit"), 15)
        self.assertEqual(game.t_evolve(st, "list")["available"]["acid_spit"].split()[0],
                         str(game.rank_cost(st["world"]["evolutions"]["acid_spit"], 16)))

    def test_too_poor_for_next_rank(self):
        st = player_with(10)                                       # rank 1 costs 5, rank 2 costs 6
        game.t_evolve(st, "efficient_digestion")
        r = game.t_evolve(st, "efficient_digestion")
        self.assertIn("error", r)
        self.assertEqual(st["player"]["biomass"], 5)               # nothing was taken

    def test_list_shows_next_rank_price(self):
        st = player_with(100)
        game.t_evolve(st, "dense_core")
        menu = game.t_evolve(st, "list")["available"]
        self.assertIn("17 Bio-Mass for rank 2", menu["dense_core"])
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
        self.assertEqual(r["next_rank_costs"], 10)                      # 5 x 1.25^3 = 9.8 (Efficient Digestion is a basic evolution)
        r = game.t_evolve(player_with(100), "hardened_membrane")
        self.assertEqual(r["all_ranks_together"], {"natural_armor": 1, "max_hp": 4})
        self.assertEqual(r["next_rank_costs"], 10)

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
        self.assertEqual(game.R.ac(p), ac + 0 + 2)                # rank 11 itself adds nothing more here (7 -> 6.75 rounds to 7), the trait adds +2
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
