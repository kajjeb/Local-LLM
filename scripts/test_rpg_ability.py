"""
test_rpg_ability.py: +1 ability point every 4th level (3.5 rules). No model.

    py scripts\\test_rpg_ability.py        (python3 scripts/test_rpg_ability.py on Ubuntu)
"""

import unittest
import rpg_game as game
import rpg_rules as R


def at_level(level):
    st = game.new_game()
    p = st["player"]
    p["xp"] = R.xp_for_level(level)
    game.level_up(st)
    return st


class TestAbilityPoints(unittest.TestCase):
    def test_points_only_at_4_8_12(self):
        self.assertEqual(at_level(3)["player"].get("ability_points", 0), 0)
        self.assertEqual(at_level(4)["player"]["ability_points"], 1)
        self.assertEqual(at_level(5)["player"]["ability_points"], 1)
        self.assertEqual(at_level(8)["player"]["ability_points"], 2)

    def test_level_up_result_mentions_it(self):
        st = game.new_game()
        st["player"]["xp"] = R.xp_for_level(4)
        self.assertIn("new_ability_point", game.level_up(st))

    def test_raise_spends_the_point(self):
        p = at_level(4)["player"]
        before = p["abilities"]["STR"]
        r = R.raise_ability(p, "str")
        self.assertEqual(p["abilities"]["STR"], before + 1)
        self.assertEqual(p["ability_points"], 0)
        self.assertEqual(r["raised"], "STR")
        self.assertIn("error", R.raise_ability(p, "STR"))            # none left

    def test_no_point_before_level_4(self):
        p = at_level(2)["player"]
        self.assertIn("error", R.raise_ability(p, "STR"))
        self.assertEqual(p["abilities"]["STR"], 12)

    def test_bad_name(self):
        p = at_level(4)["player"]
        self.assertIn("error", R.raise_ability(p, "luck"))
        self.assertEqual(p["ability_points"], 1)

    def test_con_raise_gives_hp_for_each_level(self):                # Con 14 (+2) -> 15 is still +2; 15 -> 16 is +3
        p = at_level(4)["player"]
        p["abilities"]["CON"] = 15
        hp, mx = p["hp"], p["max_hp"]
        r = R.raise_ability(p, "CON")
        self.assertEqual(r["extra_max_hp"], 4)                        # +1 mod x level 4
        self.assertEqual((p["max_hp"], p["hp"]), (mx + 4, hp + 4))
        p["ability_points"] = 1
        r = R.raise_ability(p, "CON")                                 # 16 -> 17: mod stays +3
        self.assertEqual(r["extra_max_hp"], 0)

    def test_summary_shows_points(self):
        p = at_level(4)["player"]
        self.assertEqual(R.summary(p)["ability_points_unspent"], 1)

    def test_old_save_without_the_key(self):
        p = game.new_game()["player"]
        p.pop("ability_points", None)
        self.assertEqual(R.summary(p)["ability_points_unspent"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
