"""
Tests for the pet's small view of the game (rpg_pet.py and /api/pet). No model needed:
    py scripts/test_rpg_pet.py
"""

import http.client, http.server, json, pathlib, sys, tempfile, threading, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import rpg_game as game
import rpg_pet as pet
import rpg_saves as saves
import rpg_web as web

KEY = "test-key-0123456789abcdef"
TOOL_OF = {"attack": "attack", "absorb": "absorb", "rest": "rest", "go": "move", "pickup": "pickup",
           "accept": "quest", "turnin": "quest", "talk": None, "look": None}


def parse(text):
    head, _, story = text.partition("\nstory\n")
    lines = head.split("\n")
    return lines[0], dict(l.split(" ", 1) for l in lines[1:] if not l.startswith("c ")), \
        [l[2:].split("|", 1) for l in lines if l.startswith("c ")], story


class Choices(unittest.TestCase):
    def test_every_choice_everywhere_asks_for_its_tool(self):
        state = game.new_game()
        for place, loc in state["world"]["locations"].items():
            state["player"]["location"] = place
            for dead in (False, True):
                for live in state["enemies"][place].values():
                    live.update(hp=0 if dead else 5, absorbed=False, down_turn=state["turn"])
                for key, label, sentence in pet.choices(state):
                    self.assertEqual(game.action_needed(sentence), TOOL_OF[key.split(":")[0]], sentence)
                    self.assertLessEqual(len(label), pet.MAX_LABEL)
                    self.assertNotIn("|", label)
            self.assertLessEqual(len(pet.choices(state)), pet.MAX_CHOICES)

    def test_start(self):
        magic, facts, choices, story = parse(pet.view(game.new_game()))
        self.assertEqual(magic, "RPG1")
        self.assertEqual(facts["place"], "Spawn Pool")
        self.assertEqual(facts["lisa"], "0")
        self.assertIn(["go:mossy_path", "Go: Mossy Path"], choices)
        self.assertEqual(choices[-1], ["look", "Look around"])
        self.assertTrue(story.startswith("Spawn Pool."))

    def test_fight_and_lisa(self):
        state = game.new_game()
        state["player"]["location"] = "mossy_path"
        _, facts, choices, _ = parse(pet.view(state))
        self.assertEqual(facts["fight"], "1")
        self.assertTrue(choices[0][0].startswith("attack:"))
        state["player"]["location"] = "fox_clearing"
        self.assertEqual(parse(pet.view(state))[1]["lisa"], "1")

    def test_plain_text(self):
        self.assertEqual(pet.plain("## **The fox** says \u201chello\u201d\u2014softly\u2026\n\n\u2694 d20=4"),
                         'The fox says "hello" - softly...\n* d20=4')
        self.assertEqual(pet.plain("Cr\u00eape \U0001f40d"), "Crepe")

    def test_long_story_is_cut(self):
        state = game.new_game()
        state["chat"] = [{"role": "assistant", "text": "slime " * 1000}]
        self.assertLessEqual(len(parse(pet.view(state))[3]), pet.MAX_STORY + 1)


class Web(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.old = game.SAVE_FILE, game.model_turn
        game.SAVE_FILE = pathlib.Path(self.folder.name) / "save.json"     # never your real save
        self.said = []

        def fake_turn(state, history, text, *args, **kwargs):             # stands in for the model
            self.said.append(text)
            if game.action_needed(text) == "move":
                state["player"]["location"] = "mossy_path"
            return "You slide on."

        game.model_turn = fake_turn
        web.Handler.games, web.Handler.key = {"main": game.new_game()}, KEY
        web.Handler.args = type("A", (), {"manual": False, "no_check": True, "no_lore": True, "url": "",
                                          "model": "", "lore_every": 10})()
        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), web.Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        web.Handler.key = None
        game.SAVE_FILE, game.model_turn = self.old
        self.folder.cleanup()

    def ask(self, method, body=None, key=KEY):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request(method, "/api/pet", body=None if body is None else json.dumps(body),
                  headers={"Cookie": f"rpg_key={key}"})
        r = c.getresponse()
        out = r.status, r.read().decode()
        c.close()
        return out

    def test_locked_without_the_key(self):
        self.assertEqual(self.ask("GET", key="wrong")[0], 403)
        self.assertEqual(self.ask("POST", {"do": "look"}, key="wrong")[0], 403)
        self.assertEqual(self.said, [])

    def test_pick_a_choice(self):
        status, text = self.ask("POST", {"do": "go:mossy_path"})
        self.assertEqual(status, 200)
        _, facts, choices, story = parse(text)
        self.assertEqual(self.said, ["I go to the Mossy Path"])
        self.assertEqual(facts["place"], "Mossy Path")
        self.assertEqual(story, "You slide on.\n")
        self.assertEqual([c["text"] for c in web.Handler.games["main"]["chat"]], ["I go to the Mossy Path", "You slide on."])
        self.assertTrue(game.SAVE_FILE.exists())

    def test_old_choice_plays_nothing(self):
        _, text = self.ask("POST", {"do": "go:bear_ridge"})
        self.assertIn("note Things changed.", text)
        self.assertEqual(self.said, [])


MODEL_KEY = "model-key-0123456789abcdef"


class ModelKey(Web):
    """The model's key: its own game, /api/pet, and nothing else."""

    def setUp(self):
        super().setUp()
        web.Handler.model_key = MODEL_KEY
        saves.save("main", web.Handler.games["main"])
        self.gid, other = saves.create("Someone else")
        web.Handler.games[self.gid] = other

    def tearDown(self):
        web.Handler.model_key = None
        super().tearDown()

    def raw(self, method, path, body=None, cookie=f"rpg_key={MODEL_KEY}"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request(method, path, body=None if body is None else json.dumps(body), headers={"Cookie": cookie})
        r = c.getresponse()
        out = r.status, r.getheader("X-RPG-Game"), r.read().decode()
        c.close()
        return out

    def others(self):
        return {g: saves.path(g).read_bytes() for g in ("main", self.gid)}

    def test_plays_its_own_game_whatever_the_cookie_says(self):
        before = self.others()
        for chosen in ("main", self.gid, "nothing"):
            cookie = f"rpg_key={MODEL_KEY}; rpg_game={chosen}"
            status, gid, _ = self.raw("GET", "/api/pet", cookie=cookie)
            self.assertEqual((status, gid), (200, saves.MODEL))
        status, gid, text = self.raw("POST", "/api/pet", {"do": "go:mossy_path"}, cookie)
        self.assertEqual((status, gid, parse(text)[1]["place"]), (200, saves.MODEL, "Mossy Path"))
        self.assertEqual(self.others(), before)
        self.assertEqual([web.Handler.games[g]["turn"] for g in ("main", self.gid)], [0, 0])
        self.assertEqual(saves.load(saves.MODEL)["turn"], 1)
        self.assertEqual(saves.summary(saves.MODEL)["name"], saves.MODEL_NAME)

    def test_everything_else_is_locked(self):
        before = self.others()
        for method, path in [("GET", "/"), ("GET", "/api/state"), ("GET", "/api/games"), ("GET", f"/?key={MODEL_KEY}"),
                             ("GET", "/api/pet?x=1")] + [("POST", p) for p in (
                             "/api/games", "/api/new", "/api/turn", "/api/phone", "/api/battle", "/api/remember",
                             "/api/style", "/api/evolve", "/api/feat")]:
            body = {"choose": "main", "text": "x", "do": "rest"} if method == "POST" else None
            self.assertEqual(self.raw(method, path, body)[0], 403, path)
        self.assertEqual((self.said, self.others()), ([], before))

    def test_model_key_is_not_a_login(self):
        status, _, _ = self.raw("GET", f"/?key={MODEL_KEY}", cookie="")
        self.assertEqual(status, 403)

    def test_your_key_gets_no_model_header(self):
        self.assertEqual(self.raw("GET", "/api/pet", cookie=f"rpg_key={KEY}")[1], None)

    def test_broken_save_is_not_replaced(self):
        saves.path(saves.MODEL).parent.mkdir(parents=True, exist_ok=True)
        saves.path(saves.MODEL).write_text("{not json")
        with self.assertRaises(ValueError):
            saves.model_game()

    def test_nobody_else_can_take_its_name(self):
        self.assertNotEqual(saves.create("model player")[0], saves.MODEL)


if __name__ == "__main__":
    unittest.main()
