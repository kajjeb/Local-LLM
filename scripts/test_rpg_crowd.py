#!/usr/bin/env python3
"""More creatures on the map, and all of them back after a rest. No model."""
import unittest
from unittest import mock

import rpg_frontier as frontier
import rpg_game as game


def kill(st, place, key):
    st["enemies"][place][key].update(hp=0, absorbed=True)


class TestCrowd(unittest.TestCase):
    def test_ordinary_creatures_have_company_and_the_great_ones_do_not(self):
        w = game.new_game()["world"]["locations"]
        ids = lambda place: [e["id"] for e in w[place]["enemies"]]
        self.assertEqual(ids("mossy_path"), ["ant", "ant_1x", "ant_2x"])
        self.assertEqual(ids("web_heart"), ["sovereign"])
        self.assertEqual(len(ids("beetle_floor_1")), 5)             # a pack stays the size written
        self.assertEqual(len(ids("eagle_camp")), 3)                 # players too
        self.assertEqual(w["mossy_path"]["enemies"][1]["kind"], "ant")   # quests count any of them

    def test_an_old_save_gets_them_once(self):
        st = game.new_game()
        for _ in range(2):
            game.add_new_world(st)
        self.assertEqual(len(st["world"]["locations"]["mossy_path"]["enemies"]), 3)
        self.assertIn("ant_2x", st["enemies"]["mossy_path"])

    def test_a_rest_brings_them_back_but_not_a_boss(self):
        st = game.new_game()
        kill(st, "mossy_path", "ant")
        kill(st, "web_heart", "sovereign")
        self.assertTrue(game.t_rest(st)["rested"])                  # the Spawn Pool is safe
        self.assertFalse(st["enemies"]["mossy_path"]["ant"]["absorbed"])
        self.assertTrue(st["enemies"]["web_heart"]["sovereign"]["absorbed"])

    def test_frontier_zones_too(self):
        st = game.new_game()
        zone = frontier.add_zone(st)
        frontier.apply(st)                                          # as after a load
        self.assertEqual(len(st["world"]["locations"]["z1_deeps"]["enemies"]), 4)   # three of a kind, one elite
        self.assertEqual(len(st["world"]["locations"]["z1_wilds"]["enemies"]), 3)   # the pack as written


if __name__ == "__main__":
    unittest.main()
