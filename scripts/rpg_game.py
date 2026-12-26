"""
rpg_game.py: Level 5, step 1. A tiny AI role-playing game on a local model.

The big idea: **Python owns the game, the model only tells the story.**
  - The game state (HP, Bio-Mass, place, evolutions...) lives in a JSON save file.
  - The model can't write numbers into it. It can only call *tools* (look, move,
    attack, absorb, evolve, rest, skill_check, saving_throw, roll_dice). Each tool
    checks the rules first (d20 rules in the style of D&D 3.5, see rpg_rules.py)
    and refuses anything not allowed ("there is no wolf here").
  - Dice are real random numbers rolled by Python, so the model can't cheat.
  - The model then narrates what the tools returned.

It is the same loop as mini_harness.py, plus a save file and a chat loop.
Standard library only: nothing to install. Talks to LM Studio on this PC.

    py scripts/rpg_game.py --manual                 # no model: you press the buttons
    py scripts/rpg_game.py --model gpt-oss-20b      # the model is the game master
    py scripts/rpg_game.py --model gpt-oss-20b --new   # start over
    py scripts/rpg_web.py --model gpt-oss-20b       # same game in a browser, sheet beside the chat
    py scripts/rpg_game.py --model gpt-oss-20b --lore-every 3   # lorebook summary every 3 turns (to test)

(`py` on Windows, `python3` on Ubuntu.)
"""

import argparse, json, pathlib, random, re, sys, time, urllib.error, urllib.request
import rpg_rules as R      # the d20 maths (3.5 SRD style)
import rpg_checker as checker   # checks the numbers in each story
import rpg_lorebook as lore
import rpg_adapt as adapt
import rpg_paths as paths     # long-term memory: summaries + lorebook cards
import rpg_quests as quests
import rpg_shop as shop
import rpg_mana as mana
import rpg_support as support
import rpg_frontier as frontier   # quests, allies (Lisa), locked places

HERE = pathlib.Path(__file__).parent
WORLD_FILE = HERE / "rpg_worlds" / "slime_forest.json"
SAVE_FILE = HERE / "rpg_saves" / "save.json"      # rpg_saves/ is in .gitignore
MAX_STEPS = 8          # tool calls per turn, so a confused model can't loop forever
KEEP_TURNS = 6         # how many past turns the model sees (its short-term memory)
ASK_TRIES = 3          # tries per model call when LM Studio can't read the model's answer
LOG_LINES = 12         # how many recent game events go into every prompt

# ---------------------------------------------------------------- game state

def crowd(locations):
    """More creatures to meet. Wherever an ordinary creature lives, there are two more of its kind
    than the world file lists: the elites, bosses, players and packs stay as written. Copies keep
    the "kind", so quests count any of them. Safe to repeat. Our choice, not the book's."""
    for loc in locations.values():
        foes = loc.get("enemies", [])
        if any(e.get("copy") for e in foes):
            continue
        kinds = {}
        for e in foes:
            if not (e.get("player") or e.get("pack") or e.get("rarity") in ("rare", "epic", "legendary")):
                kinds.setdefault(e.get("kind", e["id"]), e)
        for kind, e in kinds.items():
            foes.extend(json.loads(json.dumps(e)) | {"id": f"{e['id']}_{n}x", "kind": kind, "copy": True} for n in (1, 2))
    return locations


def new_game():
    world = json.loads(WORLD_FILE.read_text(encoding="utf-8"))
    crowd(world["locations"])
    p = json.loads(json.dumps(world["player"]))           # a fresh copy
    p["max_hp"] = p["cls"]["hit_die"] + R.mod(p["abilities"]["CON"])   # level 1: full hit die
    p["hp"] = p["max_hp"]
    p["feats"], p["feat_points"] = [], R.feat_slots(1)    # feats are retired (hybrid rules): 0 slots
    p["allies"] = []
    state = {"world": world, "player": p, "turn": 0, "log": [], "chat": [], "quests": {},
             "enemies": {}}            # enemies[place][id] = {"hp":.., "absorbed":..}
    for place, loc in world["locations"].items():
        state["enemies"][place] = {e["id"]: {"hp": e["hp"], "absorbed": False}
                                   for e in loc["enemies"]}
        state.setdefault("ground", {})[place] = list(loc.get("items", []))   # things lying around
    return state


def load_game(fresh, path=None):
    path = path or SAVE_FILE                     # other games have their own file: rpg_saves.py
    if path.exists() and not fresh:
        state = json.loads(path.read_text(encoding="utf-8"))
        if "abilities" in state["player"]:
            if "items" not in state["world"]:             # save from before the inventory: add it
                fresh = new_game()
                state["world"] = fresh["world"]
                state["ground"] = fresh["ground"]
                state["player"].setdefault("inventory", {})
            fresh_evos = json.loads(WORLD_FILE.read_text(encoding="utf-8"))["evolutions"]
            state["world"]["class_steps"] = json.loads(WORLD_FILE.read_text(encoding="utf-8"))["class_steps"]   # no state in it: always current
            state["world"]["fusions"] = json.loads(WORLD_FILE.read_text(encoding="utf-8"))["fusions"]   # recipes: no state in them
            for k, v in fresh_evos.items():                         # evolutions added since the save was made
                state["world"]["evolutions"].setdefault(k, v)
            for k, v in state["world"]["evolutions"].items():      # save from before rank-11 traits: add them
                for rank, q in fresh_evos.get(k, {}).get("qualitative", {}).items():
                    v.setdefault("qualitative", {}).setdefault(rank, q)
            for k, field in (("passive_digestion", "text"), ("sacred_light_core", "text"), ("sacred_light_core", "from_prey")):
                state["world"]["evolutions"][k][field] = fresh_evos[k][field]                   # reworded
            add_new_world(state)                          # bigger world: new places, quests, allies, items
            p = state["player"]
            if "feats" not in p:                          # save from before feats: give the slots owed
                p["feats"], p["feat_points"] = [], R.feat_slots(p["level"])
            if "skill_points" in p:                       # save from before Bio-Mass skills: points become Bio-Mass
                p["biomass"] += 4 * p.pop("skill_points")
            if p.get("feat_points") and not R.FEAT_SLOTS_ENABLED:    # unspent feat slots too (20 Bio-Mass each)
                p["biomass"] += 20 * p["feat_points"]
                p["feat_points"] = 0
            weaken_acid_spit(state, fresh_evos["acid_spit"])
            for k in mana.SKILL_EVOLUTIONS:
                become_skill(state, k, fresh_evos[k])
            restore_fused_parents(state)
            auto_fuse(state, {})                          # a save that already holds both halves
            toughen(state, state["player"]["location"])
            return state
        print("(old save from before the d20 rules: starting a new game)")
    return new_game()


def weaken_acid_spit(state, new):
    """Acid Spit is not a skill of the book and gave too much damage, so it was cut down (2026-12-26).
    A save from before that goes back to rank 1 and gets the Bio-Mass of the higher ranks back."""
    old, p = state["world"]["evolutions"]["acid_spit"], state["player"]
    if old["effect"] == new["effect"]:
        return
    ranks = p["evolutions"].count("acid_spit")
    if ranks:
        traits = [q for q in old.get("qualitative", {}).values() if q["name"] in [t["name"] for t in p["traits"]]]
        p["traits"] = [t for t in p["traits"] if t["name"] not in [q["name"] for q in traits]]
        lost = effect_total(old["effect"], ranks)["damage_bonus"] + sum(q["effect"].get("damage_bonus", 0) for q in traits)
        R.apply_effect(p, {"damage_bonus": effect_total(new["effect"], 1)["damage_bonus"] - lost})
        for _ in range(ranks - 1):
            p["evolutions"].remove("acid_spit")
        free = state.get("stone_ranks", {}).get("acid_spit", 0)          # ranks from mana stones cost nothing
        refund = sum(rank_cost(old, r) for r in range(2, ranks - free + 1))
        p["biomass"] += refund
        log(state, f"Acid Spit was weakened: back to rank 1, {refund} Bio-Mass returned")
    state["world"]["evolutions"]["acid_spit"] = json.loads(json.dumps(new))


def become_skill(state, key, new):
    """Magic evolutions are now skills that cost Mana (the book's split), so their always-on bonus
    goes away. Ranks stay, and so do the rank 11/21 traits."""
    old, p = state["world"]["evolutions"][key], state["player"]
    if old["effect"] != new["effect"]:
        ranks = p["evolutions"].count(key)
        if ranks:
            R.apply_effect(p, {k: -v for k, v in effect_total(old["effect"], ranks).items()})
            log(state, f"{key.replace('_', ' ').title()} is now a skill that costs Mana")
    state["world"]["evolutions"][key] = json.loads(json.dumps(new))


def add_new_world(state):
    """Places, quests, allies and items have no state in them (creature HP and the things on
    the ground are kept apart), so a save always takes them fresh from the world file. Places
    added since the save was made get their creatures and ground items."""
    fresh = json.loads(WORLD_FILE.read_text(encoding="utf-8"))
    w = state["world"]
    for key in ("locations", "items", "quests", "allies"):
        w[key] = fresh.get(key, {})
    crowd(w["locations"])
    for place, loc in w["locations"].items():
        mine = state["enemies"].setdefault(place, {})
        for e in loc["enemies"]:
            mine.setdefault(e["id"], {"hp": e["hp"], "absorbed": False})
        state.setdefault("ground", {}).setdefault(place, list(loc.get("items", [])))
    state.setdefault("quests", {})
    state["player"].setdefault("allies", [])
    frontier.apply(state)
    adapt.stack_traits(state["player"])
    if "ground_timers" not in state:            # older save: what you left lying around starts the clock now
        state["ground_timers"] = []
        for place, lying in state["ground"].items():
            placed = list(w["locations"].get(place, {}).get("items", []))
            for i in lying:
                if i in placed:
                    placed.remove(i)
                else:
                    state["ground_timers"].append([place, i, state["turn"]])


def save_game(state, path=None):
    path = path or SAVE_FILE
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(state, indent=1), encoding="utf-8")


def log(state, text):
    state["log"].append(f"turn {state['turn']}: {text}")
    state["log"] = state["log"][-50:]


def roll(dice):
    """'2d4' or '1d6+1' -> (list of rolls, total)."""
    dice, _, plus = dice.lower().partition("+")
    n, s = (int(x) for x in dice.split("d"))
    rolls = [random.randint(1, s) for _ in range(n)]
    return rolls, sum(rolls) + int(plus or 0)


def status(state):
    p = state["player"]
    items = state["world"]["items"]
    load = R.load_info(p, items)
    carrying = {items[i]["name"]: n for i, n in p.get("inventory", {}).items()}
    magic = {"mana": f"{mana.mana(p)}/{mana.max_mana(p)}",
             "mana_skills": [mana.SKILLS[k][0] for k in mana.known(p)]} if mana.max_mana(p) else {}
    team = {}
    if p.get("allies"):
        team["ally_hp"] = {state["world"]["allies"][a]["name"]: f"{support.hp(p, a)}/{support.max_hp(p, a)}" for a in p["allies"]}
    if p.get("support") or p.get("clones"):
        team["support"] = [f"{support.POWERS[s['power']][0]} on {state['world']['allies'][s['ally']]['name']}"
                           for s in p.get("support", [])] + ([f"{p['clones']} clone(s)"] if p.get("clones") else [])
    if support.known(p):
        team["support_powers"] = [support.POWERS[k][0] for k in support.known(p)]
    return R.summary(p) | magic | team | {"place": state["world"]["locations"][p["location"]]["name"],
                           "carrying": carrying or "nothing", "coins": shop.money(p.get("coins", 0)),
                           "allies": [state["world"]["allies"][a]["name"] for a in p.get("allies", [])] or "none",
                           "active_quests": [q["name"] for k, q in state["world"].get("quests", {}).items()
                                             if state.get("quests", {}).get(k, {}).get("status") == "active"] or "none",
                           "load": f"{load['category']}, {load['weight']:g} of {load['heavy_max']} lb max"}


def refresh_load(state):
    """Keep the skill penalty for a heavy load up to date (R.skill_total reads it)."""
    p = state["player"]
    p["load_penalty"] = R.load_info(p, state["world"]["items"])["penalty"]


def find_item(ids, text, items):
    """Pick an item id from a list by id or by (part of) its name."""
    t = text.lower().strip().replace(" ", "_")
    for i in ids:
        if t in (i, items[i]["name"].lower().replace(" ", "_")):
            return i
    for i in ids:
        if t and (t in i or t in items[i]["name"].lower().replace(" ", "_")):
            return i
    return None


def status_line(state):
    p = state["player"]
    magic = f" | Mana {mana.mana(p)}/{mana.max_mana(p)}" if mana.max_mana(p) else ""
    return (f"[HP {p['hp']}/{p['max_hp']}{magic} | AC {R.ac(p)} | Bio-Mass {p['biomass']} "
            f"| Level {p['level']} | XP {p['xp']}/{R.xp_for_level(p['level'] + 1)} "
            f"| {status(state)['place']}]")


def enemy_here(state, target, want="alive"):
    """Find an enemy at the player's place by id or name. Returns (info, live) or None.
    Several creatures may share a name (two Swamp Slugs): `want` picks one that fits the action,
    "alive" for attacks, "corpse" for absorbing, else the first match."""
    place = state["player"]["location"]
    found = [(e, state["enemies"][place][e["id"]])
             for e in state["world"]["locations"][place]["enemies"]
             if target.lower().strip() in (e["id"], e["name"].lower())]
    for e, live in found:
        if (want == "alive" and live["hp"] > 0) or (want == "corpse" and live["hp"] <= 0 and not live["absorbed"]):
            return e, live
    return found[0] if found else None

# ---------------------------------------------------------------- the tools
# Every tool checks the rules, changes the state, and returns a dict that the
# model reads. "error" means: refused, nothing changed.

def t_look(state):
    p = state["player"]
    opened = frontier.check(state)
    refresh_respawns(state, p["location"])
    loc = state["world"]["locations"][p["location"]]
    names = state["world"]["locations"]
    foes = []
    for e in loc["enemies"]:
        live = state["enemies"][p["location"]][e["id"]]
        if not live["absorbed"]:
            foes.append({"id": e["id"], "name": e["name"],
                         "state": "alive" if live["hp"] > 0 else "defeated, can be absorbed"}
                        | ({"rarity": e["rarity"]} if e.get("rarity", "common") != "common" else {})
                        | ({"player": True} if e.get("player") else {})
                        | ({"pack": True} if e.get("pack") else {}))
    news = {"new_land": f"The frontier is open: a road leads from the Thalendor Gate to the {opened}"} if opened else {}
    return news | {"place": loc["name"], "description": loc["text"], "safe": loc["safe"],
            "exits": {x: names[x]["name"] for x in loc["exits"]},
            "creatures": foes, "people": loc.get("npcs", []),
            "quests": quests.here(state), "shop": shop.look(state),
            "items_here": [state["world"]["items"][i]["name"] for i in state["ground"][p["location"]]],
            "you": status(state)}


# The world answers a hero who has grown past it. A hero of ordinary strength for a creature's level
# (slam 8.5 + level/2, AC 15 + level/2, HP 10 + 7 x level) meets the creature as the world file has it.
# A stronger one meets a tougher one: more HP, a surer strike, a harder bite. Only partly, so what
# you grind for still counts, and creatures far below you stay easy. Our rule, not the book's.
TOUGH_FROM = 5          # the first creatures are never touched
TOUGH_BELOW = 5         # creatures more than this many levels under you stay as they are
TOUGH_HP = 0.75         # share of your extra damage that becomes creature HP (at most +200%)
TOUGH_ATTACK = 6        # most it can add to the creature's attack
TOUGH_BITE = 1.5        # most extra damage, as a multiple of the creature's average hit
TOUGH_BOSS = 0.5        # bosses are already hard: they grow half as much


def toughness(p, e):
    """(HP, attack, damage) added to this creature for this hero."""
    lv = e.get("level", 1)
    if lv < TOUGH_FROM or p["level"] - lv > TOUGH_BELOW:
        return 0, 0, 0
    share = TOUGH_BOSS if e.get("rarity") in ("epic", "legendary") or e.get("respawn_turns", 0) >= 60 else 1
    edge = max(0.0, (3.5 + R.damage_bonus(p)) / (8.5 + lv // 2) - 1)
    hp = int(e["hp"] * min(2.0, TOUGH_HP * edge) * share)
    attack = int(max(0, min(TOUGH_ATTACK, R.ac(p) - (15 + lv // 2))) * share)
    dice = re.match(r"(\d+)d(\d+)\+?(\d*)", e["damage"])
    average = int(dice[1]) * (int(dice[2]) + 1) / 2 + int(dice[3] or 0)
    bite = int(average * max(0.0, min(TOUGH_BITE, p["max_hp"] / (10 + 7 * lv) - 1)) * share)
    return hp, attack, bite


def harder_bite(damage, extra):
    dice, _, flat = damage.partition("+")
    return f"{dice}+{int(flat or 0) + extra}" if extra else damage


def toughen(state, place):
    """Set the creatures of a place to the hero's measure. The world file's numbers are kept in
    "base", so this is safe to repeat. A wounded creature keeps the HP it has left."""
    if re.match(r"z\d+_", place):                             # frontier zones are built to your measure already
        return
    p = state["player"]
    for e in state["world"]["locations"][place]["enemies"]:
        base = e.setdefault("base", {k: e[k] for k in ("hp", "attack", "damage", "enraged") if k in e})
        hp, attack, bite = toughness(p, e | base)
        e.update(hp=base["hp"] + hp, attack=base["attack"] + attack, damage=harder_bite(base["damage"], bite))
        if "enraged" in base:
            angry = dict(base["enraged"])
            if "attack" in angry:
                angry["attack"] += attack
            if "damage" in angry:
                angry["damage"] = harder_bite(angry["damage"], bite)
            e["enraged"] = angry
        live = state["enemies"][place][e["id"]]
        old = live.get("max", base["hp"])
        if live["hp"] > 0 and old != e["hp"]:                 # untouched: the new full HP; wounded: what is left
            live["hp"] = e["hp"] if live["hp"] == old else min(live["hp"], e["hp"])
        live["max"] = e["hp"]


def refresh_respawns(state, place):
    """Enemies keep coming (grinding is part of the game, as in the novel): a defeated creature is
    replaced after its "respawn_turns" game turns (default 5; elites 20, bosses 60).
    Loot you left on the ground stays. Called when you arrive, look or fight."""
    now = state["turn"]
    toughen(state, place)
    for e in state["world"]["locations"][place]["enemies"]:
        live = state["enemies"][place][e["id"]]
        if live["hp"] > 0 and not live["absorbed"]:
            continue
        down = live.setdefault("down_turn", now)               # old saves: the clock starts when first seen
        if now - down >= e.get("respawn_turns", 5) or (live["absorbed"] and e.get("respawns")):
            live.update(hp=e["hp"], max=e["hp"], absorbed=False)
            unbind(live)
            live.pop("down_turn", None)


def revive(state):
    """After a rest the ordinary creatures are all back. Bosses and players keep their own clocks."""
    for place, loc in state["world"]["locations"].items():
        for e in loc["enemies"]:
            live = state["enemies"][place][e["id"]]
            if e.get("player") or e.get("rarity") in ("epic", "legendary") or e.get("respawn_turns", 5) >= 60:
                continue
            if live["hp"] <= 0 or live["absorbed"]:
                live.update(hp=e["hp"], max=e["hp"], absorbed=False)
                unbind(live)
                live.pop("down_turn", None)


def xp_for_kill(p, e):
    """XP shrinks when the creature is far below you (3.5 does the same), so ants can't level you forever:
    up to 2 levels below you: full, 3-4 below: half, 5-6: a quarter, 7+: a tenth. Bio-Mass is not reduced."""
    if e.get("player"):                                        # killing a player gives no EXP (book ch 110)
        return 0
    gap = p["level"] - e.get("level", p["level"])
    return e["xp"] if gap <= 2 else e["xp"] // 2 if gap <= 4 else e["xp"] // 4 if gap <= 6 else e["xp"] // 10


def t_move(state, to):
    p = state["player"]
    loc = state["world"]["locations"][p["location"]]
    names = {k: v["name"].lower() for k, v in state["world"]["locations"].items()}
    dest = next((k for k in loc["exits"] if to.lower().strip() in (k, names[k])), None)
    if not dest:
        return {"error": f"can't go to '{to}' from here", "exits": loc["exits"]}
    shut = quests.place_locked(state, dest)
    if shut:
        return {"error": shut}
    for live in state["enemies"][p["location"]].values():     # glue and webs end when you leave
        unbind(live)
    support.end_all(p)
    p["location"] = dest
    step_mana = mana.recover(p, 1)
    quests.record(state, "visit", dest)
    refresh_respawns(state, dest)
    log(state, f"moved to {state['world']['locations'][dest]['name']}")
    seen = state.setdefault("visited", [p["location"]])        # for the map (the log only keeps recent lines)
    if dest not in seen:
        seen.append(dest)
    return {"moved_to": state["world"]["locations"][dest]["name"]} | ({"mana_back": step_mana} if step_mana else {}) | t_look(state)


def confirm_crit(bonus, ac):
    """3.5 critical hit: a natural 20 is only a THREAT. Roll d20 + the same bonus again;
    if that also beats AC, the hit is critical (double damage). Returns (confirmed, text)."""
    d = random.randint(1, 20)
    ok = d != 1 and (d == 20 or d + bonus >= ac)      # natural 1 misses, natural 20 succeeds
    return ok, f"confirm d20={d} {bonus:+d} = {d + bonus} vs AC {ac}: " + ("CRITICAL" if ok else "not confirmed")


def pack_strikes(state, e, out):
    """Creatures of one pack fight together: after your blow the others bite too (at most two,
    so a fight stays readable; a "swarm" like the Beetle Tree's all bite). Regeneration is paid once per round, by the creature you fight."""
    place = state["player"]["location"]
    mates = [o for o in state["world"]["locations"][place]["enemies"]
             if e.get("pack") and o.get("pack") == e["pack"] and o["id"] != e["id"]
             and state["enemies"][place][o["id"]]["hp"] > 0]
    for o in mates if e.get("swarm") else mates[:2]:
        if "you_died" in out or state["player"]["location"] != place:
            break
        res = {"ally_guard": out.get("ally_guard", 0)}
        enemy_strikes(state, o, res, regen_on=False)
        res.pop("ally_guard")
        out.setdefault("pack_attacks", []).append({"who": o["name"]} | res)
        if "you_died" in res:
            out["you_died"] = res["you_died"]


def enemy_strikes(state, e, out, regen_on=True):
    """The enemy's answer after your action (an attack or a heal): one swing at you, then your
    Bio-Mass Regeneration (if you evolved it) pays its upkeep. Fills `out`, may kill you."""
    p = state["player"]
    if (aim := support.pick_target(p)) is not None:
        strike_other(state, e, aim, out)
    else:
        strike_halon(state, e, out)
    for aid, got in support.drip(p):
        out.setdefault("drip", []).append(f"{state['world']['allies'][aid]['name']} +{got} HP for 1 Bio-Mass")
    log(state, f"fought {e['name']}, your HP {p['hp']}")
    if p["hp"] > 0 and regen_on:
        regen = regen_round(state)
        if regen:
            out |= regen
    if p["hp"] <= 0:
        out |= die(state, e["name"])


def strike_other(state, e, aim, out):
    """The creature goes for an ally or a clone instead of Halon."""
    p = state["player"]
    d = random.randint(1, 20)
    ac = 12 + p["level"] // 2
    name = "a clone" if aim == "clone" else state["world"]["allies"][aim]["name"]
    out["enemy_attack"] = f"d20={d} {e['attack']:+d} = {d + e['attack']} vs {name}'s AC {ac}"
    out["enemy_target"] = name
    if d != 1 and (d == 20 or d + e["attack"] >= ac):
        if aim == "clone":
            p["clones"] -= 1
            out["ally_hurt"] = "a clone is destroyed"
            return
        taken, left = support.hurt(p, aim, roll(e["damage"])[1])
        out["ally_hurt"] = f"{name} takes {taken} damage, " + (f"{left} HP left" if left else "and is knocked out until you rest")
    else:
        out["enemy_missed"] = True


def strike_halon(state, e, out):
    p = state["player"]
    d = random.randint(1, 20)                                 # the enemy strikes back
    ac = (R.ac(p) + min(adapt.MAX_VS_AC, p.get("vs_ac", {}).get(e["id"], 0)) + out.get("ally_guard", 0)   # adaptation, ally ability,
          + out.get("unseen_ac", 0)                                                            # Pigment Mimicry
          + (p.get("ally_ward", 0) if support.standing(p) else 0))                      # group buff
    out["enemy_attack"] = f"d20={d} {e['attack']:+d} = {d + e['attack']} vs your AC {ac}"
    if d != 1 and (d == 20 or d + e["attack"] >= ac):
        _, dmg = roll(e["damage"])
        if d == 20:                                           # the enemy threatens a critical too
            crit, out["enemy_crit_check"] = confirm_crit(e["attack"], ac)
            dmg *= 2 if crit else 1
        p["hp"] = max(0, p["hp"] - dmg)
        out["enemy_hit_you_for"] = dmg
        offer = adapt.note(state, "hit_by", e["id"], e["name"])      # being hurt again and again: pressure
        if offer:
            out["adaptation_offered"] = offer["name"]
    else:
        out["enemy_missed"] = True

def evo_rank(p, key):
    return p["evolutions"].count(key)


def digest_rate(p):
    """Passive Digestion: Bio-Mass released per passing turn from prey still in your body
    (2 per rank, same soft cap as other ranks, so the rank-11/21 traits are already in it)."""
    return 2 * eff_rank(p, "passive_digestion")


def passive_digest(state, name="move"):
    """Called after each action that lets time pass. Releases the leftovers of absorbed prey;
    bounded by what you ate, so walking back and forth can't farm it."""
    p = state["player"]
    rank = eff_rank(p, "passive_digestion")
    if not rank:
        return {}
    got = min(p.get("undigested", 0), digest_rate(p))      # leftovers of prey you absorbed
    p["undigested"] = p.get("undigested", 0) - got
    if name in STEP_TOOLS:                                   # and a small steady trickle from the body itself
        got += 1 + rank // 3
    if got <= 0:
        return {}
    p["biomass"] += got
    log(state, f"passive digestion: +{got} Bio-Mass")
    return {"digested_bio_mass": got}


def heal_per_bio(p):
    """HP restored per Bio-Mass spent on Biomass Healing: 2 per rank, plus trait bonuses."""
    return 2 * eff_rank(p, "biomass_healing") + p.get("heal_bonus", 0)


def regen_round(state):
    """Biomass Regeneration: each fight round it burns 1 Bio-Mass to restore HP equal to its
    rank (plus trait bonus). Stops by itself when you have no Bio-Mass or are at full HP."""
    p = state["player"]
    rank = eff_rank(p, "biomass_regen")
    if not rank or p.get("regen_off") or p["biomass"] < 1 or p["hp"] >= p["max_hp"]:
        return {}
    gain = min(rank + p.get("regen_bonus", 0), p["max_hp"] - p["hp"])
    p["biomass"] -= 1
    p["hp"] += gain
    log(state, f"regeneration: +{gain} HP for 1 Bio-Mass")
    return {"regen_hp": gain, "regen_paid": 1}


def set_regen(state, word):
    """The PLAYER switches Biomass Regeneration off or on (the sheet button or /regen), never the model."""
    p = state["player"]
    word = word.lower().strip()
    if word not in ("", "on", "off"):
        return {"error": "use /regen on or /regen off"}
    if word:
        p["regen_off"] = word == "off"
        log(state, f"switched Biomass Regeneration {word}")
    return {"regen": "off" if p.get("regen_off") else "on", "have_it": p["evolutions"].count("biomass_regen") > 0}


def fighting_as(e, live):
    """The creature as it fights now: a boss with "enraged" numbers uses them at half HP or less."""
    return e | e["enraged"] if e.get("enraged") and 0 < live["hp"] <= e["hp"] // 2 else e


def t_biomass_heal(state, amount):
    """Biomass Healing: spend Bio-Mass to close wounds. Takes your action: if a creature here
    is still alive, it gets its swing at you. Spends only what is needed."""
    p = state["player"]
    per = heal_per_bio(p)
    if not evo_rank(p, "biomass_healing"):
        return {"error": "you haven't evolved Biomass Healing"}
    amount = int(amount)
    if amount < 1:
        return {"error": "spend at least 1 Bio-Mass"}
    if p["hp"] >= p["max_hp"]:
        return {"error": "you are already at full HP"}
    if p["biomass"] < 1:
        return {"error": "you have no Bio-Mass"}
    need = -(-(p["max_hp"] - p["hp"]) // per)                 # round up
    spent = min(amount, need, p["biomass"])
    gain = min(spent * per, p["max_hp"] - p["hp"])
    p["biomass"] -= spent
    p["hp"] += gain
    log(state, f"biomass healing: +{gain} HP for {spent} Bio-Mass")
    out = {"healed": gain, "paid_bio_mass": spent, "hp_per_bio_mass": per}
    foes = [(e, live) for e in state["world"]["locations"][p["location"]]["enemies"]
            for live in [state["enemies"][p["location"]][e["id"]]] if live["hp"] > 0]
    if foes:                                                   # healing takes your action
        enemy_turn(state, *foes[0], out)
    return out | {"you": status(state)}


def t_attack(state, target):
    """One round of melee, 3.5 style: d20 + attack bonus vs AC. Natural 20 always hits and
    is a threat: a confirmation roll makes it a critical hit (double damage); natural 1 always misses."""
    refresh_respawns(state, state["player"]["location"])
    found = enemy_here(state, target)
    if not found:
        return {"error": f"no '{target}' here"}
    e, live = found
    if live["hp"] <= 0:
        return {"error": f"{e['name']} is already defeated"}
    p = state["player"]
    out = {}
    d, atk = random.randint(1, 20), R.attack_bonus(p) + p.pop("next_attack_bonus", 0)   # an ally's "focus" is used up here
    calm = fighting_as(e, live) is e
    ac = webbed(e, live)["ac"]
    out["your_attack"] = f"d20={d} {atk:+d} = {d + atk} vs AC {ac}"
    if d != 1 and (d == 20 or d + atk >= ac):
        dmg = slam_damage(p)
        note = ""
        if d == 20:                                           # a threat: roll again to confirm (3.5)
            crit, out["crit_check"] = confirm_crit(atk, ac)
            dmg, note = (dmg * 2, " (critical hit, double damage)") if crit else (dmg, " (natural 20, not confirmed, normal damage)")
        dmg = mana.wound(live, dmg)
        out["you_hit_for"] = f"{dmg}{note}" if note else dmg
    else:
        out["you_missed"] = True
    return finish_round(state, e, live, calm, out)


def finish_round(state, e, live, calm, out):
    """What follows your blow or your skill: allies strike, then the creature falls or answers."""
    p = state["player"]
    if live["hp"] > 0 and (p.get("allies") or p.get("clones")):   # your allies strike too (Lisa...)
        quests.ally_strikes(state, webbed(e, live), live, out)
    if live["hp"] <= 0:
        out["enemy"] = f"{e['name']} is defeated; you can absorb it"
        quests.record(state, "kill", e.get("kind", e["id"]))
        gained = xp_for_kill(p, e)
        p["xp"] += gained
        out["xp_gained"] = gained
        if e.get("player"):
            out["xp_note"] = "killing a player gives no EXP (book ch 110); absorb the body for Bio-Mass and the Predator title"
        elif gained < e["xp"]:
            out["xp_note"] = "reduced: this creature is far below your level"
        if e.get("coins"):                                        # people carry coins, beasts don't (book ch 55)
            p["coins"] = p.get("coins", 0) + e["coins"]
            out["coins_found"] = shop.money(e["coins"])
        live["down_turn"] = state["turn"]                       # the respawn clock
        if e.get("kind") == "sovereign":                        # the end of the known notes
            state["frontier_open"] = True
        loot = e.get("loot", [])
        if loot:                                              # it drops where it fell: pick it up
            state["ground"][p["location"]].extend(loot)
            start_timers(state, p["location"], loot)
            out["loot_dropped"] = [state["world"]["items"][i]["name"] for i in loot]
        log(state, f"defeated {e['name']} (+{gained} XP)")
        out |= level_up(state)
        pack_strikes(state, e, out)
        return out | {"you": status(state)}
    out["enemy_hp_left"] = live["hp"]
    if calm and fighting_as(e, live) is not e:                # second stage: said once
        out["enemy_changes"] = e["enraged"]["text"]
        log(state, f"{e['name']} entered its second stage")
    enemy_turn(state, e, live, out)
    pack_strikes(state, fighting_as(e, live), out)
    return out | {"you": status(state)}


def slam_damage(p):
    """One slam's damage. An ambush (Pigment Mimicry) is spent by it."""
    _, dmg = roll("1d6")
    return max(1, dmg + R.damage_bonus(p) + p.pop("next_damage_bonus", 0))


def unbind(live):
    live.pop("stuck", None)
    live.pop("web", None)
    live.pop("marked", None)


def webbed(e, live):
    """The creature's numbers while a web holds it."""
    w = live.get("web")
    return e | {"attack": e["attack"] - w["attack"], "ac": e["ac"] - w["ac"]} if w else e


def enemy_turn(state, e, live, out):
    """The creature's turn: it may be glued or dazed, and a web drains it."""
    p = state["player"]
    if live.get("web") and (got := mana.recover(p, 1)):
        out["mana_drained"] = got
    stuck = live.get("stuck", 0)
    if stuck:
        live["stuck"] = stuck - 1
    if stuck or out.get("enemy_dazed"):                       # glue or an ally's ability: it loses this strike
        out["enemy_lost_its_strike"] = "it is glued fast" if stuck else "ally ability"
        log(state, f"fought {e['name']}, it lost its strike")
    else:
        enemy_strikes(state, webbed(fighting_as(e, live), live), out)


def t_cast(state, skill, target):
    """A skill that costs Mana, used instead of a slam. Allies act and the creature answers as usual."""
    p = state["player"]
    key = mana.find(skill)
    if key not in mana.known(p):
        have = [mana.SKILLS[k][0] for k in mana.known(p)]
        why = "you have no Mana yet: a Magic Core comes from your first Mana Stone" if not mana.max_mana(p) else \
              f"you can't use '{skill}'"
        return {"error": why, "your_skills": have}
    name, cost = mana.SKILLS[key][:2]
    refresh_respawns(state, p["location"])
    found = enemy_here(state, target)
    if not found:
        return {"error": f"no '{target}' here"}
    e, live = found
    if live["hp"] <= 0:
        return {"error": f"{e['name']} is already defeated"}
    if key == "magical_weaving" and live.get("web"):
        return {"error": f"{e['name']} is already caught in your web"}
    if mana.mana(p) < cost:
        return {"error": f"{name} costs {cost} Mana, you have {mana.mana(p)}"}
    if key == "mark_of_rupture" and "marked" in live:
        return {"error": f"{e['name']} already carries your mark"}
    mana.spend(p, cost)
    calm = fighting_as(e, live) is e
    out = {"skill": name, "mana_paid": cost, "target": e["name"]}
    rank = eff_rank(p, key)
    core = eff_rank(p, "magic_core") + 2 * eff_rank(p, "superior_magic_core")
    wit = R.mod(p["abilities"]["INT"])
    if key == "ice_spike":
        d, atk = random.randint(1, 20), R.bab(p) + R.mod(p["abilities"]["INT"]) + p.get("attack_bonus", 0) \
                 + p.pop("next_attack_bonus", 0)
        ac = webbed(e, live)["ac"]
        out["your_attack"] = f"d20={d} {atk:+d} = {d + atk} vs AC {ac}"
        if d != 1 and (d == 20 or d + atk >= ac):
            _, dmg = roll("2d6")
            out["you_hit_for"] = mana.wound(live, max(1, dmg + wit + core))
        else:
            out["you_missed"] = True
    elif key == "selective_viscosity":
        dc = 10 + R.mod(p["abilities"]["INT"]) + rank
        d, bonus = random.randint(1, 20), 2 + e.get("level", 1) // 2
        out["enemy_save"] = f"d20={d} {bonus:+d} = {d + bonus} vs DC {dc}"
        if d != 20 and d + bonus < dc:
            live["stuck"] = 2
            out["effect"] = f"{e['name']} is glued fast: it loses two strikes"
        else:
            out["effect"] = f"{e['name']} pulls free of the glue"
    elif key == "magical_weaving":
        live["web"] = {"attack": 2 + rank // 3, "ac": 2}
        out["effect"] = f"{e['name']} is webbed: -{live['web']['attack']} to its attacks, -2 AC"
    elif key == "pigment_mimicry":
        p["next_attack_bonus"] = p.get("next_attack_bonus", 0) + 4 + rank // 3
        p["next_damage_bonus"] = 4 + rank
        out["unseen_ac"] = 6
        out["effect"] = f"you vanish: AC +6 against its next strike, your next slam +{4 + rank // 3} to hit, +{4 + rank} damage"
    elif key in ("explosive_steps", "wind_blade"):
        atk = (R.attack_bonus(p) if key == "explosive_steps" else R.bab(p) + wit + p.get("attack_bonus", 0)) \
              + p.pop("next_attack_bonus", 0)
        d, ac = random.randint(1, 20), webbed(e, live)["ac"]
        out["your_attack"] = f"d20={d} {atk:+d} = {d + atk} vs AC {ac}"
        if d != 1 and (d == 20 or d + atk >= ac):
            dmg = slam_damage(p) + roll("2d6")[1] + rank if key == "explosive_steps" else \
                  roll("3d8")[1] + wit + core + rank
            out["you_hit_for"] = mana.wound(live, max(1, dmg))
        else:
            out["you_missed"] = True
    elif key == "mark_of_rupture":
        live["marked"] = rank
        out["effect"] = f"{e['name']} is marked: the next hit on it deals double +{rank}"
    elif key == "holy_light":
        rank = eff_rank(p, "holy_light") + eff_rank(p, "sacred_light_core")
        heal = roll("2d8")[1] + 2 * rank + p.get("heal_bonus", 0)
        healed = min(heal, p["max_hp"] - p["hp"])
        p["hp"] += healed
        said = [f"you heal {healed} HP"]
        hurt = max(support.standing(p), key=lambda a: support.max_hp(p, a) - support.hp(p, a), default=None)
        if hurt and support.hp(p, hurt) < support.max_hp(p, hurt):
            got = min(heal, support.max_hp(p, hurt) - support.hp(p, hurt))
            p["ally_hurt"][hurt] -= got
            said.append(f"{state['world']['allies'][hurt]['name']} heals {got} HP")
        if e.get("kind", e["id"]) in mana.CORRUPTED:
            said.append(f"the light burns {e['name']} for {mana.wound(live, roll('4d6')[1] + 2 * rank + wit)} damage")
        out["effect"] = "; ".join(said)
    else:                                                      # vacuum_detonation
        dc = 10 + wit + rank
        d, bonus = random.randint(1, 20), 2 + e.get("level", 1) // 2
        out["enemy_save"] = f"d20={d} {bonus:+d} = {d + bonus} vs DC {dc}"
        braced = d == 20 or d + bonus >= dc
        dmg = max(1, roll("4d6")[1] + wit + core + 2 * rank)
        out["you_hit_for"] = mana.wound(live, dmg // 2 if braced else dmg)
        if braced:
            out["effect"] = f"{e['name']} braces itself: half damage"
        else:
            out["enemy_dazed"] = True
            out["effect"] = f"{e['name']} is torn off its feet: no strike from it this turn"
    log(state, f"used {name} on {e['name']}")
    return finish_round(state, e, live, calm, out)


def t_support(state, power, ally=""):
    """A support power on an ally (or a clone), instead of a slam. A living creature here
    takes its turn after it; allies and clones act as usual."""
    p = state["player"]
    key = support.find(power)
    if key not in support.known(p):
        have = [support.POWERS[k][0] for k in support.known(p)]
        return {"error": f"you can't use '{power}'", "your_support_powers": have or "none yet"}
    name, bio, cost, _, _ = support.POWERS[key]
    out = {"support": name}
    aid = None
    if key == "clone":
        if p.get("clones", 0) >= support.max_clones(p):
            return {"error": f"you can't hold more than {support.max_clones(p)} clone(s) at this rank of Partial Division"}
    else:
        here = support.standing(p)
        t = ally.lower().strip()
        aid = next((a for a in p["allies"] if t in (a, state["world"]["allies"][a]["name"].lower())), None)
        aid = aid or (here[0] if not t and len(here) == 1 else None)
        if not aid:
            return {"error": "choose an ally", "allies": [state["world"]["allies"][a]["name"] for a in here]}
        out["ally"] = state["world"]["allies"][aid]["name"]
        if aid not in here:
            return {"error": f"{out['ally']} is knocked out until you rest"}
        if key in support.held(p, aid):
            return {"error": f"{name} is already on {out['ally']}"}
    if p["biomass"] < bio or mana.mana(p) < cost:
        return {"error": f"{name} costs {bio} Bio-Mass and {cost} Mana, you have {p['biomass']} and {mana.mana(p)}"}
    p["biomass"] -= bio
    if cost:
        mana.spend(p, cost)
        out["mana_paid"] = cost
    if bio:
        out["paid_bio_mass"] = bio
    if key == "clone":
        p["clones"] = p.get("clones", 0) + 1
        out["clones_out"] = p["clones"]
    else:
        kept = p.get("support", [])
        while len(kept) >= support.slots(p):                  # the oldest one is let go
            gone = kept.pop(0)
            out["released"] = f"{support.POWERS[gone['power']][0]} on {state['world']['allies'][gone['ally']]['name']}"
        p["support"] = kept + [{"power": key, "ally": aid}]
    log(state, f"used {name}" + (f" on {out['ally']}" if aid else ""))
    for e in state["world"]["locations"][p["location"]]["enemies"]:
        live = state["enemies"][p["location"]][e["id"]]
        if live["hp"] > 0:                                     # the first living creature answers
            out["target"] = e["name"]
            return finish_round(state, e, live, fighting_as(e, live) is e, out)
    return out | {"you": status(state)}


def t_recover_mana(state, amount):
    """Emergency: turn Bio-Mass into Mana. Takes your action, like healing."""
    p = state["player"]
    amount = int(amount)
    if not mana.max_mana(p):
        return {"error": "you have no Mana yet: a Magic Core comes from your first Mana Stone"}
    if amount < 1 or p["biomass"] < 1:
        return {"error": "spend at least 1 Bio-Mass" if amount < 1 else "you have no Bio-Mass"}
    missing = mana.max_mana(p) - mana.mana(p)
    if not missing:
        return {"error": "your Mana is already full"}
    spent = min(amount, p["biomass"], -(-missing // mana.BIO_TO_MANA))
    p["biomass"] -= spent
    out = {"mana_back": mana.recover(p, spent * mana.BIO_TO_MANA), "paid_bio_mass": spent}
    log(state, f"turned {spent} Bio-Mass into {out['mana_back']} Mana")
    for e in state["world"]["locations"][p["location"]]["enemies"]:
        live = state["enemies"][p["location"]][e["id"]]
        if live["hp"] > 0:                                     # the first living creature answers
            enemy_turn(state, e, live, out)
            break
    return out | {"you": status(state)}


def level_up(state):
    """3.5: new level at 1000, 3000, 6000 XP... Hit die + CON for HP (skills are bought with Bio-Mass now).
    Every 4th level (4, 8, 12...) gives one ability point for YOU to spend (/raise or the sheet).
    Feat slots (every 3rd level) only exist while R.FEAT_SLOTS_ENABLED is True."""
    p, out = state["player"], {}
    while p["xp"] >= R.xp_for_level(p["level"] + 1):
        p["level"] += 1
        _, hp = roll(f"1d{p['cls']['hit_die']}")
        gain = max(1, hp + R.mod(p["abilities"]["CON"]))
        p["max_hp"] += gain
        p["hp"] = p["max_hp"]
        log(state, f"reached level {p['level']} (+{gain} max HP)")
        out = {"level_up": p["level"], "hp_gained": gain}
        if p["level"] % 4 == 0:
            p["ability_points"] = p.get("ability_points", 0) + 1
            out["new_ability_point"] = "you may raise one ability by 1 (the player chooses, on the sheet)"
        if R.feat_slots(p["level"]) > R.feat_slots(p["level"] - 1):          # only while feats are switched on
            p["feat_points"] = p.get("feat_points", 0) + 1
            out["new_feat"] = "you may take one feat (the player chooses, on the sheet)"
    return out


def die(state, killer):
    """SIMPLE: at 0 HP you dissolve and respawn (it's a VR game), no dying/-10 rule."""
    p, r = state["player"], state["world"]["rules"]
    lost = int(p["biomass"] * r["death_biomass_loss"])
    p["biomass"] -= lost
    p["hp"] = p["max_hp"]
    mana.refill(p)
    support.heal_all(p)
    support.end_all(p)
    for live in state["enemies"][p["location"]].values():
        unbind(live)
    p["location"] = r["respawn_at"]
    log(state, f"killed by {killer}, lost {lost} Bio-Mass, respawned")
    return {"you_died": f"killed by {killer}; lost {lost} Bio-Mass; respawned at the Spawn Pool"}


def is_stone(item):
    return item.endswith("mana_stone")


STONE_RANKS = 2          # free ranks mana stones can add to one evolution, after the stone that gave it


def stone_gift(state, key, out):
    """The book's rule: a Mana Stone always gives an evolution (ch 213). It is new at rank 1; if you
    hold it already it gains a free rank, at most STONE_RANKS times, so stones can't be farmed forever."""
    p = state["player"]
    if key not in p["evolutions"]:
        give_evolution(state, key, out)
        return
    used = state.setdefault("stone_ranks", {})
    name = key.replace("_", " ").title()
    if used.get(key, 0) >= STONE_RANKS:
        out["stone_note"] = f"mana stones can't raise {name} any further: only the Bio-Mass this time"
        return
    used[key] = used.get(key, 0) + 1
    trait = add_rank(state, key)
    log(state, f"free rank of {key} (mana stone)")
    out.setdefault("free_ranks", []).append({"evolution": key, "rank": p["evolutions"].count(key), "new_trait": trait})


def absorb_stone(state, target):
    """'absorb mana stone': the same thing as using it. None if no stone is meant."""
    p, items = state["player"], state["world"]["items"]
    i = find_item([x for x in p["inventory"] if is_stone(x)], target, items)
    if i:
        return t_use_item(state, i)
    lying = find_item([x for x in state["ground"][p["location"]] if is_stone(x)], target, items)
    return {"error": f"pick up the {items[lying]['name']} first"} if lying else None


def t_absorb(state, target):
    found = enemy_here(state, target, "corpse")
    if not found:
        return absorb_stone(state, target) or {"error": f"no '{target}' here"}
    e, live = found
    if live["hp"] > 0:
        return {"error": f"{e['name']} is still alive: defeat it first"}
    if live["absorbed"]:
        return {"error": f"{e['name']} was already absorbed"}
    p = state["player"]
    live["absorbed"] = True
    quests.record(state, "absorb", e.get("kind", e["id"]))
    gain = e["biomass"] + p.get("absorb_bonus", 0)
    gain += gain * p.get("absorb_pct", 0) // 100          # Mythical Step: +50% each time
    p["biomass"] += gain
    out = {"absorbed": e["name"], "biomass_gained": gain}
    if back := mana.recover(p, mana.max_mana(p) // 4):      # absorbing restores Mana (book ch 31)
        out["mana_back"] = back
    if digest_rate(p):                                   # Passive Digestion: part of the prey keeps digesting
        p["undigested"] = p.get("undigested", 0) + gain // 2     # half of what the meal gave, bonuses included
    trait = e.get("trait")
    if trait and trait["name"] not in [t["name"] for t in p["traits"]]:
        p["traits"].append({"name": trait["name"], "text": trait["text"]})
        R.apply_effect(p, trait["effect"])
        out["new_trait"] = f"{trait['name']} ({trait['text']})"
    gifts = e.get("evolution", [])
    before = set(p["evolutions"])
    for key in ([gifts] if isinstance(gifts, str) else gifts):        # one creature may give several
        give_evolution(state, key, out)
    if e.get("strengthens"):
        strengthen(state, e["strengthens"], out)
    for old, new in e.get("upgrades", {}).items():             # some prey transmutes what you hold (book ch 200)
        if old in p["evolutions"] and new not in p["evolutions"]:
            give_evolution(state, new, out)
            out["core_upgrade"] = (out["core_upgrade"] + "; " if "core_upgrade" in out else "") + f"The essence transmutes your {old.replace('_', ' ').title()} into a {new.replace('_', ' ').title()}"
    free_rank_try(state, e, set(p["evolutions"]) - before, out)
    if p.get("absorb_xp_pct") and e.get("xp"):                 # Memory Resonance: you relive its memories
        mem = xp_for_kill(p, e) * p["absorb_xp_pct"] // 100
        if mem:
            p["xp"] += mem
            out["memory_xp"] = mem
            out |= level_up(state)
    log(state, f"absorbed {e['name']} (+{gain} Bio-Mass)")
    return out | {"you": status(state)}


PRICE_GROWTH = 1.5   # each rank costs 1.5x the one before (Karl's choice; the novel says about 1.25, ch 3 and 9, but
                     # Halon earns Bio-Mass much faster). An evolution may set its own "growth": Weaver Mother 1.5 (ch 118).
# Each rank gives LESS than the one before (soft cap, so no single evolution runs away):
# ranks 1-3 full effect, ranks 4-10 half, ranks 11-20 a quarter, ranks 21+ a tenth.
# The novel does the same in spirit: after rank 10 the growth is a new trait (rank 11), not just bigger numbers.
SOFT_STEPS = [(3, 1.0), (10, 0.5), (20, 0.25), (10 ** 9, 0.1)]
# Ranks have no upper limit: you can always spend Bio-Mass, the price just climbs fast.
# Rank 11 is the "qualitative evolution" of the novel (ch 80): after 10 normal ranks of ONE
# evolution, the next rank also gives a new trait. The world file lists it under "qualitative"
# by rank number ("11"); another rank (21, 31...) works the same way if one is ever added.


def rank_cost(evo, rank):
    """Rank 1 costs the base price; every rank after that costs 1.5x the one before,
    rounded half up: base 8 gives 8, 12, 18, 27, 41, 61, 91, 137..."""
    if evo.get("linear"):                       # a weak common source: a fixed step per rank, not a multiple (book ch 135)
        return evo["cost"] + evo["linear"] * (rank - 1)
    return int(evo["cost"] * evo.get("growth", PRICE_GROWTH) ** (rank - 1) + 0.5)


def rank_weight(rank):
    """How many 'full ranks' of effect you have at this rank: 1, 2, 3, 3.5, 4, ... 6.5 (rank 10), 9 (rank 20)."""
    total, low = 0.0, 0
    for top, factor in SOFT_STEPS:
        total += max(0, min(rank, top) - low) * factor
        low = top
    return total


def half_up(x):
    return int(x + 0.5)


def effect_delta(effect, rank):
    """What rank number `rank` adds: the difference between the totals at rank and rank - 1."""
    return {k: half_up(v * rank_weight(rank)) - half_up(v * rank_weight(rank - 1)) for k, v in effect.items()}


def effect_total(effect, rank):
    return {k: half_up(v * rank_weight(rank)) for k, v in effect.items()}


def eff_rank(p, key):
    """The rank that counts for healing and regeneration (same soft cap)."""
    return half_up(rank_weight(evo_rank(p, key)))


def hidden(evo):
    """Fusions and evolutions that come from prey stay off the menu until you hold them."""
    return evo.get("fused_only") or evo.get("from_prey")


def give_evolution(state, key, out):
    """The book's rule: a new kind of prey (or a first Mana Stone) gives a new evolution, free, rank 1.
    Only once: if you already hold it, nothing happens."""
    p, evo = state["player"], state["world"]["evolutions"].get(key)
    if not evo or key in p["evolutions"]:
        return
    p["evolutions"].append(key)
    R.apply_effect(p, evo["effect"])
    out["new_evolution"] = (out["new_evolution"] + "; " if "new_evolution" in out else "") + f"{key.replace('_', ' ').title()} (rank 1, free): {evo['text']}"
    log(state, f"gained the evolution {key} (rank 1, free)")
    auto_fuse(state, out)


AUTO_FUSIONS = {"sacred_light_core": ("holy_light", "natural_energy_core")}


def auto_fuse(state, out):
    """The book's rule (ch 173): Holy Light and Natural Energy Core conflict, so they fuse by
    themselves, whichever came first. No price, and you keep both (as with every fusion here)."""
    for new, parents in AUTO_FUSIONS.items():
        held = state["player"]["evolutions"]
        if new not in held and all(k in held for k in parents):
            give_evolution(state, new, out)


def strengthen(state, key, out):
    """A source that only raises an evolution you already hold (the Web Sovereign, ch 312)."""
    if key in state["player"]["evolutions"]:
        stone_gift(state, key, out)


def add_rank(state, key):
    """One more rank of an evolution (paid or free): its soft-capped effect, and the new trait at rank 11/21.
    Returns the new trait as text (or None)."""
    p, evo = state["player"], state["world"]["evolutions"][key]
    p["evolutions"].append(key)
    rank = p["evolutions"].count(key)
    R.apply_effect(p, effect_delta(evo["effect"], rank))           # ranks 1-3 add it all, later ranks add less
    qual = evo.get("qualitative", {}).get(str(rank))
    if qual and qual["name"] not in [t["name"] for t in p["traits"]]:    # the qualitative step: a new trait
        p["traits"].append({"name": qual["name"], "text": qual["text"]})
        R.apply_effect(p, qual["effect"])
        log(state, f"qualitative evolution: {key} rank {rank} gave the trait {qual['name']}")
        return f"{qual['name']} ({qual['text']})"
    return None


RARITY_BONUS = {"common": 0, "uncommon": 5, "rare": 10, "epic": 20, "legendary": 30}   # prey quality sets the prize (book ch 213)
RARITY_RANKS = {"common": 1, "uncommon": 1, "rare": 2, "epic": 3, "legendary": 4}     # Predator: sure ranks by the player's rarity
PREDATOR = {"name": "Predator", "text": "Digesting a player you hunted always extracts an evolution (more for a rarer player). "
            "Traits Extraction +20%.", "effect": {"free_rank_chance": 20}}
FREE_RANK_BASE = 10      # percent: absorbing prey that gave you an evolution can raise it for free (book ch 15, 83)
FREE_RANK_LIMIT = 15     # ... but only for the first 15 of one species (the book: "stops after about 15 kills")


def free_rank_try(state, e, new_keys, out):
    """Absorbing a creature whose evolution you already hold may give a free rank. Chance: 10% plus
    the Mythical Step's Traits Extraction (+15%, +10%...). Not for evolutions it just gave you, and
    only for the first 15 creatures of that species."""
    p = state["player"]
    kind = e.get("kind", e["id"])
    counts = state.setdefault("absorb_counts", {})
    counts[kind] = counts.get(kind, 0) + 1
    if counts[kind] > FREE_RANK_LIMIT:
        return
    rarity = e.get("rarity", "common")
    if e.get("player") and "Predator" not in [t["name"] for t in p["traits"]]:     # first hunted player: the title (book ch 110)
        p["traits"].append({"name": PREDATOR["name"], "text": PREDATOR["text"]})
        R.apply_effect(p, PREDATOR["effect"])
        out["new_title"] = "Predator: " + PREDATOR["text"]
        log(state, "earned the Predator title")
    chance = min(90, FREE_RANK_BASE + p.get("free_rank_chance", 0) + RARITY_BONUS.get(rarity, 0))
    gifts = e.get("evolution", [])
    for key in ([gifts] if isinstance(gifts, str) else gifts):
        if key in new_keys or key not in p["evolutions"]:
            continue
        if e.get("player"):                                    # Predator: 100%, ranks by the player's rarity
            ranks = RARITY_RANKS.get(rarity, 1)
        else:
            ranks = 1 if random.random() * 100 < chance else 0
        for _ in range(ranks):
            trait = add_rank(state, key)
            log(state, f"free rank of {key} ({'Predator' if e.get('player') else 'Traits Extraction'})")
            out.setdefault("free_ranks", []).append({"evolution": key, "rank": p["evolutions"].count(key), "new_trait": trait})


def t_evolve(state, name):
    evos = state["world"]["evolutions"]
    key = name.lower().strip().replace(" ", "_")
    p = state["player"]
    have = lambda k: p["evolutions"].count(k)            # a rank is one entry in the list
    menu = {k: f"{rank_cost(v, have(k) + 1)} Bio-Mass for rank {have(k) + 1}: {v['text']}"
               for k, v in evos.items() if not hidden(v) or have(k)}
    if key in ("", "list"):
        return {"available": menu, "you_have": p["biomass"]}
    if key not in evos:
        return {"error": f"no evolution '{name}'", "available": menu}
    if evos[key].get("fused_only") and not have(key):
        return {"error": f"{key} can only be had by fusion (see /fuse)"}
    if evos[key].get("from_prey") and not have(key):
        return {"error": f"you can't buy {key} yet: it comes from prey ({evos[key]['from_prey']})"}
    rank = have(key) + 1
    cost = rank_cost(evos[key], rank)
    if p["biomass"] < cost:
        return {"error": f"{key} rank {rank} costs {cost} Bio-Mass, you have {p['biomass']}"}
    p["biomass"] -= cost
    new_trait = add_rank(state, key)
    log(state, f"evolved {key} (rank {rank})")
    total = effect_total(evos[key]["effect"], rank)
    return {"evolved": key, "rank": rank, "paid_bio_mass": cost,
            "each_rank_adds": evos[key]["text"],
            "this_rank_adds": effect_delta(evos[key]["effect"], rank),   # smaller than rank 1's effect from rank 4 on
            "rank_scaling": "full effect" if rank <= 3 else "half effect" if rank <= 10 else "quarter effect" if rank <= 20 else "tenth effect",
            "all_ranks_together": total,       # e.g. absorb_bonus 6 at rank 3: tell the player THIS total
            "next_rank_costs": rank_cost(evos[key], rank + 1),
            "qualitative_trait": new_trait,
            "you": status(state)}


def step_def(state, level):
    """A Mythical Step: from the world file (11, 21) or made by code (31, 41...), named and
    flavoured by the theme you hold the most ranks in (kept once you have taken it)."""
    if str(level) in state["world"]["class_steps"]:
        return state["world"]["class_steps"][str(level)]
    p = state["player"]
    ranks = paths.theme_ranks(p)
    theme = p.get("step_themes", {}).get(str(level)) or max(paths.ORDER, key=lambda t: ranks[t])
    return paths.generated_step(level, theme)


def step_forms(state, level):
    """The forms of a step: hand-written in the world file (level 11), else built by code from the
    ranks you hold right now (rpg_paths.py). Once you chose one, the choice is stored in the save."""
    chosen = state["player"].get("step_form_def", {}).get(str(level))
    if chosen:
        return {state["player"]["step_forms"][str(level)]: chosen}
    data = step_def(state, level)
    return data["forms"] if "forms" in data else paths.generate_forms(state["player"], level)


def step_levels(state):
    """Every step you can see: the world file's, plus the generated ones up to your level."""
    levels = {int(k) for k in state["world"]["class_steps"]}
    levels |= {lv for lv in range(11, state["player"]["level"] + 1) if paths.is_step_level(lv)}
    return sorted(levels)


def step_risk(state, level, s=None):
    """The chance the step fails (a 'core collapse', book ch 201: 70% at first): from your Fortitude save
    and any Harmonizer bonus against the step's difficulty. Shown on the sheet before you try."""
    p = state["player"]
    s = s or step_def(state, level)
    need = R.DIFFICULTY[s["difficulty"]] - (R.save_bonus(p, "fortitude") + p.get("step_save", 0))
    return round(100 * (1 - max(0, min(20, 21 - need)) / 20))


def class_steps(state):
    """The Mythical Steps (levels 11, 21, 31...), as the sheet and /step see them."""
    p = state["player"]
    out = []
    for lvl in step_levels(state):
        s = step_def(state, lvl)
        taken = lvl in p.get("steps_taken", [])
        chosen = p.get("step_forms", {}).get(str(lvl))
        forms = step_forms(state, lvl)
        out.append({"level": lvl, "name": s["name"], "text": s["text"], "cost": s["cost"],
                    "difficulty": s["difficulty"], "taken": taken, "risk_percent": step_risk(state, lvl, s),
                    "race": step_def(state, lvl).get("race", {}).get("text", ""), "class": step_def(state, lvl).get("class", {}).get("text", ""),
                    "available": p["level"] >= lvl and not taken,
                    "forms": [{"id": k, "name": v["name"], "text": v["text"]} for k, v in forms.items()],
                    "form": chosen, "needs_form": bool(forms) and taken and not chosen})
    return out


def find_form(forms, text):
    """'bulwark', 'Bulwark Form' or 'bul' -> the form id (None if unclear). `forms` is a dict id -> form."""
    t = text.lower().strip()
    hits = [k for k, v in forms.items() if t and (t == k or t == v["name"].lower() or k.startswith(t))]
    return hits[0] if len(hits) == 1 else None


def add_form(state, level, fid):
    """Give the chosen form (like a prestige class): its bonuses and a trait on the sheet."""
    p = state["player"]
    forms = step_forms(state, level)
    form = forms[fid]
    R.apply_effect(p, form["effect"])
    p["traits"].append({"name": form["name"], "text": form["text"]})
    p.setdefault("step_forms", {})[str(level)] = fid
    if "forms" not in step_def(state, level):          # built by code: remember exactly what you got
        p.setdefault("step_form_def", {})[str(level)] = form
    log(state, f"chose {form['name']} at the Mythical Step (level {level})")
    return form


def choose_form(state, text):
    """A step taken before forms existed has no form yet: choose one now, free (no price, no save)."""
    todo = [s for s in class_steps(state) if s["needs_form"]]
    if not todo:
        return {"error": "no Mythical Step is waiting for a form"}
    fid = find_form(step_forms(state, todo[0]["level"]), text)
    if not fid:
        return {"error": f"choose one of: {', '.join(f['id'] for f in todo[0]['forms'])}"}
    form = add_form(state, todo[0]["level"], fid)
    return {"form": form["name"], "gains": form["text"]}


def take_class_step(state, form=""):
    """The PLAYER takes the next Mythical Step they qualify for (/step or the sheet), never the model.
    A class feature at a set level, 3.5 style, repeating every 10 levels. It costs Bio-Mass and a
    Fortitude save (the book shows a real collapse risk, ch 202). Fail: you lose a quarter of your
    Bio-Mass, nothing is paid, and you can try again after a rest. Success: the step's gains plus the
    form you chose (level 11: hand-written forms; later steps: paths built from your ranks)."""
    p = state["player"]
    todo = [s for s in class_steps(state) if s["available"]]
    if not todo:
        nxt = next((lv for lv in range(p["level"] + 1, p["level"] + 12) if paths.is_step_level(lv)), None)
        return {"error": "no Mythical Step to take" + (f" (the next one is at level {nxt})" if nxt else "")}
    s = todo[0]
    step_data = step_def(state, s["level"])
    forms = step_forms(state, s["level"])
    fid = None
    if forms:                                             # like a prestige class: pick one form with the step
        fid = find_form(forms, form)
        if not fid:
            return {"error": f"{s['name']}: choose a form, e.g. /step {next(iter(forms))}",
                    "forms": {k: v["text"] for k, v in forms.items()}}
    if p.get("step_failed"):
        return {"error": "your body is still recovering from the failed step: rest in a safe place first"}
    if p["biomass"] < s["cost"]:
        return {"error": f"{s['name']} costs {s['cost']} Bio-Mass, you have {p['biomass']}"}
    dc = R.DIFFICULTY[s["difficulty"]]
    chk = R.check(R.save_bonus(p, "fortitude") + p.get("step_save", 0), dc)   # the Harmonizer helps (book ch 201)
    if not chk["success"]:
        lost = p["biomass"] // 4
        p["biomass"] -= lost
        p["step_failed"] = True
        log(state, f"{s['name']} failed, lost {lost} Bio-Mass")
        return {"step": s["name"], "success": False, "fortitude_save": chk["roll"], "lost_bio_mass": lost,
                "note": "nothing was paid; rest in a safe place, then try again"}
    p["biomass"] -= s["cost"]
    if str(s["level"]) not in state["world"]["class_steps"]:
        ranks = paths.theme_ranks(p)
        p.setdefault("step_themes", {})[str(s["level"])] = max(paths.ORDER, key=lambda t: ranks[t])
    p.setdefault("steps_taken", []).append(s["level"])
    R.apply_effect(p, step_data["effect"])
    p["traits"].append({"name": s["name"], "text": s["text"]})
    log(state, f"took {s['name']} (level {s['level']})")
    out = {"step": s["name"], "success": True, "fortitude_save": chk["roll"], "paid_bio_mass": s["cost"],
           "gains": s["text"]}
    if "race" in step_data:                               # the book: race is the hardware, class the software (ch 202)
        out["phase_1_race"] = step_data["race"]["text"]
        out["phase_2_class"] = step_data["class"]["text"]
    if fid:
        out["form"] = add_form(state, s["level"], fid)["name"]
    return out


def fusion_options(state):
    """The fusion recipes of the world file with what you have: both parents at rank 11 (the
    qualitative rank) and the price. (Book, ch 118: compatible evolutions fuse through a
    qualitative evolution, Hive Mother + Magical Weaving = Weaver Mother. Our recipes are our own.)"""
    p = state["player"]
    out = []
    for fid, f in state["world"].get("fusions", {}).items():
        ranks = {k: evo_rank(p, k) for k in f["parents"]}
        out.append({"id": fid, "text": f["text"], "result": state["world"]["evolutions"][fid]["text"],
                    "cost": f["cost"], "min_rank": f["min_rank"], "parent_ranks": ranks,
                    "done": evo_rank(p, fid) > 0,
                    "ready": evo_rank(p, fid) == 0 and all(r >= f["min_rank"] for r in ranks.values()) and p["biomass"] >= f["cost"]})
    return out


def fuse(state, name):
    """The PLAYER fuses two evolutions (/fuse <name> or the sheet button), never the model.
    Both parents must be at the recipe's rank. You keep both at their rank (the book keeps using
    Magic Weaving after it went into Weaver Mother) and gain the new evolution at rank 1, which then
    ranks up on its own."""
    key = name.lower().strip().replace(" ", "_")
    p = state["player"]
    f = state["world"].get("fusions", {}).get(key)
    if not f:
        return {"error": f"no fusion '{name}'", "fusions": list(state["world"].get("fusions", {}))}
    if evo_rank(p, key):
        return {"error": f"you already fused {key}"}
    for k in f["parents"]:
        if evo_rank(p, k) < f["min_rank"]:
            return {"error": f"{k} must be at rank {f['min_rank']} (it is at {evo_rank(p, k)})"}
    if p["biomass"] < f["cost"]:
        return {"error": f"fusing costs {f['cost']} Bio-Mass, you have {p['biomass']}"}
    p["biomass"] -= f["cost"]
    p["evolutions"].append(key)
    evo = state["world"]["evolutions"][key]
    R.apply_effect(p, evo["effect"])
    log(state, f"fused {' and '.join(f['parents'])} into {key}")
    return {"fused": key, "from": f["parents"], "paid_bio_mass": f["cost"], "now_rank": 1,
            "each_rank_adds": evo["text"], "next_rank_costs": rank_cost(evo, 2)}


def restore_fused_parents(state):
    """Fusions used to take both parents off the sheet. Give their ranks back to such a save. Their
    stats and rank traits never left, so nothing is applied again. The rank is the highest the save
    still shows (the log, or a rank trait), else the rank the fusion asked for."""
    p, evos = state["player"], state["world"]["evolutions"]
    held = {t["name"] for t in p["traits"]}
    names = [q["name"] for v in evos.values() for q in v.get("qualitative", {}).values()]
    for fid, f in state["world"].get("fusions", {}).items():
        if not evo_rank(p, fid):
            continue
        for k in f["parents"]:
            seen = [f["min_rank"]]
            seen += [int(m[1]) for line in state["log"] if (m := re.search(rf"evolved {k} \(rank (\d+)\)", line))]
            seen += [int(r) for r, q in evos[k].get("qualitative", {}).items()      # a name two share proves nothing
                     if q["name"] in held and names.count(q["name"]) == 1]
            if k == "acid_spit":        # weakened and refunded (weaken_acid_spit): the old ranks don't come back
                seen = [1]
            missing = max(seen) - evo_rank(p, k)
            if missing > 0:
                p["evolutions"] += [k] * missing
                log(state, f"{k} is back at rank {evo_rank(p, k)} (fusing keeps both parents)")


def t_inventory(state):
    p, items = state["player"], state["world"]["items"]
    here = state["ground"][p["location"]]
    return {"carrying": {items[i]["name"]: n for i, n in p["inventory"].items()} or "nothing",
            "load": status(state)["load"], "on_the_ground_here": [items[i]["name"] for i in here] or "nothing"}


ITEM_TURNS = 5      # loot and dropped things lie around this many turns, then they are gone


def start_timers(state, place, items):
    state.setdefault("ground_timers", []).extend([place, i, state["turn"]] for i in items)


def expire_ground(state):
    """Remove loot and dropped items left for more than ITEM_TURNS turns. Things the world itself
    places (healing moss and the like) have no timer and stay."""
    keep = []
    for place, item, turn in state.get("ground_timers", []):
        if state["turn"] - turn <= ITEM_TURNS:
            keep.append([place, item, turn])
        elif item in state["ground"].get(place, []):
            state["ground"][place].remove(item)
            log(state, f"{state['world']['items'][item]['name']} left lying is gone")
    state["ground_timers"] = keep


def t_pickup(state, item):
    p, items = state["player"], state["world"]["items"]
    here = state["ground"][p["location"]]
    i = find_item(here, item, items)
    if not i:
        return {"error": f"no '{item}' lying here", "on_the_ground_here": [items[x]["name"] for x in here]}
    if R.carried_weight(p, items) + items[i]["weight"] > R.carry_limits(p["abilities"]["STR"])[2]:
        return {"error": f"too heavy: you can't carry {items[i]['name']} on top of what you hold"}
    here.remove(i)
    for t in state.get("ground_timers", []):      # the timed one is taken first
        if t[0] == p["location"] and t[1] == i:
            state["ground_timers"].remove(t)
            break
    p["inventory"][i] = p["inventory"].get(i, 0) + 1
    refresh_load(state)
    log(state, f"picked up {items[i]['name']}")
    return {"picked_up": items[i]["name"], "load": status(state)["load"]}


def t_drop(state, item):
    p, items = state["player"], state["world"]["items"]
    i = find_item(list(p["inventory"]), item, items)
    if not i:
        return {"error": f"you don't carry '{item}'", "carrying": [items[x]["name"] for x in p["inventory"]]}
    if items[i].get("keep"):
        return {"error": f"{items[i]['name']} is quest proof: you keep hold of it"}
    p["inventory"][i] -= 1
    if p["inventory"][i] <= 0:
        del p["inventory"][i]
    state["ground"][p["location"]].append(i)
    start_timers(state, p["location"], [i])
    refresh_load(state)
    log(state, f"dropped {items[i]['name']}")
    return {"dropped": items[i]["name"], "load": status(state)["load"]}


def t_use_item(state, item):
    p, items = state["player"], state["world"]["items"]
    i = find_item(list(p["inventory"]), item, items)
    if not i:
        return {"error": f"you don't carry '{item}'", "carrying": [items[x]["name"] for x in p["inventory"]]}
    use = items[i].get("use")
    if not use:
        return {"error": f"{items[i]['name']} can't be used (it is just something to carry or give away)"}
    if "charm" in use:                                    # a magic item: taken into the body, once each
        if i in p.setdefault("charms_used", []):
            return {"error": f"your body already holds a {items[i]['name']}: a second one adds nothing (you can sell it)"}
        p["charms_used"].append(i)
        R.apply_effect(p, use["charm"])
        p["inventory"][i] -= 1
        if p["inventory"][i] <= 0:
            del p["inventory"][i]
        refresh_load(state)
        log(state, f"took in the {items[i]['name']}")
        return {"used": items[i]["name"], "healed": 0, "gains": items[i]["text"], "you": status(state)}
    if "biomass" in use:                                  # a Mana Stone or Life Seed: Bio-Mass instead of HP
        need = use.get("strengthens")
        if need and need not in p["evolutions"]:
            return {"error": f"keep the {items[i]['name']}: it only strengthens a {need.replace('_', ' ').title()}, which you don't have yet"}
        for qid, run in state["quests"].items():          # don't eat what an accepted quest asks for
            q = state["world"]["quests"].get(qid, {})
            if run.get("status") == "active" and any(g.get("bring") == i for g in q.get("goals", [])):
                return {"error": f"you need the {items[i]['name']} for the quest '{q['name']}': hand it in instead"}
        p["biomass"] += use["biomass"]
        p["inventory"][i] -= 1
        if p["inventory"][i] <= 0:
            del p["inventory"][i]
        refresh_load(state)
        log(state, f"used {items[i]['name']} (+{use['biomass']} Bio-Mass)")
        out = {"used": items[i]["name"], "biomass_gained": use["biomass"], "healed": 0}
        if need:
            strengthen(state, need, out)
        elif is_stone(i):
            stone_gift(state, use["evolution"], out)
        elif use.get("evolution"):
            give_evolution(state, use["evolution"], out)
        return out | {"you": status(state)}
    _, amount = roll(use["heal"])
    healed = min(amount, p["max_hp"] - p["hp"])
    p["hp"] += healed
    p["inventory"][i] -= 1
    if p["inventory"][i] <= 0:
        del p["inventory"][i]
    refresh_load(state)
    log(state, f"used {items[i]['name']} (+{healed} HP)")
    return {"used": items[i]["name"], "healed": healed, "you": status(state)}


def t_rest(state):
    """SIMPLE: a rest in a safe place heals fully (3.5 heals level x1 HP per night)."""
    p = state["player"]
    loc = state["world"]["locations"][p["location"]]
    if not loc["safe"]:
        return {"error": f"{loc['name']} isn't safe enough to rest"}
    p["hp"] = p["max_hp"]
    mana.refill(p)
    support.heal_all(p)
    support.end_all(p)
    p.pop("step_failed", None)                            # a failed Mythical Step may be tried again after a rest
    revive(state)
    log(state, f"rested at {loc['name']}")
    return {"rested": True, "you": status(state)}


def t_skill_check(state, skill, difficulty):
    p = state["player"]
    name = R.find_skill(skill)
    if not name:
        return {"error": f"no skill '{skill}'", "skills": list(R.SKILLS)}
    dc = R.DIFFICULTY.get(difficulty.lower().strip())
    if dc is None:
        return {"error": f"difficulty must be one of {list(R.DIFFICULTY)}"}
    if R.SKILLS[name][1] and p["skill_ranks"].get(name, 0) < 1:
        log(state, f"{name} check refused (trained only)")
        return {"skill": name, "success": False, "why": "trained only: you have no ranks in it"}
    out = {"skill": name, "difficulty": f"{difficulty} (DC {dc})"} | R.check(R.skill_total(p, name), dc)
    log(state, f"{name} check DC {dc}: {'success' if out['success'] else 'failure'}")
    if not out["success"] and (offer := adapt.note(state, "fail_skill", name)):
        out["adaptation_offered"] = offer["name"]
    return out


def t_saving_throw(state, save, difficulty):
    save = save.lower().strip()
    if save[:4] in ("fort", "refl", "will"):
        save = {"fort": "fortitude", "refl": "reflex", "will": "will"}[save[:4]]
    if save not in R.SAVES:
        return {"error": "save must be fortitude, reflex or will"}
    dc = R.DIFFICULTY.get(difficulty.lower().strip())
    if dc is None:
        return {"error": f"difficulty must be one of {list(R.DIFFICULTY)}"}
    out = {"save": save, "difficulty": f"{difficulty} (DC {dc})"} | \
          R.check(R.save_bonus(state["player"], save), dc)
    log(state, f"{save} save DC {dc}: {'success' if out['success'] else 'failure'}")
    if not out["success"] and (offer := adapt.note(state, "fail_save", save)):
        out["adaptation_offered"] = offer["name"]
    return out


def t_roll_dice(state, count, sides):
    count, sides = max(1, min(int(count), 10)), max(2, min(int(sides), 100))
    rolls, total = roll(f"{count}d{sides}")
    log(state, f"rolled {count}d{sides} = {total}")
    return {"rolls": rolls, "total": total}


def t_shop(state, action="list", item="", count="1"):
    p = state["player"]
    return shop.t_shop(state, action, item, count, find_item=find_item, refresh_load=refresh_load, log=log,
                       carry_ok=lambda w: R.carried_weight(p, state["world"]["items"]) + w <= R.carry_limits(p["abilities"]["STR"])[2])


def t_quest(state, action, quest=""):
    out = quests.t_quest(state, action, quest, log=log, level_up=level_up,
                         give_evolution=lambda key, out: give_evolution(state, key, out))
    if "quest_done" in out:
        qid = next(k for k, q in state["world"]["quests"].items() if q["name"] == out["quest_done"])
        frontier.after_quest(state, qid, out, give_evolution=give_evolution, add_rank=add_rank)
    return out


TOOL_FUNCS = {"shop": t_shop, "quest": t_quest, "look": t_look, "move": t_move, "attack": t_attack, "absorb": t_absorb,
              "evolve": t_evolve, "rest": t_rest, "skill_check": t_skill_check,
              "saving_throw": t_saving_throw, "roll_dice": t_roll_dice,
              "biomass_heal": t_biomass_heal, "cast": t_cast,
              "recover_mana": t_recover_mana, "support": t_support, "inventory": t_inventory, "pickup": t_pickup, "drop": t_drop, "use_item": t_use_item}


def tool(tool_name, desc, **params):
    return {"type": "function", "function": {"name": tool_name, "description": desc,
            "parameters": {"type": "object", "required": list(params),
                           "properties": {k: {"type": v} for k, v in params.items()}}}}


DIFF_WORDS = ", ".join(R.DIFFICULTY)
TOOLS = [
    tool("inventory", "List what you carry, your load, and items lying here."),
    tool("pickup", "Pick up an item lying here (loot, moss). Only items that are really here.", item="string"),
    tool("drop", "Drop a carried item on the ground here.", item="string"),
    tool("use_item", "Use a carried item, e.g. healing moss. Items without an effect can't be used.", item="string"),
    tool("quest", "Quests. action: list (offers here, your active quests), accept (needs the quest giver "
         "here) or turn_in (goals done, giver here; the game pays the reward). quest = id or name.",
         action="string", quest="string"),
    tool("shop", "Buy or sell at a market (look shows a shop). action: list, buy or sell; item = item name; "
         "count = a number or 'all'. Only this tool moves coins; never invent prices.",
         action="string", item="string", count="string"),
    tool("look", "See the current place: description, exits, creatures, people, your stats."),
    tool("move", "Move to a neighbouring place (an exit id or name).", to="string"),
    tool("attack", "One round of melee against a creature here: you strike, it strikes back.",
         target="string"),
    tool("absorb", "Absorb a defeated creature for Bio-Mass and maybe a trait, or a carried Mana Stone "
         "(Bio-Mass and an evolution).", target="string"),
    tool("cast", "Use a skill that costs Mana on a creature here, instead of an attack. skill: an id from "
         "mana_skills, for example ice_spike. Only those listed there work. The creature answers.",
         skill="string", target="string"),
    tool("recover_mana", "Turn Bio-Mass into Mana (1 gives 2). amount = Bio-Mass to spend. Takes the player's action.",
         amount="integer"),
    tool("support", "Support an ally instead of attacking (only those in support_powers). power: living_armor, "
         "drip, threads, link or clone. ally = the ally's name ('' for clone). The creature answers.",
         power="string", ally="string"),
    tool("biomass_heal", "Spend Bio-Mass to heal (needs the Biomass Healing evolution). amount = Bio-Mass to spend. "
         "It takes the player's action: a living creature here strikes back.", amount="integer"),
    tool("evolve", 'Spend Bio-Mass on an evolution. Use name "list" to see them.', name="string"),
    tool("rest", "Heal to full HP. Only in safe places."),
    tool("skill_check", "A d20 skill check (Hide, Spot, Listen, Climb, Diplomacy, Bluff, "
         f"Sense Motive...). difficulty is one of: {DIFF_WORDS}.",
         skill="string", difficulty="string"),
    tool("saving_throw", "A d20 save against a danger: fortitude (poison, cold), reflex "
         f"(traps, falls), will (fear, charm). difficulty is one of: {DIFF_WORDS}.",
         save="string", difficulty="string"),
    tool("roll_dice", "Plain dice for anything else, e.g. random loot.",
         count="integer", sides="integer"),
]


STEP_TOOLS = ("move", "attack", "cast", "support")                              # these also give the steady trickle
TIME_TOOLS = ("move", "attack", "cast", "support", "rest", "skill_check", "look", "pickup")      # actions that let time pass for Passive Digestion


def run_tool(state, name, raw_args):
    func = TOOL_FUNCS.get(name)
    try:
        args = json.loads(raw_args or "{}") if isinstance(raw_args, str) else raw_args
        res = func(state, **args) if func else {"error": f"unknown tool {name}"}
        if name in TIME_TOOLS and "error" not in res and (d := passive_digest(state, name)):
            res = res | d | {"you": status(state)}
        return args, res
    except (ValueError, TypeError, KeyError, AttributeError) as e:
        return raw_args, {"error": f"bad arguments: {e}"}

# ---------------------------------------------------------------- the model

# How the game master talks. A switch to try (/style, or "Voice" in the play window). It changes ONLY the
# wording of the story: the tools, rules and numbers are the same. Our own words, no novel text.
STYLES = {
    "plain": ("Plain", "Then narrate in 2-5 vivid sentences, second person, using the tool results."),
    "dm": ("Old-school D&D", "Then narrate in 2-5 sentences, second person, as an old-school D&D dungeon master at the "
           "table: dry, fair and a little ominous. Say what the adventurer sees, hears and smells before what it means. "
           "Call a blow a blow and a miss a miss, give monsters habits and tells, let danger feel real, and never "
           "flatter or coddle. When nothing is pressing, end with a short 'What do you do?'."),
    "novel": ("Like the novel", "Then narrate in 3-6 sentences, second person, in the manner of a monster-evolution "
              "web novel: a slime's strange senses (vibration, taste, pressure, heat), a cool, curious mind that "
              "weighs risk and gain like a researcher, quiet hunger and delight at each new adaptation, a touch of "
              "dry humour. When a tool result shows an evolution, trait, level or title, announce it on its own line "
              "like a System message in [square brackets], without numbers. Never announce one the tools didn't give."),
}
DEFAULT_STYLE = "plain"


def set_style(state, name):
    key = name.lower().strip()
    if key not in STYLES:
        return {"error": f"choose one of: {', '.join(STYLES)}", "style": state.get("style", DEFAULT_STYLE)}
    state["style"] = key
    return {"style": key, "name": STYLES[key][0]}


def system_prompt(state, lore_text=""):
    w = state["world"]
    return ("You are the game master of a text role-playing game. " + w["premise"] + "\n\n"
            "RULES FOR YOU:\n"
            "- The game code owns all numbers. Never invent HP, damage, Bio-Mass, levels or dice.\n"
            "- To make anything happen, call a tool. Use look when unsure where things are.\n"
            "- Items: only the tools pickup, drop, use_item and inventory give or take items. Never say the\n"
            "  player has or finds an item unless a tool result says so; loot lies on the ground until picked up.\n"
            "- Money: only the shop tool buys or sells; coins come from tool results, never invent a price.\n"
            "- Quests and allies: only the quest tool starts or finishes a quest and pays rewards; never\n"
            "  promise or hand out a reward yourself. A person offers a quest only when look lists it. Allies\n"
            "  fight beside the player only if CURRENT STATE lists them; their blows come from tool results.\n"
            "- Do ONLY what the player's last message asks, then stop and narrate. Never move, attack,\n"
            "  absorb, evolve or rest on your own to 'help'; wait for the player's next message.\n"
            "- If a tool returns an error, the action did not happen: tell the player why.\n"
            f"- {STYLES.get(state.get('style'), STYLES[DEFAULT_STYLE])[1]}\n"
            "- People (like Lisa) are yours to voice. For anything risky or uncertain (sneaking,\n"
            "  spotting, persuading, lying, climbing) call skill_check; for dangers call saving_throw.\n"
            "  Pick an honest difficulty word; never decide success yourself.\n"
            "- Don't print a stats line: the game adds the true one under your story.\n\n"
            f"CURRENT STATE: {json.dumps(status(state))}\n"
            "RECENT EVENTS:\n" + "\n".join(state["log"][-LOG_LINES:]) +
            ("\n\n" + lore_text if lore_text else ""))


# ---------------------------------------------------------------- the dice report
# The model's style changes from story to story: sometimes it mentions the numbers,
# sometimes it writes pure prose. So Python adds its OWN short report of what the
# tools really did this turn (dice, hit or miss, damage), the same way every time.
# It comes straight from the tool results, so it is always true.

REPORT_MARK = "\u2694 "       # every report line starts with this sign


def pack_lines(r):
    return [f"  Pack {a['who']}: {a['enemy_attack']} -> " +
            (a["ally_hurt"] if "ally_hurt" in a else
             f"HIT you for {a['enemy_hit_you_for']} damage" if "enemy_hit_you_for" in a else "MISS")
            for a in r.get("pack_attacks", [])]


def round_lines(r):
    """The report after your blow or skill: allies, then the kill or the creature's answer."""
    lines = []
    for ally in r.get("ally_attacks", []):
        lines.append(f"  {ally['who']}: {ally['attack']} -> " +
                     (f"HIT for {ally['hit_for']} damage" if "hit_for" in ally else "MISS"))
    for ab in r.get("ally_abilities", []):
        got = (f"{ab['damage']} extra damage" if "damage" in ab else f"heals you {ab['healed']} HP" if "healed" in ab else
               f"+{ab['biomass_gained']} Bio-Mass" if "biomass_gained" in ab else ab["effect"])
        lines.append(f"  {ab['who']}'s {ab['ability']}: {got}")
    if "enemy" in r:
        lines.append(f"  Result: {r['enemy']}. +{r['xp_gained']} XP" +
                     (f", LEVEL UP to {r['level_up']} (+{r['hp_gained']} max HP)" if "level_up" in r else "") +
                     (", +1 ability point to spend" if "new_ability_point" in r else "") +
                     (", +1 feat to choose" if "new_feat" in r else ""))
        if "coins_found" in r:
            lines.append(f"  Coins: +{r['coins_found']}")
        lines.extend(pack_lines(r))
        if "loot_dropped" in r:
            lines.append(f"  Loot dropped: {', '.join(r['loot_dropped'])} (pick it up)")
        return lines
    lines.append(f"  Enemy HP left: {r['enemy_hp_left']}")
    if "enemy_changes" in r:
        lines.append(f"  {r['enemy_changes']}")
    lines.extend(pack_lines(r))
    return lines + enemy_lines(r)


def enemy_lines(r):
    """The creature's answer."""
    lines = [f"  Web: +{r['mana_drained']} Mana drained"] if "mana_drained" in r else []
    if r.get("enemy_lost_its_strike"):
        return lines + [f"  Enemy: loses its strike ({r['enemy_lost_its_strike']})"]
    if "enemy_attack" not in r:
        return lines
    hit = r.get("enemy_hit_you_for")
    if "enemy_target" in r:
        lines.append(f"  Enemy: {r['enemy_attack']} -> " + (r.get("ally_hurt") or "MISS"))
    else:
        lines.append(f"  Enemy: {r['enemy_attack']} -> " + (f"HIT you for {hit} damage" if hit is not None else "MISS"))
    lines += [f"  Slow drip: {d}" for d in r.get("drip", [])]
    if "enemy_crit_check" in r:
        lines.append(f"  Enemy crit: {r['enemy_crit_check']}")
    if "regen_hp" in r:
        lines.append(f"  Regeneration: +{r['regen_hp']} HP for {r['regen_paid']} Bio-Mass")
    if "you_died" in r:
        lines.append(f"  {r['you_died']}")
    return lines


def dice_report(calls):
    """calls: [(tool name, args, result), ...] from one turn -> the report text ("" if none)."""
    lines = []
    for name, args, r in calls:
        who = args.get("target", "") if isinstance(args, dict) else ""
        if name == "attack":
            if "error" in r:
                lines.append(f"{REPORT_MARK}Attack {who}: refused, {r['error']}")
                continue
            hit = r.get("you_hit_for")
            lines.append(f"{REPORT_MARK}Attack {who}\n  You:   {r['your_attack']} -> " +
                         (f"HIT for {hit}" + ("" if "(" in str(hit) else " damage") if hit is not None else "MISS"))
            if "crit_check" in r:
                lines.append(f"  Crit:  {r['crit_check']}")
            lines.extend(round_lines(r))
        elif name == "cast":
            if "error" in r:
                lines.append(f"{REPORT_MARK}Skill {args.get('skill', '')}: refused, {r['error']}")
                continue
            lines.append(f"{REPORT_MARK}{r['skill']} on {r['target']} ({r['mana_paid']} Mana)")
            if "your_attack" in r:
                hit = r.get("you_hit_for")
                lines.append(f"  You:   {r['your_attack']} -> " + (f"HIT for {hit} damage" if hit is not None else "MISS"))
            if "enemy_save" in r:
                lines.append(f"  Its save: {r['enemy_save']}")
            if "your_attack" not in r and "you_hit_for" in r:
                lines.append(f"  {r['you_hit_for']} damage")
            if "effect" in r:
                lines.append(f"  {r['effect']}")
            lines.extend(round_lines(r))
        elif name == "support":
            if "error" in r:
                lines.append(f"{REPORT_MARK}Support {args.get('power', '')}: refused, {r['error']}")
                continue
            paid = " and ".join(x for x in (f"{r['paid_bio_mass']} Bio-Mass" if "paid_bio_mass" in r else "",
                                            f"{r['mana_paid']} Mana" if "mana_paid" in r else "") if x)
            lines.append(f"{REPORT_MARK}{r['support']}" + (f" on {r['ally']}" if "ally" in r else "") +
                         (f" ({paid})" if paid else ""))
            if "released" in r:
                lines.append(f"  You let go of {r['released']}")
            if "target" in r:
                lines.extend(round_lines(r))
        elif name == "recover_mana":
            lines.append(f"{REPORT_MARK}Recover Mana: " + (r["error"] if "error" in r else
                         f"{r['paid_bio_mass']} Bio-Mass -> +{r['mana_back']} Mana"))
            if "error" not in r:
                lines.extend(enemy_lines(r))
        elif name == "quest" and args.get("action", "") in ("accept", "turn_in"):
            lines.append(f"{REPORT_MARK}Quest {args.get('action')}: " + (
                r["error"] if "error" in r else
                f"accepted '{r['accepted']}'" if "accepted" in r else
                f"'{r['quest_done']}' done" + (f", +{r['xp_gained']} XP" if "xp_gained" in r else "") +
                (f", +{r['biomass_gained']} Bio-Mass" if "biomass_gained" in r else "") +
                (f", +{r['coins_gained']}" if "coins_gained" in r else "") +
                (f", {r['ally_joined']} joins you" if "ally_joined" in r else "") +
                (f", received {', '.join(r['items_received'])}" if "items_received" in r else "") +
                (f", LEVEL UP to {r['level_up']}" if "level_up" in r else "") +
                "".join(f"\n  {r[k]}" for k in ("free_rank", "core_upgrade", "ally_learned", "new_land") if k in r) +
                (f"\n  New evolution: {r['new_evolution']}" if "new_evolution" in r else "")))
        elif name in ("absorb", "use_item") and isinstance(r, dict) and "biomass_gained" in r and "used" in r:
            lines.append(f"{REPORT_MARK}Absorb {r['used']}: +{r['biomass_gained']} Bio-Mass" +
                         (f"\n  New evolution: {r['new_evolution']}" if "new_evolution" in r else "") +
                         "".join(f"\n  Free rank: {f['evolution'].replace('_', ' ')} is now rank {f['rank']}" +
                                 (f" (new trait {f['new_trait']})" if f.get("new_trait") else "") for f in r.get("free_ranks", [])) +
                         (f"\n  {r['stone_note']}" if "stone_note" in r else ""))
        elif name in ("pickup", "drop", "use_item", "inventory"):
            lines.append(f"{REPORT_MARK}{name.replace('_', ' ').title()} {args.get('item', '')}: " + (
                r["error"] if "error" in r else
                f"{r['picked_up']}" + f" (load {r['load']})" if "picked_up" in r else
                f"dropped {r['dropped']}" if "dropped" in r else
                f"used {r['used']}, healed {r['healed']} HP" if "used" in r else f"carrying {r['carrying']}, {r['load']}"))
        elif name == "shop" and args.get("action", "list") in ("buy", "sell"):
            lines.append(f"{REPORT_MARK}Shop {args.get('action')} {args.get('item', '')}: " + (
                r["error"] if "error" in r else
                f"bought {r['count']} x {r['bought']} for {r['paid']} ({r['coins_left']} left)" if "bought" in r else
                f"sold {r['count']} x {r['sold']} for {r['received']} ({r['coins']} now)"))
        elif name == "absorb" and any(k in r for k in ("new_title", "core_upgrade", "free_ranks", "memory_xp")):
            if "new_title" in r:
                lines.append(f"{REPORT_MARK}Title earned: {r['new_title']}")
            if "core_upgrade" in r:
                lines.append(f"{REPORT_MARK}{r['core_upgrade']}")
            for f in r.get("free_ranks", []):
                lines.append(f"{REPORT_MARK}Free rank: {f['evolution'].replace('_', ' ')} is now rank {f['rank']}" + (f" (new trait {f['new_trait']})" if f.get("new_trait") else ""))
            if "memory_xp" in r:
                lines.append(f"{REPORT_MARK}Memory Resonance: +{r['memory_xp']} XP")
        elif name == "biomass_heal":
            lines.append(f"{REPORT_MARK}Biomass heal: " + (r["error"] if "error" in r else
                         f"{r['paid_bio_mass']} Bio-Mass -> +{r['healed']} HP" + (f"\n  Enemy: {r['enemy_attack']} -> " + (f"HIT you for {r['enemy_hit_you_for']} damage" if "enemy_hit_you_for" in r else "MISS") if "enemy_attack" in r else "")))
        elif name == "evolve" and "evolved" in r:
            lines.append(f"{REPORT_MARK}Evolve {r['evolved']}: rank {r['rank']}, paid {r['paid_bio_mass']} Bio-Mass, next rank {r['next_rank_costs']}" +
                         (f"\n  QUALITATIVE EVOLUTION, new trait: {r['qualitative_trait']}" if r.get("qualitative_trait") else ""))
        elif name == "absorb":
            lines.append(f"{REPORT_MARK}Absorb {who}: " + (r["error"] if "error" in r else
                         f"+{r['biomass_gained']} Bio-Mass" + (f", new trait: {r['new_trait']}" if "new_trait" in r else "")))
        elif name in ("skill_check", "saving_throw") and "roll" in r:
            what = r.get("skill") or r.get("save", "")
            lines.append(f"{REPORT_MARK}{what.title()} {r['difficulty']}: {r['roll']} -> "
                         + ("SUCCESS" if r["success"] else "FAILURE"))
        elif name == "roll_dice" and "total" in r:
            lines.append(f"{REPORT_MARK}Dice {args.get('count')}d{args.get('sides')}: {r['rolls']} = {r['total']}")
        if isinstance(r, dict) and r.get("adaptation_offered"):
            lines.append(f"{REPORT_MARK}ADAPTATION OFFERED: {r['adaptation_offered']} (see the sheet, or /adapt)")
    return "\n".join(lines)


def strip_report(text):
    """The report is for the player's eyes: cut it before the model or the lorebook reads a story."""
    keep, skip = [], False
    for line in text.split("\n"):
        if line.startswith(REPORT_MARK):
            skip = True
        elif skip and not line.startswith("  "):
            skip = False
        if not skip:
            keep.append(line)
    return "\n".join(keep).rstrip()


# Longest answer the model may write, in tokens. Without a limit a small model can ramble for
# minutes. The retry only needs a tool call, so it gets less. (Hidden "thinking" counts too.)
MAX_TOKENS, MAX_TOKENS_RETRY = 1500, 600


# Gemma can leak its hidden-thought markers into the reply, even with thinking off (seen on oldbeast:
# nothing but markers, repeated up to the length limit). Cut them, with anything inside them.
THOUGHT = re.compile(r"<\|channel>.*?(?:<channel\|>|\Z)|<channel\|>", re.S)


def ask_model(url, model, messages, tools=True, only=None):
    """tools=False: a plain answer, no tools (used for the lorebook summary).
    only="attack": offer just that tool and tell the server the model must call it."""
    ask = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS} | ({"tools": TOOLS} if tools else {})
    if only:
        ask |= {"tools": [t for t in TOOLS if t["function"]["name"] == only], "tool_choice": "required",
                "max_tokens": MAX_TOKENS_RETRY}
    body = json.dumps(ask).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    for attempt in range(1, ASK_TRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                reply = json.load(r)["choices"][0]["message"]
            text = reply.get("content") or ""
            clean = THOUGHT.sub("", text)
            if clean != text:
                reply["content"] = clean.strip()
                if not reply["content"] and not reply.get("tool_calls") and attempt < ASK_TRIES:
                    print(f"  (the model answered with thought markers only, trying again: {attempt}/{ASK_TRIES - 1})")
                    continue
            return reply
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:500]
            # LM Studio could not read the model's own output (e.g. a garbled tool call:
            # "does not match the expected peg-native format"). The model samples new
            # text each time, so the same question usually works on the next try.
            if "expected" in text and "format" in text and attempt < ASK_TRIES:
                print(f"  (LM Studio couldn't read the model's answer, trying again: {attempt}/{ASK_TRIES - 1})")
                continue
            hint = ("The model's answer was garbled several times in a row: send the same "
                    "action again." if "format" in text else
                    "Check the --model ID against http://127.0.0.1:1234/v1/models")
            sys.exit(f"LM Studio said {e.code}: {text}\n{hint}")
        except OSError as e:
            sys.exit(f"Can't reach {url} ({getattr(e, 'reason', e)}).\n"
                     "Is LM Studio's server running? Model Server page > server on.")


# Some models narrate an action without calling its tool, so nothing happens in the game (and,
# seeing that in the history, they keep doing it). When the player's message plainly orders one of
# these actions, the game makes the model call the tool.
ACTION_TOOLS = [(tool, re.compile(r"\s*(?:(?:ok|okay|now|then|and)[,\s]+)*(?:(?:i|let'?s)\s+(?:(?:will|want to|try to)\s+)?)?"
                                  r"(?:" + verbs + r")\b", re.I)) for tool, verbs in (
    ("rest", r"rest|sleep|go to sleep|take a (?:rest|nap)"),
    ("cast", r"cast|web|glue|vanish|(?:use|shoot|fire|throw|launch)\s+(?:an?\s+|my\s+|the\s+)?"
             r"(?:ice spike|web|magical weaving|selective viscosity|pigment mimicry|explosive steps|"
             r"mark of rupture|wind blade|holy light|vacuum detonation)"),
    ("support", r"(?:wrap|armou?r|link)\s+(?:lisa|pip|elle|dan)\b|(?:make|create|split off)\s+(?:a\s+)?clone|"
                r"use\s+(?:my\s+)?(?:living armou?r|slow.drip|feeding threads|synergy link)"),
    ("attack", r"attack|hit|strike|slam|fight"),
    ("absorb", r"absorb|devour"),
    ("move", r"(?:go|walk|head|travel|move|return)\s+(?:back\s+)?(?:to|into|toward|towards)"),
    ("pickup", r"pick up"),
    ("drop", r"drop"),
    ("shop", r"buy|sell"),
    ("quest", r"accept the quest|turn in|report back"),
)]
FORCE_TRIES = 2          # how often the game insists on the tool before giving up on the turn


def action_needed(player_text):
    """The tool the player's message asks for, or None (questions and talk need no tool)."""
    if player_text.strip().endswith("?"):
        return None
    return next((tool for tool, pattern in ACTION_TOOLS if pattern.match(player_text)), None)


def one_action(player_text):
    """True when the message asks for a single thing: nothing that joins a second action or asks
    for repeats ("and", "then", a comma, "until", "twice"...)."""
    return not re.search(r"\b(?:and|then|until|all|every|both|twice|times|keep)\b|[,;]", player_text.strip(), re.I)


# A model with no tools on offer sometimes writes the call as plain text: cut it from the story.
RAW_CALL = re.compile(r"<tool_call>.*?(?:</tool_call>|\Z)|<function=.*?(?:</function>|\Z)", re.S)


def add_report(story, calls_done):
    report = dice_report(calls_done)
    return story + ("\n\n" + report if report else "")


def model_turn(state, history, player_text, url, model, report=None, check=True, use_lore=True):
    """One player turn: the model may call several tools, then narrates.
    The checker (rpg_checker.py) then compares the numbers in the story with the
    game and asks for a rewrite, at most MAX_REWRITES times.
    report: a function that gets one line per step (print in the terminal), or None.
    use_lore: put the lorebook (rpg_lorebook.py) into the prompt."""
    lore_text, cards = lore.prompt_block(state, player_text) if use_lore else ("", [])
    if report and lore_text:
        report(f"  [lorebook] {len(lore.book(state)['summaries'])} summaries + cards: "
               f"{', '.join(cards) or 'none match'}")
    history = [h | {"content": strip_report(h["content"])} for h in history]   # no dice reports for the model
    messages = [{"role": "system", "content": system_prompt(state, lore_text)}] + history + \
               [{"role": "user", "content": player_text}]
    results, rewrites = [], 0                     # this turn's tool results, for the checker
    calls_done = []                               # (tool, args, result) for the dice report
    need, forced = action_needed(player_text), 0
    force = need                                  # a plain order: require its tool from the first call
    done = False                                  # the one action asked for was tried: only narrate now
    for step in range(1, MAX_STEPS + checker.MAX_REWRITES + FORCE_TRIES + 1):
        t0 = time.time()
        if done:                                  # no tools offered, so it can't keep playing
            reply = ask_model(url, model, messages, tools=False)
            reply = {"content": reply.get("content")}
        elif force:
            reply = ask_model(url, model, messages, only=force)
        else:
            reply = ask_model(url, model, messages)
        force = None
        if report:
            report(f"  [step {step}] model answered in {time.time() - t0:.1f} s")
        keep = {"role": "assistant", "content": reply.get("content") or ""}
        if reply.get("tool_calls"):
            keep["tool_calls"] = reply["tool_calls"]
        messages.append(keep)                     # (drops the model's hidden reasoning)
        calls = reply.get("tool_calls") or []
        if not calls:
            if need and not any(name == need for name, _, _ in calls_done):
                messages.pop()                    # never let the model see its made-up story
                if report:
                    report(f"  [step {step}] no '{need}' tool call, so nothing happened: asking again")
                if forced == FORCE_TRIES:         # the made-up story is not shown or remembered
                    return add_report(f"(The game master did not carry out your '{need}', so it did not happen. "
                                      "Send it again.)", calls_done)
                forced, force = forced + 1, need
                continue
            story = RAW_CALL.sub("", reply.get("content") or "").strip() or "(the model said nothing)"
            problems = checker.find_problems(story, state["player"], results) if check else []
            if not problems:
                if report and check:
                    report(f"  [step {step}] checker: numbers OK" +
                           (f" after {rewrites} rewrite(s)" if rewrites else ""))
                return add_report(story, calls_done)
            if report:
                report(f"  [step {step}] checker: {'; '.join(problems)}")
            if rewrites == checker.MAX_REWRITES:  # give up: keep the story, flag it
                return add_report(story + ("\n(Checker: some numbers above are still wrong after "
                                           f"{rewrites} rewrites. The line below is the truth.)"), calls_done)
            rewrites += 1
            messages.append({"role": "user", "content": checker.rewrite_request(problems)})
            continue
        for call in calls:
            name = call["function"]["name"]
            args, result = run_tool(state, name, call["function"]["arguments"])
            results.append(result)
            calls_done.append((name, args, result))
            if report:
                report(f"  [step {step}] tool {name}({args}) -> {json.dumps(result)[:200]}")
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(result)})
            if name == need and one_action(player_text):     # worked or refused: that was the turn
                done = True
    return add_report(f"(That was too many actions for one turn: the game stopped after {step} model calls "
                      "before the game master wrote a story. The actions below DID happen. "
                      "Next time ask for one thing at a time, e.g. \"attack the ant\".)", calls_done)

def after_turn(state, player_text, story, url=None, model=None, report=None, every=lore.SUMMARY_EVERY):
    """Write the turn into the lorebook journal; every `every` turns, summarize.
    With no model (url None, e.g. --manual) Python writes the summary."""
    lore.record_turn(state, player_text, strip_report(story))
    ask = (lambda msgs: ask_model(url, model, msgs, tools=False).get("content") or "") if url else None
    t0 = time.time()
    adapt.name_offers(state, ask)                         # the model names new offers; code keeps the numbers
    done = lore.maybe_summarize(state, ask, every, report)
    if done and report:
        report(f"  [{done}, {time.time() - t0:.1f} s]")
    return done

# ---------------------------------------------------------------- the chat loop

HELP = """Type what Halon does, in your own words. Commands:
  /sheet   character sheet                       /train <skill>  buy a skill rank (Bio-Mass)   /raise <STR..> spend an ability point
  /adapt   adaptation offers (new from what keeps hurting you); /adapt <name> takes one
  /fuse    list fusions, /fuse <name> fuses two rank-11 evolutions into a new one (you keep both)
  /step <form>  take the Mythical Step as a form (bulwark, stalker, mender); /form <form> chooses one for a step you already took (levels 11, 21...)
  /feats   list feats                            /feat <name>    take a feat (/feat skill focus hide)
  /log     recent events                         /help  this text      /quit  save and leave
  /lore    the lorebook (long-term memory)       /remember <text>  add your own note to it
  /style <plain|dm|novel>  how the game master talks
  /regen <on|off>  Biomass Regeneration on or off"""

MANUAL_HELP = """Manual mode: you call the tools yourself, no model. Examples:
  look | move mossy_path | attack ant | absorb ant | evolve list | evolve efficient_digestion
  cast ice_spike ant (or web, glue; needs a Magic Core) | recover_mana 3
  support living_armor lisa | support clone
  biomass_heal 3 (after evolving biomass_healing) | rest | skill_check hide average | saving_throw fortitude tough | roll_dice 1 20
  /sheet | /train hide | /feat toughness | /lore | /remember <text> | /quit"""


def sheet_text(p):
    """The character sheet as text, for the terminal (the web page draws its own)."""
    lines = [f"{p['name']}, {p['race']}, {p['cls']['name']} level {p['level']}",
             f"HP {p['hp']}/{p['max_hp']}  AC {R.ac(p)}  BAB {R.bab(p):+d}  "
             f"slam {R.attack_bonus(p):+d} (1d6{R.damage_bonus(p):+d})  "
             f"XP {p['xp']}/{R.xp_for_level(p['level'] + 1)}  Bio-Mass {p['biomass']}",
             "  ".join(f"{a} {v} ({R.mod(v):+d})" for a, v in p["abilities"].items()),
             *([f"Ability points to spend: {p['ability_points']} (/raise STR, DEX, CON, INT, WIS or CHA)"]
               if p.get("ability_points") else []),
             *([f"Feats ({p.get('feat_points', 0)} slot(s) to fill): " + (", ".join(p.get("feats", [])) or "none")]
               if p.get("feats") or p.get("feat_points") else []),
             "Saves: " + "  ".join(f"{s.title()} {R.save_bonus(p, s):+d}" for s in R.SAVES),
             f"Skills (ranks cost Bio-Mass: /train <skill>; * = class skill, you have {p['biomass']} Bio-Mass):"]
    for s, (ab, trained) in R.SKILLS.items():
        ranks = p["skill_ranks"].get(s, 0)
        if trained and ranks < 1:
            continue
        lines.append(f"  {'*' if R.is_class_skill(p, s) else ' '} {s:<20} {ab}  ranks {int(ranks):<3} "
                     f"total {R.skill_total(p, s):+d}  next rank {R.skill_rank_cost(p, s)} Bio-Mass")
    lines.append("Traits: " + (", ".join(f"{t['name']} ({t['text']})" for t in p["traits"]) or "none"))
    lines.append("Evolutions: " + (", ".join(f"{k} x{p['evolutions'].count(k)}" for k in dict.fromkeys(p["evolutions"])) or "none"))
    return "\n".join(lines)


def manual_call(state, line):
    """'attack giant ant' -> run tool attack(target='giant ant')."""
    name, _, rest = line.partition(" ")
    params = {"move": ["to"], "attack": ["target"], "absorb": ["target"], "evolve": ["name"],
              "roll_dice": ["count", "sides"], "skill_check": ["skill", "difficulty"],
              "saving_throw": ["save", "difficulty"], "pickup": ["item"], "drop": ["item"],
              "use_item": ["item"], "biomass_heal": ["amount"], "recover_mana": ["amount"],
              "cast": ["skill", "target"], "support": ["power", "ally"], "quest": ["action", "quest"],
              "shop": ["action", "item", "count"]}.get(name, [])
    if name in ("skill_check", "saving_throw"):          # last word(s) = difficulty
        words = rest.split()
        n = 2 if " ".join(words[-2:]).lower() == "nearly impossible" or \
                 " ".join(words[-2:]).lower() == "very easy" else 1
        values = [" ".join(words[:-n]), " ".join(words[-n:])]
    else:
        if name == "shop":                                   # shop sell rabbit foot 2 / shop buy mana stone
            w = rest.split()
            cnt = w.pop() if len(w) > 2 and (w[-1].isdigit() or w[-1].lower() == "all") else "1"
            values = [w[0] if w else "list", " ".join(w[1:]), cnt]
        else:
            values = rest.split(" ", 1) if name in ("cast", "support") else rest.split() if name == "roll_dice" else (rest.split(" ", 1) if name == "quest" else [rest] if rest else [])
    return run_tool(state, name, dict(zip(params, values)))[1]


def main():
    ap = argparse.ArgumentParser(description="Tiny AI RPG on a local model.")
    ap.add_argument("--model", default="gpt-oss-20b")
    ap.add_argument("--url", default="http://127.0.0.1:1234/v1/chat/completions")
    ap.add_argument("--manual", action="store_true", help="no model: type tool calls yourself")
    ap.add_argument("--new", action="store_true", help="start a new game (old save is replaced)")
    ap.add_argument("--quiet", action="store_true", help="hide the tool calls")
    ap.add_argument("--no-check", action="store_true", help="switch the story checker off")
    ap.add_argument("--no-lore", action="store_true", help="no lorebook in the prompt (to compare)")
    ap.add_argument("--lore-every", type=int, default=lore.SUMMARY_EVERY,
                    help="summarize every N turns (default 10; 3 is handy for a test)")
    ap.add_argument("--xp", type=int, help="TEST ONLY: set your XP at the start (levels up as needed)")
    ap.add_argument("--bio", type=int, help="TEST ONLY: set your Bio-Mass at the start")
    ap.add_argument("--seed", type=int, help="fixed dice, for repeatable tests")
    a = ap.parse_args()
    if a.seed is not None:
        random.seed(a.seed)

    state = load_game(a.new)
    if a.xp or a.bio:                              # test shortcuts: reach level 11 or rank 11 without hours of play
        state["player"]["xp"] = a.xp or state["player"]["xp"]
        state["player"]["biomass"] = a.bio or state["player"]["biomass"]
        level_up(state)
        save_game(state)
    print(f"== {state['world']['title']} ==  (save: {SAVE_FILE})")
    print(MANUAL_HELP if a.manual else HELP)
    history = []                                   # past turns: player text + story only
    for j in lore.book(state)["journal"][-KEEP_TURNS:]:    # after a restart: the last turns
        history += [{"role": "user", "content": j["player"]},
                    {"role": "assistant", "content": j["story"]}]
    while True:
        try:
            line = input("\n> ").strip()
        except EOFError:
            line = "/quit"
        if not line:
            continue
        if line == "/quit":
            save_game(state)
            print("Saved. Bye!")
            return
        if line in ("/help", "help"):
            print(MANUAL_HELP if a.manual else HELP)
            continue
        if line in ("/sheet", "/state"):
            print(sheet_text(state["player"]))
            for s in class_steps(state):
                if s["available"]:
                    print(f"Mythical Step ready: {s['name']} costs {s['cost']} Bio-Mass, Fortitude save {s['difficulty']} (type /step"
                          + ("" if not s["forms"] else " " + "|".join(f["id"] for f in s["forms"])) + ")")
                elif s["needs_form"]:
                    print(f"{s['name']} still needs a form: /form " + "|".join(f["id"] for f in s["forms"]))
            continue
        if line in ("/inv", "/inventory"):
            print(json.dumps(t_inventory(state), indent=1))
            continue
        if line.startswith("/raise"):
            print(R.raise_ability(state["player"], line[6:]))
            save_game(state)
            continue
        if line.startswith("/adapt"):
            arg = line[6:].strip()
            offers = state["player"].get("offers", [])
            if not arg:
                for o in offers:
                    print(f"  {o['name']:<24} {o['text']}, {o['cost']} Bio-Mass" + (f"  ({o['story']})" if o["story"] else ""))
                print("  (none waiting)" if not offers else "  /adapt <name> accepts, /adapt no <name> dismisses")
            elif arg.lower().startswith("no "):
                print(adapt.dismiss(state, arg[3:]))
                save_game(state)
            else:
                print(adapt.accept(state, arg))
                save_game(state)
            continue
        if line.startswith("/fuse"):
            if line.strip() == "/fuse":
                for o in fusion_options(state):
                    print(f"  {o['id']:<22} {o['text']}: parents at {o['parent_ranks']} (need rank {o['min_rank']}), "
                          f"{o['cost']} Bio-Mass" + ("  [DONE]" if o["done"] else "  [READY]" if o["ready"] else ""))
            else:
                print(json.dumps(fuse(state, line[5:]), indent=1))
                save_game(state)
            continue
        if line.startswith("/form"):
            print(json.dumps(choose_form(state, line[5:]), indent=1))
            save_game(state)
            continue
        if line.startswith("/step"):
            print(json.dumps(take_class_step(state, line[5:]), indent=1))
            save_game(state)
            continue
        if line == "/feats":
            for c in R.feat_choices(state["player"]):
                print(f"  {c['name']:<22} {c['text']}" + (f"  [{c['locked']}]" if c["locked"] else ""))
            continue
        if line.startswith("/feat"):
            print(R.take_feat(state["player"], line[5:]))
            save_game(state)
            continue
        if line.startswith("/train"):
            print(R.train(state["player"], line[6:]))
            save_game(state)
            continue
        if line.startswith("/style"):
            r = set_style(state, line[6:])
            print(r.get("error") or f"Voice: {r['name']}")
            save_game(state)
            continue
        if line.startswith("/regen"):
            r = set_regen(state, line[6:])
            print(r.get("error") or f"Biomass Regeneration is {r['regen']}" + ("" if r["have_it"] else " (you don't have it yet)"))
            save_game(state)
            continue
        if line == "/lore":
            print(lore.show(state))
            continue
        if line.startswith("/remember"):
            note = line[9:].strip()
            if note:
                card = lore.add_entry(state, "note", f"Note {state['turn']}", note)
                print(f"Noted (always in the prompt): {card['notes'] or '(cut: no game numbers, please)'}")
                save_game(state)
            continue
        if line == "/log":
            print("\n".join(state["log"][-LOG_LINES:]) or "(nothing yet)")
            continue
        state["turn"] += 1
        expire_ground(state)
        if a.manual:
            result = manual_call(state, line)
            for key, value in result.items():      # one line per result
                if key == "you":
                    continue                       # stats: see /sheet
                print(f"  {key}: {json.dumps(value) if isinstance(value, (dict, list)) else value}")
            done = after_turn(state, line, json.dumps({k: v for k, v in result.items() if k != "you"}),
                              every=a.lore_every)
            if done:
                print(f"  [{done}]")
        else:
            try:
                story = model_turn(state, history, line, a.url, a.model, None if a.quiet else print,
                                   check=not a.no_check, use_lore=not a.no_lore)
            except SystemExit as e:                # LM Studio problem: keep playing
                print(f"\n(game master unreachable) {e}")
                save_game(state)
                continue
            print("\n" + story)
            print(status_line(state))              # the truth, from the save, not the model
            history += [{"role": "user", "content": line},
                        {"role": "assistant", "content": story}]
            history = history[-2 * KEEP_TURNS:]
            if not a.no_lore:
                after_turn(state, line, story, a.url, a.model, None if a.quiet else print, a.lore_every)
        save_game(state)                           # save after every turn


if __name__ == "__main__":
    main()
