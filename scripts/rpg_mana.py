"""
rpg_mana.py: Mana and the skills that spend it.

The book's split (ch 41): body evolutions cost Bio-Mass and are always on; magic skills cost
Mana and grow with the Magic Core. Halon gets Mana with his first Magic Core (his first Mana
Stone). The book gives few numbers, so the ones here are ours.

The save stores only what was SPENT (p["mana_spent"]), so an older save starts full and a
bigger core adds its Mana at once.
"""

# skill id -> (name, Mana cost, evolutions that give it (none: the Magic Core is enough), what it does)
SKILLS = {
    "ice_spike": ("Ice Spike", 4, (),
                  "A spike of ice: 2d6 + Intelligence, stronger with every Magic Core rank."),
    "selective_viscosity": ("Selective Viscosity", 2, ("selective_viscosity",),
                            "Glue the creature: if it fails to pull free, it loses its next two strikes."),
    "magical_weaving": ("Magical Weaving", 5, ("magical_weaving",),
                        "A web of mana threads: the creature attacks and dodges worse, and you drain 1 Mana "
                        "each time it moves."),
    "pigment_mimicry": ("Pigment Mimicry", 3, ("pigment_mimicry",),
                        "Vanish: the creature strikes at you blind, and your next slam hits far more often and harder."),
    "explosive_steps": ("Explosive Steps", 6, ("explosive_steps",),
                        "Burst into the creature: your slam, plus 2d6 and your rank."),
    "mark_of_rupture": ("Mark of Rupture", 5, ("mark_of_rupture",),
                        "A crimson sigil: the next hit on the creature, yours or an ally's, deals double."),
    "wind_blade": ("Wind Blade", 6, ("wind_blade",),
                   "A blade of hard air: 3d8 + Intelligence, stronger with rank."),
    "holy_light": ("Holy Light", 8, ("holy_light", "sacred_light_core"),
                   "Heal yourself and your most hurt ally; the same light burns corrupted creatures."),
    "vacuum_detonation": ("Vacuum Detonation", 12, ("vacuum_detonation",),
                          "Pull the creature in and blast it: it cannot strike that turn unless it braces."),
}
# evolutions that stopped giving an always-on bonus when they became skills
SKILL_EVOLUTIONS = tuple(sorted({n for _, _, need, _ in SKILLS.values() for n in need} - {"sacred_light_core"}))
CORRUPTED = ("root_mutant", "root_watcher", "sentinel_of_rot", "sovereign")   # what Holy Light burns (book ch 173, 303-317)
BIO_TO_MANA = 2          # an emergency: 1 Bio-Mass becomes this much Mana (book ch 26: Bio speeds recovery)


def max_mana(p):
    """15 with the first core, +2 per further rank, +30 at rank 11 (Parallel Processing Core),
    +20 per Superior Magic Core rank; the Mythical Step at level 11 doubles it (book ch 204)."""
    core, superior = p["evolutions"].count("magic_core"), p["evolutions"].count("superior_magic_core")
    if not core and not superior:
        return 0
    total = 15 + 2 * max(0, core - 1) + (30 if core >= 11 else 0) + 20 * superior
    return total * 2 if 11 in p.get("steps_taken", []) else total


def mana(p):
    return max(0, max_mana(p) - p.get("mana_spent", 0))


def spend(p, cost):
    p["mana_spent"] = max_mana(p) - mana(p) + cost


def recover(p, amount):
    """Give back up to `amount` Mana. Returns what really came back."""
    before = mana(p)
    p["mana_spent"] = max(0, max_mana(p) - before - amount)
    return mana(p) - before


def refill(p):
    p["mana_spent"] = 0


def known(p):
    """The skills Halon can use now (none without a Magic Core)."""
    if not max_mana(p):
        return []
    return [k for k, (_, _, need, _) in SKILLS.items() if not need or any(n in p["evolutions"] for n in need)]


def wound(live, dmg):
    """Lower a creature's HP by a hit. A Mark of Rupture on it doubles the hit and is used up.
    Returns the damage really dealt."""
    mark = live.pop("marked", None)
    if mark is not None:
        dmg = dmg * 2 + mark
    live["hp"] = max(0, live["hp"] - dmg)
    return dmg


def listing(p):
    """For the sheet and the phone."""
    return [{"id": k, "name": SKILLS[k][0], "cost": SKILLS[k][1], "text": SKILLS[k][3],
             "ready": mana(p) >= SKILLS[k][1]} for k in known(p)]


def find(text):
    t = text.lower().strip().replace(" ", "_")
    short = {"ice": "ice_spike", "spike": "ice_spike", "viscosity": "selective_viscosity",
             "glue": "selective_viscosity", "web": "magical_weaving", "weaving": "magical_weaving",
             "mimicry": "pigment_mimicry", "pigmentation_mimicry": "pigment_mimicry", "vanish": "pigment_mimicry",
             "burst": "explosive_steps", "mark": "mark_of_rupture", "rupture": "mark_of_rupture",
             "wind": "wind_blade", "blade": "wind_blade", "holy": "holy_light", "light": "holy_light",
             "vacuum": "vacuum_detonation", "detonation": "vacuum_detonation"}
    return t if t in SKILLS else short.get(t)
