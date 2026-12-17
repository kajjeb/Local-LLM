"""
rpg_game.py: Level 5, step 1. A tiny AI role-playing game on a local model.

The big idea: **Python owns the game, the model only tells the story.**
  - The game state (HP, Bio-Mass, place, evolutions...) lives in a JSON save file.
  - The model can't write numbers into it. It can only call *tools* (look, move,
    attack, absorb, evolve, rest, roll_dice). Each tool checks the rules first
    and refuses anything not allowed ("there is no wolf here").
  - Dice are real random numbers rolled by Python, so the model can't cheat.
  - The model then narrates what the tools returned.

It is the same loop as mini_harness.py, plus a save file and a chat loop.
Standard library only: nothing to install. Talks to LM Studio on this PC.

    py scripts/rpg_game.py --manual                 # no model: you press the buttons
    py scripts/rpg_game.py --model gpt-oss-20b      # the model is the game master
    py scripts/rpg_game.py --model gpt-oss-20b --new   # start over

(`py` on Windows, `python3` on Ubuntu.)
"""

import argparse, json, pathlib, random, sys, time, urllib.error, urllib.request

HERE = pathlib.Path(__file__).parent
WORLD_FILE = HERE / "rpg_worlds" / "slime_forest.json"
SAVE_FILE = HERE / "rpg_saves" / "save.json"      # rpg_saves/ is in .gitignore
MAX_STEPS = 8          # tool calls per turn, so a confused model can't loop forever
KEEP_TURNS = 6         # how many past turns the model sees (its short-term memory)
LOG_LINES = 12         # how many recent game events go into every prompt

# ---------------------------------------------------------------- game state

def new_game():
    world = json.loads(WORLD_FILE.read_text(encoding="utf-8"))
    state = {"world": world, "player": dict(world["player"]), "turn": 0, "log": [],
             "enemies": {}}            # enemies[place][id] = {"hp":.., "absorbed":..}
    for place, loc in world["locations"].items():
        state["enemies"][place] = {e["id"]: {"hp": e["hp"], "absorbed": False}
                                   for e in loc["enemies"]}
    return state


def load_game(fresh):
    if SAVE_FILE.exists() and not fresh:
        return json.loads(SAVE_FILE.read_text(encoding="utf-8"))
    return new_game()


def save_game(state):
    SAVE_FILE.parent.mkdir(exist_ok=True)
    SAVE_FILE.write_text(json.dumps(state, indent=1), encoding="utf-8")


def log(state, text):
    state["log"].append(f"turn {state['turn']}: {text}")
    state["log"] = state["log"][-50:]


def roll(dice):
    """'2d4' -> (list of rolls, total)."""
    n, s = (int(x) for x in dice.lower().split("d"))
    rolls = [random.randint(1, s) for _ in range(n)]
    return rolls, sum(rolls)


def status(state):
    p = state["player"]
    return {k: p[k] for k in ("level", "hp", "max_hp", "attack", "defense",
                               "biomass", "xp", "evolutions", "traits")} | \
           {"place": state["world"]["locations"][p["location"]]["name"]}


def status_line(state):
    p = state["player"]
    return (f"[HP {p['hp']}/{p['max_hp']} | Bio-Mass {p['biomass']} | Level {p['level']} "
            f"| {status(state)['place']}]")


def enemy_here(state, target):
    """Find an enemy at the player's place by id or name. Returns (info, live) or None."""
    place = state["player"]["location"]
    for e in state["world"]["locations"][place]["enemies"]:
        if target.lower().strip() in (e["id"], e["name"].lower()):
            return e, state["enemies"][place][e["id"]]
    return None

# ---------------------------------------------------------------- the tools
# Every tool checks the rules, changes the state, and returns a dict that the
# model reads. "error" means: refused, nothing changed.

def t_look(state):
    p = state["player"]
    loc = state["world"]["locations"][p["location"]]
    names = state["world"]["locations"]
    foes = []
    for e in loc["enemies"]:
        live = state["enemies"][p["location"]][e["id"]]
        if not live["absorbed"]:
            foes.append({"id": e["id"], "name": e["name"],
                         "state": "alive" if live["hp"] > 0 else "defeated, can be absorbed"})
    return {"place": loc["name"], "description": loc["text"], "safe": loc["safe"],
            "exits": {x: names[x]["name"] for x in loc["exits"]},
            "creatures": foes, "people": loc.get("npcs", []), "you": status(state)}


def t_move(state, to):
    p = state["player"]
    loc = state["world"]["locations"][p["location"]]
    names = {k: v["name"].lower() for k, v in state["world"]["locations"].items()}
    dest = next((k for k in loc["exits"] if to.lower().strip() in (k, names[k])), None)
    if not dest:
        return {"error": f"can't go to '{to}' from here", "exits": loc["exits"]}
    p["location"] = dest
    for e in state["world"]["locations"][dest]["enemies"]:   # ants come back, bosses don't
        live = state["enemies"][dest][e["id"]]
        if e.get("respawns") and live["absorbed"]:
            live.update(hp=e["hp"], absorbed=False)
    log(state, f"moved to {state['world']['locations'][dest]['name']}")
    return {"moved_to": state["world"]["locations"][dest]["name"]} | t_look(state)


def t_attack(state, target):
    found = enemy_here(state, target)
    if not found:
        return {"error": f"no '{target}' here"}
    e, live = found
    if live["hp"] <= 0:
        return {"error": f"{e['name']} is already defeated"}
    p = state["player"]
    out = {}
    _, hit = roll("1d20")
    out["your_roll"] = f"d20={hit} + attack {p['attack']} vs defense {e['defense']}"
    if hit + p["attack"] >= e["defense"]:
        _, dmg = roll("1d6")
        dmg += p["attack"]
        live["hp"] = max(0, live["hp"] - dmg)
        out["you_hit_for"] = dmg
    else:
        out["you_missed"] = True
    if live["hp"] <= 0:
        out["enemy"] = f"{e['name']} is defeated; you can absorb it"
        p["xp"] += e["xp"]
        log(state, f"defeated {e['name']}")
        out |= level_up(state)
        return out | {"you": status(state)}
    out["enemy_hp_left"] = live["hp"]
    _, back = roll("1d20")                                   # the enemy strikes back
    out["enemy_roll"] = f"d20={back} + attack {e['attack']} vs your defense {p['defense']}"
    if back + e["attack"] >= p["defense"]:
        _, dmg = roll(e["damage"])
        p["hp"] = max(0, p["hp"] - dmg)
        out["enemy_hit_you_for"] = dmg
    else:
        out["enemy_missed"] = True
    log(state, f"fought {e['name']}, your HP {p['hp']}")
    if p["hp"] <= 0:
        out |= die(state, e["name"])
    return out | {"you": status(state)}


def level_up(state):
    p, r = state["player"], state["world"]["rules"]
    if p["xp"] < r["xp_per_level"] * p["level"]:
        return {}
    p["xp"] -= r["xp_per_level"] * p["level"]
    p["level"] += 1
    p["max_hp"] += r["hp_per_level"]
    p["hp"] = p["max_hp"]
    log(state, f"reached level {p['level']}")
    return {"level_up": p["level"]}


def die(state, killer):
    p, r = state["player"], state["world"]["rules"]
    lost = int(p["biomass"] * r["death_biomass_loss"])
    p["biomass"] -= lost
    p["hp"] = p["max_hp"]
    p["location"] = r["respawn_at"]
    log(state, f"killed by {killer}, lost {lost} Bio-Mass, respawned")
    return {"you_died": f"killed by {killer}; lost {lost} Bio-Mass; respawned at the Spawn Pool"}


def t_absorb(state, target):
    found = enemy_here(state, target)
    if not found:
        return {"error": f"no '{target}' here"}
    e, live = found
    if live["hp"] > 0:
        return {"error": f"{e['name']} is still alive: defeat it first"}
    if live["absorbed"]:
        return {"error": f"{e['name']} was already absorbed"}
    p = state["player"]
    live["absorbed"] = True
    gain = e["biomass"] + p.get("absorb_bonus", 0)
    p["biomass"] += gain
    out = {"absorbed": e["name"], "biomass_gained": gain}
    if e.get("trait") and e["trait"] not in p["traits"]:
        p["traits"].append(e["trait"])
        out["new_trait"] = e["trait"]
    log(state, f"absorbed {e['name']} (+{gain} Bio-Mass)")
    return out | {"you": status(state)}


def t_evolve(state, name):
    evos = state["world"]["evolutions"]
    key = name.lower().strip().replace(" ", "_")
    p = state["player"]
    menu = {k: f"{v['cost']} Bio-Mass: {v['text']}" for k, v in evos.items()}
    if key in ("", "list"):
        return {"available": menu, "you_have": p["biomass"]}
    if key not in evos:
        return {"error": f"no evolution '{name}'", "available": menu}
    if key in p["evolutions"]:
        return {"error": f"you already have {key}"}
    cost = evos[key]["cost"]
    if p["biomass"] < cost:
        return {"error": f"{key} costs {cost} Bio-Mass, you have {p['biomass']}"}
    p["biomass"] -= cost
    p["evolutions"].append(key)
    for stat, plus in evos[key]["effect"].items():
        p[stat] = p.get(stat, 0) + plus
        if stat == "max_hp":
            p["hp"] += plus
    log(state, f"evolved {key}")
    return {"evolved": key, "effect": evos[key]["text"], "you": status(state)}


def t_rest(state):
    p = state["player"]
    loc = state["world"]["locations"][p["location"]]
    if not loc["safe"]:
        return {"error": f"{loc['name']} isn't safe enough to rest"}
    p["hp"] = p["max_hp"]
    log(state, f"rested at {loc['name']}")
    return {"rested": True, "you": status(state)}


def t_roll_dice(state, count, sides):
    count, sides = max(1, min(int(count), 10)), max(2, min(int(sides), 100))
    rolls, total = roll(f"{count}d{sides}")
    log(state, f"rolled {count}d{sides} = {total}")
    return {"rolls": rolls, "total": total}


TOOL_FUNCS = {"look": t_look, "move": t_move, "attack": t_attack, "absorb": t_absorb,
              "evolve": t_evolve, "rest": t_rest, "roll_dice": t_roll_dice}


def tool(tool_name, desc, **params):
    return {"type": "function", "function": {"name": tool_name, "description": desc,
            "parameters": {"type": "object", "required": list(params),
                           "properties": {k: {"type": v} for k, v in params.items()}}}}


TOOLS = [
    tool("look", "See the current place: description, exits, creatures, people, your stats."),
    tool("move", "Move to a neighbouring place (an exit id or name).", to="string"),
    tool("attack", "Attack a creature here. One round: you strike, it strikes back.", target="string"),
    tool("absorb", "Absorb a defeated creature for Bio-Mass and maybe a trait.", target="string"),
    tool("evolve", "Spend Bio-Mass on an evolution. Use name \"list\" to see them.", name="string"),
    tool("rest", "Heal to full HP. Only in safe places."),
    tool("roll_dice", "Roll dice for anything else, e.g. talking someone round (1d20).",
         count="integer", sides="integer"),
]


def run_tool(state, name, raw_args):
    func = TOOL_FUNCS.get(name)
    try:
        args = json.loads(raw_args or "{}") if isinstance(raw_args, str) else raw_args
        return args, (func(state, **args) if func else {"error": f"unknown tool {name}"})
    except (ValueError, TypeError, KeyError) as e:
        return raw_args, {"error": f"bad arguments: {e}"}

# ---------------------------------------------------------------- the model

def system_prompt(state):
    w = state["world"]
    return ("You are the game master of a text role-playing game. " + w["premise"] + "\n\n"
            "RULES FOR YOU:\n"
            "- The game code owns all numbers. Never invent HP, damage, Bio-Mass, levels or dice.\n"
            "- To make anything happen, call a tool. Use look when unsure where things are.\n"
            "- If a tool returns an error, the action did not happen: tell the player why.\n"
            "- Then narrate in 2-5 vivid sentences, second person, using the tool results.\n"
            "- People (like Lisa) are yours to voice, but use roll_dice for risky persuasion.\n"
            "- Don't print a stats line: the game adds the true one under your story.\n\n"
            f"CURRENT STATE: {json.dumps(status(state))}\n"
            "RECENT EVENTS:\n" + "\n".join(state["log"][-LOG_LINES:]))


def ask_model(url, model, messages):
    body = json.dumps({"model": model, "messages": messages, "tools": TOOLS}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)["choices"][0]["message"]
    except urllib.error.HTTPError as e:
        sys.exit(f"LM Studio said {e.code}: {e.read().decode(errors='replace')[:500]}\n"
                 "Check the --model ID against http://127.0.0.1:1234/v1/models")
    except OSError as e:
        sys.exit(f"Can't reach {url} ({getattr(e, 'reason', e)}).\n"
                 "Is LM Studio's server running? Model Server page > server on.")


def model_turn(state, history, player_text, url, model, verbose):
    """One player turn: the model may call several tools, then narrates."""
    messages = [{"role": "system", "content": system_prompt(state)}] + history + \
               [{"role": "user", "content": player_text}]
    for step in range(1, MAX_STEPS + 1):
        t0 = time.time()
        reply = ask_model(url, model, messages)
        if verbose:
            print(f"  [step {step}] model answered in {time.time() - t0:.1f} s")
        keep = {"role": "assistant", "content": reply.get("content") or ""}
        if reply.get("tool_calls"):
            keep["tool_calls"] = reply["tool_calls"]
        messages.append(keep)                     # (drops the model's hidden reasoning)
        calls = reply.get("tool_calls") or []
        if not calls:
            return reply.get("content") or "(the model said nothing)"
        for call in calls:
            name = call["function"]["name"]
            args, result = run_tool(state, name, call["function"]["arguments"])
            if verbose:
                print(f"  [step {step}] tool {name}({args}) -> {json.dumps(result)[:200]}")
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(result)})
    return f"(stopped after {MAX_STEPS} tool calls without a story: the limit did its job)"

# ---------------------------------------------------------------- the chat loop

HELP = """Type what Halon does, in your own words. Commands:
  /state   show the save file's player part     /log   recent events
  /help    this text                             /quit  save and leave"""

MANUAL_HELP = """Manual mode: you call the tools yourself, no model. Examples:
  look | move mossy_path | attack ant | absorb ant | evolve list | evolve efficient_digestion
  rest | roll_dice 1 20 | /state | /quit"""


def manual_call(state, line):
    """'attack giant ant' -> run tool attack(target='giant ant')."""
    name, _, rest = line.partition(" ")
    params = {"move": ["to"], "attack": ["target"], "absorb": ["target"], "evolve": ["name"],
              "roll_dice": ["count", "sides"]}.get(name, [])
    values = rest.split() if name == "roll_dice" else ([rest] if rest else [])
    return run_tool(state, name, dict(zip(params, values)))[1]


def main():
    ap = argparse.ArgumentParser(description="Tiny AI RPG on a local model.")
    ap.add_argument("--model", default="gpt-oss-20b")
    ap.add_argument("--url", default="http://127.0.0.1:1234/v1/chat/completions")
    ap.add_argument("--manual", action="store_true", help="no model: type tool calls yourself")
    ap.add_argument("--new", action="store_true", help="start a new game (old save is replaced)")
    ap.add_argument("--quiet", action="store_true", help="hide the tool calls")
    ap.add_argument("--seed", type=int, help="fixed dice, for repeatable tests")
    a = ap.parse_args()
    if a.seed is not None:
        random.seed(a.seed)

    state = load_game(a.new)
    print(f"== {state['world']['title']} ==  (save: {SAVE_FILE})")
    print(MANUAL_HELP if a.manual else HELP)
    history = []                                   # past turns: player text + story only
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
        if line == "/state":
            print(json.dumps(state["player"], indent=1))
            continue
        if line == "/log":
            print("\n".join(state["log"][-LOG_LINES:]) or "(nothing yet)")
            continue
        state["turn"] += 1
        if a.manual:
            for key, value in manual_call(state, line).items():   # one line per result
                print(f"  {key}: {json.dumps(value) if isinstance(value, (dict, list)) else value}")
        else:
            story = model_turn(state, history, line, a.url, a.model, not a.quiet)
            print("\n" + story)
            print(status_line(state))              # the truth, from the save, not the model
            history += [{"role": "user", "content": line},
                        {"role": "assistant", "content": story}]
            history = history[-2 * KEEP_TURNS:]
        save_game(state)                           # save after every turn


if __name__ == "__main__":
    main()
