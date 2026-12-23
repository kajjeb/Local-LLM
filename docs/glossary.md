# Glossary

Words and abbreviations used in this repo, in plain terms. Added to as we go.

| Word | Meaning |
| --- | --- |
| LLM | Large language model. A neural network with billions of weights, trained to predict the next token of text. Chatting is that prediction run in a loop. |
| token | A piece of text the model reads or writes: a word, part of a word, or a symbol. |
| parameters | The weights and biases of a network. "8B" means 8 billion. NeuroEvo's 9-6-3 network has 81. |
| quantization (Q4, Q8) | Storing each weight with fewer bits (4 or 8 instead of 16 or 32) to save memory, at a small cost in quality. |
| loss | A number that says how wrong the model's guesses are. Training lowers it. It's the opposite of NeuroEvo's fitness. |
| backpropagation (backprop) | The method that works out, from the loss, which way to nudge every weight. Gradient training's answer to evolution. |
| optimizer (Adam) | The code that applies the nudges to the weights each step. |
| tensor | PyTorch's name for an array of numbers: a list, a table, or more dimensions. |
| PyTorch | The standard Python library for building and training neural networks. |
| GPU, VRAM | The graphics card and its own memory (16 GB on the RX 9070 XT). Models must fit in VRAM to run fast. |
| ROCm | AMD's software for running computations on Radeon GPUs. AMD's answer to NVIDIA's CUDA. |
| HIP | The layer in ROCm that copies CUDA's function names, so PyTorch's `torch.cuda` calls work on AMD cards. |
| gfx1201 | AMD's chip code for the RX 9070 XT (RDNA4). Software uses it to pick the right GPU code. |
| kernel driver (amdgpu) | The part of Linux that talks directly to the graphics card. |
| HWE kernel | "Hardware enablement": a newer Linux kernel offered on Ubuntu LTS to support newer hardware. |
| venv | A Python virtual environment: a private folder of packages for one project. |
| pip, wheel | pip is Python's package installer. A wheel (`.whl`) is a ready-built package it downloads. |
| TFLOPS | Trillions of floating-point operations per second. A rough speed measure for the GPU. |
| RAG | Retrieval-augmented generation: the model searches your documents and uses what it finds in its answer. No training. |
| LoRA | Low-rank adaptation: fine-tuning by training a small add-on to a model instead of all its weights. |
| dual boot | Two operating systems on one PC. You pick one each time it starts; only one runs at a time. |
| partition | A section of a disk that the OS treats as a separate drive. C: and D: are partitions. |
| GPT, MBR | Two ways of listing partitions on a disk. GPT is the modern one that UEFI expects; MBR is the older one. |
| UEFI | The modern firmware (the "BIOS") that starts the PC before any OS. |
| ESP (EFI system partition) | A small FAT32 partition the firmware reads at start-up. Each OS keeps its bootloader there. |
| bootloader | The small program that loads an OS. Windows Boot Manager for Windows, GRUB for Ubuntu. |
| GRUB | Ubuntu's bootloader. It can also show a menu to choose between OSes. |
| boot order, boot menu key | The firmware's list of bootloaders; the first one starts by itself. The boot menu key (F8, F11 or F12) lets you pick another one once. |
| Secure Boot | A UEFI feature that only starts bootloaders and drivers signed with trusted keys. |
| MOK | Machine Owner Key: your own signing key, enrolled once, so Secure Boot accepts drivers built on your PC. |
| BitLocker, recovery key | Windows disk encryption. If start-up changes look suspicious, it asks for the 48-digit recovery key. |
| Fast Startup | A Windows setting that half-hibernates instead of fully shutting down, leaving its drives "in use". |
| NTFS, ext4 | The file systems of Windows and Ubuntu: how files are laid out on a partition. |
| ISO | A file holding a whole disc image, here the Ubuntu installer, to write to a USB stick. |
| NVMe, SATA | The two kinds of SSD connection. NVMe plugs into an M.2 slot and is faster. |
| kernel | The core of the OS that talks to the hardware. Ubuntu 26.04 uses Linux kernel 7.0. |
| nanoGPT | Andrej Karpathy's small, readable GPT training code (MIT license). Level 3 uses it to train a GPT from scratch. |
| tokenizer, vocabulary | The tokenizer turns text into token numbers and back. The vocabulary is the list of all tokens it knows: 65 characters for Shakespeare, 50,257 word pieces for GPT-2. |
| embedding | A table that turns each token number into a list of numbers (a vector) the network can work with. Learned during training. |
| attention | The part of a GPT where each position looks back at earlier tokens and takes in what's relevant. "Causal" attention can't look ahead. |
| transformer, block, layer | The GPT design: a stack of identical blocks (layers), each one attention followed by a small MLP. |
| MLP | Multi-layer perceptron: a plain feed-forward network like NeuroEvo's, used inside each transformer block. |
| context length (block_size) | How many earlier tokens the model can see at once. 256 characters in part A, 512 tokens in part B. In a chat or agent it holds the prompt, the chat so far and tool results, so agents need much more (Hermes needs 64K). |
| cross-entropy | The loss used for next-token prediction: how surprised the model was by the real next token. Random guessing among N tokens scores ln(N). |
| training, validation data | Training data is what the model learns from. Validation data is held back to check that it learned in general, not just memorised. |
| overfitting | The model memorises its training data: train loss keeps falling while validation loss rises. |
| batch, step (iteration) | A batch is a handful of text chunks processed together. One step = one batch, one backprop, one weight update. |
| gradient accumulation | Running several smaller batches before one weight update, to get the effect of a big batch with less VRAM. |
| learning rate, warmup | How big each weight nudge is. Warmup starts it small for the first steps, then it slowly decreases. |
| checkpoint | A saved copy of the model's weights (and training state) on disk, to resume training or generate text later. |
| sampling, temperature | Generating text by picking each next token at random, weighted by the model's probabilities. Temperature below 1 makes it safer, above 1 wilder. |
| bfloat16 | A 16-bit number format with the same range as 32-bit floats but less precision. Halves memory and speeds up training on the RX 9070 XT. |
| torch.compile | A PyTorch feature that turns the model into faster, fused GPU code the first time it runs. Uses Triton, which needs a C compiler. |
| TinyStories | A dataset of short, simple stories written by GPT-4, for training very small language models (Microsoft Research, 2023). |
| wandb | Weights & Biases: an online service for logging training runs. Needs an account, so it stays off here. |
| harness | The program around a model: it builds the prompt, offers tools, runs the ones the model asks for, loops, and enforces limits. OpenCode, Pi, Hermes and Claude Code are harnesses. See [harness-comparison.md](harness-comparison.md). |
| agent | A model inside a harness that can take several steps on its own, using tools, until a task is done. |
| tool, tool calling | A function the harness offers the model (read a file, roll dice). The model replies with the tool's name and arguments instead of text; the harness runs it and sends back the result. Models that are trained for it have "native" tool calling (the hammer icon in LM Studio). |
| KV cache | Memory the model keeps for every token in its context, so it doesn't redo work. It grows with context length and uses VRAM. |
| OpenAI-compatible API | The standard way local servers (LM Studio, Ollama, llama.cpp) accept requests, copied from OpenAI's format. It means one harness can talk to any of them by changing a URL. |
| microcontroller | A small, cheap computer on one chip, like the ESP32-S3: little memory, no operating system, runs one program. |
| SRAM, PSRAM, flash | The ESP32-S3 N16R8's three memories. SRAM: 512 KB inside the chip, fast. PSRAM: an 8 MB RAM chip beside it, slower, read through a cache. Flash: 16 MB storage for the program and data, slowest, keeps its content without power. "N16R8" = 16 MB flash, 8 MB PSRAM. |
| activations | The working numbers a network computes while it runs (as opposed to its weights, which stay fixed). |
| int4, int8 | Whole numbers stored in 4 or 8 bits (-7 to +7, -127 to +127). Quantized models store weights this way, with a scale number per group to turn them back into real values. |
| group scale | In group-wise quantization, one real number shared by a small group of weights (128 here). Weight = whole number x scale. |
| per-layer embeddings (PLE) | An idea from Google's Gemma 3n: each token also has a row of extra numbers for every layer, looked up from a big table. Only one row is read per token, so the table can sit in slow memory. |
| tied embedding, output head | The output head turns the model's last numbers into a score for every token. "Tied" means it uses the same table as the input embedding, which saves memory. |
| perplexity | e to the power of the loss. "As unsure as picking from N tokens." Lower is better. |
| greedy decoding | Always picking the most likely next token, with no randomness. Same start, same text every time. |
| firmware | The program flashed onto a microcontroller. |
| partition, partition table | The flash is split into named parts (program, model, settings). The partition table is the list of where each part starts and how big it is. |
| arduino-cli | Arduino's official command-line tool to compile and upload sketches. |
| Arduino core (esp32:esp32) | The package that teaches Arduino tools a chip family. Espressif's core for the ESP32 is built on ESP-IDF. Not the same as a CPU core. |
| ESP-IDF | Espressif's official framework for ESP32 chips. The Arduino core and PlatformIO's ESP32 support are built on it. |
| FQBN | Fully qualified board name: the board plus its settings for arduino-cli, such as `esp32:esp32:esp32s3:PSRAM=opi`. |
| esptool | Espressif's tool that writes files into the ESP32's flash over USB. |
| -Os, -O2, -O3 | Compiler settings: make the program small (-Os, Arduino's default), fast (-O2), or faster still (-O3). |
| serial monitor | A terminal window that shows the text the board sends over USB. |
| SHA-256, fingerprint | A short code computed from a file's bytes. If one byte changes, the code changes, so it proves a file is the expected one. |
| BPE | Byte-pair encoding: a way to build a tokenizer by repeatedly merging the most common pairs of pieces into new tokens. GPT-2's and Level 4's tokenizers are BPE. |
| uv | A fast Python package tool. The Level 4 reference uses it to run helper programs. |
| text embedding (embedding model) | A list of numbers (768 for nomic-embed-text) that stands for what a piece of text is about. An *embedding model* makes them; it doesn't chat. Texts on the same topic get numbers that point the same way. Level 2's RAG search uses them. |
| chunk | A piece of a note, about 800 characters, that is searched and pasted into the prompt on its own. |
| cosine similarity | A score for how closely two lists of numbers point the same way: 1.0 = same direction (same meaning), 0 = unrelated. |
| index (RAG) | The file with every chunk and its embedding, built once, so each question only needs one new embedding. |
| hallucination | A confident answer the model made up. A model without your notes will do this about your notes. |
| fine-tuning | Training an existing model a bit more on your own examples. LoRA is a cheap way to do it. |
| game state, save file | Everything the game must remember (HP, Bio-Mass, place, who is defeated), kept in a JSON file by Python, not in the model's head. |
| game master (GM) | The storyteller and referee of a role-playing game. In Level 5 the model is the storyteller; the Python code is the referee. |
| system prompt | Hidden instructions at the start of every request that tell the model its role and rules. |
| lorebook | A notebook of facts about the world and past events that is fed to the model when needed, so it doesn't have to remember a whole long game. |
| d20, SRD | d20: the dice system of D&D 3rd edition, where most rolls are one 20-sided die plus bonuses against a target number. SRD (System Reference Document): the free, reusable set of 3.5 rules under the Open Game License. |
| AC, BAB, DC | Armor Class (what an attack roll must reach to hit you), base attack bonus (attack skill from your class and level), difficulty class (what a skill check or save must reach). |
| saving throw | A d20 roll to resist a danger: Fortitude (body), Reflex (dodging), Will (mind). |
| skill rank | One step of training in a skill, bought with skill points. Total = ranks + ability modifier + other bonuses. |
| regular expression (regex) | A pattern for finding text, like "digits followed by HP". Python's `re` module uses them. |
| unit test | A tiny automatic check of one piece of code with a known answer. `test_rpg_checker.py` has 11. |
| IP address, loopback (127.0.0.1) | A device's number on a network, like 192.168.1.42. 127.0.0.1 always means "this same PC": only programs on it can use that address. |
| port | A numbered door on a PC that one program listens on. The play window uses 8000, LM Studio 1234. |
| LAN, subnet | The home network: the router and every device on its Wi-Fi or cables. Windows calls the home addresses "LocalSubnet". |
| bind address (`--host`) | Which network card a server listens on: 127.0.0.1 (this PC only) or 0.0.0.0 (every card, so other devices can reach it). |
| firewall | The part of Windows that decides which ports other devices may reach. A *rule* opens one door for a set of addresses. |
| MAC address | The fixed hardware ID of a network card, like AA-BB-CC-DD-EE-FF. |
| Wake-on-LAN (WoL), magic packet | A sleeping PC's network card listens for a "magic packet" (its MAC address repeated 16 times) and wakes the PC. Works only inside the home network. |
| cookie | A small note a web page asks the browser to keep and send back with every request. The play window keeps its key in one. |
| port forwarding | A router setting that sends traffic from the internet to one PC at home. Makes that program reachable by everyone, so we avoid it. |
| VPN, WireGuard, Tailscale | A VPN is a private, encrypted link between your own devices over the internet. WireGuard is an open-source VPN; Tailscale is a service built on it that needs no router change but needs an account. |
| CGNAT | When the internet provider shares one public address between many homes. Then nothing from outside can reach home by port forwarding at all. |
| JIT loading, TTL | LM Studio loads a model "just in time", on the first request, and unloads it after a time to live (TTL) with no requests. |
| mixture-of-experts (MoE), A3B | A model made of many small expert blocks where only a few work on each word. "35B-A3B" = 35 billion numbers in total, about 3 billion active per word: fast like a small model, memory-hungry like a big one. |
| quant (quantization) | Storing the model's numbers with fewer bits (for example 3 instead of 16) so the file is smaller, at a small cost in quality. |
| thinking mode | The model writes its reasoning first and then the answer. Better on hard questions, slower per answer. |
| llama.cpp | The open-source engine that runs GGUF models. LM Studio uses it inside; you can also run it directly (`llama-server`). |
