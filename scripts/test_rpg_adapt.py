"""
test_rpg_adapt.py: adaptations (code offers, the model only names, the player pays). No model.

    py scripts\\test_rpg_adapt.py        (python3 scripts/test_rpg_adapt.py on Ubuntu)
"""

import random
import unittest
import rpg_adapt as adapt
import rpg_game as game
import rpg_rules as R


class TestOffers(unittest.TestCase):
    def test_threshold_then_one_offer(self):
        st = game.new_game()
        self.assertIsNone(adapt.note(st, "hit_by", "wolf", "Grey Wolf"))
        self.assertIsNone(adapt.note(st, "hit_by", "wolf", "Grey Wolf"))
        o = adapt.note(st, "hit_by", "wolf", "Grey Wolf")
        self.assertEqual((o["name"], o["text"], o["n"], o["cost"]), ("Grey Wolf Wariness", "+2 AC against Grey Wolf", 2, 10))
        for _ in range(5):                                       # same offer waiting: no second copy
            adapt.note(st, "hit_by", "wolf", "Grey Wolf")
        self.assertEqual(len(st["player"]["offers"]), 1)

    def test_only_two_wait_at_a_time_and_steps_add_a_slot(self):
        st = game.new_game()
        for who in ("a", "b", "c"):
            for _ in range(3):
                adapt.note(st, "hit_by", who)
        self.assertEqual(len(st["player"]["offers"]), 2)
        self.assertEqual(st["player"]["pressure"]["hit_by:c"], 3)    # waits for room
        st["player"]["offer_slots"] = 1
        adapt.note(st, "hit_by", "c")
        self.assertEqual(len(st["player"]["offers"]), 3)

    def test_accept_pays_and_applies(self):
        st = game.new_game()
        p = st["player"]
        p["biomass"] = 100
        for _ in range(3):
            adapt.note(st, "fail_skill", "Climb")
        for _ in range(2):
            adapt.note(st, "fail_save", "reflex")
        climb, reflex = R.skill_total(p, "Climb"), R.save_bonus(p, "reflex")
        r = adapt.accept(st, "fail_skill:Climb")
        self.assertEqual(r["paid_bio_mass"], 10)
        self.assertEqual(R.skill_total(p, "Climb"), climb + 2)
        r = adapt.accept(st, "Hardened Reflex")                   # by name, the second costs 15
        self.assertEqual(r["paid_bio_mass"], 15)
        self.assertEqual(R.save_bonus(p, "reflex"), reflex + 2)
        self.assertEqual(p["biomass"], 100 - 25)
        self.assertEqual(p["offers"], [])
        self.assertEqual(len(p["traits"]), 2)

    def test_too_poor_changes_nothing(self):
        st = game.new_game()
        st["player"]["biomass"] = 9
        for _ in range(3):
            adapt.note(st, "fail_skill", "Hide")
        self.assertIn("costs 10", adapt.accept(st, "Practised Hide")["error"])
        self.assertEqual(len(st["player"]["offers"]), 1)
        self.assertEqual(st["player"]["biomass"], 9)

    def test_dismiss(self):
        st = game.new_game()
        for _ in range(3):
            adapt.note(st, "fail_skill", "Hide")
        self.assertEqual(adapt.dismiss(st, "fail_skill:Hide")["dismissed"], "Practised Hide")
        self.assertEqual(st["player"]["offers"], [])

    def test_size_grows_with_mythical_steps(self):
        st = game.new_game()
        st["player"]["steps_taken"] = [11]
        for _ in range(3):
            o = adapt.note(st, "fail_skill", "Hide")
        self.assertEqual(o["n"], 4)


class TestGameHooks(unittest.TestCase):
    def test_enemy_hits_make_an_offer_and_ac_applies(self):
        random.seed(5)
        st = game.new_game()
        st["player"]["hp"] = st["player"]["max_hp"] = 10 ** 6
        game.t_move(st, "mossy_path")
        offered = False
        for _ in range(60):
            r = game.t_attack(st, "ant")
            offered |= "adaptation_offered" in r
            st["enemies"]["mossy_path"]["ant"]["hp"] = 999     # keep it alive
        self.assertTrue(offered)
        st["player"]["biomass"] = 100
        adapt.accept(st, "hit_by:ant")
        self.assertEqual(st["player"]["vs_ac"]["ant"], 2)
        r = game.t_attack(st, "ant")
        self.assertIn(f"vs your AC {R.ac(st['player']) + 2}", r["enemy_attack"])

    def test_failed_skill_check_counts(self):
        st = game.new_game()
        for _ in range(3):
            r = game.t_skill_check(st, "Climb", "nearly impossible")
        self.assertIn("Practised Climb", r.get("adaptation_offered", ""))

    def test_report_line(self):
        text = game.dice_report([("skill_check", {}, {"skill": "Climb", "difficulty": "x", "roll": "r", "success": False,
                                                       "adaptation_offered": "Practised Climb"})])
        self.assertIn("ADAPTATION OFFERED: Practised Climb", text)


class TestNaming(unittest.TestCase):
    def offer_state(self):
        st = game.new_game()
        for _ in range(3):
            adapt.note(st, "hit_by", "wolf", "Grey Wolf")
        return st

    def test_model_names_it(self):
        st = self.offer_state()
        adapt.name_offers(st, lambda m: 'Sure: {"name": "Pack Awareness", "story": "The slime learned to feel the wolves coming."}')
        o = st["player"]["offers"][0]
        self.assertEqual((o["name"], o["story"]), ("Pack Awareness", "The slime learned to feel the wolves coming."))
        self.assertEqual((o["n"], o["cost"], o["text"]), (2, 10, "+2 AC against Grey Wolf"))   # numbers stay code's

    def test_bad_answers_keep_the_plain_name(self):
        for raw in ("not json at all", '{"name": "Wolf Ward 99", "story": "It gains +50 armor class."}',
                    '{"name": "' + "x" * 80 + '", "story": ""}', None):
            st = self.offer_state()
            adapt.name_offers(st, lambda m, raw=raw: raw)
            o = st["player"]["offers"][0]
            self.assertEqual(o["name"], "Grey Wolf Wariness", raw)
            self.assertEqual(o["story"], "", raw)

    def test_one_try_and_no_model(self):
        st = self.offer_state()
        calls = []
        adapt.name_offers(st, lambda m: calls.append(1) or "")
        adapt.name_offers(st, lambda m: calls.append(1) or "")
        self.assertEqual(len(calls), 1)
        st2 = self.offer_state()
        adapt.name_offers(st2, None)
        self.assertTrue(st2["player"]["offers"][0]["named"])

    def test_after_turn_without_a_model_still_works(self):
        st = self.offer_state()
        game.after_turn(st, "I hide", "You hide.")
        self.assertTrue(st["player"]["offers"][0]["named"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
