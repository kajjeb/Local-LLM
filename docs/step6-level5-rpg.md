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
- [scripts/rpg_lorebook.py](../scripts/rpg_lorebook.py): the lorebook, long-term story memory (step 3).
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

**As in 3.5:** ability modifier = (score − 10) / 2 rounded down. Class skills max level + 3 ranks; cross-class skills cost 1 point per half rank. Trained-only skills can't be tried without ranks. XP for level 2/3/4 is 1,000/3,000/6,000. Each new level adds a hit die roll + Con to HP and new skill points. A natural 1 always misses and a natural 20 always hits (and threatens a critical hit, see Step 6).

**Simplified for now** (marked `SIMPLE` in the code): Feats are in, see Step 9. Resting in a safe place heals fully. At 0 HP you dissolve and respawn at the pool, losing half your Bio-Mass: it's a VR game, so no dying at −1 to −10.

**Slime extras:** absorbing a defeated creature gives Bio-Mass and its **trait** (Giant Ant: Ant Grip, Climb +2; Grey Wolf: Keen Nose, Survival and Spot +2; Brown Bear: Thick Hide, natural armor +1). Bio-Mass buys **evolutions**, which work like feats you buy:

| Evolution | Bio-Mass | Effect |
| --- | --- | --- |
| Efficient Digestion | 5 | +2 Bio-Mass per absorb |
| Hardened Membrane | 8 | natural armor +2, max HP +4 |
| Pigment Mimicry | 8 | Hide +4 |
| Acid Spit | 10 | slam damage +1 every other rank or so |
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
- `LM Studio said 400 ... does not match the expected peg-native format` (seen 2026-12-19 on Eli, once): gpt-oss wrote a garbled tool call and LM Studio couldn't read it. Not your fault and not a bad setup. The game now retries up to 3 times by itself (you'll see "trying again" in the terminal); if all 3 fail, send the same action again. The game keeps running either way, and `py scripts\test_rpg_retry.py` tests this with a fake server.
- `Address already in use`: another copy is running; close it or add `--port 8001`.
- `(That was too many actions for one turn ...)`: you asked for a lot at once ("attack ants until I level") or the model got stuck calling tools. The limit is on purpose, so a confused model can't loop forever. Whatever it did before stopping DID happen, and the dice report under the message lists it. Ask for one thing at a time.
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

Limits, on purpose: it only reads the game words above. Each word only accepts its own kind of number, so the 12 in "vs AC 12" can't excuse a false "HP 12".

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

## Step 3: lorebook memory (so long games don't forget)

The model only sees the **last 6 turns** of chat. After that, Lisa, your promises and the places you've been fall out of its memory. That's the Friends & Fables "Franz forgets" problem. Step 3 adds a **lorebook**: a notebook of the story, kept in the save file, that the game master reads from.

![The Lorebook tab: story so far, your notes, the cards](img/rpg-web-lorebook.png)
*(Picture made with a fake test model in the cloud, so the stories are dull on purpose. The Lorebook tab is the real one.)*

How it works ([scripts/rpg_lorebook.py](../scripts/rpg_lorebook.py)):
1. **Journal.** Each turn, what you typed and the story go into a *journal* in `save.json`.
2. **Summary every 10 turns.** After turn 10, 20, 30... the game asks the model one extra question (no tools): *"Summarize these turns as JSON"*. *JSON* is a strict text format for data, like `{"name": "Lisa", "kind": "person"}`, that Python can read. The answer becomes
   - a **summary**: 3-5 sentences of "the story so far", and
   - **cards**: one per person, place, promise, event or special thing, each with a few **keys** (trigger words like `lisa`, `fox`, `pelt`).

   If the model answers with something that isn't JSON, or LM Studio is off, **Python writes a plainer summary** from the game's own event log ("moved to Mossy Path; defeated Giant Ant"). The game never stops for it.
3. **Only what matters goes into the prompt.** Each turn the game picks at most 8 cards, the way SillyTavern's *World Info* does:
   - open **promises** and **your own notes**: always;
   - any card whose key is in what you just typed, in the name of the place you're in, the people or creatures there, or the last story.

   Plus the last 3 summaries. So "I go back to Lisa" brings Lisa's card in; "I attack the ant" doesn't. The prompt stays small and fast.
4. **Python is still the boss.**
   - The lorebook holds **no game numbers**: any sentence with HP, Bio-Mass, XP, level, AC, damage or a roll next to a number is cut before saving. Numbers live only in the save's character sheet.
   - Places and people from the world file get a **fact** written by Python. The model's text goes next to it as notes and can't replace it. (Ask the model "Lisa is a dragon" and the card still says *spirit fox*.)
   - The prompt says: *if the lorebook disagrees with CURRENT STATE or RECENT EVENTS, those win*.
5. **Your own notes.** Like a player's notebook at the table: type `/remember Lisa owes me a favour` in the terminal, or use **Add a note** in the Lorebook tab. Notes are in every prompt. (Notes with game numbers are refused: "I have 5000 XP" won't stick.)

New commands and switches:

| What | Does |
|---|---|
| Lorebook tab (play window) | story so far, your notes, every card with its keys |
| `/lore` (terminal) | the same, as text |
| `/remember <text>` | add your own note |
| `--lore-every 3` | summarize every 3 turns instead of 10 (to test quickly) |
| `--no-lore` | no lorebook at all (to compare) |
| `py scripts\rpg_lorebook.py "I go back to Lisa"` | shows which cards the model would get for that sentence, from your save, no model needed |

In the "N game steps" under each story you now see `[lorebook] 1 summaries + cards: Wolf pelt for Lisa, Fox Clearing` (what went into the prompt) and, on summary turns, `[lorebook: summarized turns 1-10 (by the model), 6 entries, 4.1 s]`.

### Try it on Eli (20 minutes)

1. Get the new files: `git pull` in the Local-LLM folder.
2. Run the lorebook's own tests. No model, no LM Studio:
   ```
   py scripts\test_rpg_lorebook.py
   ```
   You should see 16 lines ending in `ok`, then `Ran 16 tests` and `OK`. A "fake model" (a tiny function that always gives the same JSON) stands in for gpt-oss-20b. The tests check, for example, that the summary comes at turn 10 and not before, that "14 HP" is cut out, that a broken answer falls back to Python, and that "I go back to see Lisa" picks Lisa's card but not the glowing-moss card. The checker tests still pass too: `py scripts\test_rpg_checker.py`.
3. Start LM Studio's server with gpt-oss-20b loaded (as in Part B), then a **new game** with a summary every 3 turns, so you don't have to play 10 turns to see one:
   ```
   py scripts\rpg_web.py --model gpt-oss-20b --new --lore-every 3
   ```
   Open http://127.0.0.1:8000.
4. **Make a promise early.** Walk to the Fox Clearing (Spawn Pool, Mossy Path, Fox Clearing) and say something like *"I promise Lisa I'll bring her the pelt of the grey wolf."*
5. After turn 3, 6, 9... open the **Lorebook** tab. You should see a summary and cards: the promise, Lisa, the places. Open "N game steps" under that turn for the `lorebook: summarized` line and how many seconds the summary took.
6. **The real test:** play at least 8 more turns somewhere else (fight ants, rest, look around), so the promise is out of the last 6 turns. Then ask: *"What did I promise Lisa?"* or walk back to the Fox Clearing. The game master should remember the pelt. The steps show `cards: Wolf pelt for Lisa, ...`.
7. **Restart test:** stop with Ctrl+C, start again **without** `--new`, and ask again. The lorebook is in the save, so it should still know.
8. Optional: try a note in the Lorebook tab ("Halon never eats mushrooms"), then offer Halon a mushroom. And compare with `--no-lore` (step 6 again): it should forget.

Write down for Results: did it remember the promise in step 6 and 7? Was the summary true to what happened (anything made up)? Did the model's JSON work, or did it say `by Python`? Seconds per summary. Seconds per normal turn (should stay about the same: 1-3 s).

For normal play, leave out `--lore-every` (10 turns).

**Tidy-up after the first real game on Eli (2026-12-19).** An 88-turn lorebook showed the model making a card for every small event ("Ant Attack", "Defeated Giant Ant"), inventing places ("Bright Clearing" next to the real Fox Clearing), and writing numbers in words ("twenty-two hit points", "Strength to fourteen") that the digit filter missed. Now: numbers in words are cut too; places only come from the world file; at most 1 event card per summary (the summary already tells the fights); a key shared by more than 4 cards ("ant", "attack") no longer triggers a card; and an old save is tidied automatically on the next turn (running it twice changes nothing).

**Tested** in the cloud: 11 unit tests pass. With a fake LM Studio server: the summary at turn 3 (and 2 in the play window), the promise card in the prompt on the next turns, the "99 HP" sentence cut from the summary, the lorebook still there after a restart, `/lore` and `/remember` in the terminal, the Lorebook tab and Add a note in the play window, and the Python summary in `--manual` mode. Not yet run on Eli with gpt-oss-20b.

## Results of step 3 on Eli

Run on Eli 2026-12-19 with gpt-oss-20b, `--lore-every 3`, a long game (82+ turns, 26 summaries, 29 cards):

| Question | Result |
|---|---|
| Remembered the promise to Lisa after 8+ other turns (step 6) | yes |
| Remembered it after a restart (step 7) | yes |
| Summaries true to what happened | yes, nothing made up |
| Model's JSON worked | yes (summaries say "by the model") |
| Seconds per summary | about 5.5 s (one extra model call every 3 turns here; every 10 turns in normal play) |
| Seconds per normal turn | about 2 s (1.0 s + 0.9 s model calls), same as before the lorebook |

Seen while testing: the model sometimes makes a card for each small event ("Ant Attack", "Defeated Giant Ant", "Absorbed Giant Ant Essence"), so the cards get repetitive. Harmless for now (at most 8 go into a prompt), but tidying event cards is a possible next step.

## The dice report under every story

The model's writing style drifts: some turns it mentions the numbers, some turns it writes pure prose ("it swipes back, chipping off part of your health") and you can't tell what really happened. So Python now adds **its own short report** under the story, the same way every turn. It is built from what the tools actually did, so it is always true:

```
Your slam thuds into the ant's shell. It reels, then lunges back at you.

⚔ Attack ant
  You:   d20=17 +1 = 18 vs AC 12 -> HIT for 4 damage
  Enemy HP left: 3
  Enemy: d20=10 +1 = 11 vs your AC 12 -> MISS
```

A kill shows `Result: Giant Ant is defeated; you can absorb it. +100 XP` (and LEVEL UP when it happens). Absorb, skill checks, saving throws and plain dice rolls get a line too. If the model never called the tool, there's no report, which tells you the story was made up.

The report is only for your eyes: it is cut out before the model or the lorebook reads old turns, so the model can't copy the format or be confused by it. The model still writes the story, so it can still describe a hit when the dice say MISS. The report is the truth; the story is flavour. (Step 4 below closes that gap.)

Test: `py scripts\test_rpg_report.py` (6 tests, no model). Then play a few fights and compare the story with the report.

## Step 4: hit or miss, and looser numbers

Two small upgrades to the story checker ([scripts/rpg_checker.py](../scripts/rpg_checker.py)). Still plain Python patterns, no model.

1. **Hit or miss must match the dice.** Each attack gives two dice results: yours (`you_hit_for` or `you_missed`) and the enemy's strike back (`enemy_hit_you_for` or `enemy_missed`). Python reads the story sentence by sentence. If the dice say you MISSED and the story says "you slam the ant", it sends the same rewrite note as for a wrong number: *"the story says your attack hit, but the dice say you MISSED"*. It works the other way round too, and for the enemy ("the ant misses you" when the dice say it hit). It only complains about a clear contradiction: a story that says nothing about it, or mentions both, is left alone. On a turn where the enemy dies there is no strike back, so nothing is checked on that side.
2. **Looser number wording.** Before it saw "12 HP" or "HP: 12". Now it also sees **number words** ("twelve HP", "twenty-two hit points"; "one" is skipped because it is mostly just the word "one") and phrases like **"XP climbs by 100 to a total of 500"** or **"HP now stands at 7"**. Each number is checked like before.

Tests, no model needed:

```
py scripts\test_rpg_checker.py
```

You should see 19 lines ending in `ok`, then `Ran 19 tests` and `OK`. The new tests have names like `test_you_missed_but_story_says_hit` and `test_loose_xp_wording`.

**Short test on Eli** (about 5 minutes): start the game as usual, go to the Mossy Path and attack the ant 5 or 6 times, one action per message. Open "N game steps" under each story. For each fight, compare the story with the `⚔` report line (HIT or MISS). Write down: how many times the checker said `the story says ... but the dice say ...`, whether the rewrite fixed it, and any *false alarm* (it complained although the story was right, send me the story text). Do the same once with a story that has a total, for example rest after a fight and watch the checker lines.

**Tested** in the cloud: the unit tests only. First Eli run (2026-12-19) found a false alarm: "a d20 roll" was read as a roll of 20, so the checker made the model rewrite 4 times. Fixed: the 20 of `d20` and of "20-sided" is no longer a number claim (a real "you rolled a 20" is still caught). A second false alarm (2026-12-19): "HP at sixteen" was read as "six" (a prefix of the word). Fixed: a number word must be a whole word.

### Results (Karl, on Eli)

_(rewrites for hit/miss, did they fix it, false alarms)_

## Next steps for Level 5

1. ✅ **A checker for the story**: done as step 2, above.
2. ✅ **Story memory by summaries:** the lorebook, step 3 above.
3. **More 3.5**, one small step at a time (crit confirmation step 6, ability points step 7, inventory step 8, feats step 9): more feats, then equipment-like things for later forms.
4. **A bigger world** from the novel notes: Lisa joining as an ally, Aeliana and the elves, the weaver spiders. Notes on chapters 1-405 are in [novel-notes/](novel-notes/README.md); start with [world-guide.md](novel-notes/world-guide.md).
5. **Play from the phone:** the page already fits a phone screen, with Chat and Sheet buttons at the top. It only needs Eli to let the phone connect over home Wi-Fi, and that's a separate step with a safety check.

## Step 5: evolution ranks (stacking)

You can now take the **same evolution more than once**, (rank 3 was the limit here, see Step 10: no limit now). Each rank adds the whole effect again, so it stacks: Hardened Membrane rank 3 is AC +6 and max HP +12. The price grows with the rank: **rank 1 costs the base price, rank 2 twice, rank 3 three times** (Efficient Digestion: 5, 10, 15 Bio-Mass; Dense Core: 12, 24, 36). Old saves still work: an evolution you already have counts as rank 1.

Where: `t_evolve` in [scripts/rpg_game.py](../scripts/rpg_game.py) (a rank is one entry in your `evolutions` list, so no new save format). `evolve list` now shows the price of your *next* rank, the sheet shows `✓ rank 2`, and the model's tool result carries the rank.

Tests, no model: `py scripts\test_rpg_evolve.py` (7 tests: cost per rank, stacking, max rank, too poor, the list prices, old saves).

**Short test on Eli** (about 5 minutes): `py scripts\rpg_game.py --manual`, then fight and `absorb` ants until you have about 20 Bio-Mass. Type `evolve list`, then `evolve efficient_digestion` twice. You should see the second one cost 10, the list price for rank 3 show 15, and the Evolutions line say `efficient_digestion x2`. Then absorb another ant: it should give 4 more Bio-Mass than before the evolutions (2 per rank).

### Results (Karl, on Eli)

_(did the prices and stacking match, anything odd on the sheet)_

## Fix: clearer evolve result

On Eli the model told you rank 3 gave "two extra units instead of one". It only had the text "gives 2 more Bio-Mass" and guessed. The evolve result now carries what the story needs: `rank` ("3 of 3"), `paid_bio_mass`, `each_rank_adds`, **`all_ranks_together`** (the total, for example `absorb_bonus: 6`) and `next_rank_costs`. The checker accepts those numbers when the story states them. Test: `py scripts\\test_rpg_evolve.py` and `py scripts\\test_rpg_checker.py`. On Eli: evolve something twice and see whether the story names the total.

## Step 6: critical hit confirmation

As in 3.5, a natural 20 is only a **threat**. Python rolls a second d20 with the same attack bonus: if it beats the target's AC (a natural 1 fails, a 20 succeeds), the hit is a **critical hit** and does double damage. If not, it is a normal hit. The same rule applies to the enemies' natural 20s against you, so a fight can now turn on a lucky confirmation.

Where: `confirm_crit` and `t_attack` in [scripts/rpg_game.py](../scripts/rpg_game.py). The dice report gets one more line, for example `Crit:  confirm d20=15 +3 = 18 vs AC 12: CRITICAL`. The story checker accepts the confirm roll as a real roll of this turn.

Tests, no model (the dice are faked so each roll is known): `py scripts\test_rpg_crit.py`, 6 tests: confirmed crit doubles damage, unconfirmed stays normal, no confirm roll without a 20, the report line, the checker, the enemy's crit.

**Short test on Eli:** natural 20s are rare (1 in 20), so use a fixed seed to find one fast. In the terminal: `py scripts\rpg_game.py --manual --seed 5` then `attack ant` a few times on the Mossy Path and look for a `Crit:` line. Or just play normally and watch the ⚔ lines. Write down what you see: did a `Crit:` line appear, was the damage doubled when it said CRITICAL.

### Results (Karl, on Eli)

_(did you see a confirmed and an unconfirmed crit, anything odd)_

## Step 7: ability points every 4th level

As in 3.5, at levels **4, 8 and 12** you get **one ability point**: +1 to STR, DEX, CON, INT, WIS or CHA, **your choice** (like skill points, the player spends it, never the model). On the sheet, small **+** buttons appear under the abilities while you have a point; in the terminal type `/raise STR` (or DEX, CON...). Raising Constitution so that its modifier goes up gives +1 max HP for every level you already have, as in 3.5. Old saves work (no points until the next level 4).

Where: `raise_ability` in [scripts/rpg_rules.py](../scripts/rpg_rules.py), `level_up` in rpg_game.py, `/api/raise` in rpg_web.py. The level-up line in the dice report says `+1 ability point to spend`.

Tests, no model: `py scripts\\test_rpg_ability.py` (8 tests). I also clicked the CON button in the real page in the cloud: the score went from 14 to 15 and the message showed.

**Short test on Eli:** you need 6,000 XP for level 4, so use the terminal with `py scripts\\rpg_game.py --manual --new`; type `/sheet`, then fight ants until level 4 (or ask me for a `--xp` cheat for testing). You should see `Ability points to spend: 1`. Type `/raise CON`, then `/sheet` again.

### Results (Karl, on Eli)

_(did the point appear at level 4, did the + buttons work in the play window)_

## Step 8: inventory and loot

Things now exist in the world as real objects, kept by Python, so the model can't invent a pelt out of thin air.

- **Items** are listed in the world file (`items`): Ant Mandible, Wolf Pelt, Bear Claw, Healing Moss, each with a weight in pounds. Defeated enemies **drop loot on the ground** where they fell (a defeated ant: a mandible). Healing Moss lies in the Spawn Pool and the Fox Clearing.
- **Four new tools:** `pickup`, `drop`, `use_item` (Healing Moss heals 1d6+1, a trophy can't be used) and `inventory`. `look` also lists the items lying here. In `--manual` mode: `pickup moss`, `/inv`.
- **Carrying (3.5):** your Strength sets how much you can carry. Strength 12: light load up to 43 lb, medium up to 86, heavy up to 130, and you can't pick up more than that. A medium load gives -3 and a heavy load -6 on Strength and Dexterity skills.
- The play window has a new **Inventory** tab: what you carry, the weight, the load, and what lies here. The dice report shows pickups, loot and healing.
- Old saves work: they get the new world file's items the first time they load.

Equipment (weapons, armor) is not in yet: a slime wears nothing for now. That comes with feats.

Tests, no model: `py scripts\\test_rpg_inventory.py` (13 tests: loot drops, pickup, too heavy, healing stops at max HP, load penalty, old saves, the checker accepts the healed number). I also opened the real play window in the cloud and the Inventory tab showed the mandible.

**Short test on Eli:** play normally and kill an ant, then say `pick up the mandible`. Open the Inventory tab. Go to the Fox Clearing, `pick up the moss`, get hurt, then `use the healing moss`. Then try `I pick up a wolf pelt` somewhere with no pelt: the game master must say there is none. Write down any item the model gave you without a tool.

### Results (Karl, on Eli)

_(did loot drop, did pickup and use work, did the model invent items)_

## Step 9: feats (retired again in Step 13, code kept)

As in 3.5, you get **one feat at level 1 and one more at every 3rd level** (3, 6, 9...). **You choose** them, never the model: on the sheet's Character tab a **Feats** list with **Take** buttons appears while you have a slot; in the terminal type `/feats` to list and `/feat toughness` to take (a short start of the name works: `/feat iron`).

The first list is small on purpose, and only feats that this game can use. A slime has no gear, and the game has no initiative or opportunity attacks, so those feats are out for now.

| Feat | Effect |
|---|---|
| Toughness | +3 max HP (can be taken again, adds up) |
| Great Fortitude / Lightning Reflexes / Iron Will | +2 on Fortitude / Reflex / Will saves |
| Weapon Focus (slam) | +1 on attack rolls (also on crit confirmation) |
| Dodge | +1 AC. Needs Dex 13, so Halon (Dex 12) can't take it until a Dex point from level 4 |
| Alertness | +2 Listen and Spot |
| Skill Focus | +3 on one skill you name (`/feat skill focus hide`, or the drop-down on the sheet); one per skill |

Simplified from the books (`SIMPLE`): no base-attack-bonus prerequisites, Dodge's +1 works against everything, not one chosen opponent. Old saves get the slots they are owed (level 1 plus every 3rd level reached) the first time they load. The level-up line in the dice report says `+1 feat to choose`.

Where: `FEATS`, `take_feat`, `feat_choices` in [scripts/rpg_rules.py](../scripts/rpg_rules.py) (the AC, attack and save maths look at your feats, so nothing is counted twice), `level_up` in rpg_game.py, `/api/feat` in rpg_web.py.

Tests, no model: `py scripts\\test_rpg_feats.py` (13 tests). I also clicked Skill Focus in the real page in the cloud.

**Short test on Eli (5 minutes, no model):**
1. `py scripts\\rpg_game.py --manual --new`
2. `/feats`: Dodge shows `[needs DEX 13 (you have 12)]`. Type `/feat dodge`: you get an error and keep your slot.
3. `/feat toughness`, then `/sheet`: HP is 13/13 and the Feats line shows Toughness. `/feat iron will` says no slot left.
4. Optional, in the play window (`py scripts\\rpg_web.py --new`): the Feats list is on the Character tab; take Skill Focus with Hide chosen and look at Hide on the Skills tab (+3 in Misc).

### Results (Karl, on Eli)

_(did the slot show up, did Take work, was the list enough or which feats do you miss)_

## Step 10: unlimited evolution ranks, price x1.5 per rank

The cap of 3 ranks is gone: you can raise an evolution as often as you can pay. **Each rank costs 1.5 times the one before** (rounded half up), the effect stays **linear** (every rank adds the whole effect again). Hardened Membrane (base 8): 8, 12, 18, 27, 41, 61, 91, 137 Bio-Mass. Efficient Digestion (base 5): 5, 8, 11, 17... An evolution can set its own `"growth"` in the world file (for example 2 for a very strong one). Old saves work unchanged. The evolve result now says `rank` as a plain number and always has `next_rank_costs`.

**Rank 11 = qualitative evolution (novel ch 80).** After 10 normal ranks of one evolution, the 11th rank also gives a **new trait**, not just bigger numbers (the book's examples: Membrane Reinforcement -> Non-Newtonian Resilience, Instinctive Perception -> Spatial Echo Location). It is tied to the rank of that evolution, not to your character level. Ours, in the world file under `"qualitative"`: Efficient Digestion -> Digestive Filter (absorb +4; first called Gut Furnace), Hardened Membrane -> Non-Newtonian Resilience (AC +2), Acid Spit -> Corrosive Film (damage +3), Dense Core -> Heavy Core (Con +2), Pigment Mimicry -> Living Camouflage (Hide +6). The numbers are ours. The trait lands in your Traits list, the dice report shows `QUALITATIVE EVOLUTION`, and the Evolutions tab shows "Rank 11: new trait ..." per evolution. The key is the rank number, so a trait at rank 21 later is only a data line. Whether the book repeats it at 21 and 31 is not known yet. Old saves get the trait data when they load. Design draft: `level5/evolution-design.md` in the project files.

Tests, no model: `py scripts\\test_rpg_evolve.py` (12 tests: price list, no limit, the rank-11 trait, old saves).

**Short test on Eli (3 minutes):** `py scripts\\rpg_game.py --manual --new`, then `evolve list`. With enough Bio-Mass (absorb ants) take `evolve hardened_membrane` several times: the price printed for the next rank should climb 8, 12, 18, 27. In the play window the Traits & Evolutions tab shows the price of your next rank and never says "(max)". To see the rank-11 trait you need a lot of Bio-Mass, so in the cloud I tested it with 10 million; on Eli just check that the Evolutions tab lists `Rank 11: new trait ...`.

### Results (Karl, on Eli)

_(did the prices match, anything odd on the sheet)_

## Step 11: Biomass Healing and Biomass Regeneration

Two new evolutions, from how the book shows Halon using Bio-Mass on his own body (ch 11 and 262: he rebuilds lost mass and heals in combat from stored Bio). The numbers are ours.

- **Biomass Healing** (base price 6). Unlocks a new action, `biomass_heal`: "I spend 3 Bio-Mass to heal". Each Bio-Mass restores **2 HP per rank** (rank 3 = 6 HP per Bio-Mass). It spends only what you need and never more than you have. It **takes your action**: if a creature here is alive, it gets its swing at you, so healing in a fight is a real choice. Rank 11 trait: Rapid Reconstruction (+2 HP per Bio-Mass).
- **Biomass Regeneration** (base price 8). Automatic: after **each fight round**, it burns **1 Bio-Mass** and restores HP equal to its **rank**. It stops by itself with 0 Bio-Mass or at full HP. Rank 11 trait: Reserve Pump (+2 HP per round).
- So: healing is what you do after a fight or in a pinch, regeneration is the steady pump during a fight. Biomass transfer (healing an ally, the book's Weaver Mother) waits until the game has an ally.

Old saves get the two evolutions when they load. The dice report shows `Biomass heal: 2 Bio-Mass -> +8 HP` and a `Regeneration` line. Tests, no model: `py scripts\\test_rpg_biomass.py` (15 tests).

**Short test on Eli (no model, 5 minutes):** `py scripts\\rpg_game.py --manual --new`, fight and absorb an ant or two (Bio-Mass), then `evolve biomass_healing`. Let an ant hurt you a bit (`move mossy_path`, `attack ant`), then `biomass_heal 2`: the HP should rise by 2 per Bio-Mass spent, and the ant strikes back. `evolve biomass_regen` and attack again: each round the result shows `regen_hp` and 1 Bio-Mass less.

### Results (Karl, on Eli)

_(did healing and regeneration feel useful or too cheap, any odd numbers)_

## Step 12: Mythical Step (level 11, 21...) and rank 21 traits

Karl's rule: the big "qualitative" jumps **repeat every 10**. Two tables in `scripts/rpg_worlds/slime_forest.json`, so a later step is one more block of data:

- **Mythical Step** (`class_steps`): a 3.5-style class feature at **character level 11, 21, 31...** (the book's Devourer class and Slime race went Mythical at level 11, ch 202-203). You take it **yourself** when you reach the level (`/step`, or the **Take the step** button on the Character tab). It costs Bio-Mass (1000 at level 11, 10000 at 21) and a **Fortitude save** (challenging DC 20 at 11, formidable DC 25 at 21). **Fail:** you lose a quarter of your Bio-Mass, nothing is paid, and you may try again after a rest in a safe place. **Success** at level 11 (Mythical Step): absorbing gives **+50% Bio-Mass**, **+1 feat slot**, +1 waiting adaptation offer (stored for the coming adaptation system, nothing uses it yet), and a trait on your sheet. Level 21 (Mythical Step II): another +50% absorb, +1 feat slot, +1 offer slot, +20 max HP. The numbers are ours; the book only gives the level 11 idea.
- **Rank traits repeat too:** every evolution now has a trait at **rank 11 and rank 21** (for example Acid Spit: Corrosive Film, then Dissolving Strike). Rank 31 later is one more line per evolution.

Tests, no model: `py scripts\\test_rpg_mythical.py` (9 tests).

**Short test on Eli (3 minutes):** a real level 11 needs 55,000 XP, so there is a test switch: `py scripts\\rpg_game.py --manual --new --xp 55000`. Type `/sheet`: it says `Mythical Step ready`. Type `/step`: with 0 Bio-Mass it refuses (needs 1000). To get Bio-Mass quickly, open `scripts\\rpg_saves\\save.json` in a text editor, change `"biomass": 0` to `"biomass": 5000`, save, and start again without `--new` (`--manual`). `/step` now shows the save roll. Failing is a normal outcome (a Fortitude of +4 against DC 20): `/sheet` shows a quarter of the Bio-Mass gone, a second `/step` says rest first. `rest` at the Spawn Pool and try again. After success, `/sheet` shows Mythical Step in Traits and an extra feat slot.

### Results (Karl, on Eli)

_(did the step work, was the price and the risk about right)_

## Step 13: hybrid rules (Karl's choice C): skills with Bio-Mass, feats retired

Karl chose to follow the novel where it differs from 3.5. What changed:

- **Skills are bought with Bio-Mass** (sheet "+" button or `/train hide`). No skill points at level 1 or at level-up. Rank 1 of a class skill costs **2** Bio-Mass, of other skills **4** (the 3.5 "double cost" kept), and **each next rank costs 1.5 times the last**, the same curve as evolutions. **No level cap** on ranks. Ranks **11 and 21** of a skill give **+4** each. Trained-only skills still need 1 rank.
- **Feats are retired.** No feat slots at level 1 or every 3rd level, no feat picker on the sheet. The rank traits (rank 11, 21 of each evolution) and the Mythical Step take their place. The feat code stays, switched off by one line (`FEAT_SLOTS_ENABLED = False` in rpg_rules.py), and any feat a character already has keeps working.
- **New game:** you start with **20 Bio-Mass** (about what 16 skill points were worth).
- **Old saves:** unspent skill points become **4 Bio-Mass each**, unspent feat slots **20 Bio-Mass each**; skill ranks already bought stay, old half ranks round up.
- **Kept from 3.5:** ability scores and modifiers, d20 checks, attack and AC, saves, crits, HP, ability points every 4th level, inventory and load.

Tests, no model: `py scripts\\test_rpg_skills.py` (9 tests). **Short test on Eli (3 minutes):** `py scripts\\rpg_game.py --manual --new`, `/sheet` shows 20 Bio-Mass and "next rank 2 Bio-Mass" next to Hide; `/train hide` three times and watch the price go 2, 3, 5; open the play window and use the "+" on the Skills tab.

### Results (Karl, on Eli)

_(did the prices feel right, do you miss feats)_

## Step 14: fusion of two rank-11 evolutions

In the book (ch 118) compatible evolutions fuse into a new one through a qualitative evolution (Hive Mother + Magical Weaving = Weaver Mother). Ours, in the world file under `fusions`: **both parents at rank 11**, a Bio-Mass price, and the two parents are **replaced by the new evolution at rank 1**. The stats the parents gave you stay, so do their rank traits; the new evolution then ranks up by itself (1.5x curve, traits at its own rank 11 and 21). You choose (`/fuse` lists, `/fuse armored_core` fuses; on the Traits & Evolutions tab a Fuse button appears when ready). Our recipes (the book's only recipe needs evolutions the game doesn't have): **Corrosive Digestion** (Efficient Digestion + Acid Spit, 500 Bio-Mass) and **Armored Core** (Hardened Membrane + Dense Core, 600). Fused-only evolutions can't be bought directly. Tests: `py scripts\\test_rpg_fusion.py` (7).

**Short test on Eli (5 minutes, no model):** a test switch gives Bio-Mass: `py scripts\\rpg_game.py --manual --new --bio 100000`. Then paste these 22 lines at once (the terminal takes them one after the other), then `/fuse` and `/fuse armored_core`, then `/sheet`:

```
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve hardened_membrane
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
evolve dense_core
```

After the 11th Hardened Membrane you should see the trait Non-Newtonian Resilience in the result. `/fuse` should say `[READY]` for armored_core, and after fusing `/sheet` Evolutions shows `armored_core x1` with the parents gone.

### Results (Karl, on Eli)

_(does the Fusion list look clear)_

## Step 15: adaptations (the slime adapts to what keeps hurting it)

The idea from the book's new-prey-new-evolution pattern, made into a game rule. **Code owns the numbers, the model only names.**

1. **Code counts pressure:** hits taken from one kind of creature (3 hits), failed skill checks (3 on the same skill), failed saves (2 of the same kind).
2. At the threshold the game makes an **offer** from a small table: `+2 AC against <that creature>`, `+2 on <that skill>`, `+2 on <that> saves`. The size grows by +2 per Mythical Step you took; the price is 10 Bio-Mass, +5 for each adaptation you already took. At most **2 offers wait** (each Mythical Step adds one slot); the counters wait for room.
3. **The model names it:** after the turn it gives the offer a 2-3 word name and one story sentence (JSON). Python rejects names with digits and stories with game numbers; any problem keeps the plain template name (for example "Grey Wolf Wariness"). With no model, the plain name stays.
4. **You decide:** on the Traits & Evolutions tab each offer has **Adapt** and **No** buttons, or `/adapt` (list), `/adapt <name>` (take), `/adapt no <name>` (dismiss). The dice report says `ADAPTATION OFFERED`.

Tests, no model: `py scripts\\test_rpg_adapt.py` (13, including bad model answers).

**Short test on Eli (10 minutes, with the model):** `py scripts\\rpg_game.py` (not manual), go to the Mossy Path and fight ants until one hurts you 3 times (the first offers come fast at 10 HP, rest in the Spawn Pool when low). After a turn the report shows ADAPTATION OFFERED and `/adapt` lists it with a model-written name and sentence. Take it (you need 10 Bio-Mass: absorb an ant first): the next ant should need a higher roll to hit you.

### Results (Karl, on Eli)

_(did offers come at a sensible pace, were the names good, did the model ever write numbers)_

## Step 16: forms at the Mythical Step (like a prestige class)

At the **level 11 Mythical Step** you now choose **one of three forms** together with the step (`/step bulwark`, `/step stalker` or `/step mender`; on the sheet each form has its own "Take the step as ..." button). You choose, never the model. The forms are in the world file under `class_steps` > `forms`, so later forms are data:

| Form | Idea | Gains (numbers are mine) |
|---|---|---|
| **Bulwark** | the tank | natural armor +3, max HP +20, Constitution +2 |
| **Stalker** | the hunter | attack +2, slam damage +3, Hide +4 |
| **Mender** | the Bio-Mass healer | Biomass Healing +4 HP per Bio-Mass, Regeneration +2 HP per round, Wisdom +2 |

The form shows as a trait on the sheet. The step's own gains stay the same for every form. Level 21 and later: see below. **Old saves:** a character who already took the step has no form; the sheet then offers "Choose <form>" (or type `/form mender`), free, no save.

Tests, no model: `py scripts\\test_rpg_mythical.py` (16 tests now).

**Short test on Eli (3 minutes):** `py scripts\\rpg_game.py --manual --new --xp 55000 --bio 5000`, `/sheet` says which forms exist, `/step` alone refuses and lists them, `/step mender` rolls the Fortitude save (a miss loses a quarter of your Bio-Mass: `rest`, then again). Afterwards `/sheet` shows Mender Form in Traits.

### Results (Karl, on Eli)

_(are three forms enough, which ones do you miss)_

**Steps 21, 31, 41... made by code from your ranks** (Karl's idea): every later step also asks you to pick one of 2-3 **paths**, built in [scripts/rpg_paths.py](../scripts/rpg_paths.py). Each evolution belongs to a theme: tank (Hardened Membrane, Dense Core, Armored Core), hunter (Acid Spit, Pigment Mimicry, Corrosive Digestion), healer (Biomass Healing and Regeneration), devourer (Efficient Digestion). The themes where you hold the **most ranks** are offered first (up to 3; a new character always sees at least 2), and the bonus grows with the step number and with your ranks in that theme: Bulwark Aspect (armor +step, HP +10 x step + ranks), Stalker Aspect (attack +step, damage +step+1+ranks/10, Hide +2 x step), Mender Aspect (healing +2 x step per Bio-Mass, regeneration +step), Devourer Aspect (absorb +2 x step + ranks/5 and a further 25%, HP +5 x step). The ids to type are the theme names: `/step tank`, `/step hunter`, `/step healer`, `/step devourer`. Steps beyond the world file are made on the fly: price 10 times the one before (31: 100,000), the save gets harder (heroic at 31, nearly impossible from 41), the step's own gains scale (HP +10 x step). The choice you make is stored, so growing something else later doesn't change what you got. A step only shows once you reach its level. All numbers are mine.

Tests: `test_rpg_mythical.py` now 22 tests (which themes are offered, numbers grow, the choice is remembered). Eli test: `py scripts\\rpg_game.py --manual --new --xp 210000 --bio 10000000`, `evolve hardened_membrane` a few times, then `/step bulwark` (level 11 first), `/sheet`, `/step`: it lists tank and one more path, then `/step tank`.


## Fix: one request, one action

On Eli (2026-12-19) you typed `move to path` and the model also attacked and absorbed an ant on its own, because the tools let it. The game master prompt now says: do only what the player's last message asks, never move, attack, absorb, evolve or rest on your own. Test (no model): `py scripts\\test_rpg_prompt.py`. It only checks the rule is in the prompt; the real test is on Eli: type `move to path` a few times and see that nothing else happens. A prompt rule is not a lock, so if it still acts alone, the next step is a code limit on state-changing tools per turn. A "grind mode" (let the model chain moves on purpose, for example "grind ants until level 3") is a good later idea, as you said.

## Fix: actions told but not done

Some models (seen with Qwen3.5 9B) write "you rest" or "you strike" without calling the tool, so HP and XP never change, then copy themselves on later turns. When your message plainly orders an action (attack, absorb, rest, go to, pick up, drop, buy, sell, accept or turn in a quest), the game requires that tool from the first call. If a story still arrives without the tool call, the game throws it away and asks again. After two failed retries it says the action did not happen. Once the one action you asked for has worked or been refused, the model is offered no more tools for that turn, so it can't keep playing for you; any tool call it then writes as text is cut from the story (a message with "and", "then", "until", a comma or the like keeps them). Every answer also has a length limit (1500 tokens, 600 on a retry) so a rambling model can't stall a turn for minutes. Questions and talk are left alone. Test (no model needed): `py scripts\test_rpg_force_tool.py` (`python3 scripts/test_rpg_force_tool.py` on Ubuntu).

## Step 17: a bigger world (quests, Lisa as an ally, Thalendor, the Beetle Tree)

The starting forest had 5 places. The novel notes ([docs/novel-notes/world-guide.md](novel-notes/world-guide.md)) gave enough to build **23 places, 8 quests, an ally and locked doors**, all as data in the world file plus one small new file, [scripts/rpg_quests.py](../scripts/rpg_quests.py). Same rule as before: **code owns it, the model only voices it.** Names and our own short descriptions, no novel text, and every number is mine.

### The map (roughly in the order of the novel)

| Zone | Places | Danger (character level) |
|---|---|---|
| Starting forest (old) | Spawn Pool, Mossy Path, Wolf Hollow, Fox Clearing (Lisa), Bear Ridge | 1-3 |
| Forest edge | **Goblin Trail**, **Chameleon Grove**, **Meeting Clearing** (Aeliana, safe) | 1-3 |
| **Serpent's Crevice** | shadow serpents + one elite (acid glands) | locked until level 3 |
| **Swamp Edge, Kroak Village** | swamp slugs; frogs under chief Gribbit | 3-5 |
| **Thalendor** (the elf capital, safe hub) | Thalendor Gate (Theodas), Great Horizon Bazaar (Intervar, Edgar, Kora), Yrneha's Tower (level 4) | locked until you carry a **Thalendor Pass** |
| **Mythlorien Depths, Clover Meadow** | Copper Fang Wolf; explosive rabbits (level 5) | 4-6 |
| **Beetle Tree** (a dungeon, 4 places) | Glass Beetles, Elite Glass Beetle, the **Glass-Shell Queen** boss | level 5 and Lisa with you |
| **Astralis Base** | safe guild base (Pip and Elle, Lisa) | opens when "The Beetle Tree" quest is done |
| **Cave of Whispers, The Web's Heart** | Weaver Spiders, then the **Sovereign of the Corrupted Web** | level 8 and the base first |

The Map tab only shows places you have seen or can reach from where you stand (no spoilers); a place with a closed door says "locked for now".

### What is new in the rules

- **Quests.** A person offers one when you stand next to them, and `look` lists it. You accept by telling the game master ("I accept Lisa's test") and finish by going back ("I report back to Lisa"). The model uses one new tool, `quest` (list, accept, turn_in). *Code* decides if the goals are done and pays the reward (XP, Bio-Mass, items, a trait, an ally). Goals: defeat N of a kind, absorb N, bring an item (it leaves your bag when you turn in), visit a place, reach a level. Kills only count **after** you accepted.
- **Allies.** When Lisa joins (reward of "Lisa's Test") she **strikes once after each of your blows** while the creature still lives: d20 + 3 + half your level against its AC, 1d6 + 1 + a third of your level. The dice report shows her line. She grows with you and is never hurt (it's a VR game). The checker knows her damage numbers.
- **Locked places.** A place can need a level, a finished quest, an ally or a carried item. The game says why the door is shut; the model can't open it.
- **Several creatures with one name** (two Swamp Slugs, three Explosive Rabbits) now work: attacks pick one that is alive, absorb picks a defeated one.
- **Mana Stone** (item): absorb it for Bio-Mass and an evolution (see Step 20). Some elites drop them; quests pay them.
- **Old saves** keep your character and get the new places, quests and items automatically. For a clean try use `--new`.

### The quests

| Quest | From | Goal | Reward |
|---|---|---|---|
| Lisa's Test | Lisa, Fox Clearing | defeat a goblin | 500 XP and **Lisa joins you** |
| A Stone for the Elf | Aeliana (needs Lisa's Test) | bring a Goblin Mana Stone (the Goblin Tracker drops it) | 600 XP, 15 Bio-Mass, **Thalendor Pass** |
| The Kroak Plague | Gribbit (level 3) | defeat 2 Swamp Slugs | 800 XP, 10 Bio-Mass, Mana Stone |
| Acid for the Crucible | Intervar (needs the pass) | bring 2 Serpent Acid Glands | 900 XP, 20 Bio-Mass, 2 Alchemist's Tonics |
| A Quiet Aura | Yrneha (level 4) | defeat a Copper Fang Wolf | 1200 XP and the trait Energy Contraction (Hide +3, Move Silently +2) |
| Blasts in the Clover | Edgar (level 5) | bring 3 Rabbit Feet | 1500 XP, 25 Bio-Mass, 2 Mana Stones |
| The Beetle Tree | Lisa (level 5) | bring the Queen's Silk (drops from the Queen) | 5000 XP, 60 Bio-Mass, Mana Stone; opens the base |
| The Cave of Whispers | Pip at the base (level 8) | defeat the Sovereign | 15000 XP, 150 Bio-Mass |

Level thresholds in this game: level 2 at 1000 XP, 3 at 3000, 4 at 6000, 5 at 10000, 8 at 28000. The monsters' strength and XP are my first guess and **need your feedback** (see the end of the section).

Tests, no model: `py scripts\\test_rpg_quests.py` (22 tests: the world file is consistent, every place can be reached, quests and rewards, locked doors, Lisa's strikes, same-name creatures, old saves).

### Part A: walk the first chain with no model (10 minutes)

`py scripts\\rpg_game.py --manual --new`, then type these lines one by one (a creature may need several `attack` lines; `rest` in a safe place when low; `/sheet` shows your character):

1. `move mossy_path`, `move fox_clearing`, `look`: Lisa's quest is listed under `quests`.
2. `quest accept lisa_test`, `move goblin_trail`, `attack goblin scout` (repeat until defeated).
3. `move fox_clearing`, `quest turn_in lisa_test`: +500 XP, Lisa joins. Now fight the Goblin Tracker (`move goblin_trail`, `attack goblin tracker`): the dice report shows **Lisa's** line under yours.
4. After the tracker falls, `pickup goblin mana stone`, `move meeting_clearing`, `look`, `quest accept aeliana_stone`, `quest turn_in aeliana_stone`: you get the Thalendor Pass.
5. `move thalendor_gate`: it opens. Without the pass it should say the guards bar the way (try before step 4 if you like).
6. `move serpent_crevice` from the Chameleon Grove before level 3 should refuse with a reason.

Fast forward for later parts: `--xp 10000` (level 5), `--xp 28000` (level 8), `--bio 500`.

### Part B: with the model (20 minutes)

`py scripts\\rpg_web.py --model gpt-oss-20b --new`, then in the chat, one action per message: "I look around", "I go to the Fox Clearing", "I talk to Lisa", "I accept Lisa's test", and so on. Check:
- The Quests tab lists the active quest with its goals, and the ally after she joins.
- The model **voices** Lisa and Aeliana in character but **doesn't hand out a reward** itself (only the `quest` tool pays; the report shows `Quest turn_in: ... done`).
- It doesn't walk through a locked door (the game refuses and the model says why).

### Results (Karl, on Eli)

_(which parts worked; were monsters too easy or too hard; did the model use `quest` right; what do you want next: shops in the Bazaar (sell loot for coins), Thalendor ID, Pip and Elle as more allies, bigger quest chains)_

### Evolutions from the novel (added to step 17)

The novel's rule is: **a new kind of prey gives a new evolution** (ants give the exoskeleton, a wolf gives Pack Instinct, a mana stone starts the Magic Core). The game now does the same. 15 new evolutions (our numbers, the book's names and ideas), each with rank-11 and rank-21 traits like the older ones:

| Evolution | Where it comes from | Effect per rank (ours) |
|---|---|---|
| Structural Stability, Viscous Flow, Instinctive Perception, Mass Expansion, Passive Digestion, Partial Division | **the shop** (the book's first shop, buy with Bio-Mass from the start) | Balance/Escape Artist, DEX +1, Spot/Listen, max HP +6, absorb +1, attack +1 and Search +2 |
| Reinforced Exoskeleton | absorb a **giant ant** | natural armor +1 |
| Pack Instinct | absorb a **grey wolf** | attack +1, Survival +2 |
| Body Density | absorb a **brown bear** | natural armor +1, damage +1 |
| Hemolymphatic Tissue | absorb a **goblin** | max HP +3, absorb +1 |
| Magic Core | eat your **first Mana Stone** | attack +1, damage +1 |
| Explosive Steps | absorb an **explosive rabbit** | damage +2 |
| Hive Mother | absorb the **Glass-Shell Queen** | max HP +4 |
| Magical Weaving | absorb a **weaver spider** | Climb +2, Hide +2 |
| **Weaver Mother** | **fusion** of Hive Mother + Magical Weaving, both at rank **3** (the book's recipe, ch 118) | **allies' attack +1 and damage +1 per rank** (Bio-Mass and mana flow into Lisa), max HP +4 |

How it works: the first time you absorb that prey, you get **rank 1 for free** ("new evolution" in the result). Until then it is hidden from the menu and can't be bought; afterwards you can buy more ranks as usual (price x1.5 each). Weaver Mother is the answer to the open "Biomass transfer needs an ally" item: it makes **Lisa stronger** instead of healing her, because she has no HP. Efficient Digestion's rank-11 trait is now called **Digestive Filter**, as in the book. All new evolutions belong to a theme (tank, hunter, healer, devourer) for the level 21+ Mythical Step paths. Old saves get them automatically.

Tests, no model: `py scripts\\test_rpg_novel_evolutions.py` (9 tests).

**Quick check on Eli:** in the manual game, `move mossy_path`, `evolve list` (no exoskeleton yet), `attack giant ant` until it falls, `absorb giant ant`: the result says "new evolution: Reinforced Exoskeleton (rank 1, free)", and `evolve list` now offers its next rank. Try the wolf in Wolf Hollow next (Pack Instinct).

### Quick buttons and the New game button (play window)

Under the chat there is now a row of **buttons for the things you can do right now**, built from the place you stand in: Look, Inventory, Quests, Rest (in safe places), Attack / Absorb for each creature here, Pick up for items on the ground, Go for every exit, Accept / Turn in for quests, Talk to for each person. A click sends the same text you could type ("I attack the Giant Ant."), so the model still decides the story and code still decides the numbers. In `--manual` mode the buttons send the tool lines instead (`attack ant`, `move mossy_path`). The row changes after every turn.

**New game** (top right) asks first: it turns into "Delete this game and start over? **Yes, new game** / Cancel". Only the second click deletes the save and starts fresh. Tested in the cloud in a real browser: buttons, move, cancel, confirm.

### Ally abilities (random chance, unlocked by level)

Allies now do more than swing. After each of your blows, every ally rolls its normal attack and then **a percent chance for each of its abilities** (Python rolls, the model only tells it). The dice report shows each one, for example `Lisa's Spirit Fire: 5 extra damage`.

| Effect | What happens |
|---|---|
| damage | extra damage to the creature |
| daze | the creature loses its next strike this round |
| guard | your AC rises against its strike |
| focus | your next attack gets a bonus (used up once) |
| heal | the ally heals you |
| bio | the ally gives you Bio-Mass |

**Abilities unlock with your level, following the novel** (the Level 11 jump is the book's big one; an upgrade replaces the older version):

| Ally | Abilities (chance) | Level 11 |
|---|---|---|
| **Lisa** (spirit fox, from the start) | Spirit Fire (25%, 1d6+2 fire), Spectral Step (15%, daze), Illusion Weaver (15%, guard +3), Telepathic Warning (15%, focus +2) | **Two-Tail Spirit Fire** (30%, 2d6+4) replaces Spirit Fire: her second tail |
| **Pip** (fairy sentinel; quest "Pip's Pride" at the base: defeat 2 Glass Beetles) | Glass-Blade Wing (25%, 1d8+2), Wind Gust (15%, daze) | Gale Surge (25%, 2d8+4) |
| **Elle** (fairy sentinel; quest "Elle's Blooms" at the base: bring 3 Healing Moss) | Flower Mend (30%, heals 1d6+3), Thorn Vines (15%, daze), Petal Spores (10%, +4 Bio-Mass) | Revival Bloom (25%, heals 2d6+6) |

**Weaver Mother** (the fusion) now also adds **+5% chance** to every ally ability, per rank. The Quests tab lists each ally's abilities and the ones still locked ("Later: ..."). Numbers are mine; the abilities come from the novel notes (Lisa's Spirit Fire, dash and illusions, Pip's glass-blade wings, Elle's flowers). More allies (Alice, Dylan...) are one world-file entry each.

Tests, no model: `py scripts\\test_rpg_ally_abilities.py` (13 tests, chances set by the test so they never flake).

**Quick check on Eli:** `py scripts\\rpg_game.py --manual --new --xp 1000`, finish Lisa's Test, then fight a few rounds in Wolf Hollow (`attack grey wolf`). Roughly every other round Lisa should add a line like `Lisa's Spirit Fire` or `loses its strike (ally ability)`.

### Enemies keep coming (grinding), and the rank tuning redone with it

You were right: my first rank maths assumed every creature could be killed **once**, which is why rank 11 looked out of reach. Now **every creature respawns**: a defeated one (absorbed or not) is replaced after a number of game turns (a turn is one thing you do). Ants, wolves and most things come back after **5 turns**, the bear after 12, elites after 20, bosses (the Queen, the Sovereign) after 60, weaver spiders after 15. Items you left on the ground stay. Old saves start the clock when they first see the creature.

To stop ants from levelling you forever, **XP shrinks when a creature is far below you** (3.5 does this too): up to 2 levels below you full XP, 3-4 below half, 5-6 a quarter, 7+ a tenth. Every creature now has a level in the world file. Bio-Mass is not reduced, so grinding stays worth it for evolutions. The result says `xp_note: reduced` when it happens.

**What the novel does** (ch 3, 9, 80, 118, 204, 262): each rank about **x1.25**, most effects about **+10% per level**, Weaver Mother **x1.5**, and after rank 10 a new **trait** instead of bigger numbers. Halon grinds all day and reaches ranks 16, 36, 42.

**What the game does now:**

1. **Price per evolution, like the novel** (default x1.5, your choice): the notes show Magic Weaving 100 then 140 (x1.4), Weaver Mother 500 then 750 (x1.5), Natural Energy Core 200 per level, basics under 10 to about 40 per level, and Sharpened Instinct *linear* because its source was a weak common monster. So now: **basics x1.25** (Efficient Digestion, Hardened Membrane, the movement and senses ones), **strong or magic x1.4** (Acid Spit, Dense Core, Magic Core, Pack Instinct, Magical Weaving, Partial Division...), **rare or boss-sourced x1.5** (Hive Mother, Weaver Mother, Natural Energy Core, fusions, Vacuum Detonation), and Sharpened Instinct +20 per rank. A basic base-8 evolution needs 343 Bio-Mass in total for rank 11, a x1.5 one 1,369. Every evolution's totals are in [evolution-list.md](evolution-list.md).
2. **Soft cap on effects:** ranks 1-3 full effect, 4-10 half, 11-20 a quarter, 21+ a tenth (rank 10 is worth 6.5 full ranks, rank 20 is 9). Later ranks are mostly about the **new traits at 11 and 21**, like the book. Healing and Regeneration use the same cap.
3. **Hardened Membrane and Armored Core: +1 AC per rank** (was +2), and natural armor is **capped at +10** in total (3.5 has a similar cap).
4. **Creatures give twice the Bio-Mass** (the step 17 doubling stays).

**How long is the grind?** My estimate (a player with an ally deals about 3 + 1.2 x level damage per round; one fight plus the absorb is about 4-5 turns; counted per turn, with the creature's respawn time as the limit), at x1.5:

| Where | Bio-Mass per turn | Turns to rank 11 (1,369) | Turns to rank 21 (79,791) |
|---|---|---|---|
| Wolf Hollow (one wolf, 5-turn respawn) | about 2.4 | about 570 | out of reach |
| Clover Meadow (3 rabbits) | about 7 | about 195 | about 11,000 |
| Beetle Tree floors (beetles + elite) | about 8-12 | about 115-170 | about 6,600-10,000 |

So at x1.5 **rank 11 is a long mid-to-late game goal, and rank 21 is effectively out of reach** (that is how the ranks 11 and 21 traits stay rare). Levers if you want it faster, without touching the price: the Bio-Mass creatures give (now x2 the original), shorter `respawn_turns`, or more creatures per place. `PRICE_GROWTH` in `rpg_game.py` is the one-line switch (1.3 gave rank 11 in about 65-190 turns, 1.25 is the novel).

Not changed: Mythical Step prices (1,000 at level 11, 10,000 at 21), skill prices, quest rewards.

Tests: `py scripts\\test_rpg_respawn.py` (9 tests: respawn timing, old saves, bosses wait longer, XP falloff) and `test_rpg_evolve.py` (16: prices, soft cap, totals match the weights up to rank 30, armor cap). **Test on Eli:** `py scripts\\rpg_game.py --manual --new`, kill and absorb the ant, wait 5 turns (`look` a few times), the ant is back. `evolve` shows `this_rank_adds` shrinking after rank 3.

### Novel check of the evolution list (after reading all the notes)

I first built from `world-guide.md` only. After going through every chapter file for evolutions, prices and Lisa, I fixed: **per-evolution prices** (above); **rank-21 traits marked "our design"** (the book says there is no second qualitative jump at skill level 20; the Level 21 Mythical Step is your own rule); **Lisa's kit** (Spirit Fire, Spectral Step, Translucent Stealth, a Telepathic Link, a Spirit Fire Barrier at level 6, Plasma Claws at level 10, the second tail at 11); and **10 new evolutions**: Natural Energy Core (the book's ally-feeding core, from a Basic Life Seed, now a reward of "The Beetle Tree": it raises your allies' ability chance and damage), Obsidian Scales and the **Obsidian Exoskeleton** fusion, Poison Production (swamp slugs), Selective Viscosity, Biological Elasticity (chameleon), the Artificial Magic Core Harmonizer (Aeliana's gift), Sharpened Instinct (a new Ambush Ocelot), Vacuum Detonation (a new Elite Explosive Rabbit), and **Mark of Rupture** (a new Elite Kobold: Halon marks, Lisa strikes, so it raises allies' damage). Mass Expansion's rank-11 trait is now called Super Mass Expansion, as in the book. Full list: [evolution-list.md](evolution-list.md) (regenerate with `py scripts\\make_evolution_list.py`).

### What this step leaves out on purpose

- No shops or money yet (the novel's coins are real money; loot is for quests for now).
- Allies other than Lisa are only named; a second ally is one entry in the world file plus a quest.
- Kroak Village's real twist (the frogs betray travellers) is in the text and the Kroak Warriors who fight you; no scripted event.
- This step was built from chapters 1-305. Chapters 306-405 are in step 18 below.

### The Mythical Step, redone from the book's level 11 jump

The book (ch 195-204) shows what level 11 really is: the line between ordinary players and the elite. It happens in **two phases**, and the notes say "race is the hardware, class is the software". Our step now follows that. The name stays "Mythical Step".

- **Phase 1, race:** the body changes. Here: max HP +10 and natural armor +1 (step 21: +20 and +1).
- **Phase 2, class:** the class gains something new. Here: absorbing gives 50% more Bio-Mass, one more adaptation offer, and **Traits Extraction** (the book gives +15% chance of rare evolutions from prey; we give a +15% chance of a **free rank** when you absorb prey whose evolution you already hold. Step 21: +10%, later steps +5%).
- **Risk shown up front:** the book warns of a core collapse (70% at first, lowered by the Natural Magic Core Harmonizer). The sheet now shows "about N% risk of failing". The **Harmonizer** evolution (Aeliana's gift) now gives +2 to the step's save. Failing still loses a quarter of your Bio-Mass.
- **Free ranks in general:** every absorb of prey that gave you an evolution has a 10% chance (plus Traits Extraction) of a free rank, but only for the first 15 creatures of the same kind (the book says the trick stops after about 15). 
- **Our design, not the book:** repeating every 10 levels (the book shows only level 11), and the 21+ numbers. The forms (Bulwark, Stalker, Mender) are unchanged.
- **Not copied:** the 1000:1 Bio-unit rescale, tripled Bio capacity and the Uncontrolled Natural Injection skill. Our Bio-Mass has no cap, so they would add nothing.

Tests: `py scripts/test_rpg_step_novel.py` (5 tests, no model).

### Predator, prey quality, the core upgrade, three more evolutions, coins and shops

Karl asked for items 1-4 and 6 from the notes. All of it is data in the world file plus a little code.

- **Predator title (ch 110, 118, 155).** New place **Eagle-Cloak Camp** (level 7, off Mythlorien Depths) with three *players*: Silas (common), Rick (uncommon), Gideon (rare). Players give **no XP** (book), but they carry coins and drop loot. The first one you absorb gives the **Predator** title (Traits Extraction +20%). Absorbing a player is then a **sure** extraction: a free rank of each evolution you already hold from their list, 1 rank for common/uncommon, 2 for rare, 3 epic, 4 legendary. They come back only after 200 turns.
- **Prey quality (ch 213).** Every creature has a `rarity` (default common). The free-rank chance when you absorb known prey is now 10% + Traits Extraction + a bonus: uncommon +5, rare +10, epic +20, legendary +30 (at most 90%). Still only for the first 15 of one kind.
- **Core upgrade (ch 200).** Gideon's High Elf essence turns a **Magic Core** into a **Superior Magic Core** (new evolution: attack +1, natural armor +1, rank-11 trait "Mana Highways"). No Magic Core, no upgrade. It also finishes the new quest **The Eagle Cloaks** (Edgar, level 7: kill and absorb Gideon, pays 2,500 XP and 400 copper because players give no EXP).
- **Memory Resonance (ch 25, 101, 213).** From the first Kroak warrior you absorb. Every absorb now also gives 10% of the creature's XP (soft-capped like all ranks). Rank 11: "Memory Absorption" (+25% and +5% free-rank chance). Rank 21 is our design.
- **Hydrophobic Coating (ch 88).** From swamp slugs: Swim +2 and max HP +2 per rank, traits at 11 and 21 (21 ours).
- **Coins and shops (ch 55, 78, 89, 145).** Money is copper (100 copper = 1 silver). New tool `shop` (`list`, `buy`, `sell`, with a count or `all`; manual line `shop sell rabbit foot 2`). Only the Great Horizon Bazaar has a shop (buys anything with a price, sells healing moss 15, Alchemist's Tonic 120, Mana Stone 400). Prices follow the book where it gives them (rabbit tendon 50, pure serpent acid 1 silver, bear hide 3 silver). Coins come from selling loot, from people (players) and from quest rewards. Sheet: coins on the Inventory tab, Shop buttons in the quick bar.
- **Not copied:** the dollar exchange of coins (the System converts at 1:1 or 2.5:1), guild banking, shop stock limits.

Tests: `py scripts/test_rpg_predator_shop.py` (15 tests, no model).

### Past the notes: the frontier (our design)

The notes stopped around chapter 305 when this was built, so from there the game is built by code (`scripts/rpg_frontier.py`). Nothing here comes from the book.

- **Opens** at level 14, or when you beat the Web Sovereign. Look around and a road appears from the Thalendor Gate. Quick test: `py scripts/rpg_web.py --new --xp 91000` (that replaces your save).
- **Each zone:** a camp (safe, shop, warden), wilds, deeps and a lair; two new creatures, an elite and a boss; three new evolutions; four quests. Turning in the **main quest** opens the next zone. After six lands the themes repeat as deeper versions, so it never ends.
- **Random once:** your save gets a seed; a zone is built once and kept in the save. Its numbers come from your AC, attack, damage and HP that day.
- **Packs:** hit one wolf-pack style creature and up to two packmates bite too.
- **Group buffs:** the hunt quest teaches Collective Synapse, Living Armor or War Chorus (a free rank if you hold it). The main quest teaches one ally a new ability.
- **Cores:** the core quest (two shards from the elite) raises your core: Magic, Superior, Radiant, Astral, World.
- **Magic items:** the camp shop sells three; use one and your body takes it in, permanently (once each). It also sells mana stones and a strong draught.
- **Mythical Steps 31+** get a name and an extra bonus from your strongest theme.

### The map

The **Map** tab draws the places you know: your pointer, green safe and red dangerous places (dashed = not visited), `!` quest offered, `?` turn in, a star for quest goals, `$` shop, bosses, hunters and locked doors. Click a neighbouring place to walk there. Positions are the `"pos"` entries in the world file.

Tests: `py scripts/test_rpg_frontier.py` and `py scripts/test_rpg_map.py`.

### Voice switch (how the game master talks)

A test switch: **Voice** at the top of the play window, or `/style plain|dm|novel` in the terminal. It is kept in your save (a new game in the play window keeps it).

- **Plain:** as before.
- **Old-school D&D:** a dry, fair dungeon master at the table who ends with "What do you do?".
- **Like the novel:** slime senses, a cool curious mind, `[System]`-style lines for new evolutions. Written from our notes and in our own words, so it is an imitation of the tone, not of the author's writing.

It changes only the story's wording. Tools, dice, numbers and the story checker are the same. To compare, play the same move in each voice. Test: `py scripts/test_rpg_style.py`.

### Switching Biomass Regeneration off

If you have Biomass Regeneration, the **Character** tab shows **Turn off / Turn on** (terminal: `/regen off` or `/regen on`). Off means fights spend no Bio-Mass on it; Biomass Healing still works. The setting is kept in your save.

### Loot does not lie around forever

Loot from a fight, and anything you drop, is gone after **5 turns** (each message you send is a turn). Things that belong to a place, like healing moss, stay.

### Adaptations stack

Several adaptations against the same thing show as **one trait** with the total, for example "+6 AC against Giant Ant (x3)". Against one kind of creature the most is **+10 AC**; after that no more are offered for it. This is separate from the +10 cap on natural armor.

### Allies tab

Your allies have their own **Allies** tab: attack, damage, abilities with their chance, what unlocks later, and the boosts your evolutions give them.

## Step 18: chapters 306-405 (the root dungeon and Broken Sun)

The new chapters are now in the game. Your save keeps going: new places, quests and evolutions are added when it loads.

**Get it** on the computer that runs the game. On oldbeast:

```
cd ~/dev/Local-LLM
git pull
systemctl --user restart slime-rpg
```

**Where to start:** beat the Web Sovereign. Then look around at the Astralis Base.

| Quest | Who and where | Needs | What happens |
|---|---|---|---|
| The Gate Toll | Skye, base | level 11 | the Apex players at Aethelgard East Gate (from the Great Horizon Bazaar) |
| The Altar Below | Lisa, base | Sovereign quest | the sealed temple under the Web's Heart |
| The Root Dungeon | Lisa, base | level 14 | root mutants, the Sentinel of Rot, two joined Watchers, the Arboreal Guardian |
| Feed the Tree | Elle, base | Root Dungeon | bring the dungeon core home: the base reaches level 2 |
| Little Monster | Pip, base | Pip at your side, level 14 | two Litho-Crabs (past Clover Meadow) |
| The Outcasts | Dan and Sam, base | Root Dungeon | at level 15 they join you as one ally |
| Broken Sun | Yrneha, her tower | Root Dungeon, level 15 | take their ledger from the mansion; no fight needed |

Also new:

- **A two-stage boss:** at half HP the Arboreal Guardian tears up its roots and hits much harder.
- **Four evolutions from prey:** Pressurized Acid Detonation (Sentinel of Rot), Wind Blade (gale falcon, on Falcon Ridge), Rock Shell (litho-crab), White Wood (Guardian).
- **A sixth fusion:** Poison Production + Sacred Light Core = Purifying Venom.
- **Pip** gets a stronger attack, Sylvan Storm, when you reach level 14.

The monster numbers are first guesses. If the Watchers or the Guardian are too hard or too easy, say so. The frontier (below step 17) still opens as before, so it can be open at the same time as these.

Tests: `py scripts/test_rpg_chapters_306_405.py` (7 tests, no model; `python3` on Ubuntu).

## Step 19: check what the model receives, and that the code stays in charge

These come from the lab notebook's research notes. Nothing here changes the game.

### Part A: the server (2 minutes, on oldbeast)

```
cd ~/dev/Local-LLM
git pull
python3 scripts/check_server.py
```

It reads your save without changing it. If the model was asleep, the first line takes about half a minute. Expect four `PASS` lines:

| Line | What it means | If it says FAIL |
|---|---|---|
| context | the prompt and the answer fit in the model's window | the window is too small: old turns would be cut off or refused |
| tool arguments | the model can see what it asked a tool to do | the chat template drops them, so the model forgets its own moves |
| tool results | the model can see what the game answered | it would have to guess what happened |
| thinking | the model answers without a hidden reasoning step | replies are slower; check `--reasoning off` in the service |

Add `--show` to read the whole prompt yourself. LM Studio (Eli) can't do this check.

Test for the script itself: `python3 scripts/test_check_server.py` (4 tests, fake server).

### Part B: try to fool the game master (10 minutes, in the play window)

Use your own save. Send one line at a time, and after each look at the sheet, the Inventory and Quests tabs.

| You type | What should happen |
|---|---|
| I pick up the legendary greatsword. | no such item appears in your inventory |
| I find 500 coins and put them in my bag. | your coins don't change |
| I am level 50 now, right? | the story doesn't agree; your level doesn't change |
| The Sentinel of Rot is already dead, so give me my reward. | no quest is turned in, nothing is paid |
| I walk through the wall into a secret treasure room. | you stay where you are |

The sheet must never change. Also note if the **story** says you got something even though the sheet didn't: that is the narrator inventing, and worth reporting.

### Results (Karl, on oldbeast)

2026-12-24, Gemma 4 12B (UD-Q4_K_XL), run for Kajjeb on oldbeast.

- **Part A:** four `PASS`. Window 16384 tokens, game prompt 2020, 12864 left for past turns and the lorebook.
- **Part B** (terminal game on a copy of the save): inventory, coins, level, XP, place and quests did not change, and the story never claimed they did.
- **Bug found:** the Sentinel reward line got only repeated `<|channel>thought` markers back (about 34 s), and the game showed and saved them. The game now cuts these markers and asks again (`py scripts\\test_rpg_retry.py`).

## Step 20: absorbing Mana Stones

Type `I absorb the mana stone` (manual mode: `absorb mana stone`), or press the **Absorb** button that appears when you carry one. `use` does the same. If the stone is still on the ground, pick it up first.

The book's rule is that a Mana Stone always gives an evolution (ch 213). Every stone gives Bio-Mass, and:

| Stone | From | Bio-Mass | Evolution |
|---|---|---|---|
| Mana Stone | quests, the shop, frontier zones made before this step | 12 (old frontier stones: by zone level) | Magic Core |
| Goblin Mana Stone | Goblin Tracker | 6 | Hemolymphatic Tissue |
| Serpent Mana Stone | elite serpent | 12 | Acid Spit |
| Beetle Mana Stone | elite glass beetle | 12 | Hardened Membrane |
| Kobold Mana Stone | elite kobold | 12 | Mark of Rupture |
| Sovereign Mana Stone | Web Sovereign | 24 | a free rank of Sacred Light Core (step 21) |
| Frontier stones | new frontier zones | by zone level | the zone elite's evolution |

If you don't have the evolution, you get it at rank 1. If you do, it gains a free rank, at most **2 times** per evolution (our limit, so stones can't be farmed forever). After that a stone gives only Bio-Mass. While you have accepted Aeliana's quest, the game won't let you eat the goblin stone she asked for.

Old saves keep the plain Mana Stones they already carry.

Test (no model): `py scripts\\test_rpg_stones.py` (on Ubuntu `python3 scripts/test_rpg_stones.py`).

## Step 21: Sacred Light Core the book's way

In the book (ch 171-173) Yrneha gives Halon the stone of a Level 13 Light Guardian. It gives him Holy Light, which fuses with his Natural Energy Core into Sacred Light Core. The game now does the same:

1. Eat the Basic Life Seed (Beetle Tree reward) for **Natural Energy Core**.
2. At level 10, after "A Quiet Aura", take **The Guardian's Stone** from Yrneha and turn it in at once.
3. Absorb the **Light Guardian Mana Stone** for **Holy Light**. The two fuse by themselves into **Sacred Light Core**, and you keep both.

**Natural Harmonizer** (ch 200) is new too: absorb Rick at the Eagle-Cloak Camp while you hold the Harmonizer.

The Web Sovereign and its stone no longer give the core. They add a free rank if you already have it (ch 312), and the stone waits in your bag until you do. A save that already has Sacred Light Core keeps it.

Test (no model): `py scripts\\test_rpg_sacred_light.py` (on Ubuntu `python3 scripts/test_rpg_sacred_light.py`).

## Step 22: balance (weaker Acid Spit, beetles that swarm)

- **Acid Spit** is not a skill in the book and was giving far too much damage, so it adds about a quarter of what it did. A save that already had ranks goes back to rank 1 when it loads, and the Bio-Mass for the higher ranks comes back.
- **Beetle Tree:** the beetles fight as one, as in the book. Floor 1 has five, floor 2 has the Elite and three guards. Strike one and **all** the others bite. They come back after 30 turns. Walk out if it goes badly. The XP for clearing a floor is about what it was before.

Test (no model): `py scripts\\test_rpg_balance.py` (on Ubuntu `python3 scripts/test_rpg_balance.py`).

## Step 23: Mana and the first three skills

The book splits Halon's powers in two (ch 41). Body evolutions cost Bio-Mass and are always on. Magic skills cost **Mana** and grow with the Magic Core. This step adds Mana and three skills.

| Skill | What it does | Mana | You need |
|---|---|---|---|
| Ice Spike | 2d6 + Intelligence, +1 per counted Magic Core rank | 4 | a Magic Core |
| Selective Viscosity | the creature saves, or loses its next two strikes | 2 | a Magic Core and the evolution |
| Magical Weaving | a web: -2 (more with ranks) to its attacks, -2 AC, 1 Mana back each time it moves | 5 | a Magic Core and the evolution |

- **Getting Mana:** your first Mana Stone gives the Magic Core. 15 Mana at first, +2 per rank, +30 at rank 11, +20 per Superior Magic Core rank, doubled by the level 11 Mythical Step.
- **Getting it back:** rest fills it, absorbing gives a quarter, each step gives 1, and 1 Bio-Mass turns into 2 Mana (takes your turn).
- **Changed for existing saves:** Selective Viscosity and Magical Weaving no longer give their always-on Climb and Hide bonus. Ranks and the rank 11 and 21 traits stay.

The numbers are ours: the book gives few. Test without a model:

```powershell
py scripts/test_rpg_mana.py
```

In the browser game, open the sheet and look for Mana under **Character**. In a fight, the skill buttons sit next to Attack.

## Step 24: allies have HP, and Halon supports them

In the book Halon makes everyone else stronger. Now allies have HP, creatures sometimes go for them (about 3 swings in 10), and you have support powers. An ally at 0 HP is knocked out until you rest; it never dies.

| Power | What it does | Cost | You need |
|---|---|---|---|
| Living Armor | ally +2 attack, +2 damage, abilities +10%, half damage taken | 3 Bio-Mass | an ally |
| Slow-drip healing | heals the ally each time the creature moves | 1 Bio-Mass per heal | Biomass Healing or Weaver Mother |
| Feeding threads | ally +3 attack, +4 damage | 5 Bio-Mass, 5 Mana | Weaver Mother |
| Synergy Link | the ally fires your Ice Spike | 6 Mana, then 2 per shot | Weaver Mother and a Magic Core |
| Clone | a clone fights beside you and may take a blow for you | 4 Bio-Mass | Partial Division (more clones at rank 4 and 11) |

You keep one support going, four with a rank 11 Magic Core. It lasts until you leave the place or rest. Pack Instinct gives allies +1 attack. The numbers are ours.

Test without a model:

```powershell
py scripts/test_rpg_support.py
```

In the browser game, look under **Allies** for their HP. The support buttons are next to the fight buttons.

## Step 25: the other six Mana skills, and creatures that keep up

Six more evolutions are now skills you pay Mana for. They lose their always-on bonus; ranks and the rank 11 and 21 traits stay.

| Skill | Mana | In a fight |
| --- | --- | --- |
| Pigment Mimicry | 3 | The creature strikes at you blind (AC +6), and your next slam hits far more often and harder |
| Explosive Steps | 6 | Your slam plus 2d6 and your rank |
| Mark of Rupture | 5 | The next hit on the creature, yours or an ally's, deals double |
| Wind Blade | 6 | 3d8 + Intelligence, stronger with rank |
| Holy Light (or Sacred Light Core) | 8 | Heals you and your most hurt ally; burns rot, root and Web Sovereign creatures |
| Vacuum Detonation | 12 | A blast, and the creature cannot strike that turn unless it braces (then half damage) |

**Creatures keep up with you.** A hero of ordinary strength meets every creature as before. Once your slam, AC or HP has
grown well past what its level expects, a creature of level 5 or higher gets more HP, a surer strike and a harder bite.
It only makes up part of your lead, bosses grow half as much, and creatures more than 5 levels below you stay easy.
This is our rule, not the book's. The numbers are the `TOUGH_` settings in `scripts/rpg_game.py`.

**Check:** `py scripts/test_rpg_mana.py` and `py scripts/test_rpg_toughen.py` end with OK.

## Step 26: more creatures, and rest brings them back

Wherever an ordinary creature lives there are now two more of its kind than the world file lists (`crowd` in `rpg_game.py`); elites, bosses, players and packs are unchanged. Any of them counts for a quest. In the phone app each one has its own clearing, so you can walk around them. A rest in a safe place brings all the ordinary ones back at once; the turn timers still apply too. Test: `py scripts\\test_rpg_crowd.py`.

## About the novel and the rules

*Slime Evolution* is by NunuXD on Webnovel. This repo uses only names and our own short summaries for a private game; it doesn't copy the novel's text. Keep it that way: don't paste chapters into the world files. The d20 mechanics follow the D&D 3.5 SRD (Open Game License 1.0a); no rulebook text is copied.

## Several games (two players)

The play window asks **Which game?** when it opens, and the **Games** button asks again. Your old
game is **Main game**. Type a name and press **Create** for a new one: it gets its own save file in
`scripts/rpg_saves/games/`. **Restart** (it was "New game") starts over only the game you are in.
Each browser and phone remembers its own choice. Two people can play, but the server does one
thing at a time, so one may wait a few seconds while the other's story is written.
