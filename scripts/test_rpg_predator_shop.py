"""Predator title, prey rarity, core upgrade, Memory Resonance, coins and shops. No model needed."""
import sys, unittest
from unittest import mock
sys.path.insert(0, ".")
import rpg_game as game


def at(place, level=9):
    st = game.new_game()
    st["player"].update(location=place, level=level, xp=0)
    return st


def down(st, place, eid):
    st["enemies"][place][eid]["hp"] = 0


class TestPredator(unittest.TestCase):
    def test_players_give_no_xp_but_coins(self):
        st = at("eagle_camp")
        st["enemies"]["eagle_camp"]["silas"]["hp"] = 1
        with mock.patch("random.randint", return_value=20):
            r = game.t_attack(st, "silas")
        self.assertEqual(r["xp_gained"], 0)
        self.assertIn("no EXP", r["xp_note"])
        self.assertEqual(st["player"]["coins"], 40)
        self.assertIn("copper", r["coins_found"])

    def test_first_hunted_player_gives_the_title(self):
        st = at("eagle_camp")
        down(st, "eagle_camp", "silas")
        r = game.t_absorb(st, "silas")
        self.assertIn("Predator", r["new_title"])
        self.assertEqual(st["player"]["free_rank_chance"], 20)
        down(st, "eagle_camp", "rick"); st["enemies"]["eagle_camp"]["rick"]["absorbed"] = False
        self.assertNotIn("new_title", game.t_absorb(st, "rick"))

    def test_predator_extraction_is_sure_and_scales_with_rarity(self):
        st = at("eagle_camp")
        st["player"]["evolutions"] += ["sharpened_instinct"]
        down(st, "eagle_camp", "gideon")                      # rare: 2 sure ranks of each held gift
        with mock.patch("random.random", return_value=0.99):
            r = game.t_absorb(st, "gideon")
        self.assertEqual(st["player"]["evolutions"].count("sharpened_instinct"), 3)
        self.assertEqual(len(r["free_ranks"]), 2)

    def test_gideon_transmutes_the_magic_core(self):
        st = at("eagle_camp")
        st["player"]["evolutions"].append("magic_core")
        down(st, "eagle_camp", "gideon")
        r = game.t_absorb(st, "gideon")
        self.assertIn("superior_magic_core", st["player"]["evolutions"])
        self.assertIn("Superior Magic Core", r["core_upgrade"])

    def test_no_core_no_upgrade(self):
        st = at("eagle_camp")
        down(st, "eagle_camp", "gideon")
        r = game.t_absorb(st, "gideon")
        self.assertNotIn("superior_magic_core", st["player"]["evolutions"])
        self.assertNotIn("core_upgrade", r)

    def test_camp_is_locked_below_level_7(self):
        st = at("mythlorien_depths", level=3)
        self.assertIn("error", game.t_move(st, "eagle_camp"))


class TestRarityAndMemory(unittest.TestCase):
    def test_rarer_prey_raises_the_free_rank_chance(self):
        st = at("mythlorien_depths", level=6)
        st["player"]["evolutions"].append("sharpened_instinct")
        down(st, "mythlorien_depths", "ocelot")               # rare: 10% + 10% = 20%
        with mock.patch("random.random", return_value=0.15):
            game.t_absorb(st, "ambush ocelot")
        self.assertEqual(st["player"]["evolutions"].count("sharpened_instinct"), 2)

    def test_memory_resonance_from_kroak_and_xp_on_absorb(self):
        st = at("kroak_village", level=3)
        down(st, "kroak_village", "kroak_warrior_1")
        game.t_absorb(st, "kroak warrior")
        self.assertIn("memory_resonance", st["player"]["evolutions"])
        self.assertEqual(st["player"]["absorb_xp_pct"], 10)
        down(st, "kroak_village", "kroak_warrior_2")
        r = game.t_absorb(st, "kroak_warrior_2")
        self.assertGreater(r["memory_xp"], 0)

    def test_slugs_give_hydrophobic_coating(self):
        st = at("swamp_edge", level=3)
        down(st, "swamp_edge", "swamp_slug_1")
        game.t_absorb(st, "swamp_slug_1")
        self.assertIn("hydrophobic_coating", st["player"]["evolutions"])
        self.assertIn("poison_production", st["player"]["evolutions"])


class TestShop(unittest.TestCase):
    def test_no_shop_outside_the_bazaar(self):
        self.assertIn("error", game.t_shop(at("mossy_path"), "list"))

    def test_sell_and_buy(self):
        st = at("great_bazaar")
        st["player"]["inventory"] = {"rabbit_foot": 3}
        r = game.t_shop(st, "sell", "rabbit foot", "2")
        self.assertEqual((r["count"], st["player"]["coins"]), (2, 100))
        self.assertEqual(st["player"]["inventory"]["rabbit_foot"], 1)
        game.t_shop(st, "sell", "rabbit foot", "all")
        self.assertNotIn("rabbit_foot", st["player"]["inventory"])
        b = game.t_shop(st, "buy", "alchemist tonic", "1")
        self.assertEqual((b["count"], st["player"]["coins"]), (1, 30))
        self.assertEqual(st["player"]["inventory"]["alchemist_tonic"], 1)

    def test_not_enough_coins(self):
        st = at("great_bazaar")
        st["player"]["coins"] = 10
        self.assertIn("costs", game.t_shop(st, "buy", "mana stone")["error"])
        self.assertEqual(st["player"]["coins"], 10)

    def test_cannot_sell_what_you_do_not_have_or_cannot_price(self):
        st = at("great_bazaar")
        self.assertIn("error", game.t_shop(st, "sell", "rabbit foot"))
        st["player"]["inventory"] = {"thalendor_pass": 1}
        self.assertIn("error", game.t_shop(st, "sell", "thalendor pass"))

    def test_manual_line_and_coin_quest_reward(self):
        st = at("great_bazaar")
        st["player"]["inventory"] = {"serpent_gland": 2}
        r = game.manual_call(st, "shop sell serpent gland 2")
        self.assertEqual(r["received"], "2 silver (200 copper)")
        st["player"]["location"] = "great_bazaar"
        self.assertIn("The Eagle Cloaks", str(game.t_quest(st, "list")))
        self.assertNotIn("error", game.t_quest(st, "accept", "eagle_cloaks"))
        game.quests.record(st, "kill", "gideon")
        game.quests.record(st, "absorb", "gideon")
        done = game.t_quest(st, "turn_in", "eagle_cloaks")
        self.assertEqual(done["coins_gained"], "400 copper")
        self.assertEqual(st["player"]["coins"], 600)

    def test_every_sold_and_dropped_item_exists_with_a_price(self):
        w = game.new_game()["world"]
        for loc in w["locations"].values():
            for i in loc.get("shop", {}).get("sells", {}):
                self.assertIn(i, w["items"])
            for e in loc["enemies"]:
                for i in e.get("loot", []):
                    self.assertIn(i, w["items"])


if __name__ == "__main__":
    unittest.main()
