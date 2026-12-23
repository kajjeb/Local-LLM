"""The map's data: only known places, quest markers, frontier rows. No model needed."""
import sys, unittest
sys.path.insert(0, ".")
import rpg_game as game
import rpg_map


def by_id(st):
    return {m["id"]: m for m in rpg_map.places(st)}


class TestMap(unittest.TestCase):
    def test_new_game_shows_only_the_neighbourhood(self):
        self.assertEqual(set(by_id(game.new_game())), {"spawn_pool", "mossy_path"})

    def test_visited_places_are_remembered(self):
        st = game.new_game()
        game.t_move(st, "mossy_path")
        game.t_move(st, "fox_clearing")
        st["log"] = []
        m = by_id(st)
        self.assertTrue(m["mossy_path"]["visited"] and m["fox_clearing"]["here"])
        self.assertIn("goblin_trail", m)

    def test_quest_offer_target_and_turn_in_markers(self):
        st = game.new_game()
        game.t_move(st, "mossy_path")
        game.t_move(st, "fox_clearing")
        game.t_move(st, "goblin_trail")
        self.assertIn("offer", by_id(st)["fox_clearing"]["quests"])
        game.t_move(st, "fox_clearing")
        game.t_quest(st, "accept", "lisa_test")
        self.assertIn("target", by_id(st)["goblin_trail"]["quests"])
        game.quests.record(st, "kill", "goblin")
        self.assertIn("turn_in", by_id(st)["fox_clearing"]["quests"])

    def test_every_place_has_its_own_spot_even_in_the_frontier(self):
        st = game.new_game()
        st["player"]["level"] = 14
        game.t_look(st)
        for _ in range(8):
            game.frontier.add_zone(st)
        spots = [tuple(v["pos"]) for v in st["world"]["locations"].values()]
        self.assertEqual(len(spots), len(set(spots)))


if __name__ == "__main__":
    unittest.main()
