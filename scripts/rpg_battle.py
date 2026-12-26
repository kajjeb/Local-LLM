"""
rpg_battle.py: one practice fight for the phone game in android/.

The phone app only draws. The dice and the rules are the same functions the chat
game uses (rpg_game.py), run here on a throwaway copy of the world: a fresh
level 1 Halon on the Mossy Path against one Giant Ant. Your saved game is never
read or changed, and no model is used.

    POST /api/battle {"do": "start"}     a new fight
    POST /api/battle {"do": "attack"}    one round
    POST /api/battle {"do": "absorb"}    once the ant is down
"""

import rpg_game as game

PLACE, FOE = "mossy_path", "ant"


def start():
    state = game.new_game()
    state["player"]["location"] = PLACE
    return state


def view(state, lines, note=""):
    p = state["player"]
    enemy = next(e for e in state["world"]["locations"][PLACE]["enemies"] if e["id"] == FOE)
    live = state["enemies"][PLACE][FOE]
    if live["absorbed"]:
        status = "absorbed"
    elif live["hp"] <= 0:
        status = "won"
    else:
        status = "fight"
    if note:                                   # you died (the rules already respawned you)
        status = "lost"
    return {"status": status, "lines": lines,
            "hero": {"name": p["name"], "hp": 0 if note else p["hp"], "max_hp": p["max_hp"]},
            "enemy": {"name": enemy["name"], "hp": live["hp"], "max_hp": enemy["hp"]}}


def attack_lines(r):
    """The result of t_attack as short battle messages."""
    lines = [f"Halon slams: {r['your_attack']}"]
    if "you_hit_for" in r:
        lines.append(f"Hit for {r['you_hit_for']} damage.")
    else:
        lines.append("Halon misses.")
    if "xp_gained" in r:
        lines.append(f"The Giant Ant is down! +{r['xp_gained']} XP.")
    if "enemy_attack" in r:
        lines.append(f"The ant bites: {r['enemy_attack']}")
        lines.append(f"Halon takes {r['enemy_hit_you_for']} damage." if "enemy_hit_you_for" in r
                     else "The ant misses.")
    return lines


def absorb_lines(r):
    lines = [f"Absorbed the {r['absorbed']}: +{r['biomass_gained']} Bio-Mass."]
    if "new_trait" in r:
        lines.append(f"New trait: {r['new_trait']}")
    if "new_evolution" in r:
        lines.append(f"New evolution: {r['new_evolution']}")
    return lines


def act(state, do):
    """One button press. Returns (state, what the phone should show)."""
    if state is None or do == "start":
        state = start()
        return state, view(state, ["A Giant Ant blocks the path!"])
    if do not in ("attack", "absorb"):
        return state, view(state, ["Halon can't do that."])
    if state["player"]["location"] != PLACE:              # died last round: nothing left to do
        state = start()
        return state, view(state, ["A Giant Ant blocks the path!"])
    state["turn"] += 1
    result = (game.t_attack if do == "attack" else game.t_absorb)(state, FOE)
    if "error" in result:
        return state, view(state, [result["error"]])
    lines = attack_lines(result) if do == "attack" else absorb_lines(result)
    died = result.get("you_died", "")
    if died:
        lines.append("Halon dissolves... and will reform at the Spawn Pool.")
    return state, view(state, lines, died)
