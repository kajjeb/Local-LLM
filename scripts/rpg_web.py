"""
rpg_web.py: play rpg_game.py in a browser, with the character sheet next to the chat.

    py scripts/rpg_web.py --model gpt-oss-20b
    then open http://127.0.0.1:8000 in a browser on Eli

    py scripts/rpg_web.py --host 0.0.0.0      (phone on home Wi-Fi: see docs/step7-remote-play.md)

The game itself (rules, tools, save file) is rpg_game.py: this file only adds a
web page. It uses Python's built-in web server, so nothing to install.

By default it listens on 127.0.0.1 only ("loopback": this PC talking to itself),
so other computers and phones can't reach it. With --host 0.0.0.0 (every network
card of the PC) it needs a key: a long random password made once and kept in
rpg_saves/web_key.txt. You open the link with ?key=... once on each phone; the
page then keeps the key in a cookie (a small note the browser sends back with
every request), so the address bar stays clean. Without the key: "Locked".

The page (rpg_web.html) asks this server for two things:
  GET  /api/state   the whole save: character sheet, map, log, chat
  POST /api/turn    {"text": "I attack the ant"}: plays one turn, returns the story
  POST /api/feat    {"feat": "Toughness"} or {"feat": "Skill Focus", "skill": "Hide"}: takes a feat (the player's choice)
  POST /api/train   {"skill": "Hide"}: buys one skill rank with Bio-Mass (the player's choice)
  POST /api/remember {"text": "..."}: adds your own note to the lorebook
  GET and POST /api/pet : the same game for a small screen (rpg_pet.py)
  POST /api/battle : a practice fight for the phone game, apart from your save (rpg_battle.py)
  POST /api/phone : your real game for the phone app: walk and fight on your save (rpg_phone.py)
  GET and POST /api/games : the menu of saved games; POST {"choose": id} or {"new": name} (rpg_saves.py)

A second key, rpg_saves/model_key.txt, is for an AI model that plays by itself. It opens
GET and POST /api/pet on one game of its own (rpg_saves.MODEL) and nothing else: the server
picks the game, whatever the request's cookie says, so it can't see or change any other.
"""

import argparse, hmac, http.cookies, http.server, ipaddress, json, pathlib, random, secrets, socket
import urllib.parse
import rpg_battle as battle
import rpg_game as game
import rpg_map
import rpg_pet as pet
import rpg_phone as phone
import rpg_mana as mana
import rpg_rules as R
import rpg_support as support
import rpg_saves as saves
import rpg_lorebook as lore

PAGE = pathlib.Path(__file__).parent / "rpg_web.html"
CHAT_KEEP = 60                       # chat lines kept in the save for the page
KEY_FILE = game.SAVE_FILE.parent / "web_key.txt"   # rpg_saves/ is in .gitignore
MODEL_KEY_FILE = game.SAVE_FILE.parent / "model_key.txt"
COOKIE = "rpg_key"
GAME_COOKIE = "rpg_game"             # which save this browser or phone is playing
LOCKED = b"""<!doctype html><meta name="viewport" content="width=device-width">
<title>Locked</title><body style="font-family:sans-serif;padding:2em">
<h1>Locked</h1><p>Open the link that rpg_web.py printed on Eli, the one that ends in
<code>?key=...</code>. You only need it once per phone or browser.</p>"""


def load_key(new=False, file=None):
    """A key for non-local play: made once with Python's secrets module, kept in a file."""
    file = file or KEY_FILE
    if file.exists() and not new:
        key = file.read_text(encoding="utf-8").strip()
        if len(key) >= 16:
            return key
    key = secrets.token_urlsafe(18)            # 18 random bytes = 144 bits: can't be guessed
    file.parent.mkdir(exist_ok=True)
    file.write_text(key, encoding="utf-8")
    return key


def is_loopback(host):
    """True for 127.0.0.1, ::1 and localhost: addresses only this PC can use."""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def lan_ip():
    """This PC's address on the home network, e.g. 192.168.1.42 (a guess, nothing is sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))    # UDP "connect" only picks a route, sends no packet
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def sheet(state):
    """Everything the page shows, in one dict."""
    p, w = state["player"], state["world"]
    here = p["location"]
    return {
        "title": w["title"],
        "player": p,
        "summary": R.summary(p),
        "bab": R.bab(p),
        "support": [{"id": k, "name": support.POWERS[k][0], "bio": support.POWERS[k][1], "mana": support.POWERS[k][2],
                     "text": support.POWERS[k][4]} for k in support.known(p)],
        "clones": p.get("clones", 0),
        "mana": {"now": mana.mana(p), "max": mana.max_mana(p), "skills": mana.listing(p)},
        "feat_choices": R.feat_choices(p),
        "class_steps": game.class_steps(state),
        "fusions": game.fusion_options(state),
        "offers": state["player"].get("offers", []),
        "skill_names": list(R.SKILLS),
        "status_line": game.status_line(state),
        "skills": [{"name": s, "ability": ab, "trained_only": tr, "class_skill": R.is_class_skill(p, s),
                    "ranks": p["skill_ranks"].get(s, 0), "ability_mod": R.mod(p["abilities"][ab]),
                    "misc": p["skill_bonus"].get(s, 0), "total": R.skill_total(p, s),
                    "cost": R.skill_rank_cost(p, s)} for s, (ab, tr) in R.SKILLS.items()],
        "coins": state["player"].get("coins", 0), "inventory": {"items": [{"name": state["world"]["items"][i]["name"], "count": n,
                                 "weight": state["world"]["items"][i]["weight"] * n,
                                 "text": state["world"]["items"][i]["text"],
                                 "usable": "use" in state["world"]["items"][i]}
                                for i, n in p["inventory"].items()],
                      "ground": [state["world"]["items"][i]["name"] for i in state["ground"][here]],
                      "load": R.load_info(p, state["world"]["items"])},
        "evolutions": [{"id": k, "rank": p["evolutions"].count(k),
                         "cost": game.rank_cost(v, p["evolutions"].count(k) + 1), "text": v["text"], "qualitative": {r: q["name"] + (" (our design, not in the book)" if q.get("ours") else "") for r, q in v.get("qualitative", {}).items()},
                         "owned": p["evolutions"].count(k) > 0}
                       for k, v in w["evolutions"].items() if not game.hidden(v) or p["evolutions"].count(k)],
        "regen": {"have": "biomass_regen" in p["evolutions"], "on": not p.get("regen_off")},
        "style": state.get("style", game.DEFAULT_STYLE),
        "styles": {k: v[0] for k, v in game.STYLES.items()},
        "map": rpg_map.places(state),                         # only places you know: no spoilers
        "quest_log": [{"id": k, "name": q["name"], "giver": q["giver"],
                       "where": w["locations"][q["at"]]["name"],
                       "status": state["quests"][k]["status"],
                       "goals": game.quests.goals_text(state, k) if state["quests"][k]["status"] == "active" else [],
                       "ready": state["quests"][k]["status"] == "active" and game.quests.complete(state, k),
                       "text": q["text"]}
                      for k, q in w["quests"].items() if k in state["quests"]],
        "allies": [{"id": a, "hp": support.hp(p, a), "max_hp": support.max_hp(p, a),
                    "support": [support.POWERS[k][0] for k in support.held(p, a)], "name": w["allies"][a]["name"], "text": w["allies"][a]["text"],
                    # the same numbers ally_strikes() rolls with, your boosts included
                    "attack": w["allies"][a]["attack"] + p["level"] // 2 + p.get("ally_attack", 0),
                    "damage": w["allies"][a]["damage"],
                    "damage_bonus": w["allies"][a].get("damage_bonus", 0) + p["level"] // 3 + p.get("ally_damage", 0),
                    "abilities": [game.quests.ability_text(x | {"chance": x["chance"] + p.get("ally_chance", 0)})
                                  for x in game.quests.active_abilities(state, w["allies"][a])],
                    "later": [f"{x['name']} (level {x['min_level']})" for x in w["allies"][a].get("abilities", []) if x.get("min_level", 1) > p["level"]]}
                   for a in p.get("allies", [])],
        "ally_boosts": {k: p.get(k, 0) for k in ("ally_attack", "ally_damage", "ally_chance", "ally_ward")},
        "look": game.t_look(state),
        "manual": bool(getattr(getattr(Handler, "args", None), "manual", False)),
        "log": state["log"][-30:],
        "chat": state.get("chat", []),
        "lorebook": lore.book(state),
        "turn": state["turn"],
    }


class Handler(http.server.BaseHTTPRequestHandler):
    args = None                       # set in main()
    games = {}                        # game id -> loaded game; each request says which it plays
    battle = None                     # the phone game's practice fight (memory only)
    key = None                        # None = local only (127.0.0.1), no key needed
    model_key = None                  # opens the model's own game only, never the rest
    timeout = 30                      # drop a connection that sends nothing for 30 s

    def send(self, code, body, kind="application/json", extra=()):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        """May this request play? Local mode: only pages opened as 127.0.0.1/localhost.
        Key mode: only browsers that hold the key cookie."""
        if self.key is None:              # stops other web sites that point a fake name at 127.0.0.1
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return host in ("127.0.0.1", "localhost", "[::1]")
        sent = self.cookie(COOKIE)
        return hmac.compare_digest(sent.encode(), self.key.encode())   # same time for any wrong key

    def is_model(self):
        """Does this request carry the model's key? Then it goes to model_request and nowhere else."""
        return self.model_key is not None and \
            hmac.compare_digest(self.cookie(COOKIE).encode(), self.model_key.encode())

    def model_request(self):
        """All the model's key can do: look at its own game and pick one of the listed choices."""
        if self.path != "/api/pet":
            return self.send(403, {"error": "locked"})
        if self.command == "POST":
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        gid = saves.MODEL                                 # never from the request
        if gid not in Handler.games:
            Handler.games[gid] = saves.model_game()
        st = Handler.games[gid]
        note = ""
        if self.command == "POST":
            sentence = pet.sentence_for(st, str(body.get("do", "")))
            if sentence is None:
                note = "Things changed. Pick again."
            else:
                self.play(st, sentence, gid)
        self.send_text(pet.view(st, note), [("X-RPG-Game", gid)])   # the client checks this header

    def cookie(self, name):
        for part in self.headers.get("Cookie", "").split(";"):      # by hand: another site's odd
            k, _, v = part.strip().partition("=")                    # cookie must not hide ours
            if k == name:
                return v
        return ""

    def game(self, gid=None):
        """(id, game) for this request: the one the cookie names, else the main one."""
        gid = gid or self.cookie(GAME_COOKIE)
        if not saves.exists(gid):
            gid = saves.MAIN
        if gid not in Handler.games:
            Handler.games[gid] = saves.load(gid)
        return gid, Handler.games[gid]

    def menu(self, current, extra=()):
        self.send(200, {"current": current, "games": [saves.summary(g, Handler.games.get(g)) for g in saves.ids()]},
                  extra=extra)

    def sheet(self, gid, st):
        return sheet(st) | {"game": saves.summary(gid, st)}

    def do_GET(self):
        if self.is_model():
            return self.model_request()
        url = urllib.parse.urlsplit(self.path)
        given = urllib.parse.parse_qs(url.query).get("key", [""])[0]
        if self.key and given:            # first visit with ?key=...: store it in a cookie
            if not hmac.compare_digest(given.encode(), self.key.encode()):
                return self.send(403, LOCKED, "text/html; charset=utf-8")
            cookie = f"{COOKIE}={self.key}; Max-Age=31536000; Path=/; HttpOnly; SameSite=Strict"
            return self.send(303, b"", "text/plain", [("Location", "/"), ("Set-Cookie", cookie)])
        if not self.allowed():
            return self.send(403, LOCKED if url.path == "/" else {"error": "locked"},
                             "text/html; charset=utf-8" if url.path == "/" else "application/json")
        if self.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self.send(200, self.sheet(*self.game()))
        elif self.path == "/api/games":
            self.menu(self.game()[0])
        elif self.path == "/api/pet":                     # the small screen: see rpg_pet.py
            self.send_text(pet.view(self.game()[1]))
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        if self.is_model():
            return self.model_request()
        if not self.allowed():
            return self.send(403, {"error": "locked"})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        if self.path == "/api/games":                     # choose a game, or make one
            if "new" in body:
                try:
                    gid, st = saves.create(body["new"])
                except ValueError as e:
                    return self.send(200, {"error": str(e)})
                Handler.games[gid] = st
            else:
                gid = str(body.get("choose", ""))
                if not saves.exists(gid):
                    return self.send(200, {"error": "There is no such game."})
            chosen = f"{GAME_COOKIE}={gid}; Max-Age=31536000; Path=/; SameSite=Strict"
            return self.menu(gid, [("Set-Cookie", chosen)])
        gid, st = self.game()
        if self.path == "/api/pet":                       # one of the choices GET /api/pet listed
            sentence = pet.sentence_for(st, str(body.get("do", "")))
            if sentence is None:
                return self.send_text(pet.view(st, "Things changed. Pick again."))
            self.play(st, sentence, gid)
            return self.send_text(pet.view(st))
        if self.path == "/api/battle":                    # practice fight: your save is left alone
            Handler.battle, shown = battle.act(Handler.battle, str(body.get("do", "")))
            return self.send(200, shown)
        if self.path == "/api/phone":                     # the phone app playing your save
            shown = phone.act(st, str(body.get("do", "")), str(body.get("foe", "")), str(body.get("to", "")),
                              str(body.get("skill", "")))
            saves.save(gid, st)
            return self.send(200, shown | {"game": gid})
        if self.path == "/api/new":
            fresh = Handler.games[gid] = game.new_game()
            fresh["style"] = st.get("style", game.DEFAULT_STYLE)   # the voice is your setting, not the save's story
            if "game_name" in st:
                fresh["game_name"] = st["game_name"]
            saves.save(gid, fresh)
            return self.send(200, self.sheet(gid, fresh))
        if self.path == "/api/style":                     # how the game master talks
            game.set_style(st, str(body.get("style", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st))
        if self.path == "/api/train":                     # YOU buy skill ranks, not the model
            result = R.train(st["player"], str(body.get("skill", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"train": result})
        if self.path == "/api/evolve":                    # the + button on an evolution
            result = game.t_evolve(st, str(body.get("evolution", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"evolve": result})
        if self.path == "/api/regen":                     # Biomass Regeneration on/off
            game.set_regen(st, str(body.get("regen", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st))
        if self.path == "/api/raise":                     # YOU spend ability points too
            result = R.raise_ability(st["player"], str(body.get("ability", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"raise": result})
        if self.path == "/api/adapt":                     # YOU accept or dismiss adaptations
            fn = game.adapt.dismiss if body.get("dismiss") else game.adapt.accept
            result = fn(st, str(body.get("offer", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"adapt": result})
        if self.path == "/api/fuse":                      # YOU fuse evolutions
            result = game.fuse(st, str(body.get("fusion", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"fuse": result})
        if self.path == "/api/step":                      # YOU take the Mythical Step
            result = game.choose_form(st, str(body.get("form", ""))) if body.get("choose") else \
                game.take_class_step(st, str(body.get("form", "")))
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"step": result})
        if self.path == "/api/feat":                      # YOU choose feats too
            text = str(body.get("feat", "")) + " " + str(body.get("skill", ""))
            result = R.take_feat(st["player"], text)
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"feat": result})
        if self.path == "/api/remember":                  # your own note, always in the prompt
            card = lore.add_entry(st, "note", f"Note {st['turn']}", str(body.get("text", ""))[:400])
            saves.save(gid, st)
            return self.send(200, self.sheet(gid, st) | {"remember": card["notes"] or "cut: no game numbers, please"})
        if self.path != "/api/turn":
            return self.send(404, {"error": "not found"})
        text = str(body.get("text", "")).strip()[:500]
        if not text:
            return self.send(400, {"error": "empty"})
        self.play(st, text, gid)
        self.send(200, self.sheet(gid, st))

    def play(self, st, text, gid):
        """One turn: the player's words in, the game master's story into the chat and the save."""
        st["turn"] += 1
        game.expire_ground(st)
        steps = []
        chat = st.setdefault("chat", [])
        if self.args.manual:                              # no model: text is a tool call
            story = json.dumps(game.manual_call(st, text), indent=1)
            game.after_turn(st, text, story, report=steps.append, every=self.args.lore_every)
        else:
            history = [{"role": c["role"], "content": c["text"]} for c in chat
                       if c["role"] in ("user", "assistant")][-2 * game.KEEP_TURNS:]
            try:
                story = game.model_turn(st, history, text, self.args.url, self.args.model,
                                        steps.append, check=not self.args.no_check,
                                        use_lore=not self.args.no_lore)
                if not self.args.no_lore:
                    game.after_turn(st, text, story, self.args.url, self.args.model,
                                    steps.append, self.args.lore_every)
            except SystemExit as e:                       # LM Studio off or wrong model ID
                story = f"(game master unreachable) {e}"
        chat += [{"role": "user", "text": text},
                 {"role": "assistant", "text": story, "steps": steps,
                  "status": game.status_line(st)}]
        st["chat"] = chat[-CHAT_KEEP:]
        saves.save(gid, st)

    def send_text(self, text, extra=()):
        self.send(200, text.encode("ascii", "replace"), "text/plain; charset=us-ascii", extra)

    def log_message(self, fmt, *a):                       # keep the terminal quiet
        pass


def main():
    ap = argparse.ArgumentParser(description="Play the RPG in a browser.")
    ap.add_argument("--model", default="gpt-oss-20b")
    ap.add_argument("--url", default="http://127.0.0.1:1234/v1/chat/completions")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1",
                    help="127.0.0.1 = this PC only (default); 0.0.0.0 = phones too, with a key")
    ap.add_argument("--new-key", action="store_true",
                    help="make a new key: every phone must open the new link once")
    ap.add_argument("--manual", action="store_true", help="no model: type tool calls yourself")
    ap.add_argument("--new", action="store_true", help="start a new game")
    ap.add_argument("--no-check", action="store_true", help="switch the story checker off")
    ap.add_argument("--no-lore", action="store_true", help="no lorebook (to compare)")
    ap.add_argument("--lore-every", type=int, default=lore.SUMMARY_EVERY,
                    help="summarize every N turns (default 10; 3 is handy for a test)")
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    if a.seed is not None:
        random.seed(a.seed)
    Handler.args = a
    Handler.games = {saves.MAIN: game.load_game(a.new)}    # --new restarts the main game only
    if not is_loopback(a.host):
        Handler.key = load_key(a.new_key)
        Handler.model_key = load_key(file=MODEL_KEY_FILE)
    server = http.server.HTTPServer((a.host, a.port), Handler)
    if Handler.key is None:
        print(f"Game running. Open http://127.0.0.1:{a.port} in a browser. Ctrl+C to stop.")
    else:
        where = lan_ip() if a.host in ("0.0.0.0", "::") else a.host
        print(f"Game running on {a.host}:{a.port}, locked with a key. Ctrl+C to stop.")
        print(f"  On Eli:   http://127.0.0.1:{a.port}/?key={Handler.key}")
        print(f"  On phone: http://{where}:{a.port}/?key={Handler.key}")
        print("  Open the link once per device. The key is in rpg_saves/web_key.txt: don't share it.")
        print("  A model that plays by itself gets rpg_saves/model_key.txt instead: its own game only.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        for gid, state in Handler.games.items():
            saves.save(gid, state)
        print("\nSaved. Bye!")


if __name__ == "__main__":
    main()
