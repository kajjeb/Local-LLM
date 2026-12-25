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
        self.assertEqual(st["player"]["undigested"], e["biomass"] // 2)
        before = st["player"]["biomass"]
        _, r = game.run_tool(st, "skill_check", {"skill": "Spot", "difficulty": "easy"})
        self.assertEqual(r["digested_bio_mass"], min(e["biomass"] // 2, game.digest_rate(st["player"])))
        self.assertEqual(st["player"]["biomass"], before + r["digested_bio_mass"])

    def test_bounded_by_what_you_ate(self):
        st = game.new_game()
        st["player"]["undigested"] = 3
        st["player"]["evolutions"] = ["passive_digestion"]
        total = sum(game.passive_digest(st).get("digested_bio_mass", 0) for _ in range(10))
        self.assertEqual(total, 3)

    def test_nothing_without_the_evolution(self):
        st = game.new_game()
        st["player"]["undigested"] = 5
        self.assertEqual(game.passive_digest(st), {})


if __name__ == "__main__":
    unittest.main()
