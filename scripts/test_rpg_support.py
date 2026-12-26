"""Ally HP and Halon's support powers (no model needed): py scripts/test_rpg_support.py"""

import random, unittest
import rpg_game as game
import rpg_mana as mana
import rpg_support as support


def fight(*evos, allies=("lisa",)):
    """Halon in Wolf Hollow with these evolutions and allies, against a wolf that won't die."""
    state = game.new_game()
    p = state["player"]
    p.update(location="wolf_hollow", allies=list(allies))
    for key in evos:
        game.add_rank(state, key)
    p["hp"] = p["max_hp"] = 500
    p["biomass"] = 50
    state["enemies"]["wolf_hollow"]["wolf"]["hp"] = 500
    return state


class Support(unittest.TestCase):
    def setUp(self):
        random.seed(2)
        self.aim = support.AIM_AT_OTHERS
        self.addCleanup(setattr, support, "AIM_AT_OTHERS", self.aim)

    def hit_ally(self, state):
        """Make the creature go for the others, and attack until a blow lands on one."""
        support.AIM_AT_OTHERS = 1
        for _ in range(200):
            r = game.t_attack(state, "wolf")
            if "ally_hurt" in r:
                return r
        self.fail("never hit")

    def test_ally_takes_damage_is_knocked_out_and_rest_heals(self):
        s = fight()
        p = s["player"]
        r = self.hit_ally(s)
        self.assertEqual(r["enemy_target"], "Lisa")
        self.assertLess(support.hp(p, "lisa"), support.max_hp(p, "lisa"))
        self.assertEqual(p["hp"], 500)
        p["ally_hurt"]["lisa"] = 999
        r = game.t_attack(s, "wolf")
        self.assertNotIn("ally_attacks", r)                      # she sits out
        self.assertNotIn("enemy_target", r)                      # and isn't aimed at
        self.assertIn("knocked out", game.t_support(s, "armor", "Lisa")["error"])
        game.t_move(s, "mossy_path"), game.t_move(s, "spawn_pool")
        game.t_rest(s)
        self.assertEqual(support.hp(p, "lisa"), support.max_hp(p, "lisa"))

    def test_living_armor_boosts_and_halves(self):
        s = fight()
        p = s["player"]
        support.AIM_AT_OTHERS = 0
        r = game.t_support(s, "living armor", "lisa")
        self.assertEqual(r["paid_bio_mass"], 3)
        self.assertEqual(support.bonus(p, "lisa"), {"attack": 2, "damage": 2, "chance": 10})
        self.assertIn("enemy_attack", r)                         # it takes your turn
        self.assertEqual(support.hurt(p, "lisa", 8), (4, support.max_hp(p, "lisa") - 4))
        game.t_move(s, "mossy_path"), game.t_move(s, "spawn_pool")
        self.assertNotIn("support", p)

    def test_one_support_until_the_core_is_rank_11(self):
        s = fight("biomass_healing")
        p = s["player"]
        support.AIM_AT_OTHERS = 0
        game.t_support(s, "armor", "lisa")
        r = game.t_support(s, "drip", "lisa")
        self.assertIn("Living Armor", r["released"])
        self.assertEqual(support.held(p, "lisa"), {"drip"})
        p["ally_hurt"] = {"lisa": 5}
        r = game.t_attack(s, "wolf")
        self.assertEqual(r["drip"], ["Lisa +3 HP for 1 Bio-Mass"])
        for _ in range(11):
            game.add_rank(s, "magic_core")
        self.assertEqual(support.slots(p), 4)

    def test_clones(self):
        s = fight("partial_division", allies=())
        p = s["player"]
        support.AIM_AT_OTHERS = 0
        r = game.t_support(s, "clone")
        self.assertEqual(r["clones_out"], 1)
        self.assertEqual(r["ally_attacks"][0]["who"], "Clone 1")
        self.assertIn("can't hold more", game.t_support(s, "clone")["error"])
        self.hit_ally(s)
        self.assertEqual(p["clones"], 0)

    def test_link_lends_ice_spike(self):
        s = fight("magic_core", "hive_mother", "magical_weaving")
        p = s["player"]
        p["evolutions"].append("weaver_mother")
        support.AIM_AT_OTHERS = 0
        r = game.t_support(s, "synergy link", "lisa")
        self.assertIn("Ice Spike (linked)", [a["ability"] for a in r["ally_abilities"]])
        self.assertEqual(mana.mana(p), 15 - 6 - 2)

    def test_report_tools_and_status(self):
        s = fight()
        support.AIM_AT_OTHERS = 0
        args, r = game.run_tool(s, "support", '{"power": "living_armor", "ally": "Lisa"}')
        self.assertIn("Living Armor on Lisa (3 Bio-Mass)", game.dice_report([("support", args, r)]))
        self.assertEqual(game.status(s)["support"], ["Living Armor on Lisa"])
        self.assertEqual(game.action_needed("wrap Lisa in armor"), "support")
        self.assertEqual(game.action_needed("I make a clone"), "support")
        self.assertIn("already", game.manual_call(s, "support living_armor lisa")["error"])


if __name__ == "__main__":
    unittest.main()
