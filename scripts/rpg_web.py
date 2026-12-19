"""
rpg_web.py: play rpg_game.py in a browser, with the character sheet next to the chat.

    py scripts/rpg_web.py --model gpt-oss-20b
    then open http://127.0.0.1:8000 in a browser on Eli

The game itself (rules, tools, save file) is rpg_game.py: this file only adds a
web page. It uses Python's built-in web server, so nothing to install, and it
listens on 127.0.0.1 only: other computers and phones can't reach it (yet).

The page (rpg_web.html) asks this server for two things:
  GET  /api/state   the whole save: character sheet, map, log, chat
  POST /api/turn    {"text": "I attack the ant"}: plays one turn, returns the story
  POST /api/train   {"skill": "Hide"}: spends one skill point (the player's choice)
  POST /api/remember {"text": "..."}: adds your own note to the lorebook
"""

import argparse, http.server, json, pathlib, random
import rpg_game as game
import rpg_rules as R
import rpg_lorebook as lore

PAGE = pathlib.Path(__file__).parent / "rpg_web.html"
CHAT_KEEP = 60                       # chat lines kept in the save for the page


def sheet(state):
    """Everything the page shows, in one dict."""
    p, w = state["player"], state["world"]
    here = p["location"]
    return {
        "title": w["title"],
        "player": p,
        "summary": R.summary(p),
        "bab": R.bab(p),
        "status_line": game.status_line(state),
        "skills": [{"name": s, "ability": ab, "trained_only": tr, "class_skill": R.is_class_skill(p, s),
                    "ranks": p["skill_ranks"].get(s, 0), "ability_mod": R.mod(p["abilities"][ab]),
                    "misc": p["skill_bonus"].get(s, 0), "total": R.skill_total(p, s),
                    "max": R.max_ranks(p, s)} for s, (ab, tr) in R.SKILLS.items()],
        "evolutions": [{"id": k, "rank": p["evolutions"].count(k), "max_rank": game.MAX_RANK,
                         "cost": v["cost"] * (p["evolutions"].count(k) + 1), "text": v["text"],
                         "owned": p["evolutions"].count(k) > 0}
                       for k, v in w["evolutions"].items()],
        "map": [{"id": k, "name": v["name"], "safe": v["safe"], "here": k == here,
                 "exit": k in w["locations"][here]["exits"],
                 "visited": k == here or any(f"moved to {v['name']}" in l for l in state["log"])}
                for k, v in w["locations"].items()],
        "look": game.t_look(state),
        "log": state["log"][-30:],
        "chat": state.get("chat", []),
        "lorebook": lore.book(state),
        "turn": state["turn"],
    }


class Handler(http.server.BaseHTTPRequestHandler):
    state, args = None, None          # set in main()

    def send(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self.send(200, sheet(self.state))
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        st = Handler.state
        if self.path == "/api/new":
            Handler.state = game.new_game()
            game.save_game(Handler.state)
            return self.send(200, sheet(Handler.state))
        if self.path == "/api/train":                     # YOU spend skill points, not the model
            result = R.train(st["player"], str(body.get("skill", "")))
            game.save_game(st)
            return self.send(200, sheet(st) | {"train": result})
        if self.path == "/api/remember":                  # your own note, always in the prompt
            card = lore.add_entry(st, "note", f"Note {st['turn']}", str(body.get("text", ""))[:400])
            game.save_game(st)
            return self.send(200, sheet(st) | {"remember": card["notes"] or "cut: no game numbers, please"})
        if self.path != "/api/turn":
            return self.send(404, {"error": "not found"})
        text = str(body.get("text", "")).strip()[:500]
        if not text:
            return self.send(400, {"error": "empty"})
        st["turn"] += 1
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
        game.save_game(st)
        self.send(200, sheet(st))

    def log_message(self, fmt, *a):                       # keep the terminal quiet
        pass


def main():
    ap = argparse.ArgumentParser(description="Play the RPG in a browser.")
    ap.add_argument("--model", default="gpt-oss-20b")
    ap.add_argument("--url", default="http://127.0.0.1:1234/v1/chat/completions")
    ap.add_argument("--port", type=int, default=8000)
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
    Handler.state, Handler.args = game.load_game(a.new), a
    server = http.server.HTTPServer(("127.0.0.1", a.port), Handler)
    print(f"Game running. Open http://127.0.0.1:{a.port} in a browser. Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        game.save_game(Handler.state)
        print("\nSaved. Bye!")


if __name__ == "__main__":
    main()
