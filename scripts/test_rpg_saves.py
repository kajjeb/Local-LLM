"""Tests for rpg_saves.py and the game menu of rpg_web.py. No model; works in a temporary folder.

    py scripts/test_rpg_saves.py
"""

import http.server
import json
import pathlib
import tempfile
import threading
import types
import unittest
import urllib.request
from unittest import mock

import rpg_game as game
import rpg_saves as saves
import rpg_web as web


class Saves(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(game, "SAVE_FILE", pathlib.Path(self.tmp.name) / "save.json")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_new_game_leaves_the_old_one_alone(self):
        old = game.new_game()
        old["player"]["level"] = 11
        game.save_game(old)
        before = game.SAVE_FILE.read_bytes()
        gid, state = saves.create("Sam")
        self.assertEqual((gid, state["player"]["level"]), ("sam", 1))
        self.assertEqual(game.SAVE_FILE.read_bytes(), before)
        self.assertEqual([(s["name"], s["level"]) for s in map(saves.summary, saves.ids())],
                         [("Main game", 11), ("Sam", 1)])

    def test_names(self):
        self.assertRaises(ValueError, saves.create, "   ")
        self.assertRaises(ValueError, saves.create, "main game")
        self.assertEqual(saves.create("../../etc")[0], "etc")
        self.assertEqual(saves.create("Main")[0], "main-2")            # never the old game's file
        self.assertRaises(ValueError, saves.path, "../save")
        self.assertFalse(saves.exists("../save"))

    def test_two_players_over_http(self):
        web.Handler.games, web.Handler.args, web.Handler.key = {}, types.SimpleNamespace(manual=True), None
        server = http.server.HTTPServer(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"

        def call(route, body=None, cookie=""):
            req = urllib.request.Request(base + route, None if body is None else json.dumps(body).encode(),
                                         {"Cookie": cookie})
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.load(r), r.headers.get("Set-Cookie", "")

        try:
            made, cookie = call("/api/games", {"new": "Sam"})
            sam = cookie.split(";")[0]
            self.assertEqual((made["current"], sam), ("sam", "rpg_game=sam"))
            moved, _ = call("/api/phone", {"do": "move", "to": "mossy_path"}, sam)
            self.assertEqual((moved["game"], moved["place"]["id"]), ("sam", "mossy_path"))
            main, _ = call("/api/phone", {"do": "look"})
            self.assertEqual((main["game"], main["place"]["id"]), ("main", "spawn_pool"))
            self.assertEqual(call("/api/state", cookie=sam)[0]["game"]["name"], "Sam")
            call("/api/new", {}, sam)                                   # restart: Sam only, name kept
            self.assertEqual([g["name"] for g in call("/api/games")[0]["games"]], ["Main game", "Sam"])
            chosen, cookie = call("/api/games", {"choose": "main"}, sam)
            self.assertEqual((chosen["current"], cookie.split(";")[0]), ("main", "rpg_game=main"))
            self.assertIn("error", call("/api/games", {"choose": "nobody"})[0])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
