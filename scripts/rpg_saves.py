"""
rpg_saves.py: several games side by side, one save file each, so two people don't share a Halon.

"main" is the game you already had (rpg_saves/save.json). Every new one gets its
own file in rpg_saves/games/. Games are never deleted from here.
The browser page and the phone app remember which one you chose (a cookie).
"""

import json
import re

import rpg_game as game

MAIN, MAIN_NAME = "main", "Main game"
MAX_GAMES = 20
MODEL, MODEL_NAME = "model-player", "The model's game"   # for rpg_web.py's model key
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,23}")


def path(gid):
    if gid == MAIN:
        return game.SAVE_FILE
    if not ID.fullmatch(gid):                      # the id comes from outside: no "../" tricks
        raise ValueError(f"bad game id {gid!r}")
    return game.SAVE_FILE.parent / "games" / f"{gid}.json"


def exists(gid):
    return gid == MAIN or bool(ID.fullmatch(gid)) and path(gid).exists()


def ids():
    folder = game.SAVE_FILE.parent / "games"
    return [MAIN] + sorted(f.stem for f in folder.glob("*.json") if ID.fullmatch(f.stem) and f.stem != MAIN)


def load(gid, fresh=False):
    return game.load_game(fresh, path(gid))


def save(gid, state):
    path(gid).parent.mkdir(parents=True, exist_ok=True)
    game.save_game(state, path(gid))


def summary(gid, state=None):
    """One line of the menu. `state`: the game if it is already loaded, else the file is read."""
    if state is None:
        try:
            state = json.loads(path(gid).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = game.new_game() if gid == MAIN else None
    fallback = MAIN_NAME if gid == MAIN else gid
    if state is None:
        return {"id": gid, "name": fallback, "level": 0, "place": "can't be read"}
    p = state["player"]
    return {"id": gid, "name": state.get("game_name") or fallback, "level": p["level"],
            "place": state["world"]["locations"].get(p["location"], {}).get("name", p["location"])}


def create(name):
    """A fresh game under this name. Returns (id, state), or raises ValueError with the reason."""
    name = " ".join(str(name).split())[:24]
    if not name:
        raise ValueError("Type a name for the new game.")
    taken = ids()
    if len(taken) >= MAX_GAMES:
        raise ValueError(f"There are already {MAX_GAMES} games.")
    if name.lower() in (summary(g)["name"].lower() for g in taken):
        raise ValueError(f"There is already a game called {name}.")
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:20] or "game"
    gid, n = base, 2
    while gid in taken or gid == MODEL or path(gid).exists():
        gid, n = f"{base}-{n}", n + 1
    state = game.new_game()
    state["game_name"] = name
    save(gid, state)
    return gid, state


def model_game():
    """The model's own game, made the first time it plays. Never one of the others: a save that
    can't be read raises, it does not fall back to the main game."""
    if path(MODEL).exists():
        return load(MODEL)
    state = game.new_game()
    state["game_name"] = MODEL_NAME
    save(MODEL, state)
    return state
