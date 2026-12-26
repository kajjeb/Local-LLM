"""The phone app's talking and quests. No model needed: python3 test_rpg_phone_quests.py"""
import unittest

import rpg_game as game
import rpg_phone as phone


class Quests(unittest.TestCase):
    def setUp(self):
        self.state = game.new_game()
        self.state["player"]["location"] = "fox_clearing"

    def lisa(self):
        return next((p for p in phone.act(self.state, "look")["people"] if p["name"] == "Lisa"), None)

    def test_recruit_lisa(self):
        self.assertEqual([(q["id"], q["state"]) for q in self.lisa()["quests"]], [("lisa_test", "offer")])
        turn = self.state["turn"]
        out = phone.act(self.state, "accept", skill="lisa_test")
        self.assertEqual(out["lines"][0], "Quest accepted: Lisa's Test")
        self.assertEqual(self.lisa()["quests"][0]["state"], "active")
        self.assertIn("not done", phone.act(self.state, "turn_in", skill="lisa_test")["lines"][0])
        game.quests.record(self.state, "kill", "goblin")
        self.assertEqual(self.lisa()["quests"][0]["state"], "ready")
        out = phone.act(self.state, "turn_in", skill="lisa_test")
        self.assertIn("Joined you: Lisa", out["lines"])
        self.assertEqual(out["allies"], ["Lisa"])
        self.assertEqual(self.state["turn"], turn)              # talking takes no time
        self.assertIsNone(self.lisa())                          # follows you; next quest at level 5

    def test_bad_quest(self):
        self.assertIn("no quest", phone.act(self.state, "accept", skill="nothing")["lines"][0])
        self.assertIn("not here", phone.act(self.state, "accept", skill="pip_pride")["lines"][0])

    def test_every_person_has_something_to_say(self):
        for place, loc in self.state["world"]["locations"].items():
            self.state["player"]["location"] = place
            for p in phone.people(self.state):
                self.assertNotEqual(p["says"], "...", f"{p['name']} at {place}")


if __name__ == "__main__":
    unittest.main()
