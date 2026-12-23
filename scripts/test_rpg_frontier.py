"""The frontier past the novel notes: zones built by code. No model needed."""
import json, sys, unittest
from unittest import mock
sys.path.insert(0, ".")
import rpg_game as game
import rpg_frontier as frontier


def hero(level=14):
    st = game.new_game()
    st["player"].update(level=level, xp=1000 * level * (level - 1) // 2, hp=400, max_hp=400, location="thalendor_gate",
                        allies=["lisa", "pip", "elle"])
    return st


def opened():
    st = hero()
    game.t_look(st)
    return st


def goto(st, place):
    st["player"]["location"] = place


def turn_in(st, qid):
    q = st["world"]["quests"][qid]
    goto(st, q["at"])
    assert "error" not in game.t_quest(st, "accept", qid), qid
    for g in q["goals"]:
        if "kill" in g:
            for _ in range(g["count"]):
                game.quests.record(st, "kill", g["kill"])
        else:
            st["player"]["inventory"][g["bring"]] = g["count"]
    out = game.t_quest(st, "turn_in", qid)
    assert "quest_done" in out, out
    return out


class TestOpening(unittest.TestCase):
    def test_closed_before_level_14(self):
        st = hero(10)
        self.assertNotIn("new_land", game.t_look(st))
        self.assertNotIn("frontier", st)

    def test_opens_at_14_once(self):
        st = hero()
        self.assertIn("new_land", game.t_look(st))
        self.assertNotIn("new_land", game.t_look(st))
        self.assertIn("z1_camp", st["world"]["locations"]["thalendor_gate"]["exits"])
        self.assertNotIn("error", game.t_move(st, "z1_camp"))

    def test_sovereign_kill_opens_it_too(self):
        st = hero(10)
        st["frontier_open"] = True
        self.assertIn("new_land", game.t_look(st))

    def test_zone_survives_a_reload_unchanged(self):
        st = opened()
        before = json.dumps(st["frontier"]["zones"])
        saved = json.loads(json.dumps(st))
        game.add_new_world(saved)
        self.assertEqual(json.dumps(saved["frontier"]["zones"]), before)
        self.assertIn("z1_lair", saved["world"]["locations"])
        self.assertIn("z1_camp", saved["world"]["locations"]["thalendor_gate"]["exits"])

    def test_every_reference_exists(self):
        st = opened()
        for _ in range(8):
            frontier.add_zone(st)
        w = st["world"]
        for place, loc in w["locations"].items():
            for x in loc["exits"]:
                self.assertIn(x, w["locations"], place)
            for i in loc.get("shop", {}).get("sells", {}):
                self.assertIn(i, w["items"])
            for e in loc["enemies"]:
                for i in e.get("loot", []):
                    self.assertIn(i, w["items"])
                g = e.get("evolution", [])
                for k in ([g] if isinstance(g, str) else g):
                    self.assertIn(k, w["evolutions"])


class TestPack(unittest.TestCase):
    def test_packmates_bite_too_at_most_two(self):
        st = opened()
        goto(st, "z1_wilds")
        with mock.patch("random.randint", return_value=10), mock.patch("random.random", return_value=0.99):
            r = game.t_attack(st, "z1_pack0")
        self.assertEqual(len(r["pack_attacks"]), 2)
        self.assertIn("Pack ", game.dice_report([("attack", {"target": "x"}, r)]))

    def test_no_pack_no_extra_bites(self):
        st = opened()
        goto(st, "z1_deeps")
        r = game.t_attack(st, "z1_lone1")
        self.assertNotIn("pack_attacks", r)


class TestQuestLine(unittest.TestCase):
    def test_main_quest_teaches_an_ally_and_opens_the_next_zone(self):
        st = opened()
        r = turn_in(st, "z1_main")
        self.assertIn("learned", r["ally_learned"])
        self.assertIn("new_land", r)
        self.assertIn("z2_camp", st["world"]["locations"]["z1_camp"]["exits"])
        self.assertIn("z2_main", st["world"]["quests"])
        self.assertIn("Foxfire Storm", [x["name"] for x in st["world"]["allies"]["lisa"]["abilities"]])

    def test_hunt_gives_a_group_buff_and_again_a_rank(self):
        st = opened()
        turn_in(st, "z1_hunt")
        self.assertIn("collective_synapse", st["player"]["evolutions"])
        self.assertEqual(st["player"]["ally_attack"], 1)

    def test_core_quest_walks_the_core_line(self):
        st = opened()
        st["player"]["evolutions"].append("superior_magic_core")
        r = turn_in(st, "z1_core")
        self.assertIn("radiant_core", st["player"]["evolutions"])
        self.assertIn("Radiant", r["core_upgrade"])


class TestMagicItems(unittest.TestCase):
    def test_charm_works_once(self):
        st = opened()
        cid = "z1_charm0"
        st["player"]["inventory"][cid] = 2
        name = st["world"]["items"][cid]["name"]
        self.assertNotIn("error", game.t_use_item(st, name))
        self.assertIn("error", game.t_use_item(st, name))
        self.assertEqual(st["player"]["inventory"][cid], 1)


class TestSteps(unittest.TestCase):
    def test_later_steps_get_a_themed_name(self):
        st = hero(31)
        st["player"]["evolutions"] += ["acid_spit"] * 3
        s = game.step_def(st, 31)
        self.assertEqual(s["name"], "Mythical Step III: Endless Hunger")
        self.assertEqual(s["effect"]["attack_bonus"], 1)


if __name__ == "__main__":
    unittest.main()
