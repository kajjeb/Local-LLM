"""
rpg_pet.py: the small view of the game for the pet's 240x240 touch screen.

The pet (an ESP32 board) can't draw the whole web page, so rpg_web.py serves it:
  GET  /api/pet                  a short text: HP, place, up to 12 choices, the story
  POST /api/pet {"do": "<id>"}   plays one of those choices and returns the new text

Code makes the choices from the save, so the pet can only ask for things that make
sense where you stand. Each choice is a sentence you could have typed yourself;
it goes through the same turn as the web page, and shows in its chat too.

The text is one "key value" line each, then "story" and the story:
  RPG1
  hp 10 10
  lv 1
  place Spawn Pool
  lisa 0                   1 = Lisa is with you or here
  fight 0                  1 = a creature here is alive
  note Things changed.     only when there is something to say
  c go:mossy_path|Go: Mossy Path
  story
  You drift out of the pool...

Everything is plain ASCII: the pet's font has no other letters.
"""

import re
import unicodedata

import rpg_game as game

MAX_CHOICES = 12
MAX_LABEL = 26          # fits one button on the pet
MAX_STORY = 1500        # characters; the pet shows it in pages

PUNCTUATION = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-",
                             "\u2014": " - ", "\u2026": "...", "\u2694": "*", "\u2022": "-", "\u2192": "->",
                             "\u00a0": " ", "\u00d7": "x", "\u2212": "-"})


def plain(text):
    """Markdown and fancy letters out: what is left is plain ASCII, with its line breaks."""
    text = str(text).translate(PUNCTUATION)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"(\*\*|__|`)", "", text)
    text = re.sub(r"(?m)^\s*#+\s*", "", text)
    text = "".join(ch for ch in text if ch == "\n" or " " <= ch <= "~")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def label(verb, name):
    text = plain(f"{verb} {name}").replace("\n", " ").replace("|", "/")
    return text if len(text) <= MAX_LABEL else text[:MAX_LABEL - 2].rstrip() + ".."


def without_the(name):
    return re.sub(r"^the\s+", "", name, flags=re.I)


def choices(state, look=None):
    """[(id, label, sentence)]: what makes sense here, most urgent first."""
    look = look or game.t_look(state)
    place = state["player"]["location"]
    loc = state["world"]["locations"][place]
    out, seen = [], set()

    def add(key, verb, name, sentence):
        key = re.sub(r"[^a-z0-9_:.-]", "_", key.lower())
        if key not in seen:
            seen.add(key)
            out.append((key, label(verb, name), sentence))

    for foe in look["creatures"]:
        live = state["enemies"][place][foe["id"]]
        if live["hp"] > 0:
            add(f"attack:{foe['id']}", "Attack", foe["name"], f"I attack the {without_the(foe['name'])}")
        else:
            add(f"absorb:{foe['id']}", "Absorb", foe["name"], f"I absorb the {without_the(foe['name'])}")
    for q in look["quests"]["active"]:
        quest = state["world"]["quests"][q["id"]]
        if q["ready_to_turn_in"] and game.quests.giver_here(state, quest):
            add(f"turnin:{q['id']}", "Turn in:", q["name"], f"turn in {q['name']}")
    for q in look["quests"]["offered_here"]:
        add(f"accept:{q['id']}", "Quest:", q["name"], f"accept the quest {q['name']}")
    for item in state["ground"].get(place, []):
        name = state["world"]["items"][item]["name"]
        add(f"pickup:{item}", "Pick up", name, f"I pick up the {without_the(name)}")
    for i, person in enumerate(loc.get("npcs", [])):
        name = person.split(" (")[0]
        add(f"talk:{i}", "Talk to", name, f"I talk to {name}")
    player = state["player"]
    if loc["safe"] and player["hp"] < player["max_hp"]:
        add("rest", "Rest", "", "I rest")
    for dest in loc["exits"]:
        if not game.quests.place_locked(state, dest):
            name = state["world"]["locations"][dest]["name"]
            add(f"go:{dest}", "Go:", name, f"I go to the {without_the(name)}")
    out = out[:MAX_CHOICES - 1]
    out.append(("look", "Look around", "I look around"))
    return out


def story(state, look):
    """The last thing the game master said, or the place you are in."""
    for line in reversed(state.get("chat", [])):
        if line["role"] == "assistant":
            text = line["text"]
            break
    else:
        text = f"{look['place']}. {look['description']}"
    text = plain(text)
    return text if len(text) <= MAX_STORY else text[:MAX_STORY - 3].rstrip() + "..."


def with_lisa(state):
    place = state["world"]["locations"][state["player"]["location"]]
    return "lisa" in state["player"].get("allies", []) or \
        any(n.split(" (")[0] == "Lisa" for n in place.get("npcs", []))


def view(state, note=""):
    """The whole small view, as the text the pet reads."""
    look = game.t_look(state)
    player = state["player"]
    place = player["location"]
    fight = any(state["enemies"][place][e["id"]]["hp"] > 0 for e in state["world"]["locations"][place]["enemies"])
    lines = ["RPG1", f"hp {player['hp']} {player['max_hp']}", f"lv {player['level']}",
             f"place {plain(look['place'])}", f"lisa {int(with_lisa(state))}", f"fight {int(fight)}"]
    if note:
        lines.append(f"note {plain(note)}")
    lines += [f"c {key}|{text}" for key, text, _ in choices(state, look)]
    lines += ["story", story(state, look)]
    return "\n".join(lines) + "\n"


def sentence_for(state, key):
    """The sentence behind a choice id, or None if that choice is gone."""
    return next((sentence for k, _, sentence in choices(state) if k == key), None)
