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
        self.ok("You feel whole again: HP 10/10, Bio-Mass 20, still level 1, AC 12.", halon())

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

    # ---- looser wording and number words (step 4)
    def test_number_words(self):
        self.ok("You have ten HP and two Bio-Mass.", halon(biomass=2))
        self.bad("You have twelve HP left.", halon())
        self.bad("You feel twenty-two hit points of pure slime.", halon())

    def test_loose_xp_wording(self):
        self.ok("XP climbs by 100 to a total of 100.", halon(xp=100), [ATTACK])
        self.bad("XP climbs by 100 to a total of 500.", halon(xp=100), [ATTACK])
        self.bad("Your XP now stands at 900.", halon(xp=100))
        self.ok("Your HP now stands at 7.", halon(hp=7))

    def test_loose_wording_has_no_false_alarm(self):
        self.ok("The level of the danger rises, but you stay calm.", halon())
        self.ok("You go to the pool of light and rest by the moss.", halon())

    # ---- hit or miss against the dice (step 4)
    def test_you_missed_but_story_says_hit(self):
        miss = {"your_attack": "d20=3 +1 = 4 vs AC 12", "you_missed": True, "enemy_hp_left": 4}
        self.bad("You slam the ant hard and it reels.", halon(), [miss])
        self.ok("Your swing misses the ant by a hair.", halon(), [miss])
        self.ok("You swing, but the ant ducks away. You miss.", halon(), [miss])
        self.ok("You wobble and the ant stays calm.", halon(), [miss])      # says nothing: fine

    def test_you_hit_but_story_says_miss(self):
        hit = {"your_attack": "d20=15 +1 = 16 vs AC 12", "you_hit_for": 4, "enemy_hp_left": 2}
        self.bad("Your swing misses the ant entirely.", halon(), [hit])
        self.ok("Your pseudopod lands a solid blow.", halon(), [hit])

    def test_enemy_hit_and_miss(self):
        hurt = {"enemy_attack": "d20=14 +1 = 15 vs your AC 12", "enemy_hit_you_for": 3}
        safe = {"enemy_attack": "d20=2 +1 = 3 vs your AC 12", "enemy_missed": True}
        self.bad("The ant bites you and you feel the sting.", halon(), [safe])
        self.ok("The ant snaps, but it misses you.", halon(), [safe])
        self.ok("You dodge the ant's bite.", halon(), [safe])
        self.bad("The ant misses you completely.", halon(hp=7), [hurt])
        self.ok("The ant bites you for 3 damage.", halon(hp=7), [hurt])

    def test_both_sides_same_turn(self):
        miss = {"your_attack": "d20=3 +1 = 4 vs AC 12", "you_missed": True,
                "enemy_attack": "d20=14 +1 = 15 vs your AC 12", "enemy_hit_you_for": 3, "enemy_hp_left": 4}
        self.ok("You miss the ant, and it bites you for 3 damage.", halon(hp=7), [miss])
        self.bad("You hit the ant, and it bites you for 3 damage.", halon(hp=7), [miss])

    def test_kill_turn_not_flagged(self):                 # no enemy strike on the turn it dies
        self.ok("You slam the ant and it falls. The moss goes quiet.", halon(xp=100), [ATTACK])


    def test_d20_and_sided_are_not_numbers(self):       # false alarm seen on Eli 2026-12-19
        self.ok("You make a d20 roll and your claw lands.", halon())
        self.ok("You roll a 20-sided die, d20 in hand.", halon())
        self.bad("You rolled a 20!", halon(), [ATTACK])      # a real claim is still caught


    def test_evolve_numbers_are_fine(self):
        evo = {"evolved": "efficient_digestion", "rank": "3 of 3", "paid_bio_mass": 15,
               "all_ranks_together": {"absorb_bonus": 6}, "next_rank_costs": "none, max rank"}
        self.ok("You pay 15 Bio-Mass; each absorb now gives 6 more Bio-Mass.", halon(), [evo])
        self.bad("You pay 9 Bio-Mass.", halon(), [evo])


    def test_sixteen_is_not_six(self):                  # false alarm seen on Eli 2026-12-19
        self.ok("The bite leaves you at sixteen HP.", halon(hp=16, max_hp=24))
        self.bad("The bite leaves you at six HP.", halon(hp=16, max_hp=24))
        self.ok("You have fifteen hit points left.", halon(hp=15))


if __name__ == "__main__":
    unittest.main(verbosity=2)
