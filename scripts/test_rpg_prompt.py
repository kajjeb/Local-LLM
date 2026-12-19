"""
test_rpg_prompt.py: the game master prompt keeps its "one request, one action" rule. No model.

    py scripts\\test_rpg_prompt.py        (python3 scripts/test_rpg_prompt.py on Ubuntu)

On Eli 2026-12-19 "move to path" made the model also attack and absorb an ant by itself.
"""

import unittest
import rpg_game as game


class TestPrompt(unittest.TestCase):
    def test_one_request_one_action_rule(self):
        text = game.system_prompt(game.new_game())
        self.assertIn("Do ONLY what the player's last message asks", text)
        self.assertIn("Never move, attack", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
