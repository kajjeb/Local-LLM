"""Creatures answer a hero who has outgrown them (no model needed): py scripts/test_rpg_toughen.py"""

import unittest
import rpg_game as game

PLACE, BEETLE = "beetle_floor_1", "glass_beetle_1"


def hero(level, strong=False):
    state = game.new_game()
    p = state["player"]
    p.update(location=PLACE, level=level)
    if strong:
        p.update(hp=200, max_hp=200, natural_armor=10, damage_bonus=25, abilities=dict(p["abilities"], STR=28))
    return state


def beetle(state):
    game.toughen(state, PLACE)
    e = next(x for x in state["world"]["locations"][PLACE]["enemies"] if x["id"] == BEETLE)
    return e, state["enemies"][PLACE][BEETLE]


class Toughen(unittest.TestCase):
    def test_an_ordinary_hero_meets_the_world_as_written(self):
        e, live = beetle(hero(7))
        self.assertEqual((e["hp"], e["attack"], e["damage"], live["hp"]), (38, 8, "1d8+4", 38))

    def test_a_strong_hero_meets_a_tougher_creature_once(self):
        s = hero(11, strong=True)
        first = dict(beetle(s)[0])
        e, live = beetle(s)                                   # safe to repeat
        self.assertEqual(e, first)
        self.assertGreater(e["hp"], 38)
        self.assertGreater(e["attack"], 8)
        self.assertGreater(int(e["damage"].split("+")[1]), 4)
        self.assertEqual(live["hp"], e["hp"])

    def test_a_wound_stays(self):
        s = hero(11, strong=True)
        _, live = beetle(s)
        live["hp"] = 5
        self.assertEqual(beetle(s)[1]["hp"], 5)

    def test_far_below_you_and_early_creatures_stay_easy(self):
        self.assertEqual(beetle(hero(13, strong=True))[0]["hp"], 38)      # 6 levels under you
        s = hero(5, strong=True)
        game.toughen(s, "bear_ridge")
        self.assertEqual(s["world"]["locations"]["bear_ridge"]["enemies"][0]["hp"], 30)


if __name__ == "__main__":
    unittest.main()
