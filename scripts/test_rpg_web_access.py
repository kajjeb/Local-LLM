"""
Tests for the lock on rpg_web.py (no model, no LM Studio needed):
    py scripts/test_rpg_web_access.py
Starts the play window on a free port, on 127.0.0.1, and checks who gets in.
"""

import http.client, http.server, pathlib, sys, tempfile, threading, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import rpg_game as game
import rpg_web as web
import wake_eli


def request(port, method, path, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, body=b"{}" if method == "POST" else None, headers=headers or {})
    r = c.getresponse()
    out = (r.status, dict(r.getheaders()), r.read())
    c.close()
    return out


class Server:
    def __init__(self, key):
        web.Handler.games, web.Handler.key = {"main": game.new_game()}, key
        web.Handler.args = type("A", (), {"manual": True, "no_check": True})()
        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), web.Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        web.Handler.key = None


class LocalMode(unittest.TestCase):
    def setUp(self):
        self.s = Server(None)

    def tearDown(self):
        self.s.close()

    def test_local_page_opens(self):
        self.assertEqual(request(self.s.port, "GET", "/")[0], 200)
        self.assertEqual(request(self.s.port, "GET", "/api/state")[0], 200)

    def test_other_host_name_refused(self):   # a web site that points its name at 127.0.0.1
        self.assertEqual(request(self.s.port, "GET", "/api/state", {"Host": "evil.example:8000"})[0], 403)


class KeyMode(unittest.TestCase):
    KEY = "test-key-0123456789abcdef"

    def setUp(self):
        self.s = Server(self.KEY)

    def tearDown(self):
        self.s.close()

    def test_no_key_locked(self):
        status, _, body = request(self.s.port, "GET", "/")
        self.assertEqual(status, 403)
        self.assertIn(b"Locked", body)
        self.assertEqual(request(self.s.port, "GET", "/api/state")[0], 403)
        self.assertEqual(request(self.s.port, "POST", "/api/turn")[0], 403)
        self.assertEqual(request(self.s.port, "POST", "/api/new")[0], 403)

    def test_wrong_key_locked(self):
        self.assertEqual(request(self.s.port, "GET", "/?key=wrong")[0], 403)
        self.assertEqual(request(self.s.port, "GET", "/api/state", {"Cookie": "rpg_key=wrong"})[0], 403)

    def test_right_key_sets_cookie_then_plays(self):
        status, headers, _ = request(self.s.port, "GET", "/?key=" + self.KEY)
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/")
        cookie = headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        jar = cookie.split(";")[0]
        self.assertEqual(request(self.s.port, "GET", "/", {"Cookie": jar})[0], 200)
        self.assertEqual(request(self.s.port, "GET", "/api/state", {"Cookie": jar})[0], 200)


class Helpers(unittest.TestCase):
    def test_loopback(self):
        for h in ("127.0.0.1", "::1", "localhost"):
            self.assertTrue(web.is_loopback(h))
        for h in ("0.0.0.0", "192.168.1.42", "100.101.102.103"):
            self.assertFalse(web.is_loopback(h))

    def test_key_file_kept_and_renewed(self):
        old = web.KEY_FILE
        with tempfile.TemporaryDirectory() as d:
            web.KEY_FILE = pathlib.Path(d) / "web_key.txt"
            try:
                k1 = web.load_key()
                self.assertGreaterEqual(len(k1), 24)
                self.assertEqual(web.load_key(), k1)          # same key after a restart
                self.assertNotEqual(web.load_key(new=True), k1)
            finally:
                web.KEY_FILE = old

    def test_magic_packet(self):
        p = wake_eli.magic_packet("AA-BB-CC-DD-EE-FF")
        self.assertEqual(len(p), 102)
        self.assertEqual(p[:6], b"\xff" * 6)
        self.assertEqual(p[6:12], bytes.fromhex("AABBCCDDEEFF"))
        self.assertEqual(wake_eli.magic_packet("aa:bb:cc:dd:ee:ff"), p)
        with self.assertRaises(ValueError):
            wake_eli.magic_packet("AA-BB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
