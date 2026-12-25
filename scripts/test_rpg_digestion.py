"""
test_rpg_digestion.py: tests for Passive Digestion. No model.

    py scripts\\test_rpg_digestion.py        (python3 scripts/test_rpg_digestion.py on Ubuntu)
"""

import unittest
import rpg_game as game


class TestPassiveDigestion(unittest.TestCase):
    def test_prey_keeps_digesting_while_time_passes(self):
        st = game.new_game()
        st["player"]["biomass"] = 1000
        game.t_evolve(st, "passive_digestion")
        st["player"]["location"] = "mossy_path"
        e, live = game.enemy_here(st, "ant", "alive")
        live["hp"] = 0
        _, r = game.run_tool(st, "absorb", {"target": "ant"})
        pool = st["player"]["undigested"]
        self.assertEqual(pool, r["biomass_gained"] // 2)
        before = st["player"]["biomass"]
        _, r = game.run_tool(st, "skill_check", {"skill": "Spot", "difficulty": "easy"})
        self.assertEqual(r["digested_bio_mass"], min(pool, game.digest_rate(st["player"])))
        self.assertEqual(st["player"]["biomass"], before + r["digested_bio_mass"])

    def test_bounded_by_what_you_ate(self):
        st = game.new_game()
        st["player"]["undigested"] = 3
        st["player"]["evolutions"] = ["passive_digestion"]
        total = sum(game.passive_digest(st, "skill_check").get("digested_bio_mass", 0) for _ in range(10))
        self.assertEqual(total, 3)

    def test_steady_trickle_on_move_and_attack(self):
        st = game.new_game()
        st["player"]["evolutions"] = ["passive_digestion"] * 6      # rank 6: eff rank 5 -> 1 + 1
        self.assertEqual(game.passive_digest(st, "move"), {"digested_bio_mass": 2})
        self.assertEqual(st["player"]["biomass"], 22)
        self.assertEqual(game.passive_digest(st, "rest"), {})

    def test_look_and_pickup_release_leftovers_but_give_no_trickle(self):
        st = game.new_game()
        st["player"]["evolutions"] = ["passive_digestion"] * 6
        st["player"]["undigested"] = 14
        _, r = game.run_tool(st, "look", {})
        self.assertEqual(r["digested_bio_mass"], 10)
        _, r = game.run_tool(st, "look", {})
        self.assertEqual(r["digested_bio_mass"], 4)
        _, r = game.run_tool(st, "look", {})
        self.assertNotIn("digested_bio_mass", r)

    def test_nothing_without_the_evolution(self):
        st = game.new_game()
        st["player"]["undigested"] = 5
        self.assertEqual(game.passive_digest(st, "move"), {})


if __name__ == "__main__":
    unittest.main()
