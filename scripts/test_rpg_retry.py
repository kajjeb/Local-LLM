"""
test_rpg_retry.py: LM Studio sometimes answers HTTP 400 "does not match the expected
peg-native format" when the model garbles a tool call. The game must try again.
A tiny fake server fails twice, then answers. No model needed.

    py scripts\\test_rpg_retry.py        (python3 scripts/test_rpg_retry.py on Ubuntu)
"""

import http.server, io, json, threading, unittest, contextlib
import rpg_game as game

BAD = {"error": "Engine protocol predict stream returned an error: The model produced "
                "output that does not match the expected peg-native format"}


def server(fail_times):
    calls = {"n": 0}

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            calls["n"] += 1
            bad = calls["n"] <= fail_times
            body = json.dumps(BAD if bad else {"choices": [{"message": {"content": "ok"}}]}).encode()
            self.send_response(400 if bad else 200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, calls, f"http://127.0.0.1:{srv.server_port}/v1/chat/completions"


class TestRetry(unittest.TestCase):
    def ask(self, fail_times):
        srv, calls, url = server(fail_times)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                return game.ask_model(url, "m", [{"role": "user", "content": "hi"}]), calls["n"]
        finally:
            srv.shutdown()

    def test_garbled_answer_is_retried(self):
        reply, calls = self.ask(fail_times=2)
        self.assertEqual(reply["content"], "ok")
        self.assertEqual(calls, 3)

    def test_gives_up_after_three_tries_with_clear_message(self):
        with self.assertRaises(SystemExit) as cm:
            self.ask(fail_times=99)
        self.assertIn("garbled", str(cm.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
