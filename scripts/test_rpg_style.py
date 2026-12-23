"""The narration voice switch: changes the prompt's story line only. No model needed."""
import sys, unittest
sys.path.insert(0, ".")
import rpg_game as game


class TestStyle(unittest.TestCase):
    def test_default_is_plain(self):
        self.assertIn(game.STYLES["plain"][1], game.system_prompt(game.new_game()))

    def test_switch_changes_only_the_story_line(self):
        st = game.new_game()
        plain = game.system_prompt(st)
        self.assertEqual(game.set_style(st, " DM ")["style"], "dm")
        self.assertEqual(game.system_prompt(st), plain.replace(game.STYLES["plain"][1], game.STYLES["dm"][1]))

    def test_unknown_style_changes_nothing(self):
        st = game.new_game()
        self.assertIn("error", game.set_style(st, "pirate"))
        self.assertNotIn("style", st)


if __name__ == "__main__":
    unittest.main()
