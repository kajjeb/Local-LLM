# Level 5, step 1: a tiny AI role-playing game on my own PC

Goal of Level 5: an AI RPG (role-playing game) like Old Greg's Tavern, running on a local model on Eli, maybe playable from a phone later. The world is the web novel *Slime Evolution*: you play Halon, a slime who grows by absorbing what it defeats. The rules are **d20, in the style of D&D 3rd edition (3.5)**.

This first step builds the **engine** and a **play window**:
- a game that keeps everything in a save file, so the game master can't forget your character (the Friends & Fables problem);
- a model as game master that can only change the game through rule-checked tools;
- a browser page with the chat on the left and your **character sheet** on the right, like an artifact next to a Claude chat.

Everything runs offline in LM Studio, with nothing to install beyond Python.

![The play window: chat left, character sheet right](img/rpg-web-sheet.png)

Files:
- [scripts/rpg_web.py](../scripts/rpg_web.py) + [rpg_web.html](../scripts/rpg_web.html): the play window (Python's built-in web server, on this PC only).
- [scripts/rpg_game.py](../scripts/rpg_game.py): the game itself: save file, tools, model loop. Also playable in a plain terminal.
- [scripts/rpg_rules.py](../scripts/rpg_rules.py): the d20 maths: ability modifiers, base attack bonus, AC, saves, the skill list, DCs.
- [scripts/rpg_worlds/slime_forest.json](../scripts/rpg_worlds/slime_forest.json): the starting scenario: Halon's stats, places, creatures, evolutions.
- `scripts/rpg_saves/save.json`: your save game, made when you play. Not in git.

## The one big idea: code owns the game, the model tells the story

If you just ask a chat model "be my game master", it forgets your HP, hands out gold for free and lets you win every fight. So this game splits the jobs:

| Job | Who does it | Why |
| --- | --- | --- |
| Your character sheet, HP, XP, Bio-Mass, place | Python, in `save.json` | A file doesn't forget and can't be talked round. |
| Dice | Python (`random`) | The model can't fudge a roll. |
| Rules: "is there a wolf here?", "is that a trained-only skill?" | Python, inside each tool | A refused action changes nothing. |
| Spending your skill points | **You**, on the sheet | Your character, your choices. |
| Understanding what you typed, choosing tools, describing the scene, voicing Lisa | The model | That's what language models are good at. |

A **tool** is a small Python function the model may ask to run (like `roll_dice` in the mini harness). The model can't touch the save file directly; it can only "press buttons":

| Tool | What it does | What it refuses |
| --- | --- | --- |
| `look` | describes the place, exits, creatures, people, your stats | nothing |
| `move` | goes to a neighbouring place | places that aren't an exit from here |
| `attack` | one round of melee: d20 + your attack bonus vs its AC, then it strikes back | creatures not here, or already defeated |
| `absorb` | eats a defeated creature: Bio-Mass and maybe a trait | creatures still alive or already eaten |
| `evolve` | spends Bio-Mass on an evolution | not enough Bio-Mass, unknown name, already owned (`evolve list` shows the menu) |
| `rest` | heals to full | unsafe places |
| `skill_check` | d20 + skill total vs a DC: Hide, Spot, Diplomacy, Bluff, Climb... | trained-only skills with 0 ranks, unknown skills |
| `saving_throw` | d20 + Fortitude, Reflex or Will vs a DC | unknown saves |
| `roll_dice` | plain dice for anything else, like random loot | more than 10 dice |

For checks and saves the model picks a **difficulty word** from the SRD table (very easy 0, easy 5, average 10, tough 15, challenging 20, formidable 25, heroic 30, nearly impossible 40), never a number. So it can't quietly set DC 2 to let you win.

**Memory**, in two parts:
- *Short-term:* the model sees your last 6 turns (what you typed and its story), not the tool chatter.
- *Long-term:* every tool writes one line to an event log in the save file ("turn 5: defeated Giant Ant (+100 XP)"). The last 12 lines go into the model's instructions every turn, with your whole character summary. That's why it still knows everything after you quit and come back.

The *system prompt* (the hidden instructions at the top of every request) is built fresh each turn by `system_prompt()` in `rpg_game.py`. Read it: it's the game master's rulebook.

## The d20 rules (3.5 SRD style)

The mechanics come from the D&D 3.5 **System Reference Document (SRD)**, which is free to reuse under the Open Game License. Only the mechanics are used, written in our own code; no book text.

**Halon at level 1:**

| | |
| --- | --- |
| Race / class | Slime (Mythical) / Devourer (Mythical): our own class. d8 hit die, medium base attack (3/4 per level, like a rogue), good Fortitude save, 2 + Int skill points per level |
| Abilities | STR 12, DEX 12, CON 14, INT 14, WIS 12, CHA 8 (Halon has a human mind, hence INT 14) |
| HP | 10 (8 on the hit die + 2 Con) |
| AC | 12 (10 + Dex 1 + natural armor 1) |
| Melee | slam +1, damage 1d6+1 |
| Saves | Fortitude +4, Reflex +1, Will +1 |
| Skill points | 16 to spend: (2 + Int 2) × 4 at level 1 |
| Class skills | Balance, Climb, Escape Artist, Hide, Knowledge (nature), Listen, Move Silently, Search, Sense Motive, Spot, Survival, Swim |

**As in 3.5:** ability modifier = (score − 10) / 2 rounded down. Class skills max level + 3 ranks; cross-class skills cost 1 point per half rank. Trained-only skills can't be tried without ranks. XP for level 2/3/4 is 1,000/3,000/6,000. Each new level adds a hit die roll + Con to HP and new skill points. A natural 1 always misses and a natural 20 always hits.

**Simplified for now** (marked `SIMPLE` in the code): a natural 20 does double damage with no confirmation roll. No feats yet, and no ability increase at level 4. Resting in a safe place heals fully. At 0 HP you dissolve and respawn at the pool, losing half your Bio-Mass: it's a VR game, so no dying at −1 to −10.

**Slime extras:** absorbing a defeated creature gives Bio-Mass and its **trait** (Giant Ant: Ant Grip, Climb +2; Grey Wolf: Keen Nose, Survival and Spot +2; Brown Bear: Thick Hide, natural armor +1). Bio-Mass buys **evolutions**, which work like feats you buy:

| Evolution | Bio-Mass | Effect |
| --- | --- | --- |
| Efficient Digestion | 5 | +2 Bio-Mass per absorb |
| Hardened Membrane | 8 | natural armor +2, max HP +4 |
| Pigment Mimicry | 8 | Hide +4 |
| Acid Spit | 10 | slam damage +2 |
| Dense Core | 12 | Strength +2 |

## The starting scenario

Five places, three creatures and one person, in our own words (no novel text is copied):

```
Spawn Pool (safe) -- Mossy Path (giant ants, they come back) -- Wolf Hollow (grey wolf)
                          |
                     Fox Clearing (safe, Lisa) -- Bear Ridge (brown bear: too strong at first)
```

| Creature | HP | AC | Attack | XP | Bio-Mass |
| --- | --- | --- | --- | --- | --- |
| Giant Ant | 5 | 12 | +1, 1d4 | 100 | 2 |
| Grey Wolf | 13 | 14 | +3, 1d6+1 | 300 | 6 |
| Brown Bear | 30 | 15 | +6, 1d8+4 | 1,200 | 20 |

All the numbers are in the JSON file: change them and the game changes, no code needed.

## Part A: press the buttons yourself, no model (10 minutes)

This shows the rules work before a model is involved. On Eli's Windows, in the repo folder (`py` on Windows; `python3` on Ubuntu):

```
git pull
py scripts\rpg_game.py --manual --new
```

Then type, one line at a time:

```
/sheet
/train hide
/train spot
move wolf_hollow
move mossy_path
skill_check hide average
attack ant
absorb ant
evolve list
saving_throw fortitude tough
rest
move fox_clearing
rest
/sheet
/quit
```

What you should see:
- `/sheet`: your full character sheet, with every skill and its total. `*` marks class skills. Trained-only skills you have no ranks in are hidden.
- `/train hide`: `'trained': 'Hide', 'ranks': 1, 'total': 2`. Try it five times: the fifth is refused, because 4 ranks is the maximum at level 1.
- `move wolf_hollow` from the Spawn Pool: `error: can't go to 'wolf_hollow' from here`.
- `skill_check hide average`: `roll: d20=14 + 2 = 16 vs DC 10`, `success: True` (your numbers will differ).
- `attack ant`: `your_attack: d20=12 +1 = 13 vs AC 12`, then the ant's attack. Keep attacking until `Giant Ant is defeated`, `xp_gained: 100`.
- `absorb ant`: `biomass_gained: 2`, `new_trait: Ant Grip (Climb +2)`. Your Climb total on `/sheet` goes up by 2.
- `rest` is refused on the Mossy Path and works at the Fox Clearing.
- `/quit` saves. Run the same command **without** `--new` and you carry on where you stopped.

## Part B: the play window, with the model as game master (20 minutes)

1. LM Studio > **Model Server** page > server on, and load **gpt-oss-20b** (Ctrl+L), as in the mini harness test. Check the ID at `http://127.0.0.1:1234/v1/models` if unsure.
2. Start the game window:
   ```
   py scripts\rpg_web.py --model gpt-oss-20b --new
   ```
   It prints `Game running. Open http://127.0.0.1:8000`. Open that in a browser on Eli.
3. **Build your character first:** right side > **Skills** tab. You have 16 points: press `+` next to a skill to buy a rank. ★ marks class skills. The total updates at once. For example: Hide 4, Spot 4, Listen 4, Climb 2, Move Silently 2.
4. Play in the chat box, in your own words:
   - `I wake up in the pool. Where am I?`
   - `I slide down the path, hide in the moss and ambush the first ant` (watch for a Hide check, then an attack)
   - `I eat it`
   - `I try to attack the wolf from here` (it should refuse: the wolf isn't on this path)
   - `I go to the clearing and try to make friends with the fox girl` (a Diplomacy check: with CHA 8 it's hard!)
   - `What can I evolve into?`
5. Under each story you'll see:
   - the true stats line, like `[HP 10/10 | AC 12 | Bio-Mass 2 | Level 1 | XP 100/1000 | Mossy Path]`;
   - a fold-out "N game steps" with every tool call and dice roll.

   The sheet on the right updates after every turn. Its tabs are **Character** (abilities, combat, saves), **Skills**, **Traits & Evolutions**, **Map** and **Log**.
6. Stop with Ctrl+C in the terminal. It saves. Start again without `--new` to continue, chat included.

![Skills tab with the + buttons](img/rpg-web-skills.png)

The stats line and the sheet come from **Python and the save file**, not from the model. If the story and the sheet disagree, the sheet is right. In the cloud test, a fake model wrote "Bio-Mass 2" after a refused `absorb`; the save kept 0. That's the point of this design: the model can tell a wrong story, but it can't change your character.

The terminal version still works too: `py scripts\rpg_game.py --model gpt-oss-20b`, with `/sheet` and `/train <skill>`.

### Write down for Results
- Seconds per turn.
- How many turns picked the right tools (e.g. a Hide check when you sneak).
- How many stories had a number that disagreed with the sheet.
- How did Lisa sound?

These three numbers decide the game master mode for step 2. Mode 2, the current one, is the model with tools. Mode 3 is a stricter split: the model turns what you typed into one action, and the code runs it.

### If something goes wrong
- The page says "(game master unreachable)": LM Studio's server is off, or the `--model` ID is wrong.
- `Address already in use`: another copy is running; close it or add `--port 8001`.
- `(stopped after 8 tool calls ...)`: the model got stuck calling tools. Type the action again, more plainly.
- An old save from before the d20 rules starts a new game by itself.

## What was tested

In the cloud, on Python 3.14 with no model:
- Part A by script: the sheet, buying ranks up to the max (cross-class half ranks), trained-only refusals, skill checks and a Fortitude save, wrong exits refused, combat with natural 1/20, absorbing once only with the trait added to Climb, ants coming back, evolutions changing AC, HP, STR and Hide, levelling up to 2 at 1,000 XP (+d8+2 HP, new skill points), death and respawn, save and load.
- Part B against a fake server that answers like LM Studio, in headless Chromium at desktop and phone size. Tested: look, move, a Hide check, attack, absorb, the sheet updating, `+` buttons, an illegal attack refused, broken tool arguments returned as an error, and the lying narration described above.

**Tested on Eli** 2026-12-17 with gpt-oss-20b: see Results below.

## Results on Eli

Run on 2026-12-17, Eli (Windows), LM Studio, model **gpt-oss-20b**, play window (`rpg_web.py`):

| Measure | Result |
| --- | --- |
| Seconds per turn | 1.3 to 3 s |
| Right tools | all of them, in 20+ turns |
| Stories with a wrong number | none |
| Lisa | detached and shy, just right for the start of the story |

So mode 2 (the model is game master and uses tools, Python owns the rules) works: fast, and the tools were always right. No need for the stricter mode 3. The story checker (next step 1) is now a safety net, not a fix.

## Step 2: the story checker

Step 1 showed gpt-oss-20b gets the numbers right. Still, a model can slip, and a game master that says "you have 12 HP" when you have 9 breaks trust. So now **Python reads every story before you see it**. This is the PHOBOS "reviewer" idea.

How it works ([scripts/rpg_checker.py](../scripts/rpg_checker.py), about 60 lines of logic):
1. It finds numbers next to game words: `HP`, `hit points`, `Bio-Mass`, `XP`, `level`, `AC`, `damage`, `rolled`. It uses *regular expressions* (patterns that match text, like `12 HP` or `HP: 12`).
2. Each number must be either:
   - **the truth in the save file now**, such as your HP, Bio-Mass, level or AC (in `9/10 HP`, the 9 is checked against your HP now and the 10 against your max HP); or
   - **a number of the same kind that a tool produced this turn**, such as `you deal 3 damage` when the attack did 3, `rolled a 17` when the d20 showed 17, or `gain 2 Bio-Mass` after an absorb.
3. If a number is wrong, Python sends the model a note: *"[game checker] Your story has numbers that don't match the game: "9 damage": 9 is wrong for damage (game says 3) ... Rewrite the story."*
4. The model gets **at most 3 rewrites**. If it's still wrong, you get the story with a warning: *"(Checker: some numbers above are still wrong after 3 rewrites. The line below is the truth.)"*

Limits, on purpose: it only reads digits ("two Bio-Mass" in words isn't checked), and only the game words above. Each word only accepts its own kind of number, so the 12 in "vs AC 12" can't excuse a false "HP 12".

### Try it (10 minutes)

1. Run the checker's own tests. They need no model and no LM Studio:
   ```
   py scripts\test_rpg_checker.py
   ```
   You should see 11 lines ending in `ok`, then `Ran 11 tests` and `OK`. Each test is a made-up story, for example the step 1 lie "You swallow the ant. HP 12/12, Bio-Mass 2." after a refused absorb, and the test checks that the checker catches it. Open the file: each test is two or three lines.
2. Play as before. The checker is on by default, in both the play window and the terminal:
   ```
   py scripts\rpg_web.py --model gpt-oss-20b
   ```
   Open "N game steps" under a story. The last line is now `checker: numbers OK`, or `checker: "..." is wrong ...` followed by `numbers OK after 1 rewrite(s)`.
3. Optional: compare with `--no-check` to switch it off.

Write down for Results: how often the checker sent a rewrite, whether a rewrite fixed it, and whether it ever complained about a number that was actually fine (a *false alarm*). Every rewrite costs one more model call, about 1-3 s.

**Tested** in the cloud: the 11 unit tests pass. With a fake model that lies once, the checker caught "9 damage", "Bio-Mass 5" and "HP 12/12", and the rewrite passed: `numbers OK after 1 rewrite(s)`. With a fake model that always lies, it stopped after 3 rewrites and showed the warning. Both worked in the terminal and the play window. Not yet run on Eli with gpt-oss-20b.

## Results of step 2 on Eli

_(how often the checker sent a rewrite, whether the rewrite fixed it, any false alarms, extra seconds)_

## Next steps for Level 5

1. ✅ **A checker for the story**: done as step 2, above.
2. **Story memory by summaries:** every 10 turns the model writes a short summary into a *lorebook* (a notebook of facts about the world and what happened), so long games don't overflow the context.
3. **More 3.5:** feats, ability increase every 4th level, crit confirmation, an inventory.
4. **A bigger world** from the novel notes: Lisa joining as an ally, Aeliana and the elves, the weaver spiders.
5. **Play from the phone:** the page already fits a phone screen, with Chat and Sheet buttons at the top. It only needs Eli to let the phone connect over home Wi-Fi, and that's a separate step with a safety check.

## About the novel and the rules

*Slime Evolution* is by NunuXD on Webnovel. This repo uses only names and our own short summaries for a private game; it doesn't copy the novel's text. Keep it that way: don't paste chapters into the world files. The d20 mechanics follow the D&D 3.5 SRD (Open Game License 1.0a); no rulebook text is copied.
