# Local-LLM

Run, customise and build language models on my own PC ("Eli", Radeon RX 9070 XT 16 GB), to learn how LLMs work from the inside. Side project to [NeuroEvo](https://github.com/kajjeb/NeuroEvo).

Jargon is explained in [docs/glossary.md](docs/glossary.md).

## Plan
1. **Level 1: run a model offline** on Windows with LM Studio, and measure tokens per second.
2. **PyTorch on ROCm on Ubuntu**, so the GPU can train. First install Ubuntu next to Windows: [docs/ubuntu-dual-boot.md](docs/ubuntu-dual-boot.md). Then: [docs/step2-pytorch-rocm.md](docs/step2-pytorch-rocm.md). Shared with NeuroEvo project 3.
3. **Level 3: build a tiny GPT** with nanoGPT, and link its loss to NeuroEvo's fitness: [docs/step3-nanogpt.md](docs/step3-nanogpt.md). Shakespeare first, then TinyStories sized for 16 GB.
4. **Level 4: a tiny LLM on the ESP32-S3 N16R8.** Train a ~30M-parameter model on TinyStories on Eli, quantize it to 4 bits, and run it on the board.
5. **Level 2: make it know my stuff.** RAG over my own notes, then LoRA if needed.

Side track, any time after Level 3: **harnesses** (the code that turns a model into an agent). Ready-made options compared with building my own, plus a 60-line starter for Level 5: [docs/harness-comparison.md](docs/harness-comparison.md).

## Rules
- Models run offline, with no accounts, money or credentials.
- Employer and client documents stay on the PC.
- Standard, official tools first. Small steps, each with a visible result.
- Branches: `step<N>-<topic>`. Karl reviews every PR.
