"""
test_rpg_report.py: tests for the dice report that Python adds under every story.

    py scripts\\test_rpg_report.py        (python3 scripts/test_rpg_report.py on Ubuntu)

The model's writing style changes from turn to turn. The report doesn't: it is built
from what the tools really did, so it always shows the rolls, hit or miss and damage.
"""

import random, unittest
import rpg_game as game

M = game.REPORT_MARK


class TestReport(unittest.TestCase):
    def fight(self, seed):
        random.seed(seed)
        st = game.new_game()
        st["player"]["location"] = "mossy_path"
        st["turn"] = 1
        args = {"target": "ant"}
        return st, [("attack", args, game.t_attack(st, "ant"))]

    def test_attack_shows_both_rolls(self):
        for seed in range(20):                       # a few fights: hit, miss, kill...
            st, calls = self.fight(seed)
            text = game.dice_report(calls)
            self.assertIn(f"{M}Attack ant", text)
            self.assertIn("d20=", text)
            self.assertTrue("HIT" in text or "MISS" in text)
            if "enemy_hp_left" in calls[0][2]:       # ant survived: it strikes back, show it
                self.assertIn("Enemy:", text)
                self.assertIn(f"Enemy HP left: {calls[0][2]['enemy_hp_left']}", text)

    def test_report_numbers_are_the_tool_numbers(self):
        st, calls = self.fight(1)
        r = calls[0][2]
        text = game.dice_report(calls)
        self.assertIn(r["your_attack"], text)
        if "you_hit_for" in r:
            self.assertIn(f"HIT for {r['you_hit_for']}", text)

    def test_refused_attack(self):
        st = game.new_game()                         # Spawn Pool: no ant here
        text = game.dice_report([("attack", {"target": "ant"}, game.t_attack(st, "ant"))])
        self.assertIn("refused", text)

    def test_skill_check_and_dice(self):
        random.seed(2)
        st = game.new_game()
        r = game.t_skill_check(st, "Spot", "average")
        text = game.dice_report([("skill_check", {}, r)])
        self.assertIn("Spot", text)
        self.assertIn("SUCCESS" if r["success"] else "FAILURE", text)
        self.assertIn("Dice 2d6", game.dice_report([("roll_dice", {"count": 2, "sides": 6},
                                                      game.t_roll_dice(st, 2, 6))]))

    def test_no_report_without_dice(self):
        st = game.new_game()
        self.assertEqual(game.dice_report([("look", {}, game.t_look(st))]), "")

    def test_report_is_cut_before_the_model_reads_it(self):
        st, calls = self.fight(3)
        story = game.add_report("The ant clacks its jaws.", calls)
        self.assertIn(M, story)
        self.assertEqual(game.strip_report(story), "The ant clacks its jaws.")

    def test_step_limit_still_shows_what_happened(self):
        # a fake model that attacks forever and never writes a story
        import json, http.server, threading
        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                msg = {"content": None, "tool_calls": [{"id": "c", "type": "function", "function": {
                    "name": "attack", "arguments": json.dumps({"target": "ant"})}}]}
                body = json.dumps({"choices": [{"message": msg}]}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(body)))
                self.end_headers(); self.wfile.write(body)
            def log_message(self, *a): pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        random.seed(1)
        st = game.new_game(); st["player"]["location"] = "mossy_path"; st["turn"] = 1
        out = game.model_turn(st, [], "attack ants until I level",
                              f"http://127.0.0.1:{srv.server_port}/x", "m", None)
        srv.shutdown()
        self.assertIn("too many actions", out)
        self.assertIn(f"{M}Attack ant", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
