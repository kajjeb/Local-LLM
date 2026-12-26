"""
rpg_frontier.py: the game goes on past the novel notes. No model needed.

The notes end around chapter 305. From there on, CODE builds the world, one zone at a time, from
word lists and the rules we already know (ranks, rarity, elites drop mana stones, packs...).
Everything here is OUR design, not the book's.

It opens when you beat the Web Sovereign or reach level 14. Each zone has a camp (safe, with a
shop), wilds (a pack of three), deeps (a new creature and an elite) and a lair (a boss), new
evolutions from the new creatures, a main quest and side quests. Turning in the zone's main quest
opens the next one. A zone's numbers are set from YOUR numbers on the day it is built.

The zones are kept in the save (state["frontier"]) and merged into the world when a save loads.
"""

import random

import rpg_rules as R

OPEN_LEVEL = 14
HUB = "thalendor_gate"

#            id, zone name, adjective, two creature names, elite, boss, warden
THEMES = [("ashen", "Ashen Marsh", "Ashen", "Cinder Toad", "Soot Heron", "Ember Matriarch", "The Smouldering King", "Maren"),
          ("crystal", "Crystal Caves", "Glass", "Shard Crawler", "Prism Bat", "Faceted Stalker", "The Hollow Geode", "Tovin"),
          ("sunken", "Sunken Ruins", "Drowned", "Tide Skitterer", "Ruin Eel", "Coral Sentinel", "The Drowned Regent", "Ysra"),
          ("thorn", "Thornwood", "Bramble", "Thorn Hound", "Sap Mantis", "Briar Ogre", "The Rootbound Queen", "Fenn"),
          ("frost", "Frost Ridge", "Rime", "Snow Lurker", "Ice Moth", "Glacier Ram", "The White Wyrm", "Oda"),
          ("storm", "Storm Cliffs", "Gale", "Spark Lizard", "Thunder Kite", "Charged Colossus", "The Sky Tyrant", "Bex")]

#       effect of one rank, theme (for Mythical Step paths), organ, what it does
GIFTS = [({"natural_armor": 1}, "tank", "Carapace", "natural armor +1"),
         ({"max_hp": 6}, "tank", "Marrow", "max HP +6"),
         ({"attack_bonus": 1}, "hunter", "Eyes", "attack +1"),
         ({"damage_bonus": 2}, "hunter", "Sinew", "slam damage +2"),
         ({"regen_bonus": 1, "max_hp": 2}, "healer", "Ichor", "regeneration +1, max HP +2"),
         ({"heal_bonus": 1, "max_hp": 2}, "healer", "Gland", "Bio-Mass healing +1, max HP +2"),
         ({"absorb_bonus": 3}, "devourer", "Gut", "absorbing gives 3 more Bio-Mass"),
         ({"absorb_xp_pct": 5}, "devourer", "Cortex", "absorbing gives 5% more of the creature's XP")]

CHARMS = [("Ring", {"attack_bonus": 1}, "attack +1"), ("Amulet", {"max_hp": 12}, "max HP +12"),
          ("Band", {"natural_armor": 1}, "natural armor +1"), ("Fang Charm", {"damage_bonus": 2}, "slam damage +2"),
          ("War Banner", {"ally_damage": 1, "ally_attack": 1}, "allies hit better and harder"),
          ("Lucky Bell", {"free_rank_chance": 3}, "+3% chance of a free rank")]


def _q(name, desc, effect):
    return {"name": name, "text": desc, "effect": effect, "ours": True}


def _evo(cost, effect, text, source, q11, q21, growth=1.4):
    return {"cost": cost, "growth": growth, "effect": effect, "text": text, "from_prey": source,
            "qualitative": {"11": q11, "21": q21}}


# Group buffs: rewards of the frontier's side quests (ch 199 has Halon link and armor his whole group).
GROUP = {
    "collective_synapse": _evo(60, {"ally_attack": 1, "ally_damage": 1},
        "Your allies hit better and harder (+1 attack, +1 damage): your minds are linked.", "a frontier side quest",
        _q("Battle Chorus", "Ally abilities +5%.", {"ally_chance": 5}), _q("One Mind", "Allies +2 damage.", {"ally_damage": 2})),
    "living_armor": _evo(60, {"ally_ward": 1},
        "AC +1 while an ally fights beside you: you wrap each other in living armor.", "a frontier side quest",
        _q("Shared Shell", "Max HP +15.", {"max_hp": 15}), _q("Bulwark of Friends", "AC +1 more with an ally.", {"ally_ward": 1})),
    "war_chorus": _evo(60, {"ally_chance": 3},
        "Your allies' abilities fire 3% more often.", "a frontier side quest",
        _q("Rallying Call", "Allies +1 attack.", {"ally_attack": 1}), _q("Crescendo", "Ally abilities +5%.", {"ally_chance": 5})),
}

# The Magic Core line past the book's Superior core: each core quest gives the next one.
CORES = {
    "radiant_core": _evo(120, {"attack_bonus": 1, "max_hp": 8}, "Attack +1, max HP +8: a core that shines through your body.",
        "a frontier core quest", _q("Radiance", "Slam damage +3.", {"damage_bonus": 3}), _q("Dawn Core", "Max HP +20.", {"max_hp": 20}), 1.5),
    "astral_core": _evo(240, {"damage_bonus": 2, "natural_armor": 1}, "Slam damage +2, natural armor +1: a core that holds a piece of the sky.",
        "a frontier core quest", _q("Star Paths", "Attack +2.", {"attack_bonus": 2}), _q("Constellation", "Max HP +30.", {"max_hp": 30}), 1.5),
    "world_core": _evo(480, {"attack_bonus": 2, "max_hp": 15}, "Attack +2, max HP +15: your core beats with the land itself.",
        "a frontier core quest", _q("World Pulse", "Regeneration +3.", {"regen_bonus": 3}), _q("Heart of Everything", "Slam damage +6.", {"damage_bonus": 6}), 1.5),
}
CORE_LINE = ["magic_core", "superior_magic_core"] + list(CORES)

ALLY_SKILLS = {"lisa": [("Foxfire Storm", "damage"), ("Mirage Dance", "daze"), ("Star-Tail Lance", "damage")],
               "pip": [("Stone Ward", "guard"), ("Rallying Shout", "focus"), ("Unbreakable", "guard")],
               "elle": [("Moonbloom", "heal"), ("Pollen Veil", "daze"), ("Verdant Tide", "heal")]}


def is_open(state):
    return state.get("frontier_open") or state["player"]["level"] >= OPEN_LEVEL


def build_zone(state, n):
    """One zone as plain data. Same save seed + zone number + player numbers = same zone."""
    p = state["player"]
    rnd = random.Random(f"{state['frontier']['seed']}-{n}")
    tid, place, adj, sp1, sp2, elite, boss, warden = THEMES[(n - 1) % len(THEMES)]
    cycle = (n - 1) // len(THEMES)
    if cycle:                                              # after all themes: the same lands, gone deeper
        deeper = ["Deep", "Elder", "Primal"][min(cycle - 1, 2)]
        place, sp1, sp2, elite = f"{deeper} {place}", f"{deeper} {sp1}", f"{deeper} {sp2}", f"{deeper} {elite}"
        boss = f"{boss} Reborn"
    z = f"z{n}"
    level = max(OPEN_LEVEL, p["level"])
    hit_at = R.attack_bonus(p) + 10 + (n - 1) // 2        # about a coin flip to hit, a little harder each zone
    swing = max(4, R.ac(p) - 10 + (n - 1) // 2)
    hp = max(3 * level, int((3.5 + R.damage_bonus(p)) * 4))   # never paper-thin
    bite = p["max_hp"]

    gifts = rnd.sample(GIFTS, 3)
    evos, keys = {}, []
    for who, (effect, theme, organ, says) in zip((sp1, sp2, elite), gifts):
        key = f"{z}_{organ.lower()}"
        keys.append(key)
        evos[key] = _evo(4 * level, effect, f"{who} {organ}: {says} per rank (frontier, our design).", f"Absorb a {who}",
                         _q(f"{adj} {organ}", f"Twice the gift of one rank: {says}.", dict(effect)),
                         _q(f"Perfected {organ}", f"The same gift once more: {says}.", dict(effect)))

    def beast(i, name, kind, hp_x, atk, ac, dmg, xp, bio, rarity, respawn, **more):
        return {"id": f"{z}_{i}", "name": name, "kind": f"{z}_{kind}", "hp": max(10, int(hp * hp_x)), "attack": swing + atk,
                "ac": hit_at + ac, "damage": dmg, "xp": xp * level, "biomass": bio * level, "level": level,
                "rarity": rarity, "respawn_turns": respawn, "theme": tid} | more

    trophy = lambda who: f"{z}_{who.split()[-1].lower()}_trophy"
    t1, t2, shard, stone, potion = trophy(sp1), trophy(sp2), f"{z}_core_shard", f"{z}_mana_stone", f"{z}_potion"
    items = {
        t1: {"name": f"{sp1} Trophy", "weight": 0.5, "value": 8 * level, "text": f"Proof of a {sp1}. Sells well."},
        t2: {"name": f"{sp2} Trophy", "weight": 0.5, "value": 10 * level, "text": f"Proof of a {sp2}. Sells well."},
        shard: {"name": f"{adj} Core Shard", "weight": 0.5, "value": 20 * level, "text": "A splinter of a greater core. The warden wants two."},
        stone: {"name": f"{adj} Mana Stone", "weight": 0.5, "value": 30 * level, "text": f"A mana stone of the {elite}. Absorb it for Bio-Mass and its evolution.",
                "use": {"biomass": 6 * level, "evolution": keys[2]}},
        potion: {"name": f"{adj} Draught", "weight": 0.5, "value": 5 * level, "text": "A strong healing drink.",
                 "use": {"heal": f"4d6+{p['max_hp'] // 4}"}}}
    sells = {potion: 12 * level, stone: 90 * level}
    for k, (form, effect, says) in enumerate(rnd.sample(CHARMS, 3)):
        cid = f"{z}_charm{k}"
        items[cid] = {"name": f"{adj} {form}", "weight": 0.5, "value": 40 * level,
                      "text": f"A magic item: use it and your body takes it in ({says}, permanent).", "use": {"charm": effect}}
        sells[cid] = 120 * level

    camp, wilds, deeps, lair = f"{z}_camp", f"{z}_wilds", f"{z}_deeps", f"{z}_lair"
    back = HUB if n == 1 else f"z{n - 1}_camp"
    pack = [beast(f"pack{i}", sp1, "a", 0.6, -2, -1, f"1d6+{bite // 25}", 100, 4, "common", 8,
                  pack=f"{z}_pack", evolution=keys[0], loot=[t1] if i == 0 else []) for i in range(3)]
    locations = {
        camp: {"name": f"{place} Camp", "text": f"A frontier camp at the edge of the {place}. {warden} keeps the fire and the trade.",
               "safe": True, "exits": [back, wilds], "enemies": [], "npcs": [f"{warden} (frontier warden)"],
               "shop": {"name": f"{warden}'s wagon", "sells": sells}},
        wilds: {"name": f"{place} Wilds", "text": f"Open ground where {sp1}s hunt in packs: hit one and the others bite too.",
                "safe": False, "exits": [camp, deeps], "enemies": pack},
        deeps: {"name": f"{place} Deeps", "text": f"The deeper {place}. {sp2}s nest here, and an {elite} rules them.",
                "safe": False, "exits": [wilds, lair],
                "enemies": [beast("lone1", sp2, "b", 1.0, 0, 0, f"2d6+{max(0, bite // 12 - 7)}", 200, 8, "uncommon", 6, evolution=keys[1], loot=[t2]),
                            beast("elite", elite, "elite", 2.0, 1, 1, f"2d8+{max(0, bite // 8 - 9)}", 400, 20, "rare", 20,
                                  evolution=keys[2], loot=[shard, stone])]},
        lair: {"name": f"Lair of {boss}", "text": f"The heart of the {place}. {boss} waits.", "safe": False, "exits": [deeps],
               "enemies": [beast("boss", boss, "boss", 4.0, 2, 2, f"3d8+{max(0, bite // 6 - 13)}", 1000, 50,
                                 "legendary" if n >= 4 else "epic", 120, loot=[stone, stone])]}}

    row = 2 - (n - 1)                                      # on the map: one new row north per zone
    for col, loc in zip((5, 4, 3, 2), locations.values()):
        loc["pos"] = [col, row]

    main_id = f"{z}_main"
    req = {"quest": f"z{n - 1}_main"} if n > 1 else {}
    quest = lambda name, text, goals, reward: {"name": name, "giver": warden, "at": camp, "text": text,
                                               "requires": req, "goals": goals, "reward": reward}
    quests = {
        main_id: quest(f"Main {n}: {boss}", f"{boss} is pushing the {place} outward. End it, and the way further opens.",
                       [{"kill": f"{z}_boss", "count": 1}], {"xp": 1500 * level, "coins": 100 * level, "ally_skill": n}),
        f"{z}_hunt": quest(f"Thin the {sp1}s", f"The {sp1} packs cut off the camp. Kill six.",
                           [{"kill": f"{z}_a", "count": 6}],
                           {"xp": 500 * level, "coins": 40 * level, "boon": list(GROUP)[(n - 1) % len(GROUP)]}),
        f"{z}_trade": quest(f"{sp2} trophies", f"{warden} has a buyer: bring three {sp2} Trophies.",
                            [{"bring": t2, "count": 3}], {"xp": 400 * level, "coins": 60 * level, "items": [potion, potion]}),
        f"{z}_core": quest(f"The {adj} Core", f"Two {adj} Core Shards from the {elite} are enough to raise your core.",
                           [{"bring": shard, "count": 2}], {"xp": 500 * level, "core": True})}
    return {"n": n, "theme": tid, "name": place, "level": level, "attach": back, "camp": camp,
            "locations": locations, "items": items, "quests": quests, "evolutions": evos, "gift_themes": {k: g[1] for k, g in zip(keys, gifts)}}


def merge(state, zone):
    """Put a zone into the world (safe to repeat) with creature and ground state."""
    import rpg_paths
    w = state["world"]
    import rpg_game                                           # it imports this module
    rpg_game.crowd(zone["locations"])
    for key in ("locations", "items", "quests", "evolutions"):
        w[key].update(zone[key])
    rpg_paths.THEME_OF.update(zone["gift_themes"])
    door = w["locations"][zone["attach"]]
    if zone["camp"] not in door["exits"]:
        door["exits"] = door["exits"] + [zone["camp"]]
    for place, loc in zone["locations"].items():
        mine = state["enemies"].setdefault(place, {})
        for e in loc["enemies"]:
            mine.setdefault(e["id"], {"hp": e["hp"], "absorbed": False})
        state["ground"].setdefault(place, [])


def apply(state):
    """After a save loads (or a zone is built): merge everything the frontier owns."""
    import rpg_paths
    rpg_paths.THEME_OF.update({k: "healer" for k in GROUP} | {k: "hunter" for k in CORES})
    w = state["world"]
    for k, v in (GROUP | CORES).items():
        w["evolutions"].setdefault(k, v)
    f = state.get("frontier")
    if not f:
        return
    for zone in f["zones"]:
        merge(state, zone)
    for ally, skill in f.get("ally_skills", []):
        have = w["allies"][ally].setdefault("abilities", [])
        if skill["name"] not in [x["name"] for x in have]:
            have.append(skill)


def add_zone(state):
    f = state.setdefault("frontier", {"seed": random.randrange(10 ** 9), "zones": [], "ally_skills": []})
    apply(state)
    zone = build_zone(state, len(f["zones"]) + 1)
    f["zones"].append(zone)
    merge(state, zone)
    return zone


def check(state):
    """Open the frontier when the time has come. Returns the new zone's name, or None."""
    if state.get("frontier", {}).get("zones") or not is_open(state):
        return None
    return add_zone(state)["name"]


def ally_skill(state, n, out):
    """The main quest teaches one of your allies a new ability (they take turns)."""
    have = [a for a in state["player"].get("allies", []) if a in ALLY_SKILLS]
    if not have:
        return
    ally = have[(n - 1) % len(have)]
    names = ALLY_SKILLS[ally]
    times = sum(1 for a, _ in state["frontier"]["ally_skills"] if a == ally)
    base, effect = names[times % len(names)]
    name = base + ("" if times < len(names) else f" {times // len(names) + 1}")
    skill = {"name": name, "effect": effect, "chance": 15, "min_level": 1,
             "text": f"A new trick learned on the frontier: {name}."}
    if effect in ("damage", "heal"):
        skill.update(dice=f"{2 + n}d6", bonus=2 * n)
    if effect in ("guard", "focus"):
        skill["amount"] = 2 + n // 2
    state["frontier"]["ally_skills"].append([ally, skill])
    state["world"]["allies"][ally].setdefault("abilities", []).append(skill)
    out["ally_learned"] = f"{state['world']['allies'][ally]['name']} learned {name}"


def next_core(state):
    """The core a core quest gives: the next one in the line (or one more rank of the last)."""
    held = [c for c in CORE_LINE if c in state["player"]["evolutions"]]
    if not held:
        return CORE_LINE[0]
    i = CORE_LINE.index(held[-1])
    return CORE_LINE[min(i + 1, len(CORE_LINE) - 1)]


def after_quest(state, qid, out, *, give_evolution, add_rank):
    """The frontier's own rewards, after the quest code paid the usual ones."""
    reward = state["world"]["quests"][qid].get("reward", {})

    def gain(key):
        if key in state["player"]["evolutions"]:
            add_rank(state, key)
            out["free_rank"] = f"{key.replace('_', ' ').title()} is now rank {state['player']['evolutions'].count(key)}"
        else:
            give_evolution(state, key, out)

    if reward.get("boon"):
        gain(reward["boon"])
    if reward.get("core"):
        key = next_core(state)
        gain(key)
        out["core_upgrade"] = f"Your core is now {key.replace('_', ' ').title()}"
    zones = state.get("frontier", {}).get("zones", [])
    if reward.get("ally_skill"):
        ally_skill(state, reward["ally_skill"], out)
        if reward["ally_skill"] == len(zones):
            out["new_land"] = f"The way is open to the {add_zone(state)['name']}"
