"""
test_rpg_feats.py: feats, 3.5 style (one at level 1, one every 3rd level). No model.

    py scripts\\test_rpg_feats.py        (python3 scripts/test_rpg_feats.py on Ubuntu)
"""

import unittest
import rpg_game as game
import rpg_rules as R


R.FEAT_SLOTS_ENABLED = True       # feats are retired in the hybrid rules; these tests check the 3.5 code is still sound


def at_level(level):
    st = game.new_game()
    st["player"]["xp"] = R.xp_for_level(level)
    game.level_up(st)
    return st


class TestFeats(unittest.TestCase):
    def test_retired_by_default(self):
        R.FEAT_SLOTS_ENABLED = False
        try:
            self.assertEqual(game.new_game()["player"]["feat_points"], 0)
            self.assertEqual(at_level(9)["player"]["feat_points"], 0)
        finally:
            R.FEAT_SLOTS_ENABLED = True

    def test_one_slot_at_level_1(self):
        p = game.new_game()["player"]
        self.assertEqual((p["feat_points"], p["feats"]), (1, []))

    def test_slots_come_at_3_6_9(self):
        self.assertEqual([R.feat_slots(n) for n in (1, 2, 3, 5, 6, 9)], [1, 1, 2, 2, 3, 4])
        st = game.new_game()
        st["player"]["xp"] = R.xp_for_level(3)
        self.assertIn("new_feat", game.level_up(st))
        self.assertEqual(st["player"]["feat_points"], 2)
        st2 = game.new_game()
        st2["player"]["xp"] = R.xp_for_level(2)
        self.assertNotIn("new_feat", game.level_up(st2))

    def test_take_spends_the_slot(self):
        p = game.new_game()["player"]
        r = R.take_feat(p, "great fortitude")
        self.assertEqual(r["took"], "Great Fortitude")
        self.assertEqual(p["feat_points"], 0)
        self.assertIn("error", R.take_feat(p, "iron will"))          # no slot left

    def test_saves(self):
        p = game.new_game()["player"]
        before = R.save_bonus(p, "fortitude"), R.save_bonus(p, "will")
        R.take_feat(p, "Great Fortitude")
        self.assertEqual(R.save_bonus(p, "fortitude"), before[0] + 2)
        self.assertEqual(R.save_bonus(p, "will"), before[1])

    def test_toughness_stacks(self):
        p = at_level(3)["player"]
        hp, mx = p["hp"], p["max_hp"]
        R.take_feat(p, "toughness")
        R.take_feat(p, "toughness")
        self.assertEqual((p["max_hp"], p["hp"]), (mx + 6, hp + 6))
        self.assertEqual(p["feats"], ["Toughness", "Toughness"])

    def test_weapon_focus_and_summary(self):
        p = game.new_game()["player"]
        a = R.attack_bonus(p)
        R.take_feat(p, "weapon focus (slam)")
        self.assertEqual(R.attack_bonus(p), a + 1)
        self.assertIn("Weapon Focus (slam)", R.summary(p)["feats"])

    def test_dodge_needs_dex_13(self):
        p = game.new_game()["player"]
        r = R.take_feat(p, "dodge")
        self.assertIn("DEX 13", r["error"])
        self.assertEqual(p["feat_points"], 1)                         # nothing spent
        p["abilities"]["DEX"] = 13
        ac = R.ac(p)
        R.take_feat(p, "dodge")
        self.assertEqual(R.ac(p), ac + 1)

    def test_alertness_and_skill_focus(self):
        p = at_level(3)["player"]
        spot = R.skill_total(p, "Spot")
        R.take_feat(p, "alertness")
        self.assertEqual(R.skill_total(p, "Spot"), spot + 2)
        hide = R.skill_total(p, "Hide")
        self.assertIn("error", R.take_feat(p, "skill focus"))        # which skill?
        self.assertIn("error", R.take_feat(p, "skill focus nonsense"))
        self.assertEqual(p["feat_points"], 1)
        r = R.take_feat(p, "Skill Focus hide")
        self.assertEqual(r["took"], "Skill Focus (Hide)")
        self.assertEqual(R.skill_total(p, "Hide"), hide + 3)

    def test_no_double_take_except_toughness(self):
        p = at_level(6)["player"]
        R.take_feat(p, "iron will")
        self.assertIn("error", R.take_feat(p, "iron will"))
        R.take_feat(p, "skill focus hide")
        self.assertIn("error", R.take_feat(p, "skill focus hide"))
        R.take_feat(p, "skill focus listen")                          # another skill is fine
        self.assertEqual(p["feat_points"], 0)

    def test_name_matching(self):
        self.assertEqual(R.find_feat("iron"), ("Iron Will", ""))
        self.assertEqual(R.find_feat("skill focus hide"), ("Skill Focus", "hide"))
        self.assertEqual(R.find_feat("great"), ("Great Fortitude", ""))
        self.assertEqual(R.find_feat("xyz"), (None, ""))
        self.assertEqual(R.find_feat(""), (None, ""))

    def test_choices_for_the_sheet(self):
        p = game.new_game()["player"]
        by = {c["name"]: c for c in R.feat_choices(p)}
        self.assertTrue(by["Dodge"]["locked"])
        self.assertFalse(by["Toughness"]["locked"])
        R.take_feat(p, "iron will")
        self.assertEqual({c["name"]: c for c in R.feat_choices(p)}["Iron Will"]["locked"], "already taken")

    def test_old_save_gets_the_slots_it_is_owed(self):
        st = at_level(4)
        p = st["player"]
        p.pop("feats"); p.pop("feat_points")
        game.SAVE_FILE = game.SAVE_FILE.parent / "test_feats_save.json"
        try:
            game.save_game(st)
            loaded = game.load_game(False)
        finally:
            game.SAVE_FILE.unlink(missing_ok=True)
        self.assertEqual(loaded["player"]["feat_points"], 2)          # level 1 and level 3
        self.assertEqual(loaded["player"]["feats"], [])

    def test_dice_report_mentions_the_new_feat(self):
        st = game.new_game()
        st["player"]["xp"] = R.xp_for_level(3)
        r = game.level_up(st)
        text = game.dice_report([("attack", {}, {"your_attack": "d20=15 +1 = 16 vs AC 12", "you_hit_for": 5, "enemy": "Giant Ant is defeated", "xp_gained": 10} | r)])
        self.assertIn("feat", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
