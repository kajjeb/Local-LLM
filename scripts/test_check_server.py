"""
test_check_server.py: the server checks, against a fake server. No model needed.

    py scripts\\test_check_server.py        (python3 scripts/test_check_server.py on Ubuntu)
"""

import unittest
from unittest import mock

import check_server
import rpg_game as game


class TestCheckServer(unittest.TestCase):
    def check(self, window=16384, keep_args=True, thought=""):
        def fake(base, path, body=None):
            if path == "/props":
                return {"default_generation_settings": {"n_ctx": window}, "model_path": "m.gguf"}
            if path == "/apply-template":
                text = str(body["messages"])
                return {"prompt": text if keep_args else text.replace(check_server.ARG_MARK, "")}
            if path == "/tokenize":
                return {"tokens": [0] * 3000}
            return {"choices": [{"message": {"content": "42", "reasoning_content": thought}}]}
        lines = []
        with mock.patch.object(check_server, "ask", fake):
            return check_server.run("x", game.load_game(True), out=lines.append), "\n".join(lines)

    def test_all_good(self):
        self.assertEqual(self.check()[0], 0)

    def test_small_window_fails(self):
        self.assertIn("FAIL  context", self.check(window=2048)[1])

    def test_dropped_arguments_fail(self):
        self.assertIn("FAIL  tool arguments", self.check(keep_args=False)[1])

    def test_thinking_fails(self):
        self.assertIn("FAIL  thinking", self.check(thought="Let me think")[1])


if __name__ == "__main__":
    unittest.main()
