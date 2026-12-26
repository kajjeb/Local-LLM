"""
rpg_support.py: allies with HP, and Halon as the support (the novel: he makes everyone else
stronger, ch 199). Living Armor (ch 119, 194, 255), slow-drip healing (ch 105, 222, 226),
feeding threads (ch 149, 227-229), Synergy Link (ch 258-262, 304) and clones (ch 154, 194, 324).
The numbers are ours.

In the save: p["ally_hurt"][id] = damage an ally has taken (so levels raise its HP at once),
p["support"] = [{"power", "ally"}] what you keep going, p["clones"] = how many clones are out.
An ally at 0 HP is knocked out until you rest. It never dies.
"""

import random

# id -> (name, Bio-Mass, Mana, evolutions of which you need one (none: any ally is enough), text)
POWERS = {
    "living_armor": ("Living Armor", 3, 0, (),
                     "Wrap an ally: +2 attack, +2 damage, abilities +10%, and it takes half damage."),
    "drip": ("Slow-drip healing", 0, 0, ("biomass_healing", "weaver_mother"),
             "Heals an ally a little each time the creature moves, for 1 Bio-Mass."),
    "threads": ("Feeding threads", 5, 5, ("weaver_mother",),
                "Feed an ally through your threads: +3 attack, +4 damage."),
    "link": ("Synergy Link", 0, 6, ("weaver_mother",),
             "Lend Ice Spike: the ally fires one after your turn while you have 2 Mana to give."),
    "clone": ("Clone", 4, 0, ("partial_division",),
              "A small clone that fights beside you, and may take a blow for you."),
}
ALLY_HP = {"lisa": (10, 6), "pip": (8, 6), "elle": (6, 5), "dan_and_sam": (8, 5)}   # base, per level
AIM_AT_OTHERS = 0.3      # how often a creature goes for an ally or a clone instead of Halon


def max_hp(p, aid):
    base, per = ALLY_HP.get(aid, (8, 5))
    return base + per * p["level"]


def hp(p, aid):
    return max(0, max_hp(p, aid) - p.get("ally_hurt", {}).get(aid, 0))


def standing(p):
    return [a for a in p.get("allies", []) if hp(p, a) > 0]


def held(p, aid):
    return {s["power"] for s in p.get("support", []) if s["ally"] == aid}


def slots(p):
    """One support at first; Parallel Processing Core (Magic Core rank 11) holds four (ch 226)."""
    return 4 if p["evolutions"].count("magic_core") >= 11 else 1


def max_clones(p):
    rank = p["evolutions"].count("partial_division")
    return 0 if not rank else 1 + (rank >= 4) + 2 * (rank >= 11)


def bonus(p, aid):
    """What your support and Pack Instinct add to one ally's blows."""
    have, pack = held(p, aid), 1 if "pack_instinct" in p["evolutions"] else 0
    armor, threads = "living_armor" in have, "threads" in have
    return {"attack": pack + 2 * armor + 3 * threads, "damage": 2 * armor + 4 * threads, "chance": 10 * armor}


def known(p):
    """The powers Halon can use now."""
    if not p.get("allies") and not max_clones(p):
        return []
    out = []
    for key, (_, _, mana, need, _) in POWERS.items():
        if need and not any(e in p["evolutions"] for e in need):
            continue
        if key != "clone" and not p.get("allies"):
            continue
        if key == "link" and not (p["evolutions"].count("magic_core") or p["evolutions"].count("superior_magic_core")):
            continue
        out.append(key)
    return out


def find(text):
    t = text.lower().strip().replace(" ", "_").replace("-", "_")
    short = {"armor": "living_armor", "armour": "living_armor", "heal": "drip", "slow_drip": "drip",
             "slow_drip_healing": "drip", "feed": "threads", "feeding_threads": "threads",
             "synergy": "link", "synergy_link": "link", "clones": "clone", "divide": "clone"}
    return t if t in POWERS else short.get(t)


def end_all(p):
    """Support and clones end when you leave the place, rest or dissolve."""
    p.pop("support", None)
    p.pop("clones", None)
    p.pop("next_damage_bonus", None)                # the ambush of Pigment Mimicry is over too


def heal_all(p):
    p.pop("ally_hurt", None)


def pick_target(p):
    """Who the creature swings at: None = Halon, "clone", or an ally id."""
    others = standing(p) + ["clone"] * p.get("clones", 0)
    if not others or random.random() >= AIM_AT_OTHERS:
        return None
    return random.choice(others)


def hurt(p, aid, damage):
    """Damage to an ally. Returns (damage taken, hp left); Living Armor halves it."""
    if "living_armor" in held(p, aid):
        damage = max(1, damage // 2)
    taken = min(damage, hp(p, aid))
    p.setdefault("ally_hurt", {})[aid] = p.get("ally_hurt", {}).get(aid, 0) + taken
    if not hp(p, aid):                                   # knocked out: your support on it ends
        p["support"] = [s for s in p.get("support", []) if s["ally"] != aid]
    return taken, hp(p, aid)


def drip(p):
    """The slow drip, once per creature turn: 1 Bio-Mass per hurt ally it is on."""
    healed = []
    for s in p.get("support", []):
        aid = s["ally"]
        lost = p.get("ally_hurt", {}).get(aid, 0)
        if s["power"] == "drip" and lost and hp(p, aid) and p["biomass"] > 0:
            got = min(lost, 2 + p["level"])
            p["biomass"] -= 1
            p["ally_hurt"][aid] = lost - got
            healed.append((aid, got))
    return healed
