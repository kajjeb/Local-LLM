"""
test_rpg_crit.py: tests for critical hit confirmation (3.5 rules). No model.

    py scripts\\test_rpg_crit.py        (python3 scripts/test_rpg_crit.py on Ubuntu)

A natural 20 is only a THREAT. A second d20 roll (same bonus) must beat the target's AC
to make it a critical hit with double damage. The tests fix the dice with a fake
random.randint, so every roll is known.
"""

import unittest
from unittest import mock
import rpg_game as game
import rpg_checker as C


def fight(dice, enemy="ant"):
    """Attack with the given d20/damage rolls in order (the fake dice run out = test bug)."""
    st = game.new_game()
    st["player"]["location"] = "mossy_path"
    st["player"]["hp"] = st["player"]["max_hp"]
    with mock.patch("rpg_game.random.randint", side_effect=list(dice)):
        return st, game.t_attack(st, enemy)


class TestCrit(unittest.TestCase):
    def test_confirmed_crit_doubles_damage(self):
        # attack d20=20, damage die 3, confirm d20=15 (beats AC), then enemy rolls
        st, r = fight([20, 3, 15, 10, 10])
        self.assertIn("CRITICAL", r["crit_check"])
        self.assertIn("critical hit", str(r["you_hit_for"]))
        dmg = int(str(r["you_hit_for"]).split()[0])
        self.assertEqual(dmg % 2, 0)

    def test_unconfirmed_threat_is_a_normal_hit(self):
        st, r = fight([20, 3, 1, 10, 10])                       # confirm roll natural 1: fails
        self.assertIn("not confirmed", r["crit_check"])
        self.assertIn("normal damage", str(r["you_hit_for"]))
        base = game.R.damage_bonus(st["player"]) + 3
        self.assertEqual(int(str(r["you_hit_for"]).split()[0]), max(1, base))

    def test_no_confirm_roll_without_a_20(self):
        st, r = fight([14, 3, 10, 10])
        self.assertNotIn("crit_check", r)

    def test_report_shows_the_confirm_roll(self):
        st, r = fight([20, 3, 15, 10, 10])
        text = game.dice_report([("attack", {"target": "ant"}, r)])
        self.assertIn("Crit:", text)
        self.assertIn("confirm d20=15", text)

    def test_checker_accepts_the_confirm_roll_number(self):
        st, r = fight([20, 3, 15, 10, 10])
        self.assertEqual(C.find_problems("You rolled a 15 to confirm and crush the ant.", st["player"], [r]), [])


    def test_enemy_crit_doubles_its_damage(self):
        st, r = fight([2, 20, 3, 15])            # you miss; enemy natural 20, damage die 3, confirm 15
        self.assertIn("CRITICAL", r["enemy_crit_check"])
        self.assertEqual(r["enemy_hit_you_for"], 6)
        st, r = fight([2, 20, 3, 1])             # confirm natural 1: normal damage
        self.assertEqual(r["enemy_hit_you_for"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
