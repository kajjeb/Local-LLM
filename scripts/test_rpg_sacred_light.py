"""
test_rpg_sacred_light.py: Holy Light + Natural Energy Core = Sacred Light Core (ch 171-173). No model.

    py scripts\\test_rpg_sacred_light.py        (python3 scripts/test_rpg_sacred_light.py on Ubuntu)
"""

import unittest
from unittest import mock
import rpg_game as game


def at(place="yrneha_tower", level=10):
    st = game.new_game()
    st["player"]["location"] = place
    st["player"]["level"] = level
    return st


def carry(st, item):
    st["player"]["inventory"][item] = 1


class TestSacredLight(unittest.TestCase):
    def test_yrneha_gives_the_stone(self):
        st = at()
        st["quests"]["yrneha_lesson"] = {"status": "done", "progress": {}}
        game.t_quest(st, "accept", "guardian_light")
        game.t_quest(st, "turn_in", "guardian_light")
        self.assertEqual(st["player"]["inventory"]["light_guardian_mana_stone"], 1)

    def test_the_two_fuse_in_either_order(self):
        for order in (("basic_life_seed", "light_guardian_mana_stone"), ("light_guardian_mana_stone", "basic_life_seed")):
            st = at()
            for i in order:
                carry(st, i)
                out = game.t_use_item(st, i.replace("_", " "))
            self.assertIn("Sacred Light Core", out["new_evolution"])
            for k in ("natural_energy_core", "holy_light", "sacred_light_core"):    # parents stay
                self.assertEqual(st["player"]["evolutions"].count(k), 1)

    def test_holy_light_alone_does_not_fuse(self):
        st = at()
        carry(st, "light_guardian_mana_stone")
        game.t_use_item(st, "light guardian mana stone")
        self.assertNotIn("sacred_light_core", st["player"]["evolutions"])

    def test_the_sovereign_stone_waits_for_the_core(self):
        st = at()
        carry(st, "sovereign_mana_stone")
        self.assertIn("error", game.t_use_item(st, "sovereign mana stone"))
        self.assertEqual(st["player"]["inventory"]["sovereign_mana_stone"], 1)
        game.give_evolution(st, "sacred_light_core", {})
        game.t_use_item(st, "sovereign mana stone")
        self.assertEqual(st["player"]["evolutions"].count("sacred_light_core"), 2)

    def test_the_sovereign_itself_gives_no_core(self):
        st = at("web_heart", 13)
        st["enemies"]["web_heart"]["sovereign"]["hp"] = 0
        game.t_absorb(st, "sovereign")
        self.assertNotIn("sacred_light_core", st["player"]["evolutions"])

    def test_rick_turns_the_harmonizer_natural(self):
        st = at("eagle_camp", 11)
        game.give_evolution(st, "harmonizer", {})
        st["enemies"]["eagle_camp"]["rick"]["hp"] = 0
        out = game.t_absorb(st, "rick")
        self.assertIn("Natural Harmonizer", out["new_evolution"])

    def test_an_older_save_gets_the_quest_and_keeps_its_core(self):
        st = game.new_game()
        w = st["world"]
        del w["evolutions"]["holy_light"], w["quests"]["guardian_light"], w["items"]["light_guardian_mana_stone"]
        w["evolutions"]["sacred_light_core"]["from_prey"] = "Absorb the Web Sovereign"
        st["player"]["evolutions"].append("sacred_light_core")
        with mock.patch.object(game, "SAVE_FILE") as f:
            f.exists.return_value = True
            f.read_text.return_value = game.json.dumps(st)
            new = game.load_game(False)
        self.assertIn("holy_light", new["world"]["evolutions"])
        self.assertIn("guardian_light", new["world"]["quests"])
        self.assertIn("fuse", new["world"]["evolutions"]["sacred_light_core"]["from_prey"])
        self.assertEqual(new["player"]["evolutions"].count("sacred_light_core"), 1)


if __name__ == "__main__":
    unittest.main()
