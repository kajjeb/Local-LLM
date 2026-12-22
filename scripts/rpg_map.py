"""
rpg_map.py: what the play window's map shows. Code only, no model.

Each place in the world file has "pos": [column, row]. Only places you know are sent to the page
(where you are, where you have been, and the neighbours of places you have been), so the map has
no spoilers. Markers come from the save: quests, shops, bosses, locked doors.
"""

import rpg_quests as quests


def known_places(state):
    w, here = state["world"], state["player"]["location"]
    seen = set(state.get("visited", [])) | {here}
    # saves from before "visited": the event log still remembers recent moves
    seen |= {k for k, v in w["locations"].items() if any(f"moved to {v['name']}" in line for line in state["log"])}
    near = {x for k in seen for x in w["locations"][k]["exits"]}
    return seen, seen | near


def quest_marks(state):
    """{place: {"offer": [...], "turn_in": [...], "target": [...]}} with quest names."""
    w, marks = state["world"], {}

    def mark(place, kind, name):
        names = marks.setdefault(place, {}).setdefault(kind, [])
        if name not in names:
            names.append(name)

    for qid, q in w.get("quests", {}).items():
        status = state["quests"].get(qid, {}).get("status")
        if status is None and quests.met(state, q.get("requires"))[0]:
            mark(q["at"], "offer", q["name"])
        elif status == "active" and quests.complete(state, qid):
            mark(q["at"], "turn_in", q["name"])
        elif status == "active":
            for g in q["goals"]:
                done, need, _ = quests.goal_state(state, qid, g)
                if done >= need:
                    continue
                if "visit" in g:
                    mark(g["visit"], "target", q["name"])
                for place, loc in w["locations"].items():
                    for e in loc["enemies"]:
                        kind = e.get("kind", e["id"])
                        if kind in (g.get("kill"), g.get("absorb")) or g.get("bring") in e.get("loot", []):
                            mark(place, "target", q["name"])
    return marks


def places(state):
    w, here = state["world"], state["player"]["location"]
    seen, known = known_places(state)
    marks = quest_marks(state)
    out = []
    for k, v in w["locations"].items():
        if k not in known:
            continue
        foes = v["enemies"] if k in seen else []       # you only know who lives where you have been
        out.append({"id": k, "name": v["name"], "pos": v.get("pos", [0, 0]), "safe": v["safe"], "here": k == here,
                    "exit": k in w["locations"][here]["exits"], "visited": k in seen,
                    "locked": bool(quests.place_locked(state, k)), "shop": "shop" in v,
                    "boss": any(e.get("rarity") in ("epic", "legendary") for e in foes),
                    "players": any(e.get("player") for e in foes),
                    "links": [x for x in v["exits"] if x in known],
                    "quests": marks.get(k, {})})
    return out
