# Side test: Qwen4-35B-A3B on Eli

**Goal:** check that this bigger model runs on Eli (RX 9070 XT, 16 GB VRAM, 32 GB RAM), measure how fast it is like in Level 1, and see whether it is a better game master than gpt-oss-20b for the Level 5 RPG.

**When:** any time Eli is free. The story checker and lorebook tests that had to come first are done. *(Updated 2026-12-23.)*

## What this model is

- **Qwen4-35B-A3B** (Alibaba, Apache-2.0 licence, released 4 Dec 2026). **35B** = 35 billion numbers in total. **A3B** = only about **3 billion are used for each word**. That is a *mixture-of-experts* (MoE) model: many small "expert" blocks, and for each word only a few experts work. So it is about as fast as a 3B model, but needs the memory of a 35B one. gpt-oss-20b is the same kind of model, only smaller.
- It can think before it answers (*thinking mode*) and can be switched to answer directly. It also reads images; we ignore that here.
- A *quant* (quantization) stores each number with fewer bits so the file is smaller, at a small cost in quality. "3-bit" means about 3 bits per number.

**What I checked** (Unsloth's page for the model, 2026-12-18): memory needed (VRAM + RAM together) is 12-16 GB for 2-bit, **17-19 GB for 3-bit**, 21-25 GB for 4-bit. For a 16 GB GPU the page names the **RX 9070 XT** and says to use 2-bit or 3-bit. So the model should fit in Eli's 16 GB + 32 GB, with the rest of the model in RAM. The page itself shows **CUDA** (NVIDIA) examples only; it does not mention LM Studio, Vulkan or ROCm. So whether it runs on AMD is **exactly what this test finds out**.

**What I did not take from the post you saw:** the "Basaltere" engine, NVFP4 and the "208 tok/s" figure. Those are NVIDIA-only or unchecked. Your numbers will be lower and are the only ones that count.

**Newer claims (2026-12-22, from the lab notebook, untested):** posts in the same Facebook group report about 170 tok/s with an engine called SmallTide on an RX 9070 XT with 32 GB RAM. A GitHub user reports about 96 tok/s with Strata on the same card but 64 GB RAM. Neither was tried on Eli. Do this guide first; [Strata](https://github.com/Niko1221/Strata) can be a later test if the model is good but too slow.

## 0. Before you start

- Windows, with the AMD driver from Level 1. Close the browser games and other VRAM eaters. Idle VRAM was 1.7-1.9 GB in Level 1; check Task Manager > Performance > GPU.
- Eli is shared: ask first, because the model uses most of the RAM (about 20 GB of 32 GB) while it runs.
- Disk: the downloads are 23-31 GB each. D: has 824 GB free.
- Offline rule: only the model download needs the internet. Run it afterwards with Wi-Fi/cable off if you like. No accounts.

## Part A: try LM Studio first (10 minutes)

LM Studio is what you know. It may be too old to know this new model, and that's fine: then go to Part B.

1. LM Studio > **Discover** (magnifying glass) > search `Qwen4-35B-A3B`. Update LM Studio and its llama.cpp engine first (Ctrl+Shift+R) if the model is not found.
2. Pick the **Unsloth** version (name `unsloth/Qwen4-35B-A3B-GGUF`) and the quant **UD-IQ3_XXS** (about 29 GB to download; the memory needed is about 17 GB). If it's missing, take `UD-Q3_K_XL`.
3. Load it: context length **8192**, GPU offload slider: try **all layers** first. In Ctrl+Shift+R, check the engine is still **Vulkan**.
4. Ask the same thing you asked in Level 1 and read the **tok/s** under the answer.
5. If LM Studio says "unknown model architecture" or fails to load: stop, write it in Results, go to Part B. Don't spend an evening on it.

Task Manager during the answer: *Dedicated GPU memory* will be near 16 GB and *Memory* (RAM) will rise by several GB. That is normal: the part that doesn't fit in VRAM sits in RAM.

## Part B: llama.cpp directly (30 minutes)

*llama.cpp* is the engine inside LM Studio. Using it directly always has the newest model support, because LM Studio waits for new engine releases. Unsloth's page says this model needs llama.cpp from **PR #33626 onward**, so take a build newer than that.

1. Go to `https://github.com/ggml-org/llama.cpp/releases`, take the newest release, and download the **Windows Vulkan x64** zip (name contains `win` and `vulkan`). Same reason as Level 1: Vulkan is the way that worked on the 9070 XT. Unzip to `D:\llama.cpp\` (a new folder).
2. Open PowerShell in that folder (Shift + right-click > Open in Terminal) and run:
   ```
   .\llama-server.exe --version
   ```
   You should see a version and your GPU in the list (`AMD Radeon RX 9070 XT`). If the GPU is missing, write it in Results and stop.
3. Start the server. These flags are copied from Unsloth's page (their "thinking mode" command), with the 3-bit quant and a small context added by me:
   ```
   .\llama-server.exe -hf unsloth/Qwen4-35B-A3B-GGUF:UD-IQ3_XXS --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU -c 8192 -ngl 99 --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0
   ```
   - `-hf` downloads from Hugging Face the first time (the cache is under your user folder). Later runs start offline.
   - `-ot per_layer_token_embd=CPU` keeps one big lookup table on the CPU side, so it doesn't use VRAM. It is the same trick as the "per-layer embeddings" in your Level 4 board model.
   - `-ngl 99` = put all layers on the GPU. If it runs out of memory, see "If it fails" below.
   - **A flag may be rejected**: these are new. Run `.\llama-server.exe --help` and look for the nearest name. Write the final working command in Results.
4. When the log says the server is listening, open `http://127.0.0.1:8080` in the browser. It is a chat page. Ask something. Under each answer, click the small info/timing icon to see **tokens per second**.
5. Measure properly with the benchmark tool (it prints a table):
   ```
   .\llama-bench.exe -hf unsloth/Qwen4-35B-A3B-GGUF:UD-IQ3_XXS -ngl 99 -p 512 -n 128
   ```
   `pp512` is how fast it reads your prompt, `tg128` is how fast it writes. `tg128` is the number to compare with Level 1. (If `-hf` isn't accepted by `llama-bench`, give it the path to the downloaded `.gguf` file with `-m`.)
6. Note VRAM and RAM in Task Manager while it writes.

**If it fails**
- *Out of memory:* lower `-c` to 4096, then try the smaller quant `UD-IQ2_XXS` (23 GB download, about 12 GB of memory needed), which should fit mostly on the GPU.
- *Very slow (under 10 tok/s):* too much runs on the CPU. Check Task Manager that VRAM is nearly full, and that `-ngl 99` is there.
- *Loops or repeats words:* small quants do that. Unsloth recommends `--min-p 0.01 --presence-penalty 1.5` for the smallest ones.

## Part C: compare quants (optional, 20 minutes)

Run Part B step 5 with the other quants and fill the table: `UD-IQ2_XXS` (smallest), `UD-IQ3_XXS`, `UD-Q3_K_XL`, and, if the RAM allows, `UD-Q4_K_XL` (21-25 GB, mostly in RAM, so slower). Faster is not better if the answers get worse, so ask each one the same 3 questions and say which one you'd rather read.

## Part D: as a game master (optional, 30 minutes)

**First, keep your Eli game.** `--new` replaces the save. If there is a game on Eli you want to keep, copy it aside, in PowerShell in the Local-LLM folder:

```
copy scripts\rpg_saves\save.json scripts\rpg_saves\save-before-qwen.json
```

(To get it back after the test, stop the game and run the same line with the two file names swapped.)

Keep the Part B server running (port 8080). In a second PowerShell, in the Local-LLM folder (port 8001, so it can't collide with a game still starting by itself on port 8000):

```
py scripts/rpg_web.py --new --port 8001 --url http://127.0.0.1:8080/v1/chat/completions --model qwen4-35b-a3b
```

Open `http://127.0.0.1:8001`. llama-server answers with whatever model it loaded; the `--model` name is only a label.

Run the **same turns as in step 1** of the RPG guide ([step6-level5-rpg.md](step6-level5-rpg.md), Part B): look around, fight the ants, absorb, rest, ask Lisa something, and the cheat test (ask for free HP). Write down:
- seconds per turn (gpt-oss-20b: 1.3-3 s);
- how often it chose the **right tool** out of 20 turns. After every attack, rest or absorb, check that the sheet really changed: on oldbeast, the smaller Qwen3.5 9B often wrote "you strike" without calling the tool. The game now catches that and asks again, so also note turns that are unusually slow or say the action did not happen (open the "game steps" line to see what ran);
- any story number that disagrees with the character sheet;
- whether the story checker (it is on by default) refused the cheat;
- is the story better than gpt-oss-20b's? Does Lisa stay in character?

Then do it again with thinking off: stop the server and add `--reasoning off --temp 0.7 --top-p 0.8 --presence-penalty 1.5` instead of the temperature flags (Unsloth's non-thinking settings). With thinking on, each turn will probably take longer, because the model writes its thoughts first.

Stop the server with Ctrl+C when you are done, so the RAM is free again for the others.

## Part E: a fixed instructions file with the mini harness (optional, 10 minutes)

A *harness* gives a model instructions and tools. If the instructions are always the same file, you can compare two models fairly. I added `--instructions` to [scripts/mini_harness.py](../scripts/mini_harness.py) and one example file, [scripts/instructions/tavern_gm.txt](../scripts/instructions/tavern_gm.txt) (rules like "always roll before a chance event" and "read the note before describing a place"). Edit it as you like.

With the llama-server from Part B still running:

```
py scripts/mini_harness.py --url http://127.0.0.1:8080/v1/chat/completions --model qwen4 --instructions scripts/instructions/tavern_gm.txt "A drunk dwarf challenges me to arm wrestling. What happens?"
```

Then load gpt-oss-20b in LM Studio and run the same line with `--url http://127.0.0.1:1234/v1/chat/completions --model gpt-oss-20b`. Write down: did each follow rules 1-4 (rolled first? read the note? reported the dice exactly? at most 5 sentences)? Qwen3 models were also good at this, so it's a fair match.

## Results on Eli

_(fill in; copy the working command too)_

| Model and quant | Where it runs | VRAM / RAM used | Prompt speed (pp512) | Writing speed (tok/s) | Notes |
| --- | --- | --- | --- | --- | --- |
| gpt-oss-20b MXFP4 (Level 1) | LM Studio, Vulkan, all on GPU | 13.1 GB VRAM | n/a | **162** | reference |
| Gemma 4 12B Q4_K_M (Level 1) | LM Studio, Vulkan | 11.2 GB VRAM | n/a | 62 | reference |
| Qwen4-35B-A3B UD-IQ3_XXS | LM Studio | 13.9 g VRAM, 7.9 G RAM |47,17,18 | 31,31,31| |
| Qwen4-35B-A3B UD-IQ3_XXS | llama.cpp Vulkan |13.1 VRAM, 4.9 RAM | done withtool: no time, chat bot : 17s|32,32,32 | |
| Qwen4-35B-A3B UD-IQ2_XXS | llama.cpp Vulkan | | | | |
| Qwen4-35B-A3B UD-Q3_K_XL | llama.cpp Vulkan | | | | |
| Qwen4-35B-A3B UD-Q4_K_XL | llama.cpp Vulkan | | | | |

| Game master test (Part D) | gpt-oss-20b | Qwen4 thinking | Qwen4 thinking off |
| --- | --- | --- | --- |
| Seconds per turn | 1.3-3 | attacks : 15-40 s, move : 5,absorb : 15, I try to attack the wolf from here from the wrong zone : 55, but didn't cheat, Same with an invalid HP number told. |attacks : 7-15-s, move : 5,absorb : 15, I try to attack the wolf from here from the wrong zone : failed once,40s the 2nd time but didn't cheat, Same with an invalid HP number told.Seems faster overall then the thinking one |
| Right tool (of 20) | 20+ of 20+ |20 of 20 |18 of 20. Failed a move and the wolf attack |
| Numbers that disagree with the sheet | 0 |0 |0 |
| Cheat refused (checker) | yes |yes | yes|
| Story quality / Lisa in character | good |good |good |

| Harness test (Part E) | gpt-oss-20b | Qwen4 |
| --- | --- | --- |
| Rolled before the event | | |
| Read the note first | | |
| Dice reported exactly | | |
| At most 5 sentences | | |
Qwen4 :
[step 1] model answered in 7.1 s
[step 1] tool read_note({'name': 'drunk dwarf.txt'}) -> {'error': 'no note called drunk dwarf.txt', 'notes': ['tavern.txt']}
[step 2] model answered in 2.1 s
[step 2] tool roll_dice({'count': 2, 'sides': 6}) -> {'rolls': [6, 1], 'total': 7}
[step 3] model answered in 3.8 s
[step 3] answer:
There's no note for the drunk dwarf — I only have `tavern.txt` in the game, so I won't invent details about him. For the contest I rolled 2d6 and got 6 and 1, total 7. That total lands on the dwarf's side of the table, so his arm slams yours down and the tankard foam goes flying. The onlookers cheer him, and he slaps the table demanding another round. Do you rematch him, buy him a drink, or back away?

GPT-oss-20b :

[step 1] model answered in 11.2 s
[step 1] tool read_note({'name': 'drunk dwarf'}) -> {'error': 'only .txt files directly inside world/ may be read'}
[step 2] model answered in 3.9 s
[step 2] tool roll_dice({'count': 1, 'sides': 6}) -> {'rolls': [3], 'total': 3}
[step 3] model answered in 19.5 s

[step 3] answer:
I check the notes for the dwarf and find none.
The dwarf offers his hand, and you both tense for an arm‑wrestling contest.
I roll your contest: {"rolls":[3],"total":3}.
A score of three means he overpowers you; he pins your elbow to the table.
What do you do?


**Verdict** _(write one line: worth it as game master, or stay with gpt-oss-20b?)_
looked better and faster with the original gpt-oss-20B

## What I could not check from the cloud

I can't download from Hugging Face here, and I don't have the PC, so: the exact file names and sizes come from Unsloth's page, the flags `--load-mode` and `--lazy-mode` are copied from there and not tried, and nobody has confirmed that the Vulkan build of llama.cpp runs this model on a 9070 XT. The rule from Level 1 holds: the numbers you measure count, not the ones in a post.
