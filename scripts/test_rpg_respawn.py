"""
test_rpg_respawn.py: enemies keep coming (grinding), and far-below creatures give less XP. No model.

    py scripts\\test_rpg_respawn.py        (python3 scripts/test_rpg_respawn.py on Ubuntu)
"""

import unittest
from unittest import mock
import rpg_game as game


def at(place, level=1):
    st = game.new_game()
    st["player"].update(location=place, level=level)
    return st


def kill(st, eid, absorb=True):
    place = st["player"]["location"]
    st["enemies"][place][eid]["hp"] = 0
    st["enemies"][place][eid]["down_turn"] = st["turn"]
    if absorb:
        game.t_absorb(st, eid)


class TestRespawn(unittest.TestCase):
    def test_every_creature_has_a_level_and_a_respawn_time(self):
        w = game.new_game()["world"]
        for l in w["locations"].values():
            for e in l["enemies"]:
                self.assertIn("level", e, e["id"])
                self.assertGreater(e["respawn_turns"], 0, e["id"])

    def test_a_creature_comes_back_after_its_time_not_before(self):
        st = at("wolf_hollow")
        kill(st, "wolf")
        st["turn"] += 4
        wolf = lambda: [c for c in game.t_look(st)["creatures"] if c["id"] == "wolf"]      # its packmates aside
        self.assertEqual(wolf(), [])                                # absorbed: nothing here yet
        st["turn"] += 1                                             # 5 turns: the wolf is back
        self.assertEqual([c["state"] for c in wolf()], ["alive"])
        self.assertEqual(st["enemies"]["wolf_hollow"]["wolf"]["hp"], 13)
        self.assertFalse(st["enemies"]["wolf_hollow"]["wolf"]["absorbed"])

    def test_an_unabsorbed_corpse_also_gets_replaced(self):
        st = at("wolf_hollow")
        kill(st, "wolf", absorb=False)
        st["turn"] += 5
        self.assertEqual(game.t_attack(st, "grey wolf")["your_attack"][:3], "d20")      # a live wolf to fight

    def test_you_can_grind_the_same_ant_many_times(self):
        st = at("mossy_path")
        total = 0
        for _ in range(5):
            r = game.t_absorb(st, "giant ant") if st["enemies"]["mossy_path"]["ant"]["hp"] <= 0 else None
            st["enemies"]["mossy_path"]["ant"]["hp"] = 1
            with mock.patch("random.randint", return_value=20):
                out = game.t_attack(st, "giant ant")
            self.assertIn("enemy", out)
            total += game.t_absorb(st, "giant ant")["biomass_gained"]
            st["turn"] += 5
            game.t_look(st)
        self.assertEqual(total, 5 * 4)                              # 4 Bio-Mass each (2 x the Bio-Mass doubling)

    def test_bosses_wait_longer_than_ants(self):
        w = game.new_game()["world"]
        by_id = {e["id"]: e for l in w["locations"].values() for e in l["enemies"]}
        self.assertEqual(by_id["ant"]["respawn_turns"], 5)
        self.assertGreater(by_id["glass_queen"]["respawn_turns"], by_id["elite_glass_beetle"]["respawn_turns"])
        self.assertGreater(by_id["sovereign"]["respawn_turns"], by_id["elite_serpent"]["respawn_turns"])

    def test_old_save_clock_starts_when_first_seen(self):
        st = at("wolf_hollow")
        st["enemies"]["wolf_hollow"]["wolf"].update(hp=0, absorbed=True)       # a save from before: no down_turn
        st["turn"] = 50
        game.t_look(st)
        self.assertEqual(st["enemies"]["wolf_hollow"]["wolf"]["down_turn"], 50)
        st["turn"] = 55
        game.t_look(st)
        self.assertEqual(st["enemies"]["wolf_hollow"]["wolf"]["hp"], 13)


class TestXpFalloff(unittest.TestCase):
    def test_xp_shrinks_when_far_below_you(self):
        ant = {"xp": 100, "level": 1}
        got = [game.xp_for_kill({"level": lv}, ant) for lv in (1, 3, 4, 5, 7, 8)]
        self.assertEqual(got, [100, 100, 50, 50, 25, 10])

    def test_the_kill_reports_the_reduced_xp(self):
        st = at("mossy_path", level=6)
        st["enemies"]["mossy_path"]["ant"]["hp"] = 1
        with mock.patch("random.randint", return_value=20):
            r = game.t_attack(st, "giant ant")
        self.assertEqual(r["xp_gained"], 25)                        # 5 levels below: a quarter
        self.assertIn("xp_note", r)
        self.assertEqual(st["player"]["xp"], 25)

    def test_a_fair_fight_gives_full_xp(self):
        st = at("wolf_hollow", level=2)
        st["enemies"]["wolf_hollow"]["wolf"]["hp"] = 1
        with mock.patch("random.randint", return_value=20):
            r = game.t_attack(st, "grey wolf")
        self.assertEqual(r["xp_gained"], 300)
        self.assertNotIn("xp_note", r)


if __name__ == "__main__":
    unittest.main()
