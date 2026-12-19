"""
test_rpg_inventory.py: loot, carrying and using items (3.5 carrying rules). No model.

    py scripts\\test_rpg_inventory.py        (python3 scripts/test_rpg_inventory.py on Ubuntu)
"""

import json, unittest
from unittest import mock
import rpg_game as game
import rpg_rules as R
import rpg_checker as C


def at(place):
    st = game.new_game()
    st["player"]["location"] = place
    return st


class TestInventory(unittest.TestCase):
    def test_look_lists_items_on_the_ground(self):
        self.assertEqual(game.t_look(at("fox_clearing"))["items_here"], ["Healing Moss"])
        self.assertEqual(game.t_look(at("wolf_hollow"))["items_here"], [])

    def test_pickup_moves_item_from_ground_to_bag(self):
        st = at("fox_clearing")
        r = game.t_pickup(st, "moss")
        self.assertEqual(r["picked_up"], "Healing Moss")
        self.assertEqual(st["player"]["inventory"], {"healing_moss": 1})
        self.assertEqual(st["ground"]["fox_clearing"], [])
        self.assertIn("error", game.t_pickup(st, "moss"))             # gone

    def test_cannot_pick_up_what_is_not_here(self):
        st = at("mossy_path")
        r = game.t_pickup(st, "wolf pelt")
        self.assertIn("error", r)
        self.assertEqual(st["player"]["inventory"], {})

    def test_killing_drops_loot_on_the_ground(self):
        st = at("mossy_path")
        with mock.patch("rpg_game.random.randint", side_effect=[20, 6, 20, 10, 10, 10]):
            r = game.t_attack(st, "ant")
        self.assertIn("defeated", r["enemy"])
        self.assertEqual(r["loot_dropped"], ["Ant Mandible"])
        self.assertIn("ant_mandible", st["ground"]["mossy_path"])
        game.t_pickup(st, "mandible")
        self.assertEqual(st["player"]["inventory"], {"ant_mandible": 1})

    def test_use_healing_moss(self):
        st = at("fox_clearing")
        game.t_pickup(st, "moss")
        st["player"]["hp"] = 3
        with mock.patch("rpg_game.random.randint", return_value=4):     # 1d6+1 = 5
            r = game.t_use_item(st, "healing moss")
        self.assertEqual(r["healed"], 5)
        self.assertEqual(st["player"]["hp"], 8)
        self.assertEqual(st["player"]["inventory"], {})
        self.assertIn("error", game.t_use_item(st, "moss"))

    def test_healing_stops_at_max_hp(self):
        st = at("fox_clearing")
        game.t_pickup(st, "moss")
        with mock.patch("rpg_game.random.randint", return_value=6):
            r = game.t_use_item(st, "moss")
        self.assertEqual(r["healed"], 0)
        self.assertEqual(st["player"]["hp"], st["player"]["max_hp"])

    def test_trophy_cannot_be_used(self):
        st = at("fox_clearing")
        st["player"]["inventory"] = {"wolf_pelt": 1}
        self.assertIn("error", game.t_use_item(st, "pelt"))
        self.assertEqual(st["player"]["inventory"], {"wolf_pelt": 1})

    def test_drop_puts_it_on_the_ground_here(self):
        st = at("fox_clearing")
        st["player"]["inventory"] = {"wolf_pelt": 1}
        game.t_drop(st, "pelt")
        self.assertEqual(st["player"]["inventory"], {})
        self.assertIn("wolf_pelt", st["ground"]["fox_clearing"])

    def test_load_limits_from_strength(self):
        self.assertEqual(R.carry_limits(12), (43, 86, 130))             # the SRD table for Str 12

    def test_heavy_load_penalty_on_skills_and_refusal(self):
        st = at("fox_clearing")
        p = st["player"]
        base = R.skill_total(p, "Climb")
        p["inventory"] = {"bear_claw": 20}                              # 60 lb: medium load for Str 12
        game.refresh_load(st)
        self.assertEqual(R.skill_total(p, "Climb"), base - 3)
        p["inventory"] = {"bear_claw": 43}                              # 129 lb of the 130 lb maximum
        st["ground"]["fox_clearing"] = ["bear_claw"]
        r = game.t_pickup(st, "claw")                                   # +3 lb would be 132
        self.assertIn("too heavy", r["error"])
        self.assertEqual(p["inventory"], {"bear_claw": 43})

    def test_status_shows_what_you_carry(self):
        st = at("fox_clearing")
        game.t_pickup(st, "moss")
        s = game.status(st)
        self.assertEqual(s["carrying"], {"Healing Moss": 1})
        self.assertIn("light", s["load"])

    def test_old_save_gets_an_inventory(self):
        st = game.new_game()
        del st["world"]["items"], st["ground"], st["player"]["inventory"]
        import pathlib, tempfile
        with tempfile.TemporaryDirectory() as d:
            save = pathlib.Path(d) / "save.json"
            save.write_text(json.dumps(st), encoding="utf-8")
            with mock.patch.object(game, "SAVE_FILE", save):
                loaded = game.load_game(False)
        self.assertEqual(loaded["player"]["inventory"], {})
        self.assertIn("healing_moss", loaded["world"]["items"])

    def test_checker_accepts_healed_number(self):
        st = at("fox_clearing")
        r = {"used": "Healing Moss", "healed": 5, "you": {"hp": 8}}
        st["player"]["hp"] = 8
        self.assertEqual(C.find_problems("The moss heals 5 HP; you are at 8 HP.", st["player"], [r]), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
