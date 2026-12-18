"""
rpg_checker.py: checks the numbers in the game master's story against the game.

The model tells the story, but the save file holds the truth. After each story
this looks for numbers next to game words ("12 HP", "Bio-Mass 2", "AC 14",
"you deal 5 damage", "rolled a 17") and asks: is that number true?

A number is accepted when it is
  - the true value in the save file now (HP 10/12, Bio-Mass 2, level 1...), or
  - a number of the same kind that the tools produced THIS turn (damage 5, the d20
    roll 17, +2 Bio-Mass), so the story may say "you gain 2 Bio-Mass" or "the ant
    hits you for 3 damage".
Anything else is reported as a problem, and rpg_game.py asks the model to
rewrite (at most MAX_REWRITES times; the PHOBOS "reviewer" idea).

It only reads digits: "two Bio-Mass" in words isn't checked. Small, on purpose.
"""

import json, re
import rpg_rules as R

MAX_REWRITES = 3

# game word -> regex for the word (case is ignored)
WORDS = {
    "HP": r"hp|hit points?|health",
    "Bio-Mass": r"bio[- ]?mass",
    "XP": r"xp|experience(?: points)?",
    "level": r"level",
    "AC": r"\bac\b|armou?r class",
    "damage": r"damage|dmg",
    "roll": r"roll(?:ed|s)?(?: an?)?|d20",
}

NUM = r"(\d+)(?:\s*/\s*(\d+))?"          # "10" or "10/12"


def truth(p):
    """The true values a story may state, per game word: (now, maximum).
    "7/10 HP" is checked as now=7, max=10; a single "10 HP" must be the HP now,
    unless the story says "max" just before it."""
    return {"HP": ({p["hp"]}, {p["max_hp"]}), "Bio-Mass": ({p["biomass"]}, set()),
            "XP": ({p["xp"]}, {R.xp_for_level(p["level"] + 1)}), "level": ({p["level"]}, set()),
            "AC": ({R.ac(p)}, set()), "damage": (set(), set()), "roll": (set(), set())}


def turn_facts(results):
    """Numbers this turn's tools produced, sorted by game word. Each word only gets
    its own kind of number, so the 12 of "vs AC 12" can't excuse a false "HP 12".
    The 'you' stat blocks are skipped: they can be stale (HP before the enemy hit)."""
    f = {w: set() for w in WORDS}
    for r in results:
        damage = {v for k, v in r.items() if k in ("you_hit_for", "enemy_hit_you_for")}
        damage = {int(str(v).split()[0]) for v in damage}       # "8 (natural 20...)" -> 8
        f["damage"] |= damage
        f["HP"] |= damage | {r[k] for k in ("enemy_hp_left", "hp_gained") if k in r}
        f["Bio-Mass"] |= {r[k] for k in ("biomass_gained",) if k in r}
        f["XP"] |= {r[k] for k in ("xp_gained",) if k in r}
        f["level"] |= {r[k] for k in ("level_up",) if k in r}
        text = json.dumps({k: v for k, v in r.items() if k != "you"})
        f["roll"] |= {int(n) for n in re.findall(r"d\d+=(\d+)", text)}       # the die itself
        f["roll"] |= {int(n) for n in re.findall(r"= (\d+) vs", text)}         # die + bonus
        f["roll"] |= set(r.get("rolls", [])) | ({r["total"]} if "total" in r else set())
        f["AC"] |= {int(n) for n in re.findall(r"vs AC (\d+)", text)}         # the enemy's AC
    return f


def find_problems(story, player, results):
    """Returns a list of short problem texts; an empty list means the story is fine."""
    extra = turn_facts(results)
    true = truth(player)
    problems = []
    for word, rx in WORDS.items():
        # "12 HP", "10/12 hit points", "HP: 12", "Bio-Mass is now 4", "rolled a 17"
        before = re.finditer(rf"{NUM}\s*(?:{rx})\b", story, re.I)
        after = re.finditer(rf"(?:{rx})\s*(?:is|of|at|to|now|:|=|-|—)*\s*{NUM}", story, re.I)
        for m in list(before) + list(after):
            says_max = "max" in story[max(0, m.start() - 12):m.end()].lower()
            for i, n in ((1, m.group(1)), (2, m.group(2))):
                if n is None:
                    continue
                n = int(n)
                now, top = true[word]
                good = (top if i == 2 or says_max else now) or now
                ok = n in good or n in extra[word]
                if not ok:
                    want = " or ".join(str(x) for x in sorted(good | extra[word])) or "no such number this turn"
                    problems.append(f'"{m.group(0).strip()}": {n} is wrong for {word} (game says {want})')
    return sorted(set(problems))


def rewrite_request(problems):
    return ("[game checker] Your story has numbers that don't match the game: "
            + "; ".join(problems)
            + ". Rewrite the story. Use only numbers from the tool results and the current "
              "state, or leave the numbers out. Don't call tools again.")
