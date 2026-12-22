"""
rpg_quests.py: quests, allies and locked places for the slime RPG. No model needed.

Python owns all of it, like the dice. The model may only *voice* the people and tell the
story. Whether a quest starts, whether its goal is reached, what the reward is and whether
Lisa fights beside you are decided here, from the world file.

The world file has three new parts:
  "quests": {id: {name, giver, at, text, requires, goals, reward}}
      goals:    [{"kill": kind, "count": n}, {"absorb": kind, "count": n},
                 {"bring": item_id, "count": n}  (taken from your bag when you turn in),
                 {"visit": place_id}, {"level": n}]
      requires: {"level": n, "quest": id, "ally": id, "item": id}   (all optional)
      reward:   {"xp": n, "biomass": n, "items": [ids], "ally": id, "trait": {...}}
  "allies": {id: {name, attack, damage, damage_bonus, text}}
  a place may have "requires" (same keys) and "locked_text": it stays shut until you meet it.

Save: state["quests"] = {id: {"status": "active" | "done", "progress": {...}}},
      state["player"]["allies"] = [ids].
"""

import random


# ---------------------------------------------------------------- requirements

def met(state, req):
    """Does the player meet a "requires" block? Returns (ok, what is missing in words)."""
    if not req:
        return True, ""
    p, world = state["player"], state["world"]
    missing = []
    if p["level"] < req.get("level", 0):
        missing.append(f"level {req['level']}")
    q = req.get("quest")
    if q and state.get("quests", {}).get(q, {}).get("status") != "done":
        missing.append(f"finish the quest '{world['quests'][q]['name']}'")
    a = req.get("ally")
    if a and a not in p.get("allies", []):
        missing.append(f"{world['allies'][a]['name']} at your side")
    i = req.get("item")
    if i and p["inventory"].get(i, 0) < 1:
        missing.append(f"carry {world['items'][i]['name']}")
    return not missing, ", ".join(missing)


def place_locked(state, place):
    """None if the player may enter, else the reason (the world file's own text first)."""
    loc = state["world"]["locations"][place]
    ok, missing = met(state, loc.get("requires"))
    if ok:
        return None
    return loc.get("locked_text", "The way is shut.") + f" (You need: {missing}.)"


# ---------------------------------------------------------------- progress

def record(state, kind, what):
    """Called by the game when something happens: kind is "kill", "absorb" or "visit";
    what is the creature kind (or place id). Only active quests count it."""
    for qid, q in state.get("quests", {}).items():
        if q["status"] != "active":
            continue
        for g in state["world"]["quests"][qid]["goals"]:
            if kind in g and g[kind] == what:
                key = f"{kind}:{what}"
                q["progress"][key] = q["progress"].get(key, 0) + 1


def goal_state(state, quest_id, g):
    """(done so far, needed, text) for one goal of an active quest."""
    q, p, world = state["quests"][quest_id], state["player"], state["world"]
    need = g.get("count", 1)
    if "kill" in g or "absorb" in g:
        kind = "kill" if "kill" in g else "absorb"
        done = min(need, q["progress"].get(f"{kind}:{g[kind]}", 0))
        text = f"{kind} {need} x {g[kind].replace('_', ' ')}"
    elif "bring" in g:
        done = min(need, p["inventory"].get(g["bring"], 0))
        text = f"bring {need} x {world['items'][g['bring']]['name']}"
    elif "visit" in g:
        done = min(1, q["progress"].get(f"visit:{g['visit']}", 0))
        text = f"visit {world['locations'][g['visit']]['name']}"
    else:                                             # {"level": n}
        done, need = min(g["level"], p["level"]), g["level"]
        text = f"reach level {g['level']}"
    return done, need, text


def goals_text(state, quest_id):
    return [f"{t}: {d}/{n}" for d, n, t in (goal_state(state, quest_id, g)
            for g in state["world"]["quests"][quest_id]["goals"])]


def complete(state, quest_id):
    return all(d >= n for d, n, _ in (goal_state(state, quest_id, g)
               for g in state["world"]["quests"][quest_id]["goals"]))


# ---------------------------------------------------------------- who offers what

def giver_here(state, quest):
    """Is the quest giver standing here? The world file names them in the place's "npcs"."""
    loc = state["world"]["locations"][state["player"]["location"]]
    if state["player"]["location"] != quest["at"]:
        return False
    return any(n.split(" (")[0] == quest["giver"] for n in loc.get("npcs", []))


def here(state):
    """What look() shows: quests offered here, and your active quests with their progress."""
    world, out = state["world"], {"offered_here": [], "active": []}
    for qid, quest in world.get("quests", {}).items():
        st = state.get("quests", {}).get(qid, {}).get("status")
        if st == "active":
            out["active"].append({"id": qid, "name": quest["name"], "giver": quest["giver"],
                                  "goals": goals_text(state, qid),
                                  "ready_to_turn_in": complete(state, qid)})
        elif st is None and giver_here(state, quest) and met(state, quest.get("requires"))[0]:
            out["offered_here"].append({"id": qid, "name": quest["name"], "giver": quest["giver"],
                                        "ask": quest["text"], "goals": [g_text(state, g) for g in quest["goals"]]})
    return out


def g_text(state, g):
    """A goal in words, before the quest is accepted."""
    need = g.get("count", 1)
    if "kill" in g:
        return f"defeat {need} x {g['kill'].replace('_', ' ')}"
    if "absorb" in g:
        return f"absorb {need} x {g['absorb'].replace('_', ' ')}"
    if "bring" in g:
        return f"bring {need} x {state['world']['items'][g['bring']]['name']}"
    if "visit" in g:
        return f"visit {state['world']['locations'][g['visit']]['name']}"
    return f"reach level {g['level']}"


# ---------------------------------------------------------------- the tool

def find(state, text):
    t = text.lower().strip().replace(" ", "_")
    quests = state["world"].get("quests", {})
    for qid, q in quests.items():
        if t in (qid, q["name"].lower().replace(" ", "_")):
            return qid
    return next((qid for qid, q in quests.items() if t and (t in qid or t in q["name"].lower().replace(" ", "_"))), None)


def t_quest(state, action, quest="", *, log, level_up):
    """action: list | accept | turn_in. `log` and `level_up` come from rpg_game (no import loop)."""
    action = action.lower().strip().replace(" ", "_")
    state.setdefault("quests", {})
    p = state["player"]
    if action == "list":
        return here(state) | {"done": [state["world"]["quests"][q]["name"]
                                       for q, v in state["quests"].items() if v["status"] == "done"],
                              "allies": [state["world"]["allies"][a]["name"] for a in p.get("allies", [])]}
    if action not in ("accept", "turn_in"):
        return {"error": "action must be list, accept or turn_in"}
    qid = find(state, quest)
    if not qid:
        return {"error": f"no quest '{quest}'", "known_here": [q["id"] for q in here(state)["offered_here"] + here(state)["active"]]}
    q = state["world"]["quests"][qid]
    st = state["quests"].get(qid, {}).get("status")
    if not giver_here(state, q):
        return {"error": f"{q['giver']} is not here (find them at {state['world']['locations'][q['at']]['name']})"}
    if action == "accept":
        if st:
            return {"error": f"'{q['name']}' is already {st}"}
        ok, missing = met(state, q.get("requires"))
        if not ok:
            return {"error": f"{q['giver']} won't give you this yet. You need: {missing}"}
        state["quests"][qid] = {"status": "active", "progress": {}}
        log(state, f"accepted quest '{q['name']}'")
        return {"accepted": q["name"], "ask": q["text"], "goals": goals_text(state, qid)}
    # turn_in
    if st != "active":
        return {"error": f"'{q['name']}' is not an active quest" if not st else f"'{q['name']}' is already done"}
    if not complete(state, qid):
        return {"error": "the goals are not done yet", "goals": goals_text(state, qid)}
    for g in q["goals"]:                                      # bring-goals leave your bag
        if "bring" in g:
            p["inventory"][g["bring"]] -= g.get("count", 1)
            if p["inventory"][g["bring"]] <= 0:
                del p["inventory"][g["bring"]]
    state["quests"][qid]["status"] = "done"
    r, out = q.get("reward", {}), {"quest_done": q["name"]}
    if r.get("xp"):
        p["xp"] += r["xp"]
        out["xp_gained"] = r["xp"]
        out |= level_up(state)
    if r.get("biomass"):
        p["biomass"] += r["biomass"]
        out["biomass_gained"] = r["biomass"]
    for i in r.get("items", []):
        p["inventory"][i] = p["inventory"].get(i, 0) + 1
    if r.get("items"):
        out["items_received"] = [state["world"]["items"][i]["name"] for i in r["items"]]
    if r.get("ally") and r["ally"] not in p.setdefault("allies", []):
        p["allies"].append(r["ally"])
        out["ally_joined"] = state["world"]["allies"][r["ally"]]["name"]
    if r.get("trait"):
        from rpg_rules import apply_effect
        p["traits"].append({"name": r["trait"]["name"], "text": r["trait"]["text"]})
        apply_effect(p, r["trait"]["effect"])
        out["new_trait"] = f"{r['trait']['name']} ({r['trait']['text']})"
    log(state, f"finished quest '{q['name']}'" + (f", {out['ally_joined']} joined you" if "ally_joined" in out else ""))
    return out


# ---------------------------------------------------------------- allies in a fight

def ally_strikes(state, enemy, live, out):
    """Each ally swings once at a creature that is still alive after your blow.
    Fills out["ally_attacks"] (a list) and lowers the creature's HP."""
    p = state["player"]
    swings = []
    for aid in p.get("allies", []):
        if live["hp"] <= 0:
            break
        a = state["world"]["allies"][aid]
        atk = a["attack"] + p["level"] // 2 + p.get("ally_attack", 0)       # Weaver Mother adds to it                    # allies grow with you
        d = random.randint(1, 20)
        row = {"who": a["name"], "attack": f"d20={d} {atk:+d} = {d + atk} vs AC {enemy['ac']}"}
        if d != 1 and (d == 20 or d + atk >= enemy["ac"]):
            n, sides = a["damage"].lower().split("d")
            dmg = max(1, sum(random.randint(1, int(sides)) for _ in range(int(n))) + a.get("damage_bonus", 0) + p["level"] // 3 + p.get("ally_damage", 0))
            live["hp"] = max(0, live["hp"] - dmg)
            row["hit_for"] = dmg
        swings.append(row)
    if swings:
        out["ally_attacks"] = swings
        if "ally_hit_for" not in out:
            out["ally_hit_for"] = sum(r.get("hit_for", 0) for r in swings)
    return swings
