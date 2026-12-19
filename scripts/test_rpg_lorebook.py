"""
test_rpg_lorebook.py: small tests for the lorebook. No model, no LM Studio.

    py scripts\\test_rpg_lorebook.py        (python3 scripts/test_rpg_lorebook.py on Ubuntu)

A "fake model" (a little function that returns fixed JSON) stands in for gpt-oss-20b,
so each test is quick and gives the same answer every time.
"""

import json, unittest
import rpg_game as game
import rpg_lorebook as lore

GOOD_ANSWER = json.dumps({
    "summary": "Halon woke in the Spawn Pool, crossed the Mossy Path and met Lisa, a shy "
               "spirit fox. He promised to bring her a wolf pelt. Halon now has 14 HP.",
    "entries": [
        {"kind": "person", "name": "Lisa", "keys": ["fox"], "text": "Shy, warmed up a little to Halon."},
        {"kind": "promise", "name": "Wolf pelt for Lisa", "keys": ["pelt", "wolf"],
         "text": "Halon promised Lisa a grey wolf pelt.", "done": False},
        {"kind": "thing", "name": "Glowing moss", "keys": ["moss"], "text": "Halon tasted it, it hums."},
    ]})


def play(state, turns, ask=None, every=lore.SUMMARY_EVERY):
    """Pretend to play some turns. Returns what maybe_summarize said each turn."""
    said = []
    for _ in range(turns):
        state["turn"] += 1
        lore.record_turn(state, f"I do thing {state['turn']}", "Something happens.")
        said.append(lore.maybe_summarize(state, ask, every))
    return said


class TestLorebook(unittest.TestCase):
    def setUp(self):
        self.state = game.new_game()

    def test_summary_after_ten_turns(self):
        said = play(self.state, 10, ask=lambda msgs: GOOD_ANSWER)
        self.assertEqual(said[:9], [""] * 9)                 # nothing before turn 10
        self.assertIn("summarized turns 1-10 (by the model)", said[9])
        self.assertEqual(lore.book(self.state)["journal"], [])  # journal emptied

    def test_numbers_are_cut(self):
        play(self.state, 10, ask=lambda msgs: GOOD_ANSWER)
        text = lore.book(self.state)["summaries"][0]["text"]
        self.assertIn("wolf pelt", text)
        self.assertNotIn("14 HP", text)                      # the save holds numbers, not the book

    def test_bad_json_falls_back_to_python(self):
        bad = lambda msgs: "Sure! Here is a summary: they had fun."   # words, no JSON
        self.state["turn"] = 1
        game.t_move(self.state, "mossy_path")                 # leaves "moved to Mossy Path" in the log
        self.state["turn"] = 0
        said = play(self.state, 10, ask=bad)
        self.assertIn("by Python", said[9])
        self.assertIn("moved to Mossy Path", lore.book(self.state)["summaries"][0]["text"])

    def test_model_offline_falls_back_to_python(self):
        def offline(msgs):
            raise SystemExit("Can't reach LM Studio")
        self.assertIn("by Python", play(self.state, 10, ask=offline)[9])

    def test_relevant_cards_only(self):
        play(self.state, 10, ask=lambda msgs: GOOD_ANSWER)
        text, names = lore.prompt_block(self.state, "I go back to see Lisa")
        self.assertIn("Lisa", names)
        self.assertNotIn("Glowing moss", names)              # not mentioned: stays out
        _, names = lore.prompt_block(self.state, "I lick the moss again")
        self.assertIn("Glowing moss", names)

    def test_open_promise_always_in(self):
        play(self.state, 10, ask=lambda msgs: GOOD_ANSWER)
        _, names = lore.prompt_block(self.state, "I attack the ant")
        self.assertIn("Wolf pelt for Lisa", names)

    def test_kept_promise_leaves_prompt(self):
        play(self.state, 10, ask=lambda msgs: GOOD_ANSWER)
        lore.add_entry(self.state, "promise", "Wolf pelt for Lisa", "Halon gave her the pelt.", done=True)
        _, names = lore.prompt_block(self.state, "I attack the ant")
        self.assertNotIn("Wolf pelt for Lisa", names)

    def test_world_facts_win(self):
        self.state["player"]["location"] = "fox_clearing"
        lore.python_facts(self.state)
        lore.add_entry(self.state, "thing", "Lisa", "Lisa is actually a dragon.")   # the model makes things up
        lisa = next(e for e in lore.book(self.state)["entries"] if e["name"] == "Lisa")
        self.assertEqual(lisa["kind"], "person")                # world kind kept
        self.assertIn("spirit fox", lisa["facts"])              # world fact kept, apart from notes

    def test_my_note_always_in(self):
        lore.add_entry(self.state, "note", "Note 1", "Halon never eats mushrooms.")
        text, _ = lore.prompt_block(self.state, "I walk on")
        self.assertIn("never eats mushrooms", text)

    def test_number_only_note_is_refused(self):
        self.assertEqual(lore.add_entry(self.state, "note", "Note 1", "I have 5000 XP.")["notes"], "")

    def test_save_and_old_saves(self):
        play(self.state, 10, ask=lambda msgs: GOOD_ANSWER)
        again = json.loads(json.dumps(self.state))             # what the save file does
        self.assertEqual(lore.prompt_block(again, "Lisa"), lore.prompt_block(self.state, "Lisa"))
        old = game.new_game()                                   # a save from before the lorebook
        old.pop("lorebook", None)
        self.assertEqual(lore.prompt_block(old, "hello"), ("", []))

    # ---- found in a real 88-turn game on Eli (2026-12-19)

    def test_number_words_are_cut_too(self):
        for story in ("The wolf reduced the player to twenty\u2011two hit points.",
                      "They evolved a dense core, increasing Strength to fourteen.",
                      "The player absorbed it, gaining eight units of Bio\u2011Mass.",
                      "The slam dealt nine damage and added a +3 bonus."):
            self.assertEqual(lore.strip_numbers(story), "", story)
        keep = "The player healed to full hit points. Lisa accepted the pelt. They fought for two turns."
        self.assertEqual(lore.strip_numbers(keep), keep)           # no number next to a game word

    def test_model_cannot_invent_places(self):
        answer = json.dumps({"summary": "Halon rested.", "entries": [
            {"kind": "place", "name": "Bright Clearing", "keys": ["bright"], "text": "Warm grass."},
            {"kind": "place", "name": "Fox Clearing", "keys": ["fox"], "text": "Lisa rested here."}]})
        self.state["player"]["location"] = "fox_clearing"
        play(self.state, 10, ask=lambda msgs: answer)
        names = [e["name"] for e in lore.book(self.state)["entries"]]
        self.assertNotIn("Bright Clearing", names)
        self.assertIn("Fox Clearing", names)

    def test_only_one_event_card_per_summary(self):
        events = [{"kind": "event", "name": f"Fight {i}", "keys": [f"fight{i}"], "text": "A fight."} for i in range(5)]
        play(self.state, 10, ask=lambda msgs: json.dumps({"summary": "Fights.", "entries": events}))
        self.assertEqual(sum(e["kind"] == "event" for e in lore.book(self.state)["entries"]), lore.MAX_EVENT_CARDS)

    def test_too_common_keys_do_not_trigger(self):
        for i in range(6):                              # six cards all keyed "ant"
            lore.add_entry(self.state, "thing", f"Ant thing {i}", "x", keys=["ant"])
        lore.add_entry(self.state, "person", "Lisa", "shy", keys=["fox"])
        _, names = lore.prompt_block(self.state, "I attack the ant")
        self.assertFalse([n for n in names if n.startswith("Ant thing")])
        _, names = lore.prompt_block(self.state, "I talk to Lisa")
        self.assertIn("Lisa", names)

    def test_tidy_cleans_an_old_save(self):
        lb = lore.book(self.state)
        lb["summaries"].append({"turns": "1-3", "by": "the model",
                                "text": "Halon met Lisa. He now has twenty hit points."})
        lore.add_entry(self.state, "place", "Sun-kissed Clearing", "Warm.")
        lore.tidy(self.state)
        self.assertEqual(lb["summaries"][0]["text"], "Halon met Lisa.")
        self.assertNotIn("Sun-kissed Clearing", [e["name"] for e in lb["entries"]])
        before = json.dumps(lb, sort_keys=True)
        lore.tidy(self.state)                           # running it twice changes nothing
        self.assertEqual(json.dumps(lb, sort_keys=True), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
