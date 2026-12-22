"""
test_rpg_mythical.py: Mythical Step (class feature at levels 11, 21...) and rank 21 traits. No model.

    py scripts\\test_rpg_mythical.py        (python3 scripts/test_rpg_mythical.py on Ubuntu)
"""

import random
import unittest
import rpg_game as game
import rpg_rules as R


def at_level(level, biomass=10 ** 6):
    st = game.new_game()
    st["player"]["xp"] = R.xp_for_level(level)
    game.level_up(st)
    st["player"]["biomass"] = biomass
    return st


class TestSteps(unittest.TestCase):
    def test_not_before_level_11(self):
        st = at_level(10)
        self.assertEqual([s["available"] for s in game.class_steps(st)], [False, False])
        self.assertIn("level 11", game.take_class_step(st)["error"])

    def test_success_gives_the_gains_and_charges(self):
        for seed in range(100):                              # find a seed where the save succeeds
            random.seed(seed)
            st2 = at_level(11)
            hp_before = st2["player"]["max_hp"]
            r = game.take_class_step(st2, "bulwark")
            if r["success"]:
                break
        self.assertTrue(r["success"])
        p = st2["player"]
        self.assertEqual(p["biomass"], 10 ** 6 - 1000)
        self.assertEqual(p["absorb_pct"], 50)
        self.assertEqual(p["offer_slots"], 1)
        self.assertEqual(p["max_hp"], hp_before + 10 + 20)           # the step's +10 and Bulwark's +20
        self.assertEqual(p["steps_taken"], [11])
        self.assertIn("Mythical Step", [t["name"] for t in p["traits"]])
        self.assertIn("error", game.take_class_step(st2))    # level 21 not reached

    def test_failure_costs_a_quarter_and_needs_a_rest(self):
        for seed in range(200):
            random.seed(seed)
            st = at_level(11, 4000)
            st["player"]["abilities"]["CON"] = 1             # a hopeless save: only a natural 20 passes
            r = game.take_class_step(st, "bulwark")
            if not r["success"]:
                break
        self.assertEqual(r["lost_bio_mass"], 1000)
        self.assertEqual(st["player"]["biomass"], 3000)
        self.assertNotIn("steps_taken", st["player"])
        self.assertIn("rest", game.take_class_step(st, "bulwark")["error"])
        self.assertTrue(st["player"].get("step_failed"))
        game.t_rest(st)                                      # the Spawn Pool is safe
        self.assertNotIn("step_failed", st["player"])

    def test_too_poor(self):
        st = at_level(11, 999)
        self.assertIn("costs 1000", game.take_class_step(st, "bulwark")["error"])
        self.assertEqual(st["player"]["biomass"], 999)

    def test_repeats_at_21(self):
        random.seed(1)
        st = at_level(21, 10 ** 7)
        st["player"]["abilities"]["CON"] = 40                # make the saves safe
        a = game.take_class_step(st, "stalker")
        b = game.take_class_step(st, "tank")
        self.assertEqual((a["step"], b["step"]), ("Mythical Step", "Mythical Step II"))
        self.assertEqual(st["player"]["steps_taken"], [11, 21])
        self.assertEqual(st["player"]["absorb_pct"], 100)
        self.assertEqual([s["taken"] for s in game.class_steps(st)], [True, True])

    def test_absorb_bonus_applies(self):
        st = game.new_game()
        st["player"]["absorb_pct"] = 50
        game.t_move(st, "mossy_path")
        st["enemies"]["mossy_path"]["ant"]["hp"] = 0
        base = st["world"]["locations"]["mossy_path"]["enemies"][0]["biomass"]
        r = game.t_absorb(st, "ant")
        self.assertEqual(r["biomass_gained"], base + base * 50 // 100)

    def test_old_save_gets_the_table(self):
        st = game.new_game()
        st["world"].pop("class_steps")
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_mythical_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        self.assertEqual(len(game.class_steps(loaded)), 2)


class TestForms(unittest.TestCase):
    def take(self, form, level=11):
        for seed in range(100):
            random.seed(seed)
            st = at_level(level)
            r = game.take_class_step(st, form)
            if r.get("success"):
                return st, r
        raise AssertionError("no seed passed the save")

    def test_must_choose_a_form_and_nothing_is_rolled(self):
        st = at_level(11)
        r = game.take_class_step(st)
        self.assertIn("choose a form", r["error"])
        self.assertEqual(set(r["forms"]), {"bulwark", "stalker", "mender"})
        self.assertIn("choose a form", game.take_class_step(st, "wizard")["error"])
        self.assertEqual((st["player"]["biomass"], st["player"].get("step_failed")), (10 ** 6, None))

    def test_bulwark(self):
        st = at_level(11)
        p = st["player"]
        ac, con = R.ac(p), p["abilities"]["CON"]
        st, r = self.take("Bulwark Form")                    # the full name works too
        p = st["player"]
        self.assertEqual(r["form"], "Bulwark Form")
        self.assertEqual((R.ac(p), p["abilities"]["CON"]), (ac + 4, con + 2))   # +1 armor from the race phase
        self.assertEqual(p["step_forms"], {"11": "bulwark"})
        self.assertIn("Bulwark Form", [t["name"] for t in p["traits"]])

    def test_stalker_attacks_better(self):
        base = at_level(11)["player"]
        st, _ = self.take("stalk")                            # a short start of the id works
        p = st["player"]
        self.assertEqual(R.attack_bonus(p), R.attack_bonus(base) + 2)
        self.assertEqual(R.damage_bonus(p), R.damage_bonus(base) + 3)
        self.assertEqual(R.skill_total(p, "Hide"), R.skill_total(base, "Hide") + 4)

    def test_mender_heals_better(self):
        st, _ = self.take("mender")
        self.assertEqual(game.heal_per_bio(st["player"]), 4)
        st["player"]["evolutions"].append("biomass_healing")
        self.assertEqual(game.heal_per_bio(st["player"]), 2 + 4)

    def test_sheet_view_shows_the_forms(self):
        st = at_level(11)
        step = game.class_steps(st)[0]
        self.assertEqual([f["id"] for f in step["forms"]], ["bulwark", "stalker", "mender"])
        self.assertGreaterEqual(len(game.class_steps(st)[1]["forms"]), 2)  # level 21: paths made by code

    def test_old_save_took_the_step_without_a_form(self):
        st = at_level(11)
        p = st["player"]
        p["steps_taken"] = [11]                              # a step taken before forms existed
        self.assertTrue(game.class_steps(st)[0]["needs_form"])
        bio = p["biomass"]
        self.assertIn("choose one of", game.choose_form(st, "wizard")["error"])
        r = game.choose_form(st, "mender")
        self.assertEqual(r["form"], "Mender Form")
        self.assertEqual(p["biomass"], bio)                  # free
        self.assertFalse(game.class_steps(st)[0]["needs_form"])
        self.assertIn("error", game.choose_form(st, "mender"))             # only once

    def test_choose_form_with_nothing_waiting(self):
        self.assertIn("error", game.choose_form(game.new_game(), "bulwark"))


class TestPaths(unittest.TestCase):
    def player(self, **ranks):
        p = game.new_game()["player"]
        for k, n in ranks.items():
            p["evolutions"] += [k] * n
        return p

    def test_offers_the_themes_you_grew(self):
        import rpg_paths as paths
        p = self.player(hardened_membrane=6, dense_core=4, acid_spit=2, biomass_regen=1)
        forms = paths.generate_forms(p, 21)
        self.assertEqual(list(forms), ["tank", "hunter", "healer"])          # 10, 2, 1 ranks: most first
        p = self.player(efficient_digestion=9, biomass_healing=3)
        self.assertEqual(list(paths.generate_forms(p, 21)), ["devourer", "healer"])

    def test_a_new_character_still_gets_two_paths(self):
        import rpg_paths as paths
        self.assertEqual(list(paths.generate_forms(self.player(), 21)), ["tank", "hunter"])
        self.assertEqual(list(paths.generate_forms(self.player(acid_spit=1), 21)), ["hunter", "tank"])

    def test_numbers_grow_with_the_step_and_the_ranks(self):
        import rpg_paths as paths
        small = paths.path("tank", 2, 4)["effect"]
        big = paths.path("tank", 3, 20)["effect"]
        self.assertEqual((small["natural_armor"], small["max_hp"]), (2, 24))
        self.assertEqual((big["natural_armor"], big["max_hp"]), (3, 50))
        self.assertEqual(paths.path("devourer", 2, 10)["effect"]["absorb_bonus"], 6)
        self.assertGreater(paths.path("hunter", 2, 20)["effect"]["damage_bonus"], paths.path("hunter", 2, 0)["effect"]["damage_bonus"])

    def test_generated_steps_scale(self):
        import rpg_paths as paths
        self.assertEqual([paths.generated_step(lv)["cost"] for lv in (31, 41, 51)], [10 ** 5, 10 ** 6, 10 ** 7])
        self.assertEqual([paths.generated_step(lv)["difficulty"] for lv in (31, 41, 61)], ["heroic", "nearly impossible", "nearly impossible"])
        self.assertEqual(paths.generated_step(31)["name"], "Mythical Step III")

    def test_step_31_in_play_and_the_choice_is_remembered(self):
        for seed in range(100):
            random.seed(seed)
            st = at_level(31, 10 ** 9)
            p = st["player"]
            p["abilities"]["CON"] = 40
            p["evolutions"] += ["hardened_membrane"] * 5 + ["biomass_healing"] * 2
            game.take_class_step(st, "bulwark")
            game.take_class_step(st, "tank")
            r = game.take_class_step(st, "tank")
            if r.get("success"):
                break
        self.assertEqual(p["steps_taken"], [11, 21, 31])
        self.assertEqual(p["step_forms"], {"11": "bulwark", "21": "tank", "31": "tank"})
        self.assertIn("Bulwark Aspect III", [t["name"] for t in p["traits"]])
        steps = game.class_steps(st)
        self.assertEqual([s["level"] for s in steps], [11, 21, 31])
        p["evolutions"] += ["acid_spit"] * 30                         # growing something else later changes nothing
        self.assertEqual(game.class_steps(st)[2]["form"], "tank")
        self.assertEqual([f["name"] for f in game.class_steps(st)[2]["forms"]], ["Bulwark Aspect III"])

    def test_no_step_beyond_your_level(self):
        st = at_level(30)
        self.assertEqual([s["level"] for s in game.class_steps(st)], [11, 21])
        st["player"]["steps_taken"] = [11, 21]
        self.assertIn("level 31", game.take_class_step(st)["error"])


class TestRank21(unittest.TestCase):
    def test_every_evolution_has_traits_at_11_and_21(self):
        for k, e in game.new_game()["world"]["evolutions"].items():
            self.assertEqual(sorted(e["qualitative"]), ["11", "21"], k)

    def test_rank_21_trait(self):
        st = game.new_game()
        st["player"]["biomass"] = 10 ** 12
        names = []
        for _ in range(21):
            r = game.t_evolve(st, "acid_spit")
            if r["qualitative_trait"]:
                names.append(r["qualitative_trait"].split(" (")[0])
        self.assertEqual(names, ["Corrosive Film", "Dissolving Strike"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
