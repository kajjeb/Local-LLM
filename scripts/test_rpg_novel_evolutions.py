"""
test_rpg_novel_evolutions.py: the evolutions taken from the novel (prey gives evolutions, Weaver Mother). No model.

    py scripts\\test_rpg_novel_evolutions.py        (python3 scripts/test_rpg_novel_evolutions.py on Ubuntu)
"""

import unittest
from unittest import mock
import rpg_game as game
import rpg_paths as paths
import rpg_quests as Q

KEYS = {"natural_armor", "max_hp", "damage_bonus", "attack_bonus", "absorb_bonus", "heal_bonus",
        "regen_bonus", "ally_attack", "ally_damage", "ally_chance", "step_save", "free_rank_chance", "absorb_xp_pct"}


def good_effect(e):
    return all(k in KEYS or k.startswith(("ability:", "skill:")) for k in e)


def at(place):
    st = game.new_game()
    st["player"]["location"] = place
    return st


class TestWorldEvolutions(unittest.TestCase):
    def setUp(self):
        self.w = game.new_game()["world"]

    def test_every_evolution_has_known_effects_and_two_rank_traits(self):
        for k, v in self.w["evolutions"].items():
            self.assertTrue(good_effect(v["effect"]), k)
            self.assertEqual(set(v["qualitative"]), {"11", "21"}, k)
            for q in v["qualitative"].values():
                self.assertTrue(good_effect(q["effect"]), k)
            self.assertIn(k, paths.THEME_OF, f"{k} has no theme for the Mythical Step paths")

    def test_skill_effects_name_real_skills(self):
        import rpg_rules as R
        for k, v in self.w["evolutions"].items():
            for e in [v["effect"]] + [q["effect"] for q in v["qualitative"].values()]:
                for key in e:
                    if key.startswith("skill:"):
                        self.assertIn(key[6:], R.SKILLS, f"{k}: {key}")

    def test_prey_and_fusion_references_exist(self):
        for loc in self.w["locations"].values():
            for e in loc["enemies"]:
                gifts = e.get("evolution", [])
                for g in ([gifts] if isinstance(gifts, str) else gifts):
                    self.assertIn(g, self.w["evolutions"])
                    if not e.get("player"):          # players only give ranks of what you already hold (Predator)
                        self.assertTrue(self.w["evolutions"][g].get("from_prey"), e["id"])
        for f in self.w["fusions"].values():
            for parent in f["parents"]:
                self.assertIn(parent, self.w["evolutions"])


class TestPreyGivesEvolutions(unittest.TestCase):
    def test_a_from_prey_evolution_is_hidden_and_cannot_be_bought(self):
        st = at("mossy_path")
        st["player"]["biomass"] = 999
        self.assertNotIn("reinforced_exoskeleton", game.t_evolve(st, "list")["available"])
        self.assertIn("error", game.t_evolve(st, "reinforced exoskeleton"))
        self.assertIn("structural_stability", game.t_evolve(st, "list")["available"])    # the book's first shop

    def test_absorbing_an_ant_gives_the_exoskeleton_once(self):
        st = at("mossy_path")
        st["enemies"]["mossy_path"]["ant"]["hp"] = 0
        na = st["player"].get("natural_armor", 0)
        r = game.t_absorb(st, "giant ant")
        self.assertIn("Reinforced Exoskeleton", r["new_evolution"])
        self.assertEqual(st["player"]["evolutions"], ["reinforced_exoskeleton"])
        self.assertEqual(st["player"]["natural_armor"], na + 1)
        st["enemies"]["mossy_path"]["ant"].update(hp=0, absorbed=False)
        with mock.patch("random.random", return_value=0.99):                 # no lucky free rank this time
            self.assertNotIn("new_evolution", game.t_absorb(st, "giant ant"))     # already held
        self.assertEqual(st["player"]["evolutions"].count("reinforced_exoskeleton"), 1)

    def test_after_you_hold_it_you_can_buy_more_ranks(self):
        st = at("mossy_path")
        st["player"]["evolutions"].append("pack_instinct")
        st["player"]["biomass"] = 100
        self.assertEqual(game.t_evolve(st, "pack instinct")["rank"], 2)

    def test_the_first_mana_stone_starts_a_magic_core(self):
        st = at("fox_clearing")
        st["player"]["inventory"]["mana_stone"] = 2
        r = game.t_use_item(st, "mana stone")
        self.assertIn("Magic Core", r["new_evolution"])
        r2 = game.t_use_item(st, "mana stone")
        self.assertNotIn("new_evolution", r2)
        self.assertEqual(st["player"]["evolutions"].count("magic_core"), 2)     # a later stone: a free rank

    def test_the_wolf_the_rabbit_and_the_queen_give_theirs(self):
        for place, eid, evo in (("wolf_hollow", "wolf", "pack_instinct"),
                                ("clover_meadow", "explosive_rabbit_1", "explosive_steps"),
                                ("queen_chamber", "glass_queen", "hive_mother")):
            st = at(place)
            st["enemies"][place][eid]["hp"] = 0
            self.assertIn("new_evolution", game.t_absorb(st, eid), eid)
            self.assertIn(evo, st["player"]["evolutions"])


class TestMoreFromTheNotes(unittest.TestCase):
    def test_the_elite_kobold_gives_two_evolutions(self):
        st = at("mythlorien_depths")
        st["enemies"]["mythlorien_depths"]["elite_kobold"]["hp"] = 0
        r = game.t_absorb(st, "elite kobold")
        self.assertIn("Mark Of Rupture", r["new_evolution"]); self.assertIn("Obsidian Scales", r["new_evolution"])
        self.assertEqual(st["player"]["evolutions"], ["mark_of_rupture", "obsidian_scales"])

    def test_obsidian_exoskeleton_is_a_fusion_at_rank_3(self):
        st = at("fox_clearing")
        p = st["player"]
        p["evolutions"] += ["reinforced_exoskeleton"] * 3 + ["obsidian_scales"] * 3
        p["biomass"] = 1000
        self.assertTrue(next(x for x in game.fusion_options(st) if x["id"] == "obsidian_exoskeleton")["ready"])
        game.fuse(st, "obsidian_exoskeleton")
        self.assertEqual(p["evolutions"].count("obsidian_exoskeleton"), 1)

    def test_the_life_seed_gives_natural_energy_core_and_it_helps_allies(self):
        st = at("fox_clearing")
        st["player"]["inventory"]["basic_life_seed"] = 1
        r = game.t_use_item(st, "basic life seed")
        self.assertIn("Natural Energy Core", r["new_evolution"])
        self.assertEqual((st["player"]["ally_chance"], st["player"]["ally_damage"]), (3, 1))

    def test_aelianas_gift_is_the_harmonizer(self):
        st = at("meeting_clearing")
        st["quests"]["lisa_test"] = {"status": "done", "progress": {}}
        game.t_quest(st, "accept", "aeliana_stone")
        st["player"]["inventory"]["goblin_mana_stone"] = 1
        r = game.t_quest(st, "turn_in", "aeliana_stone")
        self.assertIn("Harmonizer", r["new_evolution"])

    def test_the_beetle_quest_pays_a_life_seed(self):
        w = game.new_game()["world"]
        self.assertIn("basic_life_seed", w["quests"]["beetle_tree"]["reward"]["items"])

    def test_swamp_slugs_give_poison_and_the_new_creatures_exist(self):
        st = at("swamp_edge")
        st["enemies"]["swamp_edge"]["swamp_slug_1"]["hp"] = 0
        self.assertIn("Poison Production", game.t_absorb(st, "swamp_slug_1")["new_evolution"])
        w = game.new_game()["world"]
        ids = {e["id"] for l in w["locations"].values() for e in l["enemies"]}
        self.assertTrue({"elite_kobold", "ocelot", "elite_rabbit"} <= ids)


class TestWeaverMother(unittest.TestCase):
    def test_fusion_at_rank_3_and_allies_get_stronger(self):
        st = at("fox_clearing")
        p = st["player"]
        p["evolutions"] += ["hive_mother"] * 3 + ["magical_weaving"] * 3
        p["biomass"] = 1000
        f = next(x for x in game.fusion_options(st) if x["id"] == "weaver_mother")
        self.assertTrue(f["ready"])
        game.fuse(st, "weaver_mother")
        self.assertEqual(p["evolutions"].count("weaver_mother"), 1)
        st = at("wolf_hollow")
        st["player"]["allies"] = ["lisa"]
        st["enemies"]["wolf_hollow"]["wolf"]["hp"] = 500
        st["player"]["ally_attack"] = 5
        with mock.patch("random.randint", return_value=10):
            r = game.t_attack(st, "grey wolf")
        self.assertIn("+8 = 18", r["ally_attacks"][0]["attack"])      # 3 base + 5 Weaver Mother, d20 = 10


if __name__ == "__main__":
    unittest.main()
