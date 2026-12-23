"""
rpg_adapt.py: adaptations. The slime adapts to what keeps hurting it, like in the novel where
new prey and new threats lead to new evolutions.

CODE watches the pressure (hits taken from one kind of creature, failed skill checks, failed
saves). When a counter passes its threshold, the game makes an OFFER from a small template table
that code owns: the kind of benefit, its size and its price are fixed here, never by the model.
The MODEL only gives the offer a name and one sentence of story (checked: no digits, short);
with no model, or a bad answer, the plain template name stays. The PLAYER accepts (pays Bio-Mass)
or dismisses an offer, on the sheet or with /adapt.
"""

import json
import re

import rpg_lorebook as lore

BASE_SLOTS = 2          # offers waiting at the same time; each Mythical Step adds one (offer_slots)
BASE_PRICE = 10         # Bio-Mass for the first adaptation, +5 for each one you already took
BASE_SIZE = 2           # the bonus; +2 for each Mythical Step you took
MAX_VS_AC = 10          # the most AC you can adapt against ONE kind of creature
MAX_CHECK = 10          # ... and the most bonus on one skill or one kind of save
STACKED = re.compile(r"\+(\d+) (AC against .+?|on .+? checks|on .+? saves)(?: \(x(\d+)\))?")

TEMPLATES = {
    "hit_by": {"threshold": 3, "name": "{target} Wariness", "text": "+{n} AC against {target}"},
    "fail_skill": {"threshold": 3, "name": "Practised {target}", "text": "+{n} on {target} checks"},
    "fail_save": {"threshold": 2, "name": "Hardened {target}", "text": "+{n} on {target} saves"},
}


def _p(state):
    p = state["player"]
    for k, v in (("pressure", {}), ("offers", []), ("adapt_taken", 0)):
        p.setdefault(k, v)
    return p


def slots(p):
    return BASE_SLOTS + p.get("offer_slots", 0)


def size(p):
    return BASE_SIZE + 2 * len(p.get("steps_taken", []))


def price(p):
    return BASE_PRICE + 5 * p.get("adapt_taken", 0)


def stack_traits(p):
    """Adaptations of the same kind become one trait line: the bonuses add up, "(x3)" counts them.
    The first name is kept. Also tidies saves made before stacking."""
    seen, traits = {}, []
    for t in p["traits"]:
        m = STACKED.fullmatch(t["text"])
        if not m:
            traits.append(t)
            continue
        n, what, times = int(m[1]), m[2], int(m[3] or 1)
        if what in seen:
            row = seen[what]
            row[1] += n
            row[2] += times
        else:
            seen[what] = [dict(t), n, times]
            traits.append(seen[what][0])
    for what, (t, n, times) in seen.items():
        if what.startswith("AC "):
            n = min(n, MAX_VS_AC)
        else:
            n = min(n, MAX_CHECK)
        t["text"] = f"+{n} {what}" + (f" (x{times})" if times > 1 else "")
    p["traits"] = traits


def room(p, template, target, label):
    """How much more you can still adapt against this. Zero = fully adapted, no more offers."""
    if template == "hit_by":
        return MAX_VS_AC - p.get("vs_ac", {}).get(target, 0)
    what = f"on {label} {'checks' if template == 'fail_skill' else 'saves'}"
    have = sum(int(m[1]) for t in p["traits"] if (m := STACKED.fullmatch(t["text"])) and m[2] == what)
    return MAX_CHECK - have


def note(state, template, target, label=None):
    """Count one piece of pressure. Makes an offer when the counter reaches the threshold and
    there is room; the counter then starts again. `label` is the target as the player reads it."""
    p = _p(state)
    key = f"{template}:{target}"
    t = TEMPLATES[template]
    p["pressure"][key] = p["pressure"].get(key, 0) + 1
    if p["pressure"][key] < t["threshold"]:
        return None
    if any(o["id"] == key for o in p["offers"]) or len(p["offers"]) >= slots(p):
        p["pressure"][key] = t["threshold"]              # waits for room, never piles up
        return None
    p["pressure"][key] = 0
    label = label or target
    n = min(size(p), room(p, template, target, label))
    if n <= 0:                                           # fully adapted: nothing left to offer
        return None
    offer = {"id": key, "template": template, "target": target, "label": label, "n": n,
             "cost": price(p), "name": t["name"].format(target=label.title()),
             "text": t["text"].format(n=n, target=label), "story": "", "named": False}
    p["offers"].append(offer)
    state["log"].append(f"adaptation offered: {offer['name']}")
    return offer


def accept(state, offer_id):
    """The PLAYER pays and the bonus is applied."""
    p = _p(state)
    o = next((o for o in p["offers"] if o["id"] == offer_id or o["name"].lower() == offer_id.lower().strip()), None)
    if not o:
        return {"error": f"no offer '{offer_id}'", "offers": [x["name"] for x in p["offers"]]}
    if p["biomass"] < o["cost"]:
        return {"error": f"{o['name']} costs {o['cost']} Bio-Mass, you have {p['biomass']}"}
    p["biomass"] -= o["cost"]
    if o["template"] == "hit_by":
        p.setdefault("vs_ac", {})[o["target"]] = min(MAX_VS_AC, p.get("vs_ac", {}).get(o["target"], 0) + o["n"])
    elif o["template"] == "fail_skill":
        p["skill_bonus"][o["target"]] = p["skill_bonus"].get(o["target"], 0) + o["n"]
    else:
        p.setdefault("save_adapt", {})[o["target"]] = p.get("save_adapt", {}).get(o["target"], 0) + o["n"]
    p["adapt_taken"] += 1
    p["offers"].remove(o)
    for other in p["offers"]:                              # the price rises with every adaptation you take
        other["cost"] = price(p)
    p["traits"].append({"name": o["name"], "text": o["text"]})
    stack_traits(p)
    state["log"].append(f"adapted: {o['name']}")
    return {"adapted": o["name"], "gains": o["text"], "paid_bio_mass": o["cost"]}


def dismiss(state, offer_id):
    p = _p(state)
    o = next((o for o in p["offers"] if o["id"] == offer_id or o["name"].lower() == offer_id.lower().strip()), None)
    if not o:
        return {"error": f"no offer '{offer_id}'"}
    p["offers"].remove(o)
    return {"dismissed": o["name"]}


def clean_name(text):
    """A short plain name: letters, spaces and hyphens, 2 to 30 characters. Else None."""
    text = (text or "").strip().strip('."\'')
    return text if re.fullmatch(r"[A-Za-z][A-Za-z' -]{1,29}", text) else None


def clean_story(text):
    """One short sentence without game numbers (they belong to the save file). Else None."""
    text = lore.strip_numbers((text or "").strip())
    return text if 5 <= len(text) <= 180 and not re.search(r"\d", text) else None


def name_offers(state, ask):
    """Let the model name every unnamed offer. `ask(messages) -> text`. Any problem keeps the plain
    template name. Only the name and the story sentence are read from the answer."""
    p = _p(state)
    for o in p["offers"]:
        if o["named"]:
            continue
        o["named"] = True                                  # one try only
        if not ask:
            continue
        try:
            raw = ask([{"role": "system", "content": "You name evolutions for a slime in a fantasy game. Answer ONLY with JSON: "
                        '{"name": "2-3 words, no numbers", "story": "one sentence on why the slime adapted, no numbers"}'},
                       {"role": "user", "content": f"The slime keeps suffering from: {o['label']} ({o['template'].replace('_', ' ')}). "
                        f"The adaptation does this: {o['text']}. Recent events:\n" + "\n".join(state["log"][-6:])}])
            m = re.search(r"\{.*\}", raw or "", re.S)
            data = json.loads(m.group(0)) if m else {}
        except (ValueError, TypeError):
            continue
        name, story = clean_name(data.get("name")), clean_story(data.get("story"))
        if name:
            o["name"] = name
        if story:
            o["story"] = story
    return p["offers"]
