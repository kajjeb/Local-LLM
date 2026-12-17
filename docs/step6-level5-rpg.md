# Level 5, step 1: a tiny AI role-playing game on my own PC

Goal of Level 5: an AI RPG (role-playing game) like Old Greg's Tavern, running on a local model on Eli, maybe playable from a phone later. The world is the web novel *Slime Evolution* (you play Halon, a slime who grows by absorbing what it defeats).

This first step builds the **engine**: a game that saves its state to a file, with a model as the game master that can only change that state through rule-checked tools. Everything runs offline in LM Studio, with nothing to install beyond Python.

Files:
- [scripts/rpg_game.py](../scripts/rpg_game.py): the game (about 300 lines of logic, standard library only).
- [scripts/rpg_worlds/slime_forest.json](../scripts/rpg_worlds/slime_forest.json): the starting scenario (places, creatures, evolutions, rules numbers).
- `scripts/rpg_saves/save.json`: your save game, made when you play. Not in git.

## The one big idea: code owns the game, the model tells the story

If you just ask a chat model "be my game master", it forgets your HP, hands out gold for free and lets you win every fight. So this game splits the jobs:

| Job | Who does it | Why |
| --- | --- | --- |
| HP, Bio-Mass, level, place, evolutions | Python, in `save.json` | A file doesn't forget and can't be talked round. |
| Dice | Python (`random`) | The model can't fudge a roll. |
| Rules: "is there a wolf here?", "can you afford it?" | Python, inside each tool | A refused action changes nothing. |
| Understanding what you typed, choosing tools, describing the scene, voicing Lisa | The model | That's what language models are good at. |

A **tool** is a small Python function the model may ask to run (the same idea as `roll_dice` in the mini harness). The model can't touch the save file directly; it can only "press buttons". This game has seven buttons:

| Tool | What it does | What it refuses |
| --- | --- | --- |
| `look` | describes the place, exits, creatures, people, your stats | nothing |
| `move` | goes to a neighbouring place | places that aren't an exit from here |
| `attack` | one round of combat: you roll d20 + attack against its defense, then it strikes back | creatures not here, or already defeated |
| `absorb` | eats a defeated creature: Bio-Mass and maybe a trait (XP comes when you defeat it) | creatures still alive or already eaten |
| `evolve` | spends Bio-Mass on an evolution (stats go up) | not enough Bio-Mass, unknown name, already owned (`evolve list` shows the menu) |
| `rest` | heals to full | unsafe places |
| `roll_dice` | dice for anything else, e.g. persuading Lisa | more than 10 dice |

**Memory**, in two parts:
- *Short-term:* the model sees your last 6 turns (what you typed and its story), not the tool chatter.
- *Long-term:* every tool writes one line to an event log in the save file ("turn 5: defeated Giant Ant"). The last 12 lines go into the model's instructions every turn, with your current stats. That's why it still knows what happened after you quit and come back.

The *system prompt* (the hidden instructions at the top of every request) is built fresh each turn by `system_prompt()` in the script. Read it: it's the game master's rulebook.

## The starting scenario

Five places, three creatures and one person, in our own words (no novel text is copied):

```
Spawn Pool (safe) -- Mossy Path (ants, they come back) -- Wolf Hollow (grey wolf)
                          |
                     Fox Clearing (safe, Lisa) -- Bear Ridge (brown bear: too strong at first)
```

You start as Halon: level 1, 12 HP, 0 Bio-Mass. Evolutions cost 5, 8 and 10 Bio-Mass. An ant gives 2, the wolf 6, the bear 20. If you die you lose half your Bio-Mass and wake up at the Spawn Pool. All these numbers are in the JSON file: change them and the game changes, no code needed.

## Part A: play without a model (10 minutes)

First, press the buttons yourself. This shows the rules work before a model is involved.

On Eli's Windows, in the repo folder (`py` on Windows; `python3` on Ubuntu):

```
git pull
py scripts\rpg_game.py --manual --new
```

Then type, one line at a time:

```
look
move wolf_hollow
move mossy_path
attack ant
absorb ant
evolve list
rest
move fox_clearing
rest
/log
/quit
```

What you should see:
- `move wolf_hollow` from the Spawn Pool: `error: can't go to 'wolf_hollow' from here`. The rule check works.
- `attack ant`: lines like `your_roll: d20=14 + attack 1 vs defense 8` and `you_hit_for: 5`. Keep attacking until `enemy: Giant Ant is defeated`. The ant may bite you back.
- `absorb ant`: `biomass_gained: 2` and `new_trait: Ant Grip`.
- `evolve list`: the three evolutions and their prices, and your Bio-Mass. You can't afford one yet.
- `rest` on the Mossy Path is refused; at the Fox Clearing it works.
- `/log`: your adventure as one line per event.
- `/quit` saves. Run the same command **without** `--new` and you carry on where you stopped. Open `scripts\rpg_saves\save.json` in Notepad to see the whole game state.

## Part B: the model as game master (20 minutes)

1. LM Studio > **Model Server** page > server on, and load **gpt-oss-20b** (Ctrl+L), as in the mini harness test. Check the ID at `http://127.0.0.1:1234/v1/models` if unsure.
2. Start a new game with the model:
   ```
   py scripts\rpg_game.py --model gpt-oss-20b --new
   ```
3. Type in your own words, for example:
   - `I wake up in the pool. Where am I?`
   - `I slide down the path and attack the first ant I see`
   - `I eat it`
   - `I go back and try to attack the wolf from the pool` (it should refuse: the wolf isn't there)
   - `I go to the clearing and wobble politely at the fox girl`
   - `What can I evolve into?`
4. Under each answer you'll see the tool calls, like `[step 2] tool attack({'target': 'ant'}) -> {"your_roll": ...}`, then the story, then a line like `[HP 11/12 | Bio-Mass 2 | Level 1 | Mossy Path]`.

That last line is printed by **Python from the save file**, not by the model. If the story and that line disagree, the line is right. In the test below, a fake model claimed "Bio-Mass 2" after the real `absorb` was refused; the save file kept 0. That's the whole point of this design: the model can tell a wrong story, but it can't change the game.

Add `--quiet` to hide the tool calls once you trust it.

### If something goes wrong

- "Can't reach ...": LM Studio's server is off.
- "LM Studio said 404": wrong `--model` ID.
- `(stopped after 8 tool calls ...)`: the model got stuck calling tools. Type the action again, more plainly.
- The model tells you numbers that don't match the `[HP ...]` line: expected now and then. Note it in Results; step 2 adds a checker.

## What was tested

In the cloud, on Python 3.14 with no model:
- Part A by script: wrong exits refused, combat and dice, absorbing once only, ants coming back after you leave and return, evolution refused without enough Bio-Mass, rest only in safe places, death against the bear (lost half the Bio-Mass, respawned), save and load.
- Part B against a fake server that answers like LM Studio: `look`, an illegal attack on a wolf that isn't there (refused), `move`, `attack`, a tool call with broken arguments (sent back to the model as an error), and the lying narration described above.

**Not yet tested on Eli with gpt-oss-20b.** Your Part B run is the first real test.

## Results on Eli

_(to fill in after the run: date, model, seconds per turn, did it call the right tools, did it ever invent numbers, how did Lisa sound)_

## Next steps for Level 5

1. **A checker for the story** (the PHOBOS "reviewer" idea): Python compares the numbers in the story with the save file and asks the model to rewrite, at most 3 tries.
2. **Story memory by summaries:** every 10 turns the model writes a short summary into a *lorebook* (a notebook of facts about the world and what happened), so long games don't overflow the context.
3. **A bigger world** from the novel notes: Lisa joining as an ally, Aeliana and the elves, the weaver spiders, levels 2-4.
4. **Play from the phone:** a small web page served by Eli on the home Wi-Fi only.

## About the novel

*Slime Evolution* is by NunuXD on Webnovel. This repo uses only names and our own short summaries for a private game; it doesn't copy the novel's text. Keep it that way: don't paste chapters into the world files.
