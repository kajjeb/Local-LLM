"""
test_rpg_quests.py: the bigger world: quests, allies (Lisa), locked places. No model.

    py scripts\\test_rpg_quests.py        (python3 scripts/test_rpg_quests.py on Ubuntu)
"""

import json, unittest
from unittest import mock
import rpg_game as game
import rpg_quests as Q
import rpg_checker as C


def at(place, level=1):
    st = game.new_game()
    st["player"]["location"] = place
    st["player"]["level"] = level
    return st


def act(st, action, quest=""):
    return game.t_quest(st, action, quest)


class TestWorldFile(unittest.TestCase):
    def setUp(self):
        self.w = game.new_game()["world"]

    def test_every_exit_exists_and_leads_back(self):
        L = self.w["locations"]
        for k, v in L.items():
            for x in v["exits"]:
                self.assertIn(x, L, f"{k} -> {x}")
                self.assertIn(k, L[x]["exits"], f"{x} has no way back to {k}")

    def test_every_place_can_be_reached_from_the_spawn(self):
        L, seen, todo = self.w["locations"], set(), ["spawn_pool"]
        while todo:
            k = todo.pop()
            if k not in seen:
                seen.add(k)
                todo += L[k]["exits"]
        self.assertEqual(seen, set(L))

    def test_loot_items_and_requirements_exist(self):
        w = self.w
        for k, v in w["locations"].items():
            for i in v.get("items", []):
                self.assertIn(i, w["items"])
            for e in v["enemies"]:
                for i in e.get("loot", []):
                    self.assertIn(i, w["items"], e["id"])
            for key, val in v.get("requires", {}).items():
                self.assertIn(key, ("level", "quest", "ally", "item"))
                if key == "quest": self.assertIn(val, w["quests"])
                if key == "ally": self.assertIn(val, w["allies"])
                if key == "item": self.assertIn(val, w["items"])

    def test_creature_ids_are_unique_in_a_place(self):
        for k, v in self.w["locations"].items():
            ids = [e["id"] for e in v["enemies"]]
            self.assertEqual(len(ids), len(set(ids)), k)

    def test_quests_are_complete(self):
        w = self.w
        for qid, q in w["quests"].items():
            self.assertIn(q["at"], w["locations"], qid)
            npcs = [n.split(" (")[0] for n in w["locations"][q["at"]].get("npcs", [])]
            self.assertIn(q["giver"], npcs, f"{qid}: {q['giver']} is not at {q['at']}")
            kinds = {e.get("kind", e["id"]) for l in w["locations"].values() for e in l["enemies"]}
            for g in q["goals"]:
                if "kill" in g: self.assertIn(g["kill"], kinds, qid)
                if "bring" in g:
                    self.assertIn(g["bring"], w["items"], qid)
                    dropped = {i for l in w["locations"].values() for e in l["enemies"] for i in e.get("loot", [])}
                    rewarded = {i for r in w["quests"].values() for i in r.get("reward", {}).get("items", [])}
                    self.assertIn(g["bring"], dropped | rewarded | {i for l in w["locations"].values() for i in l.get("items", [])}, qid)
            r = q.get("reward", {})
            self.assertTrue(all(i in w["items"] for i in r.get("items", [])))
            if "ally" in r: self.assertIn(r["ally"], w["allies"])


class TestQuests(unittest.TestCase):
    def test_lisa_offers_her_test_here_and_only_here(self):
        self.assertEqual([q["id"] for q in game.t_look(at("fox_clearing"))["quests"]["offered_here"]], ["lisa_test"])
        self.assertEqual(game.t_look(at("mossy_path"))["quests"]["offered_here"], [])
        self.assertIn("error", act(at("mossy_path"), "accept", "lisa_test"))   # she is not here

    def test_accept_then_kill_a_goblin_counts_only_after_accepting(self):
        st = at("goblin_trail")
        st["enemies"]["goblin_trail"]["goblin_scout"]["hp"] = 1
        with mock.patch("random.randint", return_value=20):
            game.t_attack(st, "goblin scout")                   # killed before the quest: no credit
        st = at("fox_clearing")
        act(st, "accept", "lisa_test")
        self.assertIn("error", act(st, "turn_in", "lisa_test"))   # goal not done
        game.t_move(st, "goblin trail")
        st["enemies"]["goblin_trail"]["goblin_scout"]["hp"] = 1
        with mock.patch("random.randint", return_value=20):
            game.t_attack(st, "goblin scout")
        game.t_move(st, "fox clearing")
        r = act(st, "turn_in", "lisa_test")
        self.assertEqual(r["quest_done"], "Lisa's Test")
        self.assertEqual(r["ally_joined"], "Lisa")
        self.assertEqual(r["xp_gained"], 500)
        self.assertEqual(st["player"]["allies"], ["lisa"])
        self.assertIn("error", act(st, "turn_in", "lisa_test"))    # only once

    def test_bring_goal_takes_the_item_from_the_bag(self):
        st = at("meeting_clearing")
        st["quests"]["lisa_test"] = {"status": "done", "progress": {}}
        self.assertEqual(act(st, "accept", "stone for the elf")["accepted"], "A Stone for the Elf")
        self.assertIn("error", act(st, "turn_in", "aeliana_stone"))
        st["player"]["inventory"]["goblin_mana_stone"] = 1
        r = act(st, "turn_in", "aeliana_stone")
        self.assertEqual(r["items_received"], ["Thalendor Pass"])
        self.assertNotIn("goblin_mana_stone", st["player"]["inventory"])
        self.assertEqual(st["player"]["inventory"]["thalendor_pass"], 1)

    def test_quest_needs_its_requirements(self):
        st = at("meeting_clearing")                                # Lisa's test not done
        r = act(st, "accept", "aeliana_stone")
        self.assertIn("error", r)
        self.assertEqual(game.t_look(st)["quests"]["offered_here"], [])

    def test_reward_levels_you_up_and_the_trait_applies(self):
        st = at("yrneha_tower", level=4)
        st["player"]["xp"] = 9000
        act(st, "accept", "a quiet aura")
        st["quests"]["yrneha_lesson"]["progress"]["kill:copper_wolf"] = 1
        r = act(st, "turn_in", "yrneha_lesson")
        self.assertEqual(r["level_up"], 5)
        self.assertEqual(r["new_trait"], "Energy Contraction (Hide +3, Move Silently +2)")
        self.assertEqual(st["player"]["skill_bonus"]["Hide"], 3)

    def test_list_and_bad_action(self):
        st = at("fox_clearing")
        self.assertEqual(act(st, "list")["offered_here"][0]["id"], "lisa_test")
        self.assertIn("error", act(st, "fly"))
        self.assertIn("error", act(st, "accept", "nonsense"))


class TestLockedPlaces(unittest.TestCase):
    def test_thalendor_needs_the_pass(self):
        st = at("meeting_clearing")
        r = game.t_move(st, "thalendor gate")
        self.assertIn("error", r)
        self.assertEqual(st["player"]["location"], "meeting_clearing")
        st["player"]["inventory"]["thalendor_pass"] = 1
        self.assertEqual(game.t_move(st, "thalendor gate")["moved_to"], "Thalendor Gate")

    def test_level_gate_and_ally_gate(self):
        st = at("chameleon_grove")
        self.assertIn("error", game.t_move(st, "serpent_crevice"))
        st["player"]["level"] = 3
        self.assertIn("moved_to", game.t_move(st, "serpent_crevice"))
        st = at("mythlorien_depths", level=6)
        self.assertIn("error", game.t_move(st, "beetle tree"))      # Lisa not with you
        st["player"]["allies"] = ["lisa"]
        self.assertIn("moved_to", game.t_move(st, "beetle tree"))

    def test_guild_base_opens_when_the_beetle_quest_is_done(self):
        st = at("beetle_tree_gate", level=6)
        self.assertIn("error", game.t_move(st, "astralis base"))
        st["quests"]["beetle_tree"] = {"status": "done", "progress": {}}
        self.assertIn("moved_to", game.t_move(st, "astralis base"))

    def test_the_map_shows_only_known_places(self):
        import rpg_web
        names = [m["name"] for m in rpg_web.sheet(game.new_game())["map"]]
        self.assertIn("Spawn Pool", names)
        self.assertNotIn("The Web's Heart", names)


class TestQuickButtons(unittest.TestCase):
    def test_the_sheet_has_what_the_buttons_need(self):
        import rpg_web
        sh = rpg_web.sheet(at("fox_clearing"))
        self.assertIn("manual", sh)
        L = sh["look"]
        self.assertTrue({"creatures", "items_here", "exits", "quests", "people", "safe"} <= set(L))
        self.assertEqual(L["quests"]["offered_here"][0]["id"], "lisa_test")


class TestAllyAndCreatures(unittest.TestCase):
    def test_lisa_strikes_after_your_blow(self):
        st = at("mossy_path")
        st["player"]["allies"] = ["lisa"]
        with mock.patch("random.randint", return_value=20):
            game.t_attack(st, "giant ant")
        self.assertEqual(st["enemies"]["mossy_path"]["ant"]["hp"], 0)
        st = at("wolf_hollow")
        st["player"]["allies"] = ["lisa"]
        with mock.patch("random.randint", return_value=1):             # you miss, and a 1 is a miss for Lisa too
            r = game.t_attack(st, "grey wolf")
        self.assertEqual(r["ally_attacks"][0]["who"], "Lisa")
        self.assertNotIn("hit_for", r["ally_attacks"][0])
        self.assertEqual(r["ally_hit_for"], 0)

    def test_ally_damage_is_in_the_truth_the_checker_knows(self):
        st = at("wolf_hollow")
        st["player"]["allies"] = ["lisa"]
        st["enemies"]["wolf_hollow"]["wolf"]["hp"] = 500              # survives, so Lisa gets her swing
        with mock.patch("random.randint", return_value=15):
            r = game.t_attack(st, "grey wolf")
        self.assertEqual(r["ally_attacks"][0]["who"], "Lisa")
        self.assertIn(r["ally_hit_for"], C.turn_facts([r])["damage"])
        self.assertIn("Lisa:", game.dice_report([("attack", {"target": "grey wolf"}, r)]))

    def test_two_slugs_with_one_name_can_both_be_fought_and_absorbed(self):
        st = at("swamp_edge")
        for k in ("swamp_slug_1", "swamp_slug_2"):
            st["enemies"]["swamp_edge"][k]["hp"] = 0
        self.assertIn("absorbed", game.t_absorb(st, "swamp slug"))
        self.assertIn("absorbed", game.t_absorb(st, "swamp slug"))     # the second one, not the first again
        self.assertIn("error", game.t_absorb(st, "swamp slug"))
        st = at("swamp_edge")
        st["enemies"]["swamp_edge"]["swamp_slug_1"]["hp"] = 0
        e, _ = game.enemy_here(st, "swamp slug")
        self.assertEqual(e["id"], "swamp_slug_2")                      # attacks pick one that is alive

    def test_mana_stone_gives_bio_mass(self):
        st = at("fox_clearing")
        st["player"]["inventory"]["mana_stone"] = 1
        b = st["player"]["biomass"]
        r = game.t_use_item(st, "mana stone")
        self.assertEqual(st["player"]["biomass"], b + 12)
        self.assertEqual(r["biomass_gained"], 12)

    def test_kills_and_absorbs_count_by_kind(self):
        st = at("swamp_edge")
        st["quests"]["kroak_slugs"] = {"status": "active", "progress": {}}
        for k in ("swamp_slug_1", "swamp_slug_2"):
            st["enemies"]["swamp_edge"][k]["hp"] = 1
        with mock.patch("random.randint", return_value=20):
            game.t_attack(st, "swamp_slug_1")
            game.t_attack(st, "swamp_slug_2")
        self.assertEqual(st["quests"]["kroak_slugs"]["progress"]["kill:swamp_slug"], 2)
        self.assertTrue(Q.complete(st, "kroak_slugs"))


class TestOldSaves(unittest.TestCase):
    def test_an_old_save_gets_the_new_world(self):
        st = game.new_game()
        old = json.loads(json.dumps(st))
        for k in ("quests", "allies"):
            old["world"].pop(k)
        old.pop("quests")
        old["player"].pop("allies")
        for k in [k for k in old["world"]["locations"] if k not in ("spawn_pool", "mossy_path", "wolf_hollow", "fox_clearing", "bear_ridge")]:
            del old["world"]["locations"][k]; del old["enemies"][k]; del old["ground"][k]
        old["world"]["locations"]["fox_clearing"]["exits"] = ["mossy_path", "bear_ridge"]
        game.add_new_world(old)
        self.assertIn("goblin_trail", old["world"]["locations"])
        self.assertIn("goblin_trail", old["enemies"])
        self.assertIn("goblin_trail", old["world"]["locations"]["fox_clearing"]["exits"])
        self.assertEqual(old["player"]["allies"], [])
        self.assertEqual(game.t_move({**old, "player": {**old["player"], "location": "fox_clearing"}}, "goblin trail")["moved_to"], "Goblin Trail")

    def test_status_and_prompt_mention_allies_and_quests(self):
        st = at("fox_clearing")
        st["player"]["allies"] = ["lisa"]
        st["quests"]["lisa_test"] = {"status": "active", "progress": {}}
        s = game.status(st)
        self.assertEqual(s["allies"], ["Lisa"])
        self.assertEqual(s["active_quests"], ["Lisa's Test"])
        self.assertIn("quest tool", game.system_prompt(st))


if __name__ == "__main__":
    unittest.main()
