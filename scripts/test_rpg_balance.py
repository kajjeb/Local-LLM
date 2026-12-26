"""
test_rpg_balance.py: tests for the weaker Acid Spit and the beetle swarms. No model.

    py scripts\\test_rpg_balance.py        (python3 scripts/test_rpg_balance.py on Ubuntu)
"""

import json
import pathlib
import tempfile
import unittest
from unittest import mock
import rpg_game as game

OLD = {"cost": 10, "growth": 1.4, "effect": {"damage_bonus": 2}, "text": "Slam damage +2 (acid).",
       "qualitative": {"11": {"name": "Corrosive Film", "text": "old", "effect": {"damage_bonus": 3}}}}


def load(state):
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "save.json"
        f.write_text(json.dumps(state), encoding="utf-8")
        with mock.patch.object(game, "SAVE_FILE", f):
            return game.load_game(False)


class TestAcidSpit(unittest.TestCase):
    def old_save(self, ranks):
        st = game.new_game()
        st["world"]["evolutions"]["acid_spit"] = json.loads(json.dumps(OLD))
        st["player"]["biomass"] = 10 ** 6
        for _ in range(ranks):
            game.t_evolve(st, "acid_spit")
        return st

    def test_old_save_goes_back_to_rank_1_with_a_refund(self):
        st = self.old_save(11)
        p = load(st)["player"]
        self.assertEqual(p["evolutions"].count("acid_spit"), 1)
        self.assertEqual(p["damage_bonus"], 1)                       # 17 before
        self.assertNotIn("Corrosive Film", [t["name"] for t in p["traits"]])
        self.assertEqual(p["biomass"], st["player"]["biomass"] + sum(game.rank_cost(OLD, r) for r in range(2, 12)))

    def test_loading_twice_refunds_once(self):
        once = load(self.old_save(11))
        self.assertEqual(load(once)["player"], once["player"])

    def test_fusion_does_not_bring_the_ranks_back(self):
        st = self.old_save(11)
        st["player"]["evolutions"].append("corrosive_digestion")     # fused from Acid Spit
        once = load(st)
        self.assertEqual(once["player"]["evolutions"].count("acid_spit"), 1)
        self.assertEqual(load(once)["player"], once["player"])

    def test_save_without_acid_spit_only_gets_the_new_numbers(self):
        st = self.old_save(0)
        got = load(st)
        self.assertEqual(got["player"]["biomass"], 10 ** 6)
        self.assertEqual(got["world"]["evolutions"]["acid_spit"]["effect"], {"damage_bonus": 0.5})


class TestSwarms(unittest.TestCase):
    def test_every_other_beetle_on_the_floor_bites(self):
        for place, target, size in (("beetle_floor_1", "glass_beetle_1", 5), ("beetle_floor_2", "elite_glass_beetle", 4)):
            st = game.new_game()
            st["player"].update(location=place, hp=10 ** 6, max_hp=10 ** 6)
            r = game.t_attack(st, target)
            self.assertEqual(len(r["pack_attacks"]), size - 1, place)


if __name__ == "__main__":
    unittest.main()
