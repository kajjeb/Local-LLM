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

It reads digits and number words ("two Bio-Mass", "twenty-two HP") and looser wording
("XP climbs by 100 to a total of 500"). It also checks hit or miss: if the dice said you
MISSED, the story may not say your claw landed (and the other way round), and the same
for the enemy's strike. Small, on purpose: plain words and patterns, no model.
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

ONES = "two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
DASH = "[\\s\u2010-\u2015-]+"                 # "twenty-two", also with the model's odd hyphens
# "one" is left out on purpose: "one HP" is rarely a number claim, "one" is mostly the pronoun
TOKEN = rf"\d+|(?:{TENS})(?:{DASH}(?:{ONES}|one))?|{ONES}|hundred|thousand"
NUM = rf"(?<![\w-])({TOKEN})\b(?![\w-]*sided)(?:\s*/\s*({TOKEN})\b)?"   # not the 20 of "d20" or "20-sided"       # "10", "10/12", "twelve", "ten of twelve" is not matched

WORD_VALUES = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
WORD_VALUES |= {w: 10 * i for i, w in enumerate("x x twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "x"}
WORD_VALUES |= {"hundred": 100, "thousand": 1000}

# "XP climbs by 100", "HP now at 7": filler words between the game word and the number
FILLER = (r"(?:climbs?|rises?|jumps?|grows?|drops?|falls?|sinks?|goes|swells?|reach(?:es)?|sits?|"
          r"stands?|stays?|totals?|increases?|decreases?|now|up|down|by|to|at|of|is|are|total|in all)")
# after a number, a total may follow: "... by 100 to a total of 500"
TAIL = r"(?:\s*,)?(?:\s+(?:up to|bringing you to|for a total of|to a total of|a total of|total of|to|reaching|now))+\s+"


def to_int(text):
    """"12" -> 12, "twenty-two" -> 22, "hundred" -> 100."""
    text = text.lower()
    if text.isdigit():
        return int(text)
    return sum(WORD_VALUES[w] for w in re.split(DASH, text) if w in WORD_VALUES)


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
        damage = {v for k, v in r.items() if k in ("you_hit_for", "enemy_hit_you_for", "ally_hit_for")}
        damage |= {a["hit_for"] for a in r.get("ally_attacks", []) if "hit_for" in a}
        damage |= {a["enemy_hit_you_for"] for a in r.get("pack_attacks", []) if "enemy_hit_you_for" in a}
        damage |= {a["damage"] for a in r.get("ally_abilities", []) if "damage" in a}
        heals = {a["healed"] for a in r.get("ally_abilities", []) if "healed" in a}
        damage = {int(str(v).split()[0]) for v in damage}       # "8 (natural 20...)" -> 8
        f["damage"] |= damage
        f["HP"] |= damage | heals | {r[k] for k in ("enemy_hp_left", "hp_gained", "healed", "regen_hp") if k in r}
        f["Bio-Mass"] |= {r[k] for k in ("biomass_gained", "paid_bio_mass", "regen_paid", "digested_bio_mass") if k in r}
        f["Bio-Mass"] |= {a["biomass_gained"] for a in r.get("ally_abilities", []) if "biomass_gained" in a}
        if isinstance(r.get("next_rank_costs"), int):                       # evolve: price of the next rank
            f["Bio-Mass"].add(r["next_rank_costs"])
        f["Bio-Mass"] |= {v for k, v in (r.get("all_ranks_together") or {}).items() if k == "absorb_bonus"}
        f["XP"] |= {r[k] for k in ("xp_gained",) if k in r}
        f["level"] |= {r[k] for k in ("level_up",) if k in r}
        text = json.dumps({k: v for k, v in r.items() if k != "you"})
        f["roll"] |= {int(n) for n in re.findall(r"d\d+=(\d+)", text)}       # the die itself
        f["roll"] |= {int(n) for n in re.findall(r"= (\d+) vs", text)}         # die + bonus
        f["roll"] |= set(r.get("rolls", [])) | ({r["total"]} if "total" in r else set())
        f["AC"] |= {int(n) for n in re.findall(r"vs AC (\d+)", text)}         # the enemy's AC
    return f


def number_claims(story, rx):
    """Every (text, number, is_second_number) the story states next to this game word."""
    found = []
    pats = (rf"{NUM}\s*(?:{rx})\b",                                           # "12 HP", "two Bio-Mass"
            rf"(?:{rx})\s*(?:is|of|at|to|now|:|=|-|\u2014)*\s*{NUM}",           # "HP: 12"
            rf"(?:{rx})\b(?:\s+{FILLER})+\s*{NUM}")                            # "XP climbs by 100"
    tail = re.compile(TAIL + NUM, re.I)
    for pat in pats:
        for m in re.finditer(pat, story, re.I):
            found.append((m.group(0).strip(), m.group(1), False, m.start()))
            if m.group(2):
                found.append((m.group(0).strip(), m.group(2), True, m.start()))
            pos = m.end()
            while pat is pats[2] or pat is pats[1]:                              # "... to a total of 500"
                t = tail.match(story, pos)
                if not t:
                    break
                found.append((story[m.start():t.end()].strip(), t.group(1), False, m.start()))
                pos = t.end()
    return found


def find_problems(story, player, results):
    """Returns a list of short problem texts; an empty list means the story is fine."""
    extra = turn_facts(results)
    true = truth(player)
    problems = []
    for word, rx in WORDS.items():
        for text, n, is_second, start in number_claims(story, rx):
            says_max = "max" in story[max(0, start - 12):start + len(text)].lower()
            n = to_int(n)
            now, top = true[word]
            good = (top if is_second or says_max else now) or now
            if n not in good and n not in extra[word]:
                want = " or ".join(str(x) for x in sorted(good | extra[word])) or "no such number this turn"
                problems.append(f'"{text}": {n} is wrong for {word} (game says {want})')
    problems += hit_miss_problems(story, results)
    return sorted(set(problems))


# ---------------------------------------------------------------- hit or miss
# The dice said hit or miss; the story must not say the opposite. Plain word lists,
# checked sentence by sentence. Only clear contradictions count, so a story that
# says nothing about it, or mixes both, is left alone.
HIT_VERBS = (r"hits?|strikes?|struck|slams?|slammed|smash(?:es|ed)?|lands?|landed|connects?|connected|"
             r"wounds?|wounded|slices?|sliced|crush(?:es|ed)?|splatters?|splattered|pierces?|pierced|"
             r"tears?|tore|burns?|burned|dissolves?|dissolved|lashes|lashed|whips?|whipped|batters?")
ENEMY_HIT_VERBS = (r"bites?|bit|stings?|stung|claws?|clawed|rakes?|raked|mauls?|mauled|nips?|nipped|"
                   r"slashes|slashed|gores?|gored|clamps?|clamped|snaps? at|" + HIT_VERBS)
MISS_WORDS = r"miss(?:es|ed)?|whiff(?:s|ed)?|swings? wide|swung wide|harmlessly|bounces? off|glances? off|glanced off"
DODGE_WORDS = r"dodg(?:e|es|ed)|sidestep(?:s|ped)?|duck(?:s|ed)?|evad(?:e|es|ed)|avoid(?:s|ed)?|slips? past|slipped past"


def sentences(story):
    return [x for x in re.split(r"(?<=[.!?])\s+|\n+", story) if x.strip()]


def says_you_hit(s):
    """"You slam the ant", "your pseudopod lands" (not a sentence that also says miss)."""
    return bool(re.search(rf"\b(?:you|your [\w-]+)\b[^.!?]{{0,30}}?\b(?:{HIT_VERBS})\b", s, re.I)) \
        and not re.search(rf"\b(?:{MISS_WORDS})\b", s, re.I)


def says_you_missed(s):
    return bool(re.search(rf"\b(?:you|your [\w-]+)\b[^.!?]{{0,30}}?\b(?:{MISS_WORDS})\b", s, re.I)
                and not re.search(rf"\b(?:{MISS_WORDS})\b[^.!?]{{0,6}}\byou\b", s, re.I))


def says_enemy_hit_you(s):
    """"The ant bites you", "fangs rake your side"; not when the same sentence says dodge or miss."""
    return bool(re.search(rf"\b(?:{ENEMY_HIT_VERBS})\b[^.!?]{{0,20}}?\b(?:you|your)\b", s, re.I)) \
        and not re.search(rf"\b(?:{MISS_WORDS}|{DODGE_WORDS})\b", s, re.I) and not says_you_hit(s)


def says_enemy_missed(s):
    """"The ant misses you", "you dodge the bite"."""
    return bool(re.search(rf"\b(?:{MISS_WORDS})\b[^.!?]{{0,6}}\byou\b", s, re.I)
                or re.search(rf"\byou\b[^.!?]{{0,12}}?\b(?:{DODGE_WORDS})\b", s, re.I))


def hit_miss_problems(story, results):
    """Compare what the story says about hit/miss with what the dice did this turn."""
    sents = sentences(story)
    problems = []
    mine = {k for r in results for k in ("you_hit_for", "you_missed") if k in r}
    if len(mine) == 1:                      # both kinds in one turn (two attacks): can't tell which is which
        hit_claim = any(says_you_hit(s) for s in sents)
        miss_claim = any(says_you_missed(s) for s in sents)
        if "you_missed" in mine and hit_claim and not miss_claim:
            problems.append("the story says your attack hit, but the dice say you MISSED")
        if "you_hit_for" in mine and miss_claim and not hit_claim:
            problems.append("the story says your attack missed, but the dice say you HIT")
    theirs = {k for r in results for k in ("enemy_hit_you_for", "enemy_missed") if k in r}
    if len(theirs) == 1:
        hit_claim = any(says_enemy_hit_you(s) for s in sents)
        miss_claim = any(says_enemy_missed(s) for s in sents)
        if "enemy_missed" in theirs and hit_claim and not miss_claim:
            problems.append("the story says the enemy hit you, but the dice say it MISSED")
        if "enemy_hit_you_for" in theirs and miss_claim and not hit_claim:
            problems.append("the story says the enemy missed you, but the dice say it HIT")
    return problems


def rewrite_request(problems):
    return ("[game checker] Your story has numbers that don't match the game: "
            + "; ".join(problems)
            + ". Rewrite the story. Use only numbers from the tool results and the current "
              "state, or leave the numbers out. Don't call tools again.")
