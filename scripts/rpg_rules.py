"""
rpg_rules.py: d20 rules in the style of the D&D 3.5 System Reference Document (SRD).

The 3.5 SRD is free game content under the Open Game License (OGL 1.0a): the
mechanics (ability modifiers, base attack bonus, saves, skills, DCs) may be
reused. This file uses only those mechanics, written in our own code.

Everything here is pure maths on the player dict: no dice except in check().
Simplifications compared with the books are marked SIMPLE.
"""

import random

ABILITIES = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]

# skill: (key ability, trained only?)  -- the 3.5 SRD core skill list
SKILLS = {
    "Appraise": ("INT", False), "Balance": ("DEX", False), "Bluff": ("CHA", False),
    "Climb": ("STR", False), "Concentration": ("CON", False), "Craft": ("INT", False),
    "Decipher Script": ("INT", True), "Diplomacy": ("CHA", False),
    "Disable Device": ("INT", True), "Disguise": ("CHA", False),
    "Escape Artist": ("DEX", False), "Forgery": ("INT", False),
    "Gather Information": ("CHA", False), "Handle Animal": ("CHA", True),
    "Heal": ("WIS", False), "Hide": ("DEX", False), "Intimidate": ("CHA", False),
    "Jump": ("STR", False), "Knowledge (nature)": ("INT", True),
    "Listen": ("WIS", False), "Move Silently": ("DEX", False),
    "Open Lock": ("DEX", True), "Perform": ("CHA", False), "Profession": ("WIS", True),
    "Ride": ("DEX", False), "Search": ("INT", False), "Sense Motive": ("WIS", False),
    "Sleight of Hand": ("DEX", True), "Spellcraft": ("INT", True), "Spot": ("WIS", False),
    "Survival": ("WIS", False), "Swim": ("STR", False), "Tumble": ("DEX", True),
    "Use Magic Device": ("CHA", True), "Use Rope": ("DEX", False),
}

# The SRD's difficulty classes. The model names a difficulty word, never a number,
# so it can't quietly pick DC 2 to let you win or DC 40 to make you lose.
DIFFICULTY = {"very easy": 0, "easy": 5, "average": 10, "tough": 15,
              "challenging": 20, "formidable": 25, "heroic": 30, "nearly impossible": 40}

SAVES = {"fortitude": "CON", "reflex": "DEX", "will": "WIS"}


def mod(score):
    """Ability modifier: 10-11 is +0, every 2 points above or below is +1 or -1."""
    return (score - 10) // 2


def xp_for_level(level):
    """Total XP needed to reach a level (3.5 table): 2 -> 1000, 3 -> 3000, 4 -> 6000."""
    return 1000 * level * (level - 1) // 2


def bab(p):
    """Base attack bonus. 'medium' = 3/4 per level (like a cleric or rogue)."""
    return {"good": p["level"], "medium": p["level"] * 3 // 4, "poor": p["level"] // 2}[p["cls"]["bab"]]


def base_save(p, save):
    good = save in p["cls"]["good_saves"]
    return 2 + p["level"] // 2 if good else p["level"] // 3


NATURAL_ARMOR_CAP = 10     # like 3.5's natural armor enhancement bonus: a cap, so AC can't run away


def ac(p):
    return 10 + mod(p["abilities"]["DEX"]) + min(p.get("natural_armor", 0), NATURAL_ARMOR_CAP) + (1 if has_feat(p, "Dodge") else 0)


def attack_bonus(p):
    return bab(p) + mod(p["abilities"]["STR"]) + (1 if has_feat(p, "Weapon Focus (slam)") else 0) + p.get("attack_bonus", 0)


def damage_bonus(p):
    return mod(p["abilities"]["STR"]) + p.get("damage_bonus", 0)


def save_bonus(p, save):
    feat = 2 if has_feat(p, FEAT_FOR_SAVE[save]) else 0
    return base_save(p, save) + mod(p["abilities"][SAVES[save]]) + feat + p.get("save_adapt", {}).get(save, 0)


def is_class_skill(p, skill):
    return skill in p["cls"]["class_skills"]


def skill_total(p, skill):
    ability, _ = SKILLS[skill]
    ranks = p["skill_ranks"].get(skill, 0)
    load = p.get("load_penalty", 0) if ability in ("STR", "DEX") else 0     # 3.5: heavy gear hampers movement
    return int(ranks) + skill_mastery(ranks) + mod(p["abilities"][ability]) + p["skill_bonus"].get(skill, 0) + load


def skill_mastery(ranks):
    """Rank 11 and 21 (and 31...) of a skill give +4 each, like the evolutions' rank-11 traits."""
    return 4 * ((int(ranks) - 1) // 10) if ranks >= 11 else 0


SKILL_BASE_COST = {"class": 2, "cross": 4}      # Bio-Mass for rank 1 (cross-class doubled, as in 3.5)
SKILL_GROWTH = 1.5                               # each rank costs 1.5x the one before, like evolutions


def skill_rank_cost(p, skill):
    """Bio-Mass for the NEXT rank of a skill: 2 x 1.5^(ranks you have), cross-class skills 4 x ..."""
    base = SKILL_BASE_COST["class" if is_class_skill(p, skill) else "cross"]
    return int(base * SKILL_GROWTH ** int(p["skill_ranks"].get(skill, 0)) + 0.5)


def find_skill(name):
    """'move silently' -> 'Move Silently'; 'knowledge' -> 'Knowledge (nature)'."""
    n = name.lower().strip()
    for s in SKILLS:
        if s.lower() == n or s.lower().startswith(n):
            return s
    return None


def check(bonus, dc):
    """A d20 check. Returns the dict the model and the log see."""
    d = random.randint(1, 20)
    return {"roll": f"d20={d} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {d + bonus} vs DC {dc}",
            "success": d + bonus >= dc}


def train(p, skill_name):
    """Buy one rank of a skill with Bio-Mass (hybrid rules: no skill points, no level cap on ranks,
    as in the book). The PLAYER does this, never the model."""
    skill = find_skill(skill_name)
    if not skill:
        return {"error": f"no skill '{skill_name}'"}
    cost = skill_rank_cost(p, skill)
    if p["biomass"] < cost:
        return {"error": f"{skill} rank {int(p['skill_ranks'].get(skill, 0)) + 1} costs {cost} Bio-Mass, you have {p['biomass']}"}
    p["biomass"] -= cost
    p["skill_ranks"][skill] = int(p["skill_ranks"].get(skill, 0)) + 1      # an old half rank rounds up
    return {"trained": skill, "ranks": p["skill_ranks"][skill], "total": skill_total(p, skill),
            "paid_bio_mass": cost, "next_rank_costs": skill_rank_cost(p, skill)}


ABILITIES = ("STR", "DEX", "CON", "INT", "WIS", "CHA")


def raise_ability(p, name):
    """3.5: every 4th level (4, 8, 12...) you get +1 to one ability score of YOUR choice.
    The PLAYER spends it (sheet button or /raise), never the model. A higher Con modifier
    gives +1 HP per level you already have, as in 3.5."""
    ab = name.strip().upper()[:3]
    if ab not in ABILITIES:
        return {"error": f"no ability '{name}' (use one of {', '.join(ABILITIES)})"}
    if p.get("ability_points", 0) < 1:
        return {"error": "no ability points left (you get one at levels 4, 8, 12...)"}
    old_con = mod(p["abilities"]["CON"])
    p["ability_points"] -= 1
    p["abilities"][ab] += 1
    extra_hp = (mod(p["abilities"]["CON"]) - old_con) * p["level"]
    p["max_hp"] += extra_hp
    p["hp"] += extra_hp
    return {"raised": ab, "now": f"{p['abilities'][ab]} ({mod(p['abilities'][ab]):+d})",
            "extra_max_hp": extra_hp, "points_left": p["ability_points"]}


# ---------------------------------------------------------------- feats (3.5)
# A small first list. SIMPLE: no equipment feats (a slime wears nothing), no initiative
# or opportunity-attack feats (the game has neither), and no "base attack bonus" prerequisites.
# Only Dodge keeps a prerequisite (Dex 13), so you can see how one works.
# "bonus" feats are worked out when you ask for AC, saves or attacks, never stored twice.
FEATS = {
    "Toughness": {"text": "+3 maximum HP. You may take it again; the bonuses add up.", "multiple": True},
    "Great Fortitude": {"text": "+2 on Fortitude saves."},
    "Lightning Reflexes": {"text": "+2 on Reflex saves."},
    "Iron Will": {"text": "+2 on Will saves."},
    "Weapon Focus (slam)": {"text": "+1 on attack rolls with your slam."},
    "Dodge": {"text": "+1 AC.", "min": {"DEX": 13}},
    "Alertness": {"text": "+2 on Listen and Spot checks."},
    "Skill Focus": {"text": "+3 on one skill of your choice (name it: /feat skill focus hide). One feat per skill.",
                    "needs_skill": True},
}
FEAT_FOR_SAVE = {"fortitude": "Great Fortitude", "reflex": "Lightning Reflexes", "will": "Iron Will"}


FEAT_SLOTS_ENABLED = False     # Karl chose hybrid rules C: rank traits replace feats. Set True to bring 3.5 feat slots back.


def feat_slots(level):
    """3.5: one feat at level 1 and one more at every 3rd level (3, 6, 9...). 0 while feats are retired."""
    return 1 + level // 3 if FEAT_SLOTS_ENABLED else 0


def has_feat(p, name):
    return name in p.get("feats", [])


def find_feat(text):
    """'toughness' -> ('Toughness', ''); 'skill focus hide' -> ('Skill Focus', 'hide');
    'iron' -> ('Iron Will', ''). Returns (None, '') if nothing fits or the start is ambiguous."""
    t = text.lower().strip()
    for name in FEATS:                                      # full name first, then what follows it
        if t == name.lower() or t.startswith(name.lower() + " "):
            return name, t[len(name):].strip()
    hits = [n for n in FEATS if n.lower().startswith(t)] if t else []
    return (hits[0], "") if len(hits) == 1 else (None, "")


def feat_choices(p):
    """For the sheet: every feat, whether you can take it now, and why not."""
    out = []
    for name, f in FEATS.items():
        why = ""
        if name != "Skill Focus" and has_feat(p, name) and not f.get("multiple"):
            why = "already taken"
        for ab, need in f.get("min", {}).items():
            if p["abilities"][ab] < need:
                why = f"needs {ab} {need} (you have {p['abilities'][ab]})"
        out.append({"name": name, "text": f["text"], "needs_skill": bool(f.get("needs_skill")),
                    "taken": p.get("feats", []).count(name), "locked": why})
    return out


def take_feat(p, text):
    """Spend a feat slot. The PLAYER does this (sheet button or /feat), never the model."""
    name, rest = find_feat(text)
    if not name:
        return {"error": f"no feat '{text.strip()}' (feats: {', '.join(FEATS)})"}
    if p.get("feat_points", 0) < 1:
        return {"error": "no feat slot left (you get one at level 1 and at levels 3, 6, 9...)"}
    f = FEATS[name]
    for ab, need in f.get("min", {}).items():
        if p["abilities"][ab] < need:
            return {"error": f"{name} needs {ab} {need} (you have {p['abilities'][ab]})"}
    label = name
    if f.get("needs_skill"):
        skill = find_skill(rest) if rest else None
        if not skill:
            return {"error": f"{name}: say which skill, e.g. /feat skill focus hide"}
        label = f"{name} ({skill})"
    if has_feat(p, label) and not f.get("multiple"):
        return {"error": f"you already have {label}"}
    p["feat_points"] -= 1
    p.setdefault("feats", []).append(label)
    extra_hp = 0
    if name == "Toughness":
        extra_hp = 3
        p["max_hp"] += 3
        p["hp"] += 3
    elif name == "Alertness":
        for s in ("Listen", "Spot"):
            p["skill_bonus"][s] = p["skill_bonus"].get(s, 0) + 2
    elif name == "Skill Focus":
        p["skill_bonus"][skill] = p["skill_bonus"].get(skill, 0) + 3
    return {"took": label, "text": f["text"], "extra_max_hp": extra_hp, "slots_left": p["feat_points"]}


def apply_effect(p, effect):
    """Evolutions and traits change stats with keys like 'natural_armor', 'max_hp',
    'ability:STR' or 'skill:Climb'."""
    for key, plus in effect.items():
        if key.startswith("ability:"):
            p["abilities"][key[8:]] += plus
        elif key.startswith("skill:"):
            p["skill_bonus"][key[6:]] = p["skill_bonus"].get(key[6:], 0) + plus
        else:
            p[key] = p.get(key, 0) + plus
            if key == "max_hp":
                p["hp"] += plus


def summary(p):
    """The numbers a 3rd-edition player looks at first."""
    return {"level": p["level"], "xp": p["xp"], "next_level_at": xp_for_level(p["level"] + 1),
            "hp": p["hp"], "max_hp": p["max_hp"], "ac": ac(p),
            "attack": f"slam {attack_bonus(p):+d}, damage 1d6{damage_bonus(p):+d}",
            "saves": {s: save_bonus(p, s) for s in SAVES},
            "abilities": {a: f"{v} ({mod(v):+d})" for a, v in p["abilities"].items()},
            "biomass": p["biomass"],
            "ability_points_unspent": p.get("ability_points", 0),
            "feats": p.get("feats", []), "feat_points_unspent": p.get("feat_points", 0),
            "evolutions": p["evolutions"], "traits": [t["name"] for t in p["traits"]]}


# ---------------------------------------------------------------- carrying (3.5)
# Heavy load limit in pounds by Strength score (SRD table). Light = up to 1/3, medium = up to 2/3.
HEAVY_LOAD = {1: 10, 2: 20, 3: 30, 4: 40, 5: 50, 6: 60, 7: 70, 8: 80, 9: 90, 10: 100, 11: 115, 12: 130,
              13: 150, 14: 175, 15: 200, 16: 230, 17: 260, 18: 300, 19: 350, 20: 400}


def carry_limits(strength):
    """(light max, medium max, heavy max) in pounds."""
    heavy = HEAVY_LOAD.get(strength, 400 + 100 * (strength - 20))     # above 20: a simple, generous steady rise
    return heavy // 3, heavy * 2 // 3, heavy


def carried_weight(p, items):
    return sum(items[i]["weight"] * n for i, n in p.get("inventory", {}).items())


def load_info(p, items):
    """{'category': light|medium|heavy, 'weight': lb, 'light_max'.., 'penalty': 0|-3|-6}.
    Medium load: -3 on Strength and Dexterity skills; heavy: -6 (simplified from 3.5)."""
    light, medium, heavy = carry_limits(p["abilities"]["STR"])
    w = carried_weight(p, items)
    cat, pen = ("light", 0) if w <= light else ("medium", -3) if w <= medium else ("heavy", -6)
    return {"category": cat, "weight": w, "light_max": light, "medium_max": medium,
            "heavy_max": heavy, "penalty": pen}
