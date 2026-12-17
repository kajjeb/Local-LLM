# LLM harnesses: ready-made (OpenCode, Pi, Hermes) or build my own?

A **harness** is the program around a model. The model only turns text into more text. The harness does everything else: it writes the prompt, tells the model which **tools** it may use, runs the tools the model asks for, feeds the results back, loops until there's an answer, and enforces limits (steps, files, time). Claude Code, OpenCode and Hermes are all harnesses. LM Studio's chat window is a very thin one.

Words in **bold** the first time are in [glossary.md](glossary.md).

**How to read this page.** ✅ = I checked it in the project's own README, licence file or docs on 2026-12-16. 🔶 = my inference, or something only reported by users. Nothing here was installed on Eli.

## Short answer
1. **Finish Level 3 (nanoGPT) first.** A harness needs a good model behind it, and that's LM Studio's job, not nanoGPT's. Nothing here blocks Level 3 or 4.
2. **Then build the tiny harness in this repo** ([scripts/mini_harness.py](../scripts/mini_harness.py), about 60 lines of logic). It's an evening, needs nothing installed beyond Python, and is the seed of Level 5 (the AI RPG).
3. **If you want a ready-made coding agent after that, try Pi first, inside a container**, pointed at LM Studio. It's the smallest of the three, so it's the easiest to read and compare with your own. OpenCode is the more polished choice for daily coding. Hermes is a 24/7 assistant platform: big, cloud-first by default, and needs a 64K context, so it's last.
4. **PHOBOS** is open on GitHub under AGPL-3.0: read it for ideas, but don't copy its code, or this repo would have to become AGPL too. Its best ideas for you: game rules in code not in the model, a fast model and a big model with different jobs, a reviewer with a 3-try limit, and a rolling summary as memory.
5. **NeuroEvo:** its engine needs none of this, but the planned step 1f interviews and Bobiverse journals do. A local model on Eli plus a code fact-checker (no invented scores) is a free, offline third option next to the sentence bank. See section 4.

## 1. The three ready-made harnesses

| | OpenCode | Pi (and Oh My Pi) | Hermes Agent |
| --- | --- | --- | --- |
| What it is | Coding agent in the terminal, plus a desktop app (beta) ✅ | "Minimal, extensible agent harness" for coding, terminal ✅. Oh My Pi (`omp`) is a bigger fork with 31 tools and a Rust core ✅ | "Self-improving" personal agent: memory, skills, cron jobs, chat gateway (Telegram, Discord, Signal...) ✅ |
| Who | Anomaly (was SST) ✅ | Mario Zechner / Earendil ✅. omp: Stencil Labs ✅ | Nous Research ✅ |
| Licence | MIT ✅ | MIT ✅ (omp also MIT ✅) | MIT ✅ |
| Written in | TypeScript 🔶 | TypeScript, Node.js 22.19+ ✅ (omp: Bun + Rust ✅) | Python 3.14 + Node.js ✅ |
| Local model setup | Finds LM Studio at `127.0.0.1:1234` and Ollama at `127.0.0.1:11434` by itself ✅. llama.cpp via a custom OpenAI-compatible provider ✅ | Ollama and LM Studio by adding an entry to `models.json` ✅. Built-in llama.cpp router support ✅ | `hermes model` > LM Studio, Ollama or custom endpoint ✅. **Needs at least 64,000 tokens of context**, refuses less ✅ |
| Calls home with a local model? | Fetches its model list from models.dev at start, update checks unless `"autoupdate": false` ✅. Air-gap request closed as "fixed" but users say not fully 🔶. `OPENCODE_DISABLE_MODELS_FETCH` exists ✅ | Overlays a model catalog from pi.dev, cached for offline use ✅. No telemetry exporter in its telemetry package ✅ | Context-size lookup may ask OpenRouter and models.dev, avoided by setting `model.context_length` ✅. Optional "Tool Gateway" sends web search etc. through Nous Portal (account) ✅ |
| Safety limits | `plan` agent is read-only and asks before shell commands; `build` agent has full access ✅ | **No permission system at all**: it can do anything your user account can. Docs say to run it in Docker or a micro-VM ✅ | Six terminal backends incl. Docker ✅ |
| Windows / Ubuntu | Both, plus desktop app ✅ | Both ✅ | Both, native Windows ✅ |
| AMD / ROCm | Doesn't matter: the GPU work is done by LM Studio / llama.cpp, not the harness 🔶 | same 🔶 | same 🔶 |
| Setup effort | Low: one installer, finds LM Studio itself 🔶 | Low, but you build your own safety box (Docker) 🔶 | Medium-high: many features and accounts you'll switch off, plus raising context to 64K 🔶 |
| Fit for Karl | Good daily coding agent later | Best to *learn from*: small, readable, "make it your own" | Best for the "always-on in a container" idea; overkill now |

### What fits on Eli's 16 GB 🔶
Agents send long prompts (tool descriptions, file contents), so **context length** matters more than in chat. From Level 1: gpt-oss-20b used 13.1 GB at 8K context. A 64K context for Hermes adds several GB of **KV cache**, so expect to drop to a ~12-14B model or a smaller quantization. Models need **native tool calling** (the hammer icon in LM Studio); Qwen models are listed as native by LM Studio ✅.

### Following the "no accounts, offline" rule
- Run the harness with its network blocked except `localhost`, or in a Docker container with no network but access to LM Studio. 🔶
- Don't run `/login` (Pi), `hermes portal`, or OpenCode's share feature. 🔶
- Give it a **copy** of a folder, never the folder with employer documents. 🔶

## 2. Building my own: `scripts/mini_harness.py`

All three tools above are, at their core, this loop:

```
messages = [system prompt, user task]
repeat (at most MAX_STEPS times):
    reply = ask the model(messages, list of tools)
    if the reply has no tool call:  print it, stop
    for each tool call:  run the tool, add its result to messages
```

Everything else (memory, sub-agents, skills, a nice screen) is built around that loop.

The script in this repo is that loop with two tools picked for Level 5:
- `roll_dice(count, sides)`: real random numbers, so the model can't fudge a roll. Game rules belong in code, story belongs to the model.
- `read_note(name)`: reads a `.txt` file, but **only** from `scripts/world/`. That check is the harness's safety limit, the same idea as OpenCode's read-only `plan` agent.
- `MAX_STEPS = 6`: stops a model that keeps calling tools forever.

**Tested** here against a fake server that answers like LM Studio ✅: it read `world/tavern.txt`, refused `../mini_harness.py`, rolled 2d6, answered, and in a second run stopped at the 6-step limit. **Tested on Eli** ✅ 2026-12-17 (Windows, LM Studio 0.4.31, gpt-oss-20b MXFP4): see Results below.

### Try it (about 15 minutes)
Works on Windows or Ubuntu, wherever LM Studio runs. Ubuntu already has Python (`python3`) from Step 2. On Windows, get the **Python install manager** from python.org/downloads/windows, then `py install 3.14`. Use **`py`** to run Python there: plain `python` may still hit Windows' Microsoft Store shortcut ("Python est introuvable"), which you can also switch off in Settings > Apps > Advanced app settings > App execution aliases.
1. LM Studio > **Model Server** page in the left sidebar (called **Developer** before version 0.4) > turn the server on. Load a model that can use tools with the top bar (Ctrl+L), e.g. gpt-oss-20b.
2. Find the model's exact ID: open `http://127.0.0.1:1234/v1/models` in a browser, or run `curl -s http://127.0.0.1:1234/v1/models`.
3. In the repo folder (`python3` on Ubuntu, `py` on Windows, where the path is `scripts\mini_harness.py`):
   ```
   python3 scripts/mini_harness.py --model <the id> "I walk into the tavern and attack the hooded stranger"
   ```
4. You should see lines like `[step 1] model answered in 2.3 s`, `[step 1] tool read_note({'name': 'tavern.txt'})`, then `roll_dice`, then the story. Each `[step N]` is one turn of the loop.

**Results on Eli** (2026-12-17, Windows, model ID `gpt-oss-20b`, ~2 s per step):
```
[step 1] model answered in 2.4 s
[step 1] tool read_note({'name': 'tavern.txt'}) -> {'text': "The Rusty Flagon is ..."}
[step 2] model answered in 2.2 s
[step 2] tool roll_dice({'count': 1, 'sides': 20}) -> {'rolls': [17], 'total': 17}
[step 3] model answered in 1.5 s
[step 3] answer:
You stride into the Rusty Flagon ... you roll a d20 for an attack: **17**. The hit lands cleanly ...
```
The model looked up the tavern on its own, chose a d20 for the attack, and used the real roll (17) in the story. Three turns of the loop, about 6 seconds in total.

If something is wrong the script says what, instead of a long error: "Can't reach ..." means the server isn't running; "LM Studio said 404 ..." usually means the model ID is wrong. A tool call with bad arguments is sent back to the model as an error so it can try again.

### Own harness vs ready-made

| | Own (mini_harness.py) | OpenCode / Pi / Hermes |
| --- | --- | --- |
| Learn how it works | Every line visible | Thousands of files |
| Offline guarantee | Only talks to the URL you give it ✅ | Needs settings and checking 🔶 |
| Coding help today | None | Yes, ready |
| Fits Level 5 | Exactly: game state, dice, memory are your code | You'd fight a coding agent's prompts |
| Effort to grow | You add each feature | Already there |

**Next steps for the own harness, toward Level 5** (one per evening):
1. A `game_state.json` (health, gold, inventory) with `get_state` / `change_state` tools. Code checks the rules, e.g. gold can't go below 0.
2. **Story memory**: after each scene, ask the model for a 3-line summary and append it to `world/story.txt`. Send only the summaries, not the whole chat, to save context.
3. A chat loop (keep asking for input) instead of one task.
4. Later, a phone: serve it as a small web page on the home network.

## 3. PHOBOS: what it is and what to borrow

**What it is** ✅ ([github.com/armyofbear136/PHOBOS](https://github.com/armyofbear136/PHOBOS), README, LICENSE and `PHOBOS-architecture-v2.html`, read only, nothing run): a "self-sovereign creative AI operating system" by Autarch Industries, written in TypeScript (Node.js backend, React front end). It starts and manages its own `llama-server` (llama.cpp) processes, so it hosts the models itself rather than using LM Studio. Around that it bundles a lot more than a harness: image and video generation, a music studio, a media center, a security scanner, a 2D game engine. Tested on NVIDIA, an AMD Radeon 890M laptop chip (Vulkan and ROCm) and Apple; not on an RX 9070 XT. 181 commits, 19 stars, one author, built in 55 days with Claude.

**Licence: AGPL-3.0** ✅. You may read it, learn from it and run it. But if you **copy its code** into this repo, this repo has to become AGPL too, and anyone who uses it over a network must be offered the source. So: borrow ideas, write your own code. That's also what the README itself says: "not a finished product you should adopt wholesale... Go make yours."

**Things that don't fit this project's rules** ✅: its web browser is a Firefox fork built to get past CAPTCHAs and bot detection, the build setup asks for a GitHub token in `.env`, and it has an optional paid "Patron" key. None of that is needed for the ideas below.

**How its loop works** ✅ (from the architecture page), in harness words:
- **Three "brains".** SAYON is a fast coordinator model (e.g. Qwen3-8B): it reads the user, summarises small files, plans small jobs, runs tools, and **reviews** the other model's work. SEREN is the big reasoning model (e.g. Qwen3-30B): it plans and does the hard work. CORE is plain code that **never generates text**: it runs the loop, the tools and all saving. On a one-GPU PC both models share the card.
- **The plan is a to-do table, not chat.** SEREN writes a task list to a small database (DuckDB). Each task says who does it, what it depends on, and gets only the slice of context it needs. Code, not a model, picks the next task.
- **Review with a retry limit.** SAYON answers APPROVE, NEEDS_REVISION or REJECT. After 3 failed attempts the task is marked failed, with the reason saved.
- **Memory is a summary, not the whole chat.** A rolling `chat_summary` is saved after each reply and sent next time instead of the full history. `token_count` is checked before every call so nothing gets cut off silently.
- **Edit by line numbers.** Tools read a file with line numbers, then replace lines N to M, instead of rewriting whole files.

**What to borrow for your harness and Level 5** 🔶:

| PHOBOS idea | In mini_harness / the RPG |
| --- | --- |
| CORE is code, never the model | Dice, health, gold and rules live in Python and `game_state.json`. The model only narrates and asks for tools. Same split as `roll_dice` today. |
| Two models, two jobs | Later: a small model (~4B) as "rules clerk" that turns the player's words into tool calls, a bigger one (~12B) that writes the story. Both must fit in 16 GB together. Start with one. |
| Reviewer with max 3 tries | A check step: "Did the story contradict game_state? APPROVE or FIX." Retry at most 3 times. Same idea as `MAX_STEPS`. |
| Rolling summary | Next-step 2 in section 2: save a 3-line scene summary, send summaries instead of the whole chat. |
| Count tokens first | Warn when the prompt gets near the context length you set in LM Studio. |
| Task table | Not needed for a game; worth knowing for coding agents. |

My view: PHOBOS is a big, one-person project and a good read on *how* to organise a harness, but too large to learn the basics from or to run as a daily tool. His "development doctrine" in the README (understand each error, document as you go, small steps) matches how this repo already works.

## 4. Ideas for NeuroEvo

Checked against the [NeuroEvo](https://github.com/kajjeb/NeuroEvo) README and docs on 2026-12-16 ✅. NeuroEvo's evolved networks have no language model in them, so the LLM-side ideas don't apply to the engine. They do fit the **writing** jobs NeuroEvo already plans: the step 1f post-match interviews and journal with bravado, and the Bobiverse probe journals.

**Already done the PHOBOS way** ✅
- *Rules in code, not in the model.* NeuroEvo scores every network with exact fitness code, and `doc/ideas-from-related-repos.md` already says "facts (raw data) and the story told about them (the journal) are always kept apart". Same principle.
- *Limits and retries.* The engine's stall-breaker and the gateway's ESP-NOW "cure ladder" (wait, restart ESP-NOW, restart WiFi, restart board) are the same idea as PHOBOS's 3-attempt limit.
- *Logs you can compare.* `tools/tournament_log.py` already sums up tournaments from the gateway logs.

**New for NeuroEvo** 🔶
1. **A third option for the interviews (step 1f).** `doc/results-site-options.md` has two: a sentence bank on the gateway (recommended, offline) or an AI model in the GitHub Action (needs a paid API key and "can invent things that did not happen"). A third: a **local model on Eli** reads each tournament JSON the gateway uploads and writes the interview. Free and offline (only `git pull`/`git push` to the stadium repo), but it only runs when Eli is on and free, so the sentence bank stays the fallback.
2. **A fact-checker step against made-up results.** PHOBOS's reviewer idea, done in code: after the model writes an interview, Python checks that every number and name in it matches the JSON (wins, draws, streak, node names). If not, ask again, at most 3 times, then fall back to the sentence bank. This fixes the "can invent" problem the doc already names.
3. **Mood as a tool input, not a guess.** The planned mood score (from M5PORKCHOP) and win streak go into the prompt as facts; the model only picks the tone. Same split as `roll_dice` in `mini_harness.py`.
4. **Rolling summary per fighter or probe.** Keep a 3-line "story so far" per node (Goku, Vegeta) or per Bobiverse probe, updated after each tournament, so interviews can refer to rivalries without sending every old result. Same as section 2, next-step 2.
5. **One row per generation.** If you later log training on the PC side, keep one table row per generation (best and average fitness, mutation size, stall mode, time), like PHOBOS's `dispatch_log`. Optional.

**How this links the plans** 🔶: the Level 5 mini harness and a NeuroEvo interview writer are almost the same program: facts in, tools for the numbers, story out, checked by code. Level 4 (tiny LLM on the S3) is the on-board version that NeuroEvo's README already lists for Bobiverse probe journals. So: build the harness here first, then point it at one stadium JSON file as a test. No NeuroEvo code changes are needed for that test.

## Other names from the thread (not checked in depth)
- **Cline**: a coding agent inside VS Code 🔶. **Paseo**: not checked.
- **[FrontierHarness Arena](https://arena.frontierharness.org)**: says it compares 22 coding harnesses by pass rate, cost and speed, across 5 models and 25 tasks ✅. It doesn't say whether it tests local models, so its ranking may not apply to a 14B model on Eli 🔶.

## Sources (read 2026-12-16)
- OpenCode: [README and LICENSE](https://github.com/anomalyco/opencode), [providers](https://opencode.ai/docs/providers), [config](https://opencode.ai/docs/en/config/), [offline issue #18492](https://github.com/anomalyco/opencode/issues/18492)
- Pi: [README and LICENSE](https://github.com/earendil-works/pi), [models.md](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/models.md); Oh My Pi: [README](https://github.com/can1357/oh-my-pi)
- Hermes: [README and LICENSE](https://github.com/NousResearch/hermes-agent), [providers](https://hermes-agent.nousresearch.com/docs/integrations/providers), [Ollama's Hermes page](https://docs.ollama.com/integrations/hermes)
- LM Studio: [tool use](https://lmstudio.ai/docs/developer/openai-compat/tools)
- PHOBOS: [autarch.net](https://autarch.net/), [GitHub README, LICENSE, architecture page](https://github.com/armyofbear136/PHOBOS)
