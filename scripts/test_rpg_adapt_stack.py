"""Adaptations of one kind stack into one trait, and AC against one creature stops at +10."""
import sys, unittest
sys.path.insert(0, ".")
import rpg_game as game
import rpg_adapt as adapt


def adapt_once(st):
    for _ in range(3):
        offer = adapt.note(st, "hit_by", "ant", "Giant Ant")
    if offer:
        adapt.accept(st, offer["id"])
    return offer


class TestStack(unittest.TestCase):
    def setUp(self):
        self.st = game.new_game()
        self.st["player"]["biomass"] = 1000

    def texts(self):
        return [t["text"] for t in self.st["player"]["traits"]]

    def test_three_make_one_line(self):
        for _ in range(3):
            adapt_once(self.st)
        self.assertEqual(self.texts(), ["+6 AC against Giant Ant (x3)"])
        self.assertEqual(self.st["player"]["vs_ac"]["ant"], 6)

    def test_stops_at_ten(self):
        for _ in range(5):
            adapt_once(self.st)
        self.assertEqual(self.st["player"]["vs_ac"]["ant"], 10)
        self.assertIsNone(adapt_once(self.st))
        self.assertEqual(self.texts(), ["+10 AC against Giant Ant (x5)"])

    def test_skills_and_saves_stop_at_ten(self):
        for template, label in (("fail_skill", "Hide"), ("fail_save", "fortitude")):
            for _ in range(8):
                for _ in range(3):
                    offer = adapt.note(self.st, template, label)
                    if offer:
                        adapt.accept(self.st, offer["id"])
        self.assertEqual(self.texts(), ["+10 on Hide checks (x5)", "+10 on fortitude saves (x5)"])
        self.assertEqual(self.st["player"]["skill_bonus"]["Hide"], 10)
        self.assertEqual(self.st["player"]["save_adapt"]["fortitude"], 10)

    def test_old_save_is_tidied_and_other_traits_stay(self):
        self.st["player"]["traits"] = [{"name": "Ant Grip", "text": "Climb +2"}] + [
            {"name": n, "text": "+2 AC against Giant Ant"} for n in ("A", "B", "C")]
        game.add_new_world(self.st)
        self.assertEqual([(t["name"], t["text"]) for t in self.st["player"]["traits"]],
                         [("Ant Grip", "Climb +2"), ("A", "+6 AC against Giant Ant (x3)")])


if __name__ == "__main__":
    unittest.main()
