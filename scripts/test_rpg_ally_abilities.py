"""
test_rpg_ally_abilities.py: allies with random-chance abilities (Lisa's Spirit Fire...). No model.

    py scripts\\test_rpg_ally_abilities.py        (python3 scripts/test_rpg_ally_abilities.py on Ubuntu)
"""

import unittest
from unittest import mock
import rpg_game as game
import rpg_quests as Q
import rpg_checker as C

EFFECTS = {"damage", "daze", "guard", "heal", "focus", "bio"}


def fight(allies=("lisa",), level=1, hp=500, place="wolf_hollow", enemy="wolf"):
    st = game.new_game()
    st["player"].update(location=place, level=level, allies=list(allies))
    st["enemies"][place][enemy]["hp"] = hp
    st["player"]["hp"] = st["player"]["max_hp"] = 100              # the mocked dice hit hard: survive them
    return st


def attack(st, rnd=0.0, die=10):
    """One attack: every ability fires (rnd=0.0) or none does (rnd=0.99)."""
    with mock.patch("random.random", return_value=rnd), mock.patch("random.randint", return_value=die):
        return game.t_attack(st, "grey wolf")


class TestData(unittest.TestCase):
    def test_every_ability_is_well_formed(self):
        w = game.new_game()["world"]
        for aid, a in w["allies"].items():
            names = {x["name"] for x in a["abilities"]}
            for x in a["abilities"]:
                self.assertIn(x["effect"], EFFECTS, aid)
                self.assertTrue(0 < x["chance"] <= 100)
                if x.get("replaces"): self.assertIn(x["replaces"], names)
                if x["effect"] in ("damage", "heal"): self.assertIn("d", x["dice"])
                if x["effect"] in ("guard", "focus", "bio"): self.assertGreater(x["amount"], 0)
                Q.ability_text(x)                                   # words for the sheet work too
        for q in w["quests"].values():
            if "ally" in q.get("reward", {}): self.assertIn(q["reward"]["ally"], w["allies"])

    def test_lisa_grows_with_the_novel(self):
        st = fight()
        lisa = st["world"]["allies"]["lisa"]
        low = {x["name"] for x in Q.active_abilities(st, lisa)}
        self.assertIn("Spirit Fire", low); self.assertNotIn("Two-Tail Spirit Fire", low); self.assertNotIn("Plasma Claws", low)
        st["player"]["level"] = 11                                  # her second tail (novel ch 195-197)
        high = {x["name"] for x in Q.active_abilities(st, lisa)}
        self.assertIn("Two-Tail Spirit Fire", high); self.assertNotIn("Spirit Fire", high)   # the upgrade replaces it
        self.assertTrue({"Spectral Step", "Translucent Stealth", "Telepathic Link", "Spirit Fire Barrier", "Plasma Claws"} <= high)


class TestEffects(unittest.TestCase):
    def test_no_roll_no_ability(self):
        r = attack(fight(), rnd=0.99)
        self.assertNotIn("ally_abilities", r)

    def test_spirit_fire_adds_damage(self):
        st = fight(); st["player"]["level"] = 1
        r = attack(st, rnd=0.0)
        fire = next(a for a in r["ally_abilities"] if a["ability"] == "Spirit Fire")
        self.assertGreaterEqual(fire["damage"], 3)
        self.assertIn(fire["damage"], C.turn_facts([r])["damage"])
        self.assertIn("Spirit Fire", game.dice_report([("attack", {"target": "grey wolf"}, r)]))

    def test_daze_makes_the_creature_lose_its_strike(self):
        r = attack(fight(), rnd=0.0)
        self.assertTrue(r["enemy_lost_its_strike"])
        self.assertNotIn("enemy_attack", r)
        self.assertIn("loses its strike", game.dice_report([("attack", {"target": "grey wolf"}, r)]))

    def test_guard_raises_ac_against_the_strike(self):
        game.support.AIM_AT_OTHERS, keep = 0, game.support.AIM_AT_OTHERS   # the strike is at Halon
        self.addCleanup(setattr, game.support, "AIM_AT_OTHERS", keep)
        st = fight(allies=("lisa",))
        lisa = st["world"]["allies"]["lisa"]
        lisa["abilities"] = [x for x in lisa["abilities"] if x["name"] == "Translucent Stealth"]
        r = attack(st, rnd=0.0)
        self.assertIn("vs your AC 15", r["enemy_attack"])           # AC 12 + 3

    def test_focus_helps_only_the_next_attack(self):
        st = fight()
        lisa = st["world"]["allies"]["lisa"]
        lisa["abilities"] = [x for x in lisa["abilities"] if x["effect"] == "focus"]
        attack(st, rnd=0.0)
        self.assertEqual(st["player"]["next_attack_bonus"], 2)
        r = attack(st, rnd=0.99)                                    # used up here
        self.assertIn("+3 = 13", r["your_attack"])                  # slam +1, focus +2, d20 10
        self.assertNotIn("next_attack_bonus", st["player"])

    def test_elle_heals_but_not_beyond_max_hp(self):
        st = fight(allies=("elle",))
        st["player"]["hp"] = 5; st["player"]["max_hp"] = 20
        r = attack(st, rnd=0.0)
        heal = next(a for a in r["ally_abilities"] if a["ability"] == "Flower Mend")
        self.assertGreaterEqual(heal["healed"], 4)
        self.assertLessEqual(st["player"]["hp"], st["player"]["max_hp"])
        self.assertIn(heal["healed"], C.turn_facts([r])["HP"])

    def test_petal_spores_give_bio_mass(self):
        st = fight(allies=("elle",))
        b = st["player"]["biomass"]
        r = attack(st, rnd=0.0)
        self.assertTrue(any("biomass_gained" in a for a in r["ally_abilities"]))
        self.assertGreater(st["player"]["biomass"], b)

    def test_ability_damage_can_finish_the_creature(self):
        st = fight(hp=3)
        r = attack(st, rnd=0.0, die=1)                              # you and Lisa miss; her fire kills it
        self.assertIn("enemy", r)
        self.assertEqual(st["enemies"]["wolf_hollow"]["wolf"]["hp"], 0)
        self.assertIn("xp_gained", r)

    def test_weaver_mother_raises_every_chance(self):
        st = fight()
        st["player"]["ally_chance"] = 5
        with mock.patch("random.random", return_value=0.27), mock.patch("random.randint", return_value=10):
            r = game.t_attack(st, "grey wolf")                      # 27 < 25 + 5: Spirit Fire fires
        self.assertIn("Spirit Fire", [a["ability"] for a in r["ally_abilities"]])
        st = fight()
        with mock.patch("random.random", return_value=0.27), mock.patch("random.randint", return_value=10):
            r = game.t_attack(st, "grey wolf")
        self.assertNotIn("Spirit Fire", [a["ability"] for a in r.get("ally_abilities", [])])


class TestQuestsAndSheet(unittest.TestCase):
    def test_pip_and_elle_join_through_quests(self):
        st = game.new_game()
        st["player"]["location"] = "guild_base"
        st["quests"]["beetle_tree"] = {"status": "done", "progress": {}}
        game.t_quest(st, "accept", "pip_pride")
        st["quests"]["pip_pride"]["progress"]["kill:glass_beetle"] = 2
        self.assertEqual(game.t_quest(st, "turn_in", "pip_pride")["ally_joined"], "Pip")
        game.t_quest(st, "accept", "elle_blooms")
        st["player"]["inventory"]["healing_moss"] = 3
        self.assertEqual(game.t_quest(st, "turn_in", "elle_blooms")["ally_joined"], "Elle")
        self.assertEqual(st["player"]["allies"], ["pip", "elle"])

    def test_the_sheet_lists_abilities_and_later_ones(self):
        import rpg_web
        st = fight()
        lisa = rpg_web.sheet(st)["allies"][0]
        self.assertTrue(any(x.startswith("Spirit Fire (25%)") for x in lisa["abilities"]))
        self.assertIn("Two-Tail Spirit Fire (level 11)", lisa["later"])


if __name__ == "__main__":
    unittest.main()
