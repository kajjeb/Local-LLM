"""
test_rpg_force_tool.py: a plain order requires its tool from the first call, and a model that still
only describes the action is asked again.
A fake model, no server needed.

    py scripts\\test_rpg_force_tool.py        (python3 scripts/test_rpg_force_tool.py on Ubuntu)
"""

import io
import json
import unittest
from unittest import mock

import rpg_game as game


def call(name, args="{}"):
    return {"content": "", "tool_calls": [{"id": "1", "function": {"name": name, "arguments": args}}]}


class TestForceTool(unittest.TestCase):
    def turn(self, text, replies):
        asked, self.tools = [], []

        def fake(url, model, messages, tools=True, only=None):
            asked.append((only, [m.get("content") for m in messages]))
            self.tools.append(tools)
            return replies.pop(0)
        with mock.patch.object(game, "ask_model", fake), mock.patch.object(game, "save_game"):
            story = game.model_turn(game.load_game(True), [], text, "", "m", check=False, use_lore=False)
        return story, asked

    def test_a_plain_order_requires_the_tool_first(self):
        _, asked = self.turn("I rest.", [call("rest"), {"content": "Rested."}])
        self.assertEqual([only for only, _ in asked], ["rest", None])

    def test_talk_does_not_require_a_tool(self):
        _, asked = self.turn("I talk to Lisa.", [{"content": "She nods."}])
        self.assertEqual([only for only, _ in asked], [None])

    def test_made_up_rest_is_redone_with_the_tool(self):
        story, asked = self.turn("I rest.", [{"content": "You sleep deeply."}, call("rest"), {"content": "Rested."}])
        self.assertEqual([only for only, _ in asked], ["rest", "rest", None])
        self.assertNotIn("You sleep deeply.", asked[1][1])          # the fake story is not shown back
        self.assertTrue(story.startswith("Rested."))

    def test_gives_up_without_keeping_the_made_up_story(self):
        story, asked = self.turn("I attack the ant.", [{"content": "You win!"}] * 3)
        self.assertEqual(len(asked), 3)
        self.assertNotIn("You win!", story)
        self.assertIn("did not happen", story)

    def test_one_action_then_only_narration(self):
        story, _ = self.turn("I rest.", [call("rest"), call("move", '{"to": "mossy_path"}') | {"content": "Rested."}])
        self.assertEqual(self.tools, [True, False])
        self.assertTrue(story.startswith("Rested."))

    def test_a_refused_action_is_narrated_only_and_raw_calls_are_cut(self):
        raw = "You cannot.\n<tool_call>\n<function=look>\n</function>\n</tool_call>"
        story, _ = self.turn("I absorb the ant.", [call("absorb", '{"target": "ant"}'), {"content": raw}])
        self.assertEqual(self.tools, [True, False])
        self.assertEqual(story.split("\n\n")[0], "You cannot.")

    def test_two_actions_keep_the_tools(self):
        self.turn("I rest and then look around.", [call("rest"), call("look"), {"content": "Done."}])
        self.assertEqual(self.tools, [True, True, True])

    def test_questions_and_talk_are_left_alone(self):
        for text in ("Can I attack the ant?", "I look around.", "I talk to Lisa.", "I don't attack."):
            self.assertIsNone(game.action_needed(text), text)

    def test_answers_have_a_length_limit(self):
        sent = []

        def fake_urlopen(req, timeout):
            sent.append(json.loads(req.data))
            return io.BytesIO(b'{"choices": [{"message": {"content": "ok"}}]}')
        with mock.patch.object(game.urllib.request, "urlopen", fake_urlopen):
            game.ask_model("http://x", "m", [])
            game.ask_model("http://x", "m", [], only="rest")
        self.assertEqual([a["max_tokens"] for a in sent], [1500, 600])

    def test_button_texts(self):
        for text, tool in (("I rest.", "rest"), ("I attack the ant.", "attack"), ("go to sleep", "rest"),
                           ("I absorb the defeated ant.", "absorb"), ("I go to Mossy Path.", "move"),
                           ("I pick up the stone.", "pickup"), ("I sell my fang to the shop.", "shop"),
                           ("I accept the quest Ant Trouble.", "quest"), ("I report back about ants.", "quest")):
            self.assertEqual(game.action_needed(text), tool, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
