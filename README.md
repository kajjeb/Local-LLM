# Local-LLM

Run, customise and build language models on my own PC ("Eli", Radeon RX 9070 XT 16 GB), to learn how LLMs work from the inside. Side project to [NeuroEvo](https://github.com/kajjeb/NeuroEvo).

New words are explained in [docs/glossary.md](docs/glossary.md). An **LLM** (large language model) is a program that writes text by guessing the next word, again and again.

## Where I am now (updated 2026-12-17)

| # | Step | Status | Guide |
|---|------|--------|-------|
| 1 | **Level 1:** run a ready-made model offline on Windows | ✅ Done 2026-12-15 | [Level 1 guide](https://claude.ai/artifact/XctPSm8BCzhP57cMrjBfif) (in the Claude project, not in this repo) |
| 2a | Install Ubuntu next to Windows | ✅ Done 2026-12-15 | [docs/ubuntu-dual-boot.md](docs/ubuntu-dual-boot.md) |
| 2b | **Step 2:** PyTorch on ROCm, so the GPU can train | ✅ Done 2026-12-15 | [docs/step2-pytorch-rocm.md](docs/step2-pytorch-rocm.md) |
| 3 | **Level 3:** build a tiny GPT from scratch with nanoGPT | ✅ Done 2026-12-16 | [docs/step3-nanogpt.md](docs/step3-nanogpt.md) |
| 4 | **Level 4:** a tiny LLM on the ESP32-S3 board | ✅ Done 2026-12-17 | [docs/step4-esp32-tinystories.md](docs/step4-esp32-tinystories.md) |
| 5 | **Level 2:** make a model know my own notes (RAG first, LoRA later) | ✅ RAG done 2026-12-17 (test notes, all steps worked, ~1 s per question); LoRA optional, later | [docs/step5-level2-rag.md](docs/step5-level2-rag.md), [scripts/notes_rag.py](scripts/notes_rag.py) |
| 6 | **Level 5:** an AI role-playing game on a local LLM (world: the novel *Slime Evolution*) | ✅ Step 1 done 2026-12-17: played on Eli with gpt-oss-20b, 1.3-3 s per turn, right tools in 20+ turns, no wrong numbers. ✅ Step 2 (story checker) merged 2026-12-18, cheat test refused on Eli. ✅ Step 3 lorebook tested on Eli 2026-12-19. 🟡 Checker step 4 (hit/miss vs dice, looser numbers) written 2026-12-19, waiting for my run. Evolution system (unlimited ranks x1.5, rank traits, fusion, healing/regen, Mythical Step, adaptations, Bio-Mass skills) written 2026-12-19 in PR #40, summary in [docs/evolution-system-summary.md](docs/evolution-system-summary.md), waiting for my run. 🟡 Bigger world written 2026-12-21 (23 places, 8 quests, Lisa as an ally, locked doors; step 17 of the guide), waiting for my run. Built from the novel notes in [docs/novel-notes/](docs/novel-notes/README.md) (chapters 1-305 read 2026-12-21, 306-405 read 2026-12-23). 🟡 Chapters 306-405 added to the game 2026-12-24 (root dungeon, Broken Sun, Dan and Sam, five evolutions; step 18), waiting for my run | [docs/step6-level5-rpg.md](docs/step6-level5-rpg.md), [scripts/rpg_game.py](scripts/rpg_game.py) |
| side | Harness comparison (OpenCode, Pi, Hermes, PHOBOS, ideas for NeuroEvo) and my own mini harness | ✅ Written and merged 2026-12-16; ✅ mini harness tried with LM Studio on Eli 2026-12-17 (gpt-oss-20b, 3 steps, ~6 s) | [docs/harness-comparison.md](docs/harness-comparison.md), [scripts/mini_harness.py](scripts/mini_harness.py) |
| 7 | **Level 5, step 4:** wake Eli and play the slime game from the phone (home Wi-Fi first, then outside home) | 🟡 Home Wi-Fi play from the phone works on Eli (2026-12-19, fails on mobile data as it should). Locked without the key. Wake-on-LAN skipped by choice; outside-home play parked for now | [docs/step7-remote-play.md](docs/step7-remote-play.md), [scripts/rpg_web.py](scripts/rpg_web.py), [scripts/wake_eli.py](scripts/wake_eli.py) |
| side | Try Qwen4-35B-A3B (35B model, 3B active) on Eli, as a possible game master | ✅ Run on Eli 2026-12-23: works, about 32 tok/s, but slower per turn than gpt-oss-20b, which stays the game master | [docs/side-qwen4-35b-a3b.md](docs/side-qwen4-35b-a3b.md) |
| side | Try Strata (a fast engine for big models) | ⬜ Optional, researched only | — |

The levels are numbered by how hard they are, not by order. I chose to do Level 3 and 4 before Level 2.

## Next steps, in order

1. ✅ **Try the mini harness** (done 2026-12-17 on Windows; next for it: the Level 5 steps at the end of its section). A *harness* is the small program around a model that sends it messages and lets it use tools, such as rolling dice. Run `scripts/mini_harness.py` with LM Studio on Windows ("Try it" in section 2 of [docs/harness-comparison.md](docs/harness-comparison.md)). Section 4 has the ideas for NeuroEvo's step 1f interviews.
2. ✅ **Level 2: make it know my stuff** (RAG done 2026-12-17 with the test notes; next: Part C, my real notes). *RAG* first (the model looks things up in my notes before it answers): Part A in LM Studio, Part B with my own script and the made-up test notes, Part C with real notes, offline, in [docs/step5-level2-rag.md](docs/step5-level2-rag.md). *LoRA* (a small extra training on top of an existing model) only later, for writing style; the guide's comparison says why.
3. **Level 5: an AI role-playing game** running on a local model, maybe playable from a phone. Step 1: play the slime game in [docs/step6-level5-rpg.md](docs/step6-level5-rpg.md), first without a model (Part A), then in the browser play window with gpt-oss-20b as game master and the character sheet next to the chat (Part B). Python keeps the character in a save file with d20 (3.5-style) rules; the model only tells the story.
4. **Play from the phone** ([docs/step7-remote-play.md](docs/step7-remote-play.md)): wake Eli with Wake-on-LAN, start LM Studio and the play window at login, open the game on the phone over home Wi-Fi with a key. From outside home only through a private VPN, never by opening a router port.

Optional, any time after Level 1: try **Strata** ([github.com/Niko1221/Strata](https://github.com/Niko1221/Strata)), an engine that runs big *mixture-of-experts* models (models where only a small part works on each word) fast. It supports the 9070 XT; Eli's 32 GB of RAM is the limit, so start with a 35B-A3B model pack.

## What is done, in short

- **Level 1:** LM Studio with the Vulkan engine (Vulkan is a way to talk to the GPU). All layers on the GPU: Gemma 4 12B 62 tokens/s, Gemma 3 14B 63, gpt-oss-20b 162. A *token* is a piece of a word.
- **Ubuntu:** Ubuntu 26.04.1 on the spare Samsung 250 GB SSD. Windows is untouched.
- **Step 2:** PyTorch 2.15.0 with ROCm 10.2.0 sees the GPU. A big multiplication runs 16 times faster on the GPU than on the CPU. Numbers are in the guide's Results section.
- **Level 3, part A:** fake Shakespeare. Best val loss about 1.47. Real speed 31 ms per step.
- **Level 3, part B:** a 51M-parameter model trained on TinyStories (541 million tokens) in about 1 h 20 min. Final loss: train 1.138, val 1.167, so no overfitting. It writes complete short stories. (*Loss* is the model's error score: lower means it guesses the next word better.)
- **Level 4:** a 28.9M-parameter story model runs on the ESP32-S3 N16R8 at 10.4 tokens/s, with no PC. Most of it is a lookup table kept in flash (*per-layer embeddings*), stored as 4-bit numbers. I trained my own copy on Eli in 2.5 minutes (perplexity 11.40, same as the published 11.41) and flashed it. (*Perplexity* is how many tokens the model is unsure between: lower is better.)
- **Level 2 (RAG):** my own 100-line script finds the right note by meaning and gpt-oss-20b answers from it, naming the file, in about 1 s per question. A *RAG* setup looks things up in my notes before it answers; no training.
- **Harness comparison:** OpenCode, Pi, Hermes and PHOBOS compared with a 60-line harness of my own, in [docs/harness-comparison.md](docs/harness-comparison.md).

## Rules
- Models run offline, with no accounts, money or credentials.
- Employer and client documents stay on the PC.
- Standard, official tools first. Small steps, each with a visible result.
- Branches: `step<N>-<topic>`. Karl reviews every PR.
