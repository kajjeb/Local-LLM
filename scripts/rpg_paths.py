"""
rpg_paths.py: the Mythical Steps after level 11, made by CODE from the ranks you have.

Level 11 has hand-written forms in the world file. Every later step (21, 31, 41...) offers 2-3
paths that are built here from what you actually grew: each evolution belongs to a theme (tank,
hunter, healer, devourer), your ranks in a theme decide which paths are offered (the themes you
invested most in come first) and how big the bonus is. Bigger steps get bigger numbers.
The numbers are ours; the book only shows the level 11 jump.
"""

THEME_OF = {
    "hardened_membrane": "tank", "dense_core": "tank", "armored_core": "tank",
    "acid_spit": "hunter", "pigment_mimicry": "hunter", "corrosive_digestion": "hunter",
    "biomass_healing": "healer", "biomass_regen": "healer",
    "efficient_digestion": "devourer",
    "reinforced_exoskeleton": "tank", "body_density": "tank", "mass_expansion": "tank", "structural_stability": "tank",
    "viscous_flow": "hunter", "instinctive_perception": "hunter", "pack_instinct": "hunter", "magic_core": "hunter",
    "explosive_steps": "hunter", "partial_division": "hunter",
    "hemolymphatic_tissue": "healer", "hive_mother": "healer", "weaver_mother": "healer",
    "passive_digestion": "devourer", "magical_weaving": "devourer",
    "obsidian_scales": "tank", "obsidian_exoskeleton": "tank", "biological_elasticity": "tank",
    "selective_viscosity": "hunter", "harmonizer": "hunter", "sharpened_instinct": "hunter", "vacuum_detonation": "hunter",
    "poison_production": "hunter", "superior_magic_core": "hunter", "memory_resonance": "devourer", "hydrophobic_coating": "tank", "mark_of_rupture": "hunter", "natural_energy_core": "healer",
    "sacred_light_core": "healer", "holy_light": "healer", "natural_harmonizer": "hunter", "pressurized_acid_detonation": "hunter", "wind_blade": "hunter", "rock_shell": "tank",
    "white_wood": "tank", "purifying_venom": "healer",
}
ORDER = ["tank", "hunter", "healer", "devourer"]      # also the tie-break and the padding
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII", 9: "IX", 10: "X"}


def step_number(level):
    """Level 11 is step 1, 21 is step 2, 31 is step 3..."""
    return (level - 1) // 10


def is_step_level(level):
    return level >= 11 and level % 10 == 1


def theme_ranks(p):
    """Ranks you hold per theme, e.g. {'tank': 14, 'hunter': 3, 'healer': 0, 'devourer': 11}."""
    out = {t: 0 for t in ORDER}
    for evo in p.get("evolutions", []):
        out[THEME_OF.get(evo, "devourer")] += 1
    return out


# What a later step is called and adds, by your strongest theme (our design).
FLAVOR = {"tank": (["Worldshell", "Mountain Heart", "Unbroken"], {"natural_armor": 1}, "natural armor +1"),
          "hunter": (["Endless Hunger", "Star Fang", "Silent End"], {"attack_bonus": 1}, "attack +1"),
          "healer": (["Spring Tide", "Undying Bloom", "Wellspring"], {"regen_bonus": 2}, "regeneration +2"),
          "devourer": (["Great Maw", "Devouring Sky", "All-Eater"], {"absorb_bonus": 10}, "absorbing gives 10 more Bio-Mass")}


def generated_step(level, theme=None):
    """A step that is not in the world file: price x10 per step, harder save, bigger gains.
    Like the book, in two phases: race (the hardware) and class (the software)."""
    n = step_number(level)
    race = {"name": "Mythical Race Evolution " + ROMAN.get(n, str(n)), "text": f"Max HP +{10 * n}.", "effect": {"max_hp": 10 * n}}
    cls = {"name": "Mythical Class Evolution " + ROMAN.get(n, str(n)),
           "text": "Absorbing gives 50% more again, Traits Extraction +5%, one more adaptation slot.",
           "effect": {"absorb_pct": 50, "offer_slots": 1, "free_rank_chance": 5}}
    name = "Mythical Step " + ROMAN.get(n, str(n))
    if theme:
        epithets, extra, says = FLAVOR[theme]
        epithet = epithets[(n - 3) % len(epithets)]
        name += f": {epithet}"
        race = {"name": race["name"], "text": f"{race['text']} The {epithet} form: {says}.", "effect": race["effect"] | extra}
    return {"name": name,
            "text": f"Another change of kind. Race: {race['text']} Class: {cls['text']}",
            "cost": 10 ** (n + 2),
            "difficulty": {2: "formidable", 3: "heroic"}.get(n, "nearly impossible"),
            "race": race, "class": cls,
            "effect": race["effect"] | cls["effect"]}


def path(theme, n, ranks):
    """One path: its bonuses grow with the step number n and with your ranks in that theme."""
    if theme == "tank":
        eff = {"natural_armor": n, "max_hp": 10 * n + ranks, "ability:CON": 1}
        return {"name": f"Bulwark Aspect {ROMAN.get(n, n)}", "effect": eff,
                "text": f"The tank: natural armor +{n}, max HP +{eff['max_hp']}, Constitution +1."}
    if theme == "hunter":
        eff = {"attack_bonus": n, "damage_bonus": n + 1 + ranks // 10, "skill:Hide": 2 * n}
        return {"name": f"Stalker Aspect {ROMAN.get(n, n)}", "effect": eff,
                "text": f"The hunter: attack +{n}, slam damage +{eff['damage_bonus']}, Hide +{2 * n}."}
    if theme == "healer":
        eff = {"heal_bonus": 2 * n, "regen_bonus": n, "ability:WIS": 1}
        return {"name": f"Mender Aspect {ROMAN.get(n, n)}", "effect": eff,
                "text": f"The Bio-Mass healer: healing +{2 * n} HP per Bio-Mass, regeneration +{n} HP per round, Wisdom +1."}
    eff = {"absorb_bonus": 2 * n + ranks // 5, "absorb_pct": 25, "max_hp": 5 * n}
    return {"name": f"Devourer Aspect {ROMAN.get(n, n)}", "effect": eff,
            "text": f"The devourer: absorbing gives {eff['absorb_bonus']} more Bio-Mass and a further 25%, max HP +{5 * n}."}


def generate_forms(p, level, how_many=3):
    """The paths offered at this step: the themes where you hold the most ranks (at least 2 offered,
    padded in the fixed order when you invested in fewer than 2 themes)."""
    ranks = theme_ranks(p)
    chosen = [t for t in sorted(ORDER, key=lambda t: (-ranks[t], ORDER.index(t))) if ranks[t] > 0][:how_many]
    for t in ORDER:                                    # a new character still sees two paths
        if len(chosen) >= 2:
            break
        if t not in chosen:
            chosen.append(t)
    n = step_number(level)
    return {t: path(t, n, ranks[t]) for t in chosen}
