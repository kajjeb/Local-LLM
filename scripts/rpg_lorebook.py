"""
rpg_lorebook.py: long-term story memory for rpg_game.py (Level 5, step 3).

The problem: the model only sees the last few turns (KEEP_TURNS in rpg_game.py).
In a long game it forgets who Lisa is, what you promised her, where you have been.
(The "GM keeps forgetting" problem from Friends & Fables.)

The fix, the way SillyTavern's "World Info" does it, in about 150 lines:
  1. Every turn, the player's words and the story go into a *journal* in the save file.
  2. Every SUMMARY_EVERY turns (10), the journal is turned into
       - a short *summary* of those turns ("the story so far"), and
       - *lorebook entries*: one card per person, place, promise, event or thing,
         each with a few *keys* (trigger words like "lisa", "fox").
     The model writes them (one extra model call, asked for JSON). If it fails or
     there is no model, Python writes a plainer summary from the event log.
  3. Each turn, only the entries whose keys show up in what you typed (or in the
     place you're in, or the last story) go into the prompt, plus open promises,
     your own notes, and the last 3 summaries. So the prompt stays small.

Python stays the boss:
  - The lorebook never holds game numbers (HP, Bio-Mass, XP, levels...): any
    sentence with one is cut out. The save file is the only place for numbers.
  - Facts about places and people come from the world file ("facts"); the model's
    text is kept apart as "notes" and can't overwrite them.
  - The prompt says: if the lorebook and CURRENT STATE disagree, CURRENT STATE wins.

Look at the lorebook of your save (no model needed):
    py scripts\\rpg_lorebook.py                     # every entry and summary
    py scripts\\rpg_lorebook.py "I go back to Lisa"  # what the model would get for that text
"""

import json, re
import rpg_checker as checker

SUMMARY_EVERY = 10     # summarize after turn 10, 20, 30...
KEEP_SUMMARIES = 3     # the last 3 summaries always go into the prompt
MAX_ENTRIES = 8        # at most 8 lorebook cards per prompt
MAX_ENTRIES_SAVED = 150
MAX_EVENT_CARDS = 1    # per summary: fights and absorbs are in the summary already
COMMON_KEY = 4         # a key shared by more than 4 cards ("ant", "attack") is too common to trigger one
KINDS = ("person", "place", "promise", "event", "thing", "note")
SKIP_WORDS = {"the", "and", "for", "with", "from", "into", "his", "her", "its", "who", "was"}

# ---------------------------------------------------------------- storage

def book(state):
    """The lorebook inside the save. Old saves (before step 3) get an empty one."""
    lb = state.setdefault("lorebook", {})
    lb.setdefault("entries", [])
    lb.setdefault("summaries", [])
    lb.setdefault("journal", [])        # turns since the last summary
    lb.setdefault("summarized_to", 0)   # last turn that is in a summary
    return lb


ONES = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
# "7", "+3", "fourteen", "twenty-two", "a hundred" (the model uses all of them, even non-breaking hyphens)
NUMBER = rf"(?:[+-]?\d+|(?:{TENS})(?:[\s\u2010-\u2015-]+(?:{ONES}))?|{ONES}|hundred|thousand|dozen)"
GAME_WORDS = "|".join(checker.WORDS.values()) + r"|bio[- ]?mass|bonus|units?|strength|dexterity|constitution|intelligence|wisdom|charisma|hit dice"
NEAR = r"(?:[\s,:=\u2010-\u2015'-]+[\w+]+){0,3}?[\s,:=\u2010-\u2015'-]+"


def strip_numbers(text):
    """Cut every sentence that has a number, in digits OR words ("twenty-two hit points",
    "Strength to fourteen", "gaining 2 Bio-Mass", "+3 bonus"), within a few words of a game
    word. Numbers belong to the save file, not the lorebook."""
    game_number = re.compile(rf"\b{NUMBER}\b{NEAR}(?:{GAME_WORDS})\b|\b(?:{GAME_WORDS})\b{NEAR}{NUMBER}\b", re.I)
    keep = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s and not game_number.search(s)]
    return " ".join(keep)


def in_world(state, name):
    """Is this name a place in the world file? Python owns the map: the model may not invent places."""
    low = name.lower()
    return any(low == v["name"].lower() or low == k.replace("_", " ") for k, v in state["world"]["locations"].items())


def tidy(state):
    """Clean the lorebook (also old saves): re-cut numbers, drop places the model invented.
    Safe to run every turn: a second run changes nothing."""
    lb = book(state)
    for sm in lb["summaries"]:
        sm["text"] = strip_numbers(sm["text"]) or "(details left out)"
    for e in lb["entries"]:
        e["notes"] = strip_numbers(e["notes"])
    lb["entries"] = [e for e in lb["entries"] if not (e["kind"] == "place" and not e["facts"] and not in_world(state, e["name"]))]


def _keys(name, extra=()):
    """Trigger words: the name, each long word of it, plus any extra keys."""
    keys = {name.lower()} | {w for w in re.findall(r"[a-z][a-z'-]{2,}", name.lower())
                             if w not in SKIP_WORDS}
    keys |= {str(k).lower().strip() for k in extra if len(str(k).strip()) >= 3}
    return sorted(keys)


def add_entry(state, kind, name, text="", keys=(), facts=None, done=False):
    """Add a card, or update the card with the same name. facts = Python's text
    (from the world file); text = the model's or your notes. Returns the card."""
    lb, name = book(state), str(name).strip()[:60]
    kind = kind if kind in KINDS else "thing"
    text = strip_numbers(str(text))[:400]
    if kind == "note" and not text:      # a note that was only numbers: nothing left to keep
        return {"notes": ""}
    low = name.lower()                   # "Lisa the spirit fox" updates the card "Lisa"
    card = next((e for e in lb["entries"] if e["name"].lower() == low), None) or \
        next((e for e in lb["entries"] if low.startswith(e["name"].lower() + " ")), None)
    if card is None:
        card = {"kind": kind, "name": name, "keys": _keys(name), "facts": "", "notes": "",
                "done": False, "first_turn": state["turn"]}
        lb["entries"].append(card)
    card["keys"] = _keys(name, card["keys"] + list(keys))
    if facts is not None:
        card["facts"] = facts            # only Python passes facts
    if text and text not in card["notes"]:
        card["notes"] = text if kind != "note" or not card["notes"] else card["notes"] + " " + text
    card["done"] = bool(done)
    card["last_turn"] = state["turn"]
    if not card["facts"]:                # a world place or person keeps its kind
        card["kind"] = kind
    lb["entries"] = lb["entries"][-MAX_ENTRIES_SAVED:]
    return card

# ---------------------------------------------------------------- every turn

def record_turn(state, player_text, story):
    book(state)["journal"].append({"turn": state["turn"], "player": player_text[:500],
                                   "story": story[:1500]})


def python_facts(state):
    """Cards Python writes from the world file: places you've been, people there."""
    w = state["world"]
    visited = {state["player"]["location"], w["rules"]["respawn_at"]}
    visited |= {k for k, v in w["locations"].items()
                if any(f"moved to {v['name']}" in l for l in state["log"])}
    lb = book(state)
    known = {e["name"].lower() for e in lb["entries"]}
    for k in visited:
        loc = w["locations"][k]
        if loc["name"].lower() not in known:
            add_entry(state, "place", loc["name"], facts=loc["text"], keys=[k.replace("_", " ")])
        for npc in loc.get("npcs", []):
            who, _, about = npc.partition(" (")
            if who.lower() not in known:
                add_entry(state, "person", who, facts=f"Met at {loc['name']}: {about.rstrip(')')}.")


def python_summary(state, first, last):
    """The fallback summary: the game's own event log for those turns, without numbers."""
    events = []
    for line in state["log"]:
        m = re.match(r"turn (\d+): (.*)", line)
        if m and first <= int(m.group(1)) <= last:
            ev = re.sub(r"\s*\(.*?\)|, your HP \d+", "", m.group(2))   # drop "(+100 XP)" etc.
            if ev not in events:
                events.append(ev)
    return ("; ".join(events) if events else "nothing much happened") + "."


SUMMARY_PROMPT = """You keep the lorebook (the long-term memory) of a text role-playing game.
Read the turns below and answer with JSON only, no other text, in this shape:
{"summary": "3-5 sentences: what happened in these turns, in past tense",
 "entries": [{"kind": "person|place|promise|event|thing", "name": "short name",
              "keys": ["2-4 lowercase trigger words"], "text": "1-2 sentences", "done": false}]}
Make an entry for each NEW person met, promise or deal made (by or to the player), and special
item. Places: only places that are already in the known entries, never invent a place name.
Event entries: at most ONE, and only for a lasting change (a death, a big discovery). Fights,
absorbing, evolving, resting and walking are NOT entries: the summary covers them.
Use the same name for the same thing, never a second entry. For a promise that was kept or
broken, set "done": true. Give each entry 2-4 SPECIFIC keys (a name, not "attack" or "ant").
Never write numbers for HP, Bio-Mass, XP, levels, strength, bonuses or damage, not even in
words ("four", "twenty-two"): the game keeps those.
Known entries (update them by using the same name): """


def parse_json(text):
    """Models wrap JSON in ``` or add words: take the outermost {...}."""
    m = re.search(r"\{.*\}", text or "", re.S)
    data = json.loads(m.group(0)) if m else None
    if not isinstance(data, dict) or not isinstance(data.get("summary"), str):
        raise ValueError("no summary in the answer")
    return data


def maybe_summarize(state, ask=None, every=SUMMARY_EVERY, report=None):
    """Call after each turn. At turn 10, 20, 30... it summarizes the journal.
    ask: a function(messages) -> the model's text, or None to use Python only.
    Returns a short line saying what it did, or "" when it wasn't time yet."""
    lb = book(state)
    lb["every"] = every
    tidy(state)
    python_facts(state)                         # cheap, so every turn
    if state["turn"] - lb["summarized_to"] < every or not lb["journal"]:
        return ""
    first, last = lb["summarized_to"] + 1, state["turn"]
    how = "Python (no model)"
    data = None
    if ask:
        turns = "\n".join(f"Turn {j['turn']}. Player: {j['player']}\nGame master: {j['story']}"
                          for j in lb["journal"])
        names = ", ".join(e["name"] for e in lb["entries"]) or "none yet"
        try:
            data = parse_json(ask([{"role": "system", "content": SUMMARY_PROMPT + names},
                                   {"role": "user", "content": turns}]))
            how = "the model"
        except (ValueError, KeyError, TypeError, SystemExit) as e:
            if report:
                report(f"  [lorebook] model summary failed ({str(e)[:80]}), Python writes it")
    if data:
        summary = strip_numbers(data["summary"]) or python_summary(state, first, last)
        events = 0
        for e in data.get("entries", [])[:15]:
            if isinstance(e, dict) and e.get("name"):
                kind = str(e.get("kind", "thing")).lower()
                if kind == "place" and not in_world(state, str(e["name"])):
                    continue                    # Python owns the map
                if kind == "event":
                    events += 1
                    if events > MAX_EVENT_CARDS:
                        continue                # the summary already tells what happened
                add_entry(state, str(e.get("kind", "thing")).lower(), e["name"], e.get("text", ""),
                          e.get("keys") or [], done=e.get("done", False))
    else:
        summary = python_summary(state, first, last)
    lb["summaries"].append({"turns": f"{first}-{last}", "text": summary[:800], "by": how})
    lb["journal"], lb["summarized_to"] = [], last
    return f"lorebook: summarized turns {first}-{last} (by {how}), {len(lb['entries'])} entries"

# ---------------------------------------------------------------- into the prompt

def pick(state, player_text):
    """The cards for this turn: open promises and your notes always, then any card
    whose key is in what you typed, the place you're in, or the last story."""
    lb = book(state)
    p, w = state["player"], state["world"]
    here = w["locations"][p["location"]]
    last_story = lb["journal"][-1]["story"] if lb["journal"] else ""
    look_in = " ".join([player_text, here["name"], last_story, *here.get("npcs", []),
                        *(e["name"] for e in here["enemies"])]).lower()
    count = {}                                    # how many cards use each key
    for e in lb["entries"]:
        for k in e["keys"]:
            count[k] = count.get(k, 0) + 1
    always, hits = [], []
    for e in lb["entries"]:
        keys = [k for k in e["keys"] if count[k] <= COMMON_KEY or k == e["name"].lower()]
        if e["kind"] in ("promise", "note") and not e["done"]:
            always.append(e)
        elif any(re.search(rf"\b{re.escape(k)}\b", look_in) for k in keys):
            hits.append(e)
    hits.sort(key=lambda e: e.get("last_turn", 0), reverse=True)
    return (always + hits)[:MAX_ENTRIES]


def prompt_block(state, player_text):
    """The text that goes into the system prompt, and the names used (for the log)."""
    lb = book(state)
    cards = pick(state, player_text)
    lines = [f"Turns {s['turns']}: {s['text']}" for s in lb["summaries"][-KEEP_SUMMARIES:]]
    if lb["summaries"][:-KEEP_SUMMARIES]:
        lines.insert(0, f"({len(lb['summaries']) - KEEP_SUMMARIES} older summaries not shown)")
    for e in cards:
        state_word = " (done)" if e["done"] else ""
        lines.append(f"- {e['name']} [{e['kind']}{state_word}]: " + " ".join(x for x in (e["facts"], e["notes"]) if x))
    if not lines:
        return "", []
    return ("STORY SO FAR AND LOREBOOK (memory of older turns. If anything here disagrees with "
            "CURRENT STATE or RECENT EVENTS, those win):\n" + "\n".join(lines)), [e["name"] for e in cards]


def show(state):
    """The whole lorebook as text, for /lore and this file's command line."""
    lb = book(state)
    out = [f"Lorebook: {len(lb['entries'])} entries, {len(lb['summaries'])} summaries, "
           f"{len(lb['journal'])} turns waiting for the next summary (every {lb.get('every', SUMMARY_EVERY)} turns)."]
    out += [f"  Turns {s['turns']} (by {s['by']}): {s['text']}" for s in lb["summaries"]]
    for e in lb["entries"]:
        text = " | ".join(x for x in (e["facts"] and "fact: " + e["facts"], e["notes"]) if x)
        out.append(f"  - {e['name']} [{e['kind']}{', done' if e['done'] else ''}] keys {e['keys']}: {text}")
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    import rpg_game as game
    st = game.load_game(False)
    print(show(st))
    if len(sys.argv) > 1:
        text, names = prompt_block(st, " ".join(sys.argv[1:]))
        print(f"\nFor \"{' '.join(sys.argv[1:])}\" the model would get these cards: {names or 'none'}\n")
        print(text or "(nothing: the lorebook is empty)")
