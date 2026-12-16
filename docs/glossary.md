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
