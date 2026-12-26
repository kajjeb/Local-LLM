"""
rpg_phone.py: your real game, for the phone app in android/.

Unlike the practice fight (rpg_battle.py) this plays on your save: walking,
fights, XP, Bio-Mass, loot and deaths all count. The buttons run the same tools
the game master uses, with the same dice. No model is called, so it is instant.

    POST /api/phone {"do": "look"}                      where you are
    POST /api/phone {"do": "move", "to": "mossy_path"}  take an exit
    POST /api/phone {"do": "face", "foe": "ant"}        open the fight screen (no dice)
    POST /api/phone {"do": "attack", "foe": "ant"}      one round
    POST /api/phone {"do": "absorb", "foe": "ant"}      once it is down
    POST /api/phone {"do": "cast", "foe": "ant", "skill": "ice_spike"}   a Mana skill instead of a slam
    POST /api/phone {"do": "recover_mana"}              2 Bio-Mass into Mana
    POST /api/phone {"do": "support", "skill": "living_armor", "to": "lisa", "foe": "ant"}
    POST /api/phone {"do": "rest"} / {"do": "pickup"}
"""

import rpg_game as game
import rpg_mana as mana
import rpg_support as support
import rpg_quests as quests

ACTIONS = ("move", "attack", "cast", "support", "recover_mana", "absorb", "rest", "pickup")


def creature(state, foe):
    """(info, live) for a creature id at your place, or None."""
    place = state["player"]["location"]
    for e in state["world"]["locations"][place]["enemies"]:
        if e["id"] == foe:
            return e, state["enemies"][place][foe]
    return None


def view(state, lines, foe="", died=False):
    """Everything the phone needs to draw the place, and the fight if `foe` is named."""
    look = game.t_look(state)                      # also brings back creatures whose time has come
    w, p = state["world"], state["player"]
    here = p["location"]
    loc = w["locations"][here]
    x, y = loc.get("pos", [0, 0])
    exits = []
    for k in loc["exits"]:
        ex, ey = w["locations"][k].get("pos", [x, y])
        exits.append({"id": k, "name": w["locations"][k]["name"], "dx": ex - x, "dy": ey - y})
    creatures = []
    for c in look["creatures"]:
        e, live = creature(state, c["id"])
        creatures.append({"id": e["id"], "name": e["name"], "alive": live["hp"] > 0,
                          "hp": live["hp"], "max_hp": e["hp"]})
    out = {"place": {"id": here, "name": loc["name"], "safe": loc["safe"]}, "exits": exits,
           "creatures": creatures, "items": look["items_here"], "lines": lines,
           "allies": [w["allies"][a]["name"] for a in p.get("allies", [])],
           "hero": {"name": p["name"], "hp": 0 if died else p["hp"], "max_hp": p["max_hp"],
                    "level": p["level"], "xp": p["xp"], "biomass": p["biomass"],
                    "mana": mana.mana(p), "max_mana": mana.max_mana(p)},
           "skills": mana.listing(p),
           "allies": [{"id": a, "name": w["allies"][a]["name"], "hp": support.hp(p, a), "max_hp": support.max_hp(p, a),
                       "support": sorted(support.held(p, a))} for a in p.get("allies", [])],
           "powers": [{"id": k, "name": support.POWERS[k][0], "bio": support.POWERS[k][1], "mana": support.POWERS[k][2]}
                      for k in support.known(p)]}
    if foe:
        c = next((c for c in creatures if c["id"] == foe), None)
        if c:
            out["enemy"] = {"name": c["name"], "hp": c["hp"], "max_hp": c["max_hp"]}
        if died:                                   # you are back at the Spawn Pool already
            out["status"] = "lost"
        elif c is None:
            out["status"] = "absorbed"
        else:
            out["status"] = "fight" if c["alive"] else "won"
    return out


def report_lines(do, args, r):
    """The result of one tool as short messages."""
    if "error" in r:
        return [r["error"]]
    if do == "move":
        return [f"You reach {r['moved_to']}."] + ([r["new_land"]] if "new_land" in r else [])
    if do == "rest":
        return ["You rest and recover."]
    if do == "absorb":
        lines = [f"Absorbed the {r.get('absorbed') or r.get('used')}: +{r['biomass_gained']} Bio-Mass."]
        lines += [f"{label}: {r[k]}" for k, label in
                  (("new_trait", "New trait"), ("new_evolution", "New evolution"), ("new_title", "Title earned"))
                  if k in r]
        lines += [r[k] for k in ("core_upgrade", "stone_note") if k in r]
        lines += [f"Free rank: {f['evolution'].replace('_', ' ')} is now rank {f['rank']}"
                  for f in r.get("free_ranks", [])]
        if "memory_xp" in r:
            lines.append(f"Memory Resonance: +{r['memory_xp']} XP")
        if "level_up" in r:
            lines.append(f"LEVEL UP to {r['level_up']}!")
        return lines
    text = game.dice_report([(do, args, r)])       # the same dice lines the browser game shows
    return [s.strip() for s in text.split("\n") if s.strip() and not s.startswith(game.REPORT_MARK + "Attack ")]


def act(state, do, foe="", to="", skill=""):
    """One button press on the phone. Returns what to draw; the caller saves the game."""
    if do == "face":
        c = creature(state, foe)
        if c is None:
            return view(state, ["There is nothing there."])
        name = c[0]["name"]
        return view(state, [f"{name} blocks the way!" if c[1]["hp"] > 0 else f"The {name} is down."], foe)
    if do not in ACTIONS:
        return view(state, [] if do == "look" else ["Halon can't do that."])
    state["turn"] += 1
    game.expire_ground(state)
    if do == "pickup":
        ground = state["ground"][state["player"]["location"]]
        lines = []
        for item in list(dict.fromkeys(ground)):
            r = game.t_pickup(state, state["world"]["items"][item]["name"])
            lines.append(r.get("error") or f"Picked up {r['picked_up']}.")
        return view(state, lines or ["There is nothing to pick up."])
    args = {"to": to} if do == "move" else {} if do == "rest" else {"amount": 1} if do == "recover_mana" \
           else {"skill": skill, "target": foe} if do == "cast" \
           else {"power": skill, "ally": to} if do == "support" else {"target": foe}
    args, result = game.run_tool(state, do, args)
    lines = report_lines(do, args, result)
    if result.get("adaptation_offered"):
        lines.append("An adaptation is offered: see the sheet in the browser game.")
    died = "you_died" in result
    return view(state, lines, foe if do in ("attack", "cast", "support", "recover_mana", "absorb") else "", died)
