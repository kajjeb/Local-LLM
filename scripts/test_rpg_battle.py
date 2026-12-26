"""Tests for rpg_battle.py, the phone game's practice fight. No model, no save file.

    py scripts/test_rpg_battle.py
"""

import random
import unittest

import rpg_battle as battle
import rpg_game as game


class Battle(unittest.TestCase):
    def test_fights_end_and_absorb_works(self):
        seen = set()
        for seed in range(200):
            random.seed(seed)
            state, v = battle.act(None, "start")
            self.assertEqual((v["status"], v["hero"]["hp"], v["enemy"]["hp"]), ("fight", 10, 5))
            for _ in range(100):
                state, v = battle.act(state, "attack")
                if v["status"] != "fight":
                    break
            seen.add(v["status"])
            if v["status"] == "won":
                state, v = battle.act(state, "absorb")
                self.assertEqual(v["status"], "absorbed")
                self.assertIn("+4 Bio-Mass", v["lines"][0])
            else:
                self.assertEqual(v["hero"]["hp"], 0)
                state, v = battle.act(state, "attack")        # next press: a new fight
                self.assertEqual(v["status"], "fight")
        self.assertEqual(seen, {"won", "lost"})

    def test_bad_presses(self):
        state, v = battle.act(None, "attack")                  # no fight yet: starts one
        self.assertEqual(v["status"], "fight")
        state, v = battle.act(state, "absorb")                 # ant still alive
        self.assertIn("still alive", v["lines"][0])
        state, v = battle.act(state, "dance")
        self.assertEqual(v["lines"], ["Halon can't do that."])

    def test_save_is_not_touched(self):
        before = game.SAVE_FILE.stat().st_mtime_ns if game.SAVE_FILE.exists() else None
        state, _ = battle.act(None, "start")
        for _ in range(10):
            state, _ = battle.act(state, "attack")
        after = game.SAVE_FILE.stat().st_mtime_ns if game.SAVE_FILE.exists() else None
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
