"""Biomass Regeneration can be switched off and on. No model needed."""
import sys, unittest
sys.path.insert(0, ".")
import rpg_game as game


def hurt():
    st = game.new_game()
    st["player"].update(hp=1, biomass=10)
    st["player"]["evolutions"].append("biomass_regen")
    return st


class TestRegenSwitch(unittest.TestCase):
    def test_off_spends_nothing_and_heals_nothing(self):
        st = hurt()
        self.assertEqual(game.set_regen(st, "off")["regen"], "off")
        self.assertEqual(game.regen_round(st), {})
        self.assertEqual((st["player"]["hp"], st["player"]["biomass"]), (1, 10))

    def test_on_again_works(self):
        st = hurt()
        game.set_regen(st, "off")
        game.set_regen(st, "on")
        self.assertEqual(game.regen_round(st)["regen_paid"], 1)

    def test_bad_word_changes_nothing(self):
        st = hurt()
        self.assertIn("error", game.set_regen(st, "maybe"))
        self.assertNotIn("regen_off", st["player"])


if __name__ == "__main__":
    unittest.main()
