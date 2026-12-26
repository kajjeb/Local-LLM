"""
test_rpg_stones.py: absorbing Mana Stones. No model.

    py scripts\\test_rpg_stones.py        (python3 scripts/test_rpg_stones.py on Ubuntu)
"""

import unittest
import rpg_game as game


def carrying(*stones):
    st = game.new_game()
    for s in stones:
        st["player"]["inventory"][s] = st["player"]["inventory"].get(s, 0) + 1
    return st


def absorb(st, target):
    return game.run_tool(st, "absorb", {"target": target})[1]


class TestStones(unittest.TestCase):
    def test_absorb_takes_a_carried_stone(self):
        st = carrying("mana_stone")
        r = absorb(st, "mana stone")
        self.assertEqual(r["biomass_gained"], 12)
        self.assertIn("magic_core", st["player"]["evolutions"])
        self.assertNotIn("mana_stone", st["player"]["inventory"])
        self.assertIn("Magic Core", game.dice_report([("absorb", {"target": "mana stone"}, r)]))

    def test_each_monster_stone_gives_its_evolution(self):
        for item, use in game.new_game()["world"]["items"].items():
            if game.is_stone(item):
                st = carrying(item)
                absorb(st, item)
                if "evolution" in use["use"]:              # a "strengthens" stone waits: test_rpg_sacred_light
                    self.assertIn(use["use"]["evolution"], st["player"]["evolutions"], item)

    def test_later_stones_add_two_free_ranks_then_stop(self):
        st = carrying(*["mana_stone"] * 4)
        results = [absorb(st, "mana stone") for _ in range(4)]
        self.assertEqual(st["player"]["evolutions"].count("magic_core"), 3)
        self.assertIn("free_ranks", results[2])
        self.assertIn("stone_note", results[3])
        self.assertEqual(results[3]["biomass_gained"], 12)

    def test_a_stone_on_the_ground_must_be_picked_up(self):
        st = game.new_game()
        st["ground"][st["player"]["location"]].append("mana_stone")
        self.assertIn("pick up", absorb(st, "mana stone")["error"])

    def test_a_quest_item_is_not_eaten_by_accident(self):
        st = carrying("goblin_mana_stone")
        st["quests"]["aeliana_stone"] = {"status": "active", "progress": {}}
        self.assertIn("error", absorb(st, "goblin mana stone"))
        self.assertIn("goblin_mana_stone", st["player"]["inventory"])

    def test_creatures_are_still_refused_the_same_way(self):
        self.assertEqual(absorb(game.new_game(), "dragon")["error"], "no 'dragon' here")

    def test_the_plain_order_forces_the_tool(self):
        self.assertEqual(game.action_needed("I absorb the mana stone."), "absorb")


if __name__ == "__main__":
    unittest.main()
