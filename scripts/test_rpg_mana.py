"""Mana and the magic skills (no model needed): py scripts/test_rpg_mana.py"""

import random, unittest
import rpg_game as game
import rpg_mana as mana


def fight(*evos, foe="ant", place="mossy_path"):
    """A fresh Halon on the Mossy Path holding these evolutions, against one Giant Ant."""
    state = game.new_game()
    p = state["player"]
    p["location"] = place
    for key in evos:
        game.add_rank(state, key)
    p["hp"] = p["max_hp"] = 500                    # no dying in the middle of a test
    state["enemies"][place][foe]["hp"] = 500
    return state


class Mana(unittest.TestCase):
    def setUp(self):
        random.seed(1)

    def test_none_without_a_magic_core(self):
        s = fight()
        self.assertEqual(mana.max_mana(s["player"]), 0)
        self.assertNotIn("mana", game.status(s))
        self.assertIn("Magic Core", game.t_cast(s, "ice_spike", "ant")["error"])

    def test_pool_grows_with_the_core_and_doubles_at_the_step(self):
        s = fight("magic_core")
        p = s["player"]
        self.assertEqual(mana.max_mana(p), 15)
        game.add_rank(s, "magic_core")
        self.assertEqual(mana.max_mana(p), 17)
        for _ in range(9):
            game.add_rank(s, "magic_core")
        self.assertEqual(mana.max_mana(p), 15 + 20 + 30)
        p["steps_taken"] = [11]
        self.assertEqual(mana.max_mana(p), 130)

    def test_ice_spike_spends_mana_and_runs_out(self):
        s = fight("magic_core")
        for _ in range(3):
            r = game.t_cast(s, "ice spike", "ant")
            self.assertIn("your_attack", r)
            self.assertIn("enemy_attack", r)                   # the creature answers
        self.assertEqual(mana.mana(s["player"]), 3)
        self.assertIn("costs 4 Mana", game.t_cast(s, "ice_spike", "ant")["error"])

    def test_glue_takes_two_strikes(self):
        s = fight("magic_core", "selective_viscosity")
        live = s["enemies"]["mossy_path"]["ant"]
        random.seed(3)
        for _ in range(20):
            mana.refill(s["player"])
            r = game.t_cast(s, "glue", "ant")
            if "glued fast" in r["effect"]:
                break
        self.assertNotIn("enemy_attack", r)
        self.assertEqual(live["stuck"], 1)
        self.assertNotIn("enemy_attack", game.t_attack(s, "ant"))
        self.assertIn("enemy_attack", game.t_attack(s, "ant"))

    def test_web_weakens_and_drains(self):
        s = fight("magic_core", "magical_weaving")
        ant = s["world"]["locations"]["mossy_path"]["enemies"][0]
        r = game.t_cast(s, "web", "ant")
        self.assertIn(f"{ant['attack'] - 2:+d} =", r["enemy_attack"])
        self.assertEqual(r["mana_drained"], 1)
        self.assertEqual(mana.mana(s["player"]), 15 - 5 + 1)
        self.assertIn(f"vs AC {ant['ac'] - 2}", game.t_attack(s, "ant")["your_attack"])
        self.assertIn("already", game.t_cast(s, "web", "ant")["error"])
        game.t_move(s, "spawn_pool")
        self.assertNotIn("web", s["enemies"]["mossy_path"]["ant"])

    def test_recovery(self):
        s = fight("magic_core")
        p = s["player"]
        mana.spend(p, 12)
        self.assertEqual(game.t_move(s, "spawn_pool")["mana_back"], 1)
        p["biomass"] = 10
        self.assertEqual(game.t_recover_mana(s, 2)["mana_back"], 4)
        self.assertEqual(p["biomass"], 8)
        game.t_move(s, "mossy_path")
        s["enemies"]["mossy_path"]["ant"]["hp"] = 0
        self.assertEqual(game.t_absorb(s, "ant")["mana_back"], 3)      # a quarter of 15
        game.t_move(s, "spawn_pool")
        game.t_rest(s)
        self.assertEqual(mana.mana(p), 15)

    def test_old_save_loses_the_always_on_bonus_once(self):
        s = game.new_game()
        p = s["player"]
        old = s["world"]["evolutions"]["magical_weaving"]
        new = dict(old)
        old = s["world"]["evolutions"]["magical_weaving"] = dict(old, effect={"skill:Climb": 2, "skill:Hide": 2})
        before = dict(p.get("skill_adapt", {})), game.R.skill_total(p, "Climb")
        game.add_rank(s, "magical_weaving")
        self.assertEqual(game.R.skill_total(p, "Climb"), before[1] + 2)
        for _ in range(2):
            game.become_skill(s, "magical_weaving", new)
        self.assertEqual(game.R.skill_total(p, "Climb"), before[1])
        self.assertEqual(p["evolutions"].count("magical_weaving"), 1)

    def test_the_six_later_skills_need_their_evolution(self):
        s = fight("magic_core")
        self.assertEqual(mana.known(s["player"]), ["ice_spike"])
        for key in ("pigment_mimicry", "explosive_steps", "mark_of_rupture", "wind_blade", "holy_light", "vacuum_detonation"):
            s = fight("magic_core", key)
            self.assertIn(key, mana.known(s["player"]))
            self.assertEqual(s["world"]["evolutions"][key]["effect"], {})
            r = game.t_cast(s, key, "ant")
            self.assertEqual(r["mana_paid"], mana.SKILLS[key][1], key)
            self.assertIn(r["skill"], game.dice_report([("cast", {"skill": key}, r)]))

    def test_mimicry_sets_up_the_next_slam(self):
        s = fight("magic_core", "pigment_mimicry")
        p = s["player"]
        r = game.t_cast(s, "vanish", "ant")
        ant = s["world"]["locations"]["mossy_path"]["enemies"][0]
        self.assertIn(f"your AC {game.R.ac(p) + 6}", r["enemy_attack"])
        self.assertEqual((p["next_attack_bonus"], p["next_damage_bonus"]), (4, 5))
        game.t_attack(s, ant["id"])
        self.assertNotIn("next_damage_bonus", p)

    def test_mark_doubles_one_hit(self):
        live = {"hp": 100, "marked": 2}
        self.assertEqual((mana.wound(live, 7), mana.wound(live, 7), live["hp"]), (16, 7, 77))

    def test_vacuum_stops_the_strike_unless_braced(self):
        s = fight("magic_core", "vacuum_detonation")
        seen = set()
        for _ in range(40):
            mana.refill(s["player"])
            s["enemies"]["mossy_path"]["ant"]["hp"] = 500
            r = game.t_cast(s, "vacuum", "ant")
            braced = "braces" in r["effect"]
            self.assertEqual("enemy_attack" in r, braced)
            seen.add(braced)
        self.assertEqual(seen, {True, False})

    def test_holy_light_heals_and_burns_the_corrupted(self):
        s = fight("magic_core", "holy_light")
        p = s["player"]
        p.update(hp=10, allies=["lisa"], ally_hurt={"lisa": 9})
        r = game.t_cast(s, "holy light", "ant")
        self.assertIn("you heal", r["effect"])
        self.assertIn("Lisa heals", r["effect"])
        self.assertNotIn("burns", r["effect"])
        s["world"]["locations"]["mossy_path"]["enemies"][0]["kind"] = "root_mutant"
        mana.refill(p)
        self.assertIn("burns", game.t_cast(s, "holy", "ant")["effect"])

    def test_report_and_tools(self):
        s = fight("magic_core")
        args, r = game.run_tool(s, "cast", '{"skill": "ice_spike", "target": "ant"}')
        text = game.dice_report([("cast", args, r)])
        self.assertIn("Ice Spike on Giant Ant (4 Mana)", text)
        self.assertIn("Enemy:", text)
        self.assertEqual(game.action_needed("cast ice spike at the ant"), "cast")
        self.assertEqual(game.action_needed("I use my web on the ant"), "cast")
        self.assertEqual(game.action_needed("I attack the ant"), "attack")
        self.assertEqual(game.manual_call(s, "cast ice_spike ant")["skill"], "Ice Spike")


if __name__ == "__main__":
    unittest.main()
