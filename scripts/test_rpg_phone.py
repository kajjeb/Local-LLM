"""Tests for rpg_phone.py, the phone app's view of the real game. No model, nothing is saved.

    py scripts/test_rpg_phone.py
"""

import random
import unittest

import rpg_game as game
import rpg_phone as phone


class Phone(unittest.TestCase):
    def setUp(self):
        random.seed(1)
        self.state = game.new_game()

    def test_walk(self):
        v = phone.act(self.state, "look")
        self.assertEqual((v["place"]["id"], [x["id"] for x in v["exits"]]), ("spawn_pool", ["mossy_path"]))
        self.assertEqual((v["exits"][0]["dx"], v["exits"][0]["dy"]), (1, 0))
        v = phone.act(self.state, "move", to="mossy_path")
        self.assertEqual(self.state["player"]["location"], "mossy_path")
        self.assertEqual(v["creatures"][0]["id"], "ant")
        v = phone.act(self.state, "move", to="web_heart")             # not an exit here
        self.assertIn("can't go", v["lines"][0])

    def test_fight_counts_on_the_save(self):
        p = self.state["player"]
        p["level"], p["hp"], p["max_hp"] = 1, 200, 200                # long enough to win
        phone.act(self.state, "move", to="mossy_path")
        v = phone.act(self.state, "face", foe="ant")
        self.assertEqual(v["status"], "fight")
        for _ in range(100):
            v = phone.act(self.state, "attack", foe="ant")
            if v["status"] == "won":
                break
        self.assertEqual((v["status"], p["xp"]), ("won", 100))
        bio = p["biomass"]
        v = phone.act(self.state, "absorb", foe="ant")
        self.assertEqual((v["status"], p["biomass"]), ("absorbed", bio + 4))
        self.assertIn("Absorbed the Giant Ant", v["lines"][0])
        v = phone.act(self.state, "pickup")
        self.assertIn("ant_mandible", p["inventory"])

    def test_allies_stay_names_for_the_app(self):
        # the installed app loads each ally's picture by name; details go in "party"
        self.state["player"]["allies"] = ["lisa"]
        v = phone.act(self.state, "look")
        self.assertEqual(v["allies"], ["Lisa"])
        self.assertEqual([(a["id"], a["name"]) for a in v["party"]], [("lisa", "Lisa")])
        self.assertGreater(v["party"][0]["max_hp"], 0)

    def test_death_sends_you_home(self):
        p = self.state["player"]
        phone.act(self.state, "move", to="mossy_path")
        for _ in range(500):
            p["hp"] = 1
            self.state["enemies"]["mossy_path"]["ant"]["hp"] = 5
            v = phone.act(self.state, "attack", foe="ant")
            if v.get("status") == "lost":
                break
        self.assertEqual((v["status"], v["place"]["id"], v["hero"]["hp"]), ("lost", "spawn_pool", 0))

    def test_every_place_can_be_drawn(self):
        for place in self.state["world"]["locations"]:
            self.state["player"]["location"] = place
            v = phone.act(self.state, "look")
            self.assertEqual(v["place"]["id"], place)
            for c in v["creatures"]:
                self.assertIn("status", phone.act(self.state, "face", foe=c["id"]))

    def test_bad_press(self):
        self.assertEqual(phone.act(self.state, "dance")["lines"], ["Halon can't do that."])
        self.assertIn("lines", phone.act(self.state, "attack", foe="dragon"))


if __name__ == "__main__":
    unittest.main()
