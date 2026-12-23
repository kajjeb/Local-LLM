"""Loot and dropped items vanish after 5 turns; things the world places stay. No model needed."""
import sys, unittest
sys.path.insert(0, ".")
import rpg_game as game


def pass_turns(st, n):
    for _ in range(n):
        st["turn"] += 1
        game.expire_ground(st)


class TestItemTimer(unittest.TestCase):
    def setUp(self):
        self.st = game.new_game()
        self.here = self.st["player"]["location"]
        self.st["player"]["inventory"] = {"wolf_pelt": 1}

    def lying(self):
        return self.st["ground"][self.here]

    def test_dropped_item_is_gone_after_five_turns(self):
        game.t_drop(self.st, "wolf pelt")
        pass_turns(self.st, 5)
        self.assertIn("wolf_pelt", self.lying())
        pass_turns(self.st, 1)
        self.assertNotIn("wolf_pelt", self.lying())

    def test_placed_items_stay(self):
        before = list(self.lying())
        self.assertTrue(before)
        pass_turns(self.st, 50)
        self.assertEqual(self.lying(), before)

    def test_picking_up_stops_the_clock(self):
        placed = self.lying()[0]
        self.st["player"]["inventory"][placed] = 1
        game.t_drop(self.st, placed.replace("_", " "))
        game.t_pickup(self.st, placed.replace("_", " "))
        pass_turns(self.st, 20)
        self.assertIn(placed, self.lying())

    def test_old_save_leftovers_start_the_clock(self):
        self.lying().append("wolf_pelt")
        self.st.pop("ground_timers", None)
        placed = [i for i in self.lying() if i != "wolf_pelt"]
        game.add_new_world(self.st)
        pass_turns(self.st, 6)
        self.assertEqual(self.lying(), placed)


if __name__ == "__main__":
    unittest.main()
