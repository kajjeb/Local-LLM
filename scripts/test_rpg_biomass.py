"""
test_rpg_biomass.py: Biomass Healing (an action) and Biomass Regeneration (per fight round). No model.

    py scripts\\test_rpg_biomass.py        (python3 scripts/test_rpg_biomass.py on Ubuntu)
"""

import random
import unittest
import rpg_game as game


def state_with(biomass, **evos):
    st = game.new_game()
    p = st["player"]
    p["biomass"] = biomass
    for k, n in evos.items():
        p["evolutions"] += [k] * n
    return st


class TestHealing(unittest.TestCase):
    def test_needs_the_evolution(self):
        st = state_with(10)
        st["player"]["hp"] = 3
        self.assertIn("error", game.t_biomass_heal(st, 2))
        self.assertEqual((st["player"]["hp"], st["player"]["biomass"]), (3, 10))

    def test_two_hp_per_bio_per_rank(self):
        st = state_with(10, biomass_healing=2)
        st["player"]["hp"] = 1
        r = game.t_biomass_heal(st, 2)                      # rank 2: 4 HP per Bio-Mass
        self.assertEqual((r["healed"], r["paid_bio_mass"]), (8, 2))
        self.assertEqual((st["player"]["hp"], st["player"]["biomass"]), (9, 8))

    def test_spends_only_what_is_needed(self):
        st = state_with(10, biomass_healing=1)
        st["player"]["hp"] = 7                              # missing 3 HP, 2 per Bio-Mass: 2 Bio-Mass
        r = game.t_biomass_heal(st, 9)
        self.assertEqual((r["paid_bio_mass"], r["healed"]), (2, 3))
        self.assertEqual(st["player"]["hp"], st["player"]["max_hp"])

    def test_errors_change_nothing(self):
        st = state_with(0, biomass_healing=1)
        st["player"]["hp"] = 5
        self.assertIn("no Bio-Mass", game.t_biomass_heal(st, 1)["error"])
        st["player"]["biomass"] = 4
        self.assertIn("error", game.t_biomass_heal(st, 0))
        st["player"]["hp"] = st["player"]["max_hp"]
        self.assertIn("full HP", game.t_biomass_heal(st, 1)["error"])
        self.assertEqual(st["player"]["biomass"], 4)

    def test_poor_player_heals_what_they_can(self):
        st = state_with(1, biomass_healing=1)
        st["player"]["hp"] = 2
        self.assertEqual(game.t_biomass_heal(st, 5)["healed"], 2)
        self.assertEqual(st["player"]["biomass"], 0)

    def test_healing_costs_the_round_when_a_foe_is_alive(self):
        st = state_with(10, biomass_healing=1)
        st["player"]["hp"] = 4
        game.t_move(st, "mossy_path")                       # giant ants live here
        r = game.t_biomass_heal(st, 1)
        self.assertIn("enemy_attack", r)
        st2 = state_with(10, biomass_healing=1)
        st2["player"]["hp"] = 4                             # the Spawn Pool is empty
        self.assertNotIn("enemy_attack", game.t_biomass_heal(st2, 1))

    def test_rank_11_trait(self):
        st = state_with(10 ** 7)
        for _ in range(11):
            game.t_evolve(st, "biomass_healing")
        self.assertEqual(game.heal_per_bio(st["player"]), 2 * 7 + 2)       # rank 11 counts as 7 full ranks (soft cap)


class TestRegen(unittest.TestCase):
    def test_burns_one_bio_per_round_for_rank_hp(self):
        st = state_with(5, biomass_regen=2)
        st["player"]["hp"] = 4
        self.assertEqual(game.regen_round(st), {"regen_hp": 2, "regen_paid": 1})
        self.assertEqual((st["player"]["hp"], st["player"]["biomass"]), (6, 4))

    def test_stops_without_bio_or_at_full_hp(self):
        st = state_with(0, biomass_regen=1)
        st["player"]["hp"] = 4
        self.assertEqual(game.regen_round(st), {})
        st["player"]["biomass"] = 3
        st["player"]["hp"] = st["player"]["max_hp"]
        self.assertEqual(game.regen_round(st), {})
        self.assertEqual(st["player"]["biomass"], 3)

    def test_never_above_max_hp(self):
        st = state_with(3, biomass_regen=5)
        st["player"]["hp"] = st["player"]["max_hp"] - 1
        self.assertEqual(game.regen_round(st)["regen_hp"], 1)

    def test_runs_inside_an_attack_round(self):
        random.seed(3)
        st = state_with(50, biomass_regen=1)
        game.t_move(st, "mossy_path")
        seen = False
        for _ in range(30):
            st["player"]["hp"] = 3
            r = game.t_attack(st, "ant")
            if "regen_hp" in r:
                seen = True
                self.assertEqual(r["regen_paid"], 1)
            if "enemy" in r or "you_died" in r:
                break
        self.assertTrue(seen)

    def test_no_regen_without_the_evolution(self):
        st = state_with(50)
        st["player"]["hp"] = 5
        self.assertEqual(game.regen_round(st), {})


class TestPlumbing(unittest.TestCase):
    def test_tool_is_registered(self):
        self.assertIn("biomass_heal", game.TOOL_FUNCS)
        self.assertIn("biomass_heal", [t["function"]["name"] for t in game.TOOLS])

    def test_manual_call_and_report(self):
        st = state_with(10, biomass_healing=1)
        st["player"]["hp"] = 5
        r = game.manual_call(st, "biomass_heal 2")
        self.assertEqual(r["healed"], 4)
        self.assertIn("Biomass heal", game.dice_report([("biomass_heal", {"amount": 2}, r)]))

    def test_evolutions_are_on_the_list_and_old_saves_get_them(self):
        st = game.new_game()
        self.assertIn("biomass_healing", st["world"]["evolutions"])
        st["world"]["evolutions"].pop("biomass_regen")
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_biomass_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        self.assertIn("biomass_regen", loaded["world"]["evolutions"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
