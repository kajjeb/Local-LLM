"""
test_rpg_checker.py: small tests for the story checker. No model, no LM Studio.

    py scripts\\test_rpg_checker.py        (python3 scripts/test_rpg_checker.py on Ubuntu)

Each test is a made-up story plus what the tools did this turn. "OK" means
every check gave the expected answer.
"""

import unittest
import rpg_checker as C
import rpg_game as game


def halon(**changes):
    p = game.new_game()["player"]          # level 1: HP 10/10, AC 12, Bio-Mass 0, XP 0
    p.update(changes)
    return p


ATTACK = {"your_attack": "d20=17 +1 = 18 vs AC 12", "you_hit_for": 5,
          "enemy": "Giant Ant is defeated", "xp_gained": 100,
          "you": {"hp": 10, "biomass": 0}}
ABSORB = {"absorbed": "Giant Ant", "biomass_gained": 2, "you": {"biomass": 2}}


class TestChecker(unittest.TestCase):
    def ok(self, story, player, results=()):
        self.assertEqual(C.find_problems(story, player, list(results)), [])

    def bad(self, story, player, results=()):
        self.assertNotEqual(C.find_problems(story, player, list(results)), [])

    def test_no_numbers_is_fine(self):
        self.ok("You wobble through the moss, hungry and curious.", halon())

    def test_true_stats(self):
        self.ok("You feel whole again: HP 10/10, Bio-Mass 0, still level 1, AC 12.", halon())

    def test_wrong_hp(self):
        self.bad("Bruised, you are down to 7 HP.", halon())

    def test_lie_after_refused_absorb(self):           # the bug the fake model showed in step 1
        self.bad("You swallow the ant. HP 12/12, Bio-Mass 2.", halon())

    def test_gain_from_this_turn_is_fine(self):
        self.ok("The ant melts into you: you gain 2 Bio-Mass, now Bio-Mass 2.",
                halon(biomass=2), [ABSORB])

    def test_damage_and_roll_from_tools(self):
        self.ok("You rolled a 17 and slammed the ant for 5 damage, earning 100 XP.",
                halon(xp=100), [ATTACK])

    def test_invented_damage(self):
        self.bad("You slam the ant for 9 damage.", halon(xp=100), [ATTACK])

    def test_invented_roll(self):
        self.bad("You rolled a 20!", halon(xp=100), [ATTACK])

    def test_stale_hp_from_you_block_not_accepted(self):
        hurt = {"enemy_hit_you_for": 3, "you": {"hp": 10}}
        self.bad("Ouch, but you still have 10 HP.", halon(hp=7), [hurt])
        self.ok("The ant bites for 3 damage; you are at 7 HP.", halon(hp=7), [hurt])

    def test_number_of_another_kind_doesnt_excuse(self):    # the 12 of "vs AC 12" isn't HP
        self.bad("You slam the ant! HP 12/12.", halon(hp=9), [ATTACK])

    def test_max_hp_and_enemy_hp(self):
        self.ok("You are hurt, 7 of your max HP 10 left.", halon(hp=7))
        self.ok("The wolf snarls, 8 HP left.", halon(), [{"enemy_hp_left": 8}])


if __name__ == "__main__":
    unittest.main(verbosity=2)
