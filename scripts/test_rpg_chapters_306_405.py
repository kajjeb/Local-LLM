"""Content from chapters 306-405: the root dungeon, the second-stage boss, new quests and allies. No model."""

import pathlib, sys, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import rpg_game as game

NEW_PLACES = ["sealed_temple", "root_cave", "rot_hall", "root_gallery", "guardian_hall", "ironshell_flats",
              "falcon_ridge", "aethelgard_gate", "broken_sun_hall"]
NEW_QUESTS = ["altar_below", "root_dungeon", "feed_the_tree", "little_monster", "outcasts", "gate_toll", "broken_sun"]


def at(place, level=15):
    st = game.new_game()
    st["player"].update(location=place, level=level, hp=500, max_hp=500)
    return st


class Chapters306to405(unittest.TestCase):
    def test_every_new_place_is_connected_both_ways(self):
        locs = game.new_game()["world"]["locations"]
        for k in NEW_PLACES:
            for x in locs[k]["exits"]:
                self.assertIn(k, locs[x]["exits"], f"{x} has no door back to {k}")

    def test_quests_point_at_real_givers_places_and_creatures(self):
        w = game.new_game()["world"]
        kinds = {e.get("kind", e["id"]) for loc in w["locations"].values() for e in loc["enemies"]}
        for qid in NEW_QUESTS:
            q = w["quests"][qid]
            self.assertIn(q["giver"], [n.split(" (")[0] for n in w["locations"][q["at"]]["npcs"]], qid)
            for g in q["goals"]:
                if "kill" in g:
                    self.assertIn(g["kill"], kinds)

    def test_creatures_give_evolutions_that_exist(self):
        w = game.new_game()["world"]
        for loc in w["locations"].values():
            for e in loc["enemies"]:
                gifts = e.get("evolution", [])
                for k in [gifts] if isinstance(gifts, str) else gifts:
                    self.assertIn(k, w["evolutions"])

    def test_the_root_dungeon_needs_the_sovereign_first(self):
        st = at("guild_base")
        self.assertIn("error", game.t_move(st, "root_cave"))
        st["quests"]["web_sovereign"] = {"status": "done", "progress": {}}
        self.assertNotIn("error", game.t_move(st, "root_cave"))

    def test_guardian_enrages_once_below_half_health(self):
        st = at("guardian_hall")
        boss = st["world"]["locations"]["guardian_hall"]["enemies"][0]
        live = st["enemies"]["guardian_hall"]["arboreal_guardian"]
        st["player"]["abilities"]["STR"] = 40                   # sure to hit
        game.toughen(st, "guardian_hall")                       # the Guardian as this hero meets it
        live["hp"] = boss["hp"] // 2 + 1
        with mock.patch("random.randint", lambda a, b: 15 if b == 20 else 1):
            first = game.t_attack(st, "arboreal_guardian")
            second = game.t_attack(st, "arboreal_guardian")
        self.assertIn("enemy_changes", first)
        self.assertNotIn("enemy_changes", second)
        self.assertIn(f"d20=15 +{boss['enraged']['attack']} =", second["enemy_attack"])
        self.assertIn("tears up its own roots", game.dice_report([("attack", {"target": "x"}, first)]))

    def test_the_ledger_cannot_be_lost(self):
        st = at("broken_sun_hall")
        game.t_pickup(st, "Broken Sun Ledger")
        self.assertIn("error", game.t_drop(st, "Broken Sun Ledger"))

    def test_a_save_from_before_gets_the_new_content(self):
        st = game.new_game()
        w = st["world"]
        for k in NEW_PLACES:
            del w["locations"][k], st["enemies"][k], st["ground"][k]
        for k in ("sacred_light_core", "white_wood"):
            del w["evolutions"][k]
        del w["fusions"]["purifying_venom"]
        with mock.patch.object(game, "SAVE_FILE") as f:
            f.exists.return_value = True
            f.read_text.return_value = game.json.dumps(st)
            back = game.load_game(False)
        self.assertIn("guardian_hall", back["enemies"])
        self.assertIn("broken_sun_ledger", back["ground"]["broken_sun_hall"])
        self.assertIn("white_wood", back["world"]["evolutions"])
        self.assertIn("purifying_venom", back["world"]["fusions"])


if __name__ == "__main__":
    unittest.main()
