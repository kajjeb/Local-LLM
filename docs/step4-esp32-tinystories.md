# Step 4 (Level 4): a tiny LLM on the ESP32-S3 N16R8

Goal: a language model writes short stories on an ESP32-S3 N16R8, with no PC, no network and no server. First you run a ready-made 28.9M-**parameter** model on the board, then you train your own on Eli and put it on the board in its place.

It writes TinyStories-style text, like the Level 3 part B model: it won't answer questions or follow instructions. The point is to see how a model that needs about 15 MB fits on a chip with 512 KB of fast memory, and what decides its speed.

Words in **bold** the first time are in [glossary.md](glossary.md).

| Part | What you do | Time (my estimate) | Visible result |
| --- | --- | --- | --- |
| A | Install the tools, check the board | 1 hour | The board prints its flash and PSRAM size and its memory speeds |
| B | Flash the ready-made model | 1 hour | A story appears in the serial monitor at about 10 tokens/s |
| C | Train your own model on Eli and flash it | An evening | Your own model's story on the board |
| D | Experiments (optional) | Any time | Your own comparisons |

## Which reference, and its license
The project brief mixed up two different projects. Both are MIT licensed, so you may use, change and share the code if you keep the copyright notice.

- **[slvDev/esp32-ai](https://github.com/slvDev/esp32-ai)** (Viacheslav Sierbov, MIT, last change 2026-09-23). This is the **28.9M-parameter model at about 9.5 to 9.9 tokens/s** with **per-layer embeddings (PLE)** in flash, the one in the [hackster news article](https://hackster.io/news/running-a-28-9m-parameter-llm-on-an-8-microcontroller-173f1f370708). It was built and measured on an **ESP32-S3 N16R8**: your exact board. This guide uses it.
- **[PocketGPT, mmm1712/Local_AI_esp32](https://github.com/mmm1712/Local_AI_esp32)** (MIT), the [hackster project page](https://www.hackster.io/marinmandarinegirl/i-trained-my-own-30m-parameter-ai-to-run-on-an-esp32-898629) linked in the brief. A different 30.5M chat model at **1.4 tokens/s**. It needs a board with 32 MB flash and 16 MB PSRAM, or a XIAO with a microSD card, so it doesn't fit the N16R8. Good reading, not used here.

The data, TinyStories, is CDLA-Sharing-1.0, as in Level 3. The ready-made model's own license is on its Hugging Face page ([slvDev/esp32-ai-tinystories](https://huggingface.co/slvDev/esp32-ai-tinystories)); I couldn't open that page from my machine, so read it before you share the downloaded model file. Your own model from part C has no such question.

It's one person's code, not an Espressif library. It's careful work (it checks its C code against PyTorch before every flash), but treat it as a learning reference. It has no hand-written assembly in the language model part, only plain C.

## How 15 MB of model fits on the chip
The ESP32-S3 N16R8 has three kinds of memory. The trick is to put each part of the model in the memory that matches how often it's read.

| Memory | Size | Speed | What goes there |
| --- | --- | --- | --- |
| **SRAM** (inside the chip) | 512 KB | Fast | The working numbers (**activations**) and the small norm weights, used many times per token |
| **PSRAM** (extra RAM chip on the module) | 8 MB | Medium, about 60 MB/s | The model's core and its output table, read once per token |
| **Flash** (storage chip) | 16 MB | Slow | A 25-million-number lookup table, of which only about 450 bytes are read per token |

The model, by its parts:
- **Core:** 6 layers, each 96 numbers wide, with **attention** and a small MLP, like your Level 3 GPT but much narrower. Only 559K parameters.
- **Output head:** turns the core's 96 numbers into a score for each of the 32,768 tokens. 3.1M parameters, the same table as the input **embedding** (a **tied** embedding).
- **Per-layer embeddings (PLE):** an idea from Google's Gemma 3n. Besides the normal embedding, each token has a row of 6 x 128 = 768 extra numbers, 128 for each layer, added into the layer as it runs. That's a table of 32,768 tokens x 768 = 25.2M parameters, but each token reads only its own row. At 4 bits per number that's about 450 bytes per token, so it can stay in slow flash.

So "28.9M parameters" is true, but only 3.7M of them are actually read for each token.

**4-bit quantization:** after training, each weight is stored as a whole number from -7 to +7 (4 bits), with one scale number shared by each group of 128 weights. 28.9M parameters x 4 bits = about 14.9 MB. On the board, the core and head are unpacked once at start-up into **int8** (8-bit whole numbers) in PSRAM, so each token's maths is plain int8 x int8 multiply-adds.

**Why not your Level 3 model?** It has 51M parameters, half of them the GPT-2 token table (50,304 x 512). Even at 4 bits, its core alone is about 12 MB, all of it read for every token. At 60 MB/s from PSRAM that's 0.2 s per token at best, and it doesn't fit next to the table anyway. The rule of thumb for small chips: **time per token is about the bytes read per token divided by the memory speed.** Part A measures that speed on your board.

## Lessons from NeuroEvo that apply here
From the lab notebook, all from your ESP32-S3 work:
- **Measure speed on the board, not the PC.** The board prints its own tokens/s.
- **-O2 or -O3, not -Os.** Arduino's default `-Os` (make it small) is slower. The reference's `deploy.sh` builds with `-O3` (make it fast).
- **Use both cores.** The reference splits the output head across both cores (a second task pinned to core 0).
- **Watch int8 requantisation.** In NeuroEvo, esp-nn's int8 rounding broke the scores. Here, the reference checked its int8 activations: the error score changed by only 0.0003 (2.4793 to 2.4796) over 32,768 test tokens. `deploy.sh` also tests the int8 code on the PC before every flash (the "staging gate").
- **Suspect the USB cable first.** A charge-only or bad cable looks like a broken board.

## 0. Before you start
- Level 3 is done, and Ubuntu on Eli works with the venv from step 2.
- **Which board:** use the **spare N16R8, label C2E8** (the ESP-NOW stress-test sender), not the NeuroEvo gateway BAD4 or the screen board 8870. Flashing the model replaces the board's whole program and its partition table, so a NeuroEvo board would need reflashing afterwards.
- Plug it into Eli with a **data** USB cable, on the port marked **USB** (the chip's own USB, not COM/UART).
- Every terminal starts with:
```bash
cd ~/Local-LLM && git pull && source .venv/bin/activate
```

## Part A: tools and a board check

### 1. Install arduino-cli and the ESP32 core
**arduino-cli** is Arduino's official command-line tool: it compiles and uploads sketches without the Arduino IDE. The reference project uses it, so we use it too. The ESP32 part comes from Espressif's official **Arduino core** (`esp32:esp32`), which is built on ESP-IDF, Espressif's own framework. NeuroEvo uses the same core through PlatformIO.

```bash
mkdir -p ~/.local/bin
curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | BINDIR=~/.local/bin sh
arduino-cli version
```
If `arduino-cli: command not found`, close the terminal and open a new one (Ubuntu adds `~/.local/bin` to the path at login when it exists). I checked on 2026-12-17: the current version is 1.6.0.

Add Espressif's board list and install the core:
```bash
arduino-cli config init
arduino-cli config add board_manager.additional_urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core update-index
arduino-cli core install esp32:esp32@3.3.10
```
**Why 3.3.10 and not the newest (4.0.0):** the reference's measurements are with 3.3.10, and its code has a speed note tied to that version. 4.0 is a major change. Pin the version that's known to work; try newer ones later, one change at a time. The download is about 1 GB.

### 2. Let your user talk to the board, and find its port
On Ubuntu, serial ports belong to the `dialout` group:
```bash
sudo usermod -aG dialout $USER
```
**Log out and back in** (or reboot) for it to take effect. Then plug in the board and run:
```bash
ls -l /dev/serial/by-id/
```
You should see `usb-Espressif_USB_JTAG_serial_debug_unit_F8:5B:1B:8B:C2:E8-if00 -> ../../ttyACM0`. That long name never changes; the `ttyACM0` number can. Save it in a variable for this terminal:
```bash
export PORT=/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_F8:5B:1B:8B:C2:E8-if00
```
(If C2E8 isn't the board you use, copy your board's name from the `ls` output.)

### 3. Run the board check
`sketches/board_check/board_check.ino` prints what the chip says about itself and measures how fast it reads each kind of memory.

```bash
FQBN='esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashSize=16M,FlashMode=qio,PSRAM=opi,CPUFreq=240'
arduino-cli compile --fqbn "$FQBN" --build-property "compiler.optimization_flags=-O2" sketches/board_check
arduino-cli upload  --fqbn "$FQBN" -p "$PORT" sketches/board_check
arduino-cli monitor -p "$PORT" --config baudrate=115200
```
- The **FQBN** (fully qualified board name) tells arduino-cli the board and its settings. `PSRAM=opi` turns on the 8 MB PSRAM (it's off by default!). `FlashSize=16M` uses the whole flash. `USBMode=hwcdc,CDCOnBoot=cdc` makes the USB port the serial port.
- `--build-property ...=-O2` replaces Arduino's default `-Os` (see the NeuroEvo lessons above).
- Leave the monitor with **Ctrl+C**. The check repeats every 15 seconds.

You should see something like (speeds are my estimate; yours are the real ones):
```
=== Level 4 board check ===
chip    : ESP32-S3 rev 2, 2 cores, 240 MHz
flash   : 16.0 MB
PSRAM   : 8.0 MB (free 3.7 MB)
SRAM    : free 300 KB
read    : SRAM     500 MB/s
read    : PSRAM     60 MB/s
int8 MAC:     80 million per second (one core, plain C)
result  : OK, this board can hold the Level 4 model
```
I wrote this sketch and checked that it compiles and runs with stand-in headers on a PC, but I couldn't build it for the ESP32 on my machine. If it doesn't compile, paste me the error.

**Do the maths:** the model's head is 2.43 MB of int8 read per token. 2.43 MB / (your PSRAM MB/s) = the least time per token the head can take. With 60 MB/s that's 40 ms, and the reference measured 59 ms for the head. Note your numbers for the Results section.

**Part A is done** when the result line says OK.

## Part B: run the ready-made model

### 4. Get the reference code and uv
```bash
git clone https://github.com/slvDev/esp32-ai.git ~/esp32-ai
cd ~/esp32-ai
git checkout 52ebcbb
```
`52ebcbb` is the version I read for this guide (2026-09-23). Like nanoGPT, it lives in its own folder next to `~/Local-LLM`.

Its scripts use **uv**, a fast Python package tool, to run two small helper programs in their own throwaway environment. Install it with its official installer:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```
Open a new terminal afterwards (and redo the `cd ~/Local-LLM && ...` line, `cd ~/esp32-ai` and `export PORT=...`).

The download script in step 5 uses `hf`, Hugging Face's official command-line tool. Install it with uv (no account or login needed; the model is public):
```bash
uv tool install huggingface_hub
hf version
```
If `hf: command not found`, run `uv tool update-shell` and open a new terminal. The script also needs `shasum`, which Ubuntu normally has (if not: `sudo apt install libdigest-sha-perl`).

### 5. Download the model
```bash
cd ~/esp32-ai
scripts/fetch_model.sh tinystories
```
It downloads `model.bin` (14.9 MB) and `tokenizer.json` from Hugging Face, checks each file against a **SHA-256** fingerprint written in the script, and only then puts them in `artifacts/tinystories/`. Internet is needed for this step only; the board itself never uses the network.

### 6. Turn off the screen code
The sketch expects a small OLED screen wired to pins 18 and 46. You have none on this board, so switch it to serial only:
```bash
sed -i 's/#define USE_DISPLAY 1/#define USE_DISPLAY 0/' firmware/esp32_tinystories/esp32_tinystories.ino
grep -n "define USE_DISPLAY" firmware/esp32_tinystories/esp32_tinystories.ino
```
The `grep` should show `#define USE_DISPLAY 0`.

### 7. Build and flash
```bash
scripts/deploy.sh tinystories
```
`PORT` must be set (step 2): the script's default only finds Mac ports. It does, in order:
1. Writes `generated/vocab.h`, the table the board uses to turn token numbers back into text.
2. **Host gates:** compiles the same C inference code (`runtime/llm.h`) for the PC and checks it against the answers PyTorch gave for the same model. A bug shows up here, not on the board.
3. Compiles the sketch at `-O3`.
4. Prints the model's fingerprint (`expect : fp=...`), then writes the model into the flash **partition** named `model` (at address `0x110000`), then uploads the program.

The **partition table** (`firmware/esp32_tinystories/partitions.csv`) splits the 16 MB flash: 1 MB for the program, 14.9 MB for the model.

### 8. Watch it write
```bash
arduino-cli monitor -p "$PORT" --config baudrate=115200
```
Then press the board's **RST** button (it writes one story after each start). RST makes the board's USB port disappear for a moment, which closes the monitor. This loop reopens it by itself, fast enough to catch the start (stop it with Ctrl+C a few times, or close the terminal):
```bash
while true; do arduino-cli monitor -p "$PORT" --config baudrate=115200 --quiet; sleep 0.2; done
```
Start the loop first, then press RST. You should see something like:
```
=== ESP32-S3 PLE TinyLM ===
model: Vin=32768 Vout=25353 D=96 L=6 H=4 F=66 P=128  (mapped 15.6 MB)
...
build: bytes=14912348 fp=a9bdd778 sram=29320B psram=4.19MB
free: sram 294 KB | psram 3.74 MB

>>> Once upon a time, there was a little girl named Lily. ...

--- 200 tokens in 20.2 s ---
throughput: 9.88 tok/s   (94.9 ms/token)
profile ms/token: input 2.2 | attn 20.5 | ffn 6.4 | ple 6.4 | head 59.4
```
- `fp=` must match the `expect : fp=` line `deploy.sh` printed: it proves the board runs the file you flashed.
- `Vout=25353`: the model has room for 32,768 tokens, but its tokenizer ended up with only 25,353 (300 MB of children's stories don't have enough different words to fill the list). Only those rows of the head are computed, which saves time.
- The **profile** line shows where the time goes. The head is most of it: that's the PSRAM read speed from step 3 at work.
- The text is always the same because the board picks the single most likely next token every time (**greedy decoding**), with no randomness.

**Part B is done** when a story appears and you have its tokens/s. Send me the last three lines.

## Part C: train your own on Eli

### 9. Install the two extra packages and prepare the data
The reference's training code runs in your existing venv (the one with PyTorch on ROCm). Don't use `uv sync` for training: it would install a PyTorch for NVIDIA cards instead.
```bash
python -m pip install "tokenizers==0.23.1" tqdm
cd ~/esp32-ai
PYTHONPATH=src python -m research.tinystories.prepare --vocab 32768
```
`PYTHONPATH=src` lets Python find the model code in `src/` without installing anything. `tokenizers` is pinned to 0.23.1, the version the reference uses: 1.0.0 (December 2026) fails with `cannot import name 'trainers'`.

What it does (internet needed once; my estimate 10 to 30 minutes):
- Downloads the first 300 MB of TinyStories (the first version, not the V2 file from Level 3).
- Trains a **BPE** tokenizer with 32,768 tokens on it. Unlike GPT-2's 50,257, this vocabulary only has words that appear in children's stories.
- Turns the text into tokens: about 75 million.

Send me the last lines (token counts and `compression: ... bytes/token`).

### 10. Time it first
```bash
PYTHONPATH=src python -m research.tinystories.train --arm ple --vocab 32768 --d-model 96 --n-layers 6 --ple-dim 128 \
  --target-core 560000 --batch-size 16 --seq-len 256 --steps 50 --eval-every 25 --tag test
```
These are exactly the settings of the published model. It prints a line at steps 0, 25 and 49 with the elapsed seconds (the last number). Multiply to estimate 5,000 steps. Watch `nvtop` in a second terminal: the GPU should be busy (this code doesn't use bfloat16 or `torch.compile`, so it's simpler than nanoGPT but not as fast).

If the GPU stays idle or it's very slow, run `python ~/Local-LLM/scripts/check_gpu.py` again.

### 11. The real run
```bash
PYTHONPATH=src python -m research.tinystories.train --arm ple --vocab 32768 --d-model 96 --n-layers 6 --ple-dim 128 \
  --target-core 560000 --batch-size 16 --seq-len 256 --steps 5000 --seed 0 --tag eli
```
- `step 0` starts near **val 10.4** (random guessing among 32,768 tokens: ln(32,768) = 10.4).
- The published model ended at **perplexity about 11.4** (val about 2.43). **Perplexity** is e to the power of the loss: "it's as unsure as if it picked from 11 tokens". Yours should land close, from 11 to 12.
- Don't compare it with Level 3's val 1.167: a different tokenizer splits text differently, so the numbers mean different things. Compare the stories instead.
- The checkpoint is saved at the end to `runs/ple-eli-s0.pt`, with a `runs/ple-eli-s0.json` record of every evaluation.

### 12. Read its stories on Eli
```bash
PYTHONPATH=src python -m research.tinystories.sample --run runs/ple-eli-s0.pt \
  --tokenizer data/tinystories/vocab-32768/tokenizer.json
```

### 13. Export it to 4 bits, and keep the reference copy
The export overwrites `artifacts/tinystories/`, so back up the downloaded model first:
```bash
cp -r artifacts/tinystories artifacts/tinystories-reference
PYTHONPATH=src python -m research.tinystories.export ple-eli-s0 --tokenizer data/tinystories/vocab-32768/tokenizer.json
```
It writes `model.bin` (the 4-bit model, about 14.9 MB), `tokenizer.json`, and `golden.txt`: the scores PyTorch gives for a test input, which the host gate in `deploy.sh` checks the C code against.

### 14. Check the start text, then flash your model
The sketch starts every story with `PROMPT_IDS`, four token numbers for "Once upon a time" in the reference's tokenizer. Your tokenizer was trained the same way, so they should be the same, but check:
```bash
python -c "from tokenizers import Tokenizer; t = Tokenizer.from_file('artifacts/tinystories/tokenizer.json'); print(t.encode('Once upon a time').ids)"
grep -n "PROMPT_IDS\[\] =" firmware/esp32_tinystories/esp32_tinystories.ino
```
If the four numbers differ, put yours in the `PROMPT_IDS` line with a text editor. Then:
```bash
scripts/deploy.sh tinystories
arduino-cli monitor -p "$PORT" --config baudrate=115200
```
and press RST. Same shape, so the speed should be the same; the story will be different. To go back to the reference model: `ARTIFACTS=artifacts/tinystories-reference scripts/deploy.sh tinystories`.

**Level 4 is done** when your own model writes a story on the board, and you have its tokens/s and perplexity.

## Part D: experiments (optional, one at a time)
Each changes one thing, so you can see what it does. Give each run its own `--tag`.
- **Is PLE worth it?** Train `--arm baseline` with the same settings: no flash table, same core. The reference found PLE better by 0.098 in loss (perplexity 12.6 to 11.4). Does yours?
- **Train longer:** `--steps 20000`. The core is tiny, so more data helps only so much; see where the val loss stops falling.
- **Your own start text:** encode a new start (step 14's `python -c` line) and put it in `PROMPT_IDS`. Start plus story must fit in the model's context of 256 tokens (the training length); the sketch writes 200 new tokens.
- **Different Arduino core:** 4.0.0 instead of 3.3.10, and compare the tokens/s. Only after everything above works.
- Don't make the model wider without asking me first: the core must stay small enough for its scratch memory in SRAM, and a wider head means more PSRAM bytes per token.

## Where each part lives
The same parts as Level 3, in C this time. Open `runtime/llm.h` (about 560 lines, plain C, one file).

| Part | Where | What it does |
| --- | --- | --- |
| Model file layout | `llm.h`, `llm_load` | Reads the header (sizes) and points each tensor at its place in flash. Nothing is copied. |
| 4-bit weights | `llm.h`, `deq_row` and `matvec_q_range` | Unpacks two 4-bit numbers per byte and multiplies by the group's scale. |
| int8 path | `llm.h`, `quantize_act` and `matvec_i8_range` | Turns the activations into int8 once per token, then int8 x int8 into a 32-bit sum. |
| One token | `llm.h`, `llm_forward` | Embedding + PLE row, then for each layer: RMSNorm, attention with the **KV cache**, PLE gate, SwiGLU MLP; then the head. |
| Memory placement | `esp32_tinystories.ino`, `setup` | Copies the norms to SRAM, unpacks core and head to int8 in PSRAM, leaves the PLE table in flash. |
| Both cores | `esp32_tinystories.ino`, `worker_main` and `matvec_par` | Core 0 computes half of the head's rows while core 1 does the other half. |
| Generation loop | `esp32_tinystories.ino`, end of `setup` | Feed the start tokens, then pick the top-scoring token 200 times. |
| Training | `src/model.py`, `class TinyLM` | The PyTorch twin of `llm_forward`. |
| 4-bit export | `research/tinystories/export.py` | Quantizes, writes `model.bin` and the golden test. |

## If something goes wrong
- **No `/dev/serial/by-id/` entry, or "write timeout":** try another USB cable first (data, not charge-only), then the other USB port on the board, then hold **BOOT**, press **RST**, release **BOOT** to force download mode.
- **`Permission denied` on the port:** step 2's `dialout` group needs a log out and back in. Check with `groups`: it must list `dialout`.
- **Upload fails right after plugging in:** Ubuntu's ModemManager sometimes probes new serial ports for a few seconds. Wait 10 seconds and retry.
- **Board check says PSRAM 0 MB:** `PSRAM=opi` is missing from the FQBN, or the board isn't an R8.
- **`FATAL: required PSRAM allocation failed`** on the model: same cause, or a different `FQBN`. Use `deploy.sh`, which sets it.
- **`missing: hf`** or **`missing: shasum`** from `fetch_model.sh`: see the end of step 4.
- **`bad model magic` or `model partition not found`:** the model wasn't written. Run `deploy.sh` again and read its output for a `failed:` line.
- **`FATAL: tokenizer/model mismatch`:** `vocab.h` and the model come from different tokenizers. `deploy.sh` regenerates `vocab.h` from `artifacts/tinystories/tokenizer.json`; check that the folder holds the files of one model.
- **The story is nonsense from the first word on your own model:** `PROMPT_IDS` doesn't match your tokenizer (step 14).
- **Training on the CPU** (GPU idle in `nvtop`): the venv must be active (`(.venv)` in the prompt). `No module named model`: `PYTHONPATH=src` must be on the same line, run from `~/esp32-ai`.
- **`tokenizer ... does not match`** from sample or export: you passed a different `tokenizer.json` than the one the run trained with. Use `data/tinystories/vocab-32768/tokenizer.json`.
- Anything else: paste the full message.

## Sources
- [slvDev/esp32-ai](https://github.com/slvDev/esp32-ai) (MIT): `README.md`, `RESULTS.md`, `firmware/esp32_tinystories/README.md`, `research/tinystories/README.md`, read at commit 52ebcbb on 2026-12-17.
- [PocketGPT, mmm1712/Local_AI_esp32](https://github.com/mmm1712/Local_AI_esp32) (MIT) and its [hackster page](https://www.hackster.io/marinmandarinegirl/i-trained-my-own-30m-parameter-ai-to-run-on-an-esp32-898629).
- [Gemma 3n overview](https://ai.google.dev/gemma/docs/gemma-3n) (per-layer embeddings).
- [Arduino CLI installation](https://docs.arduino.cc/arduino-cli/installation) and [Espressif's Arduino core](https://github.com/espressif/arduino-esp32).
- [TinyStories paper](https://arxiv.org/abs/2305.07759) and [dataset](https://huggingface.co/datasets/roneneldan/TinyStories) (CDLA-Sharing-1.0).
- Andrej Karpathy's [llama2.c](https://github.com/karpathy/llama2.c), which the reference credits for running a small model in plain C.

## Results
To fill in after the runs.

Part A, board check, run on 2026-12-17 (board C2E8):
- ESP32-S3 rev 2, 2 cores, 240 MHz. Flash 16.0 MB, PSRAM 8.0 MB.
- SRAM read 318 MB/s, PSRAM read 61 MB/s, int8 MAC 30 million per second (one core, plain C).

Part B, ready-made model, run on 2026-12-17:
- fp=a9bdd778, matches deploy.sh.
- 10.42 tokens/s, 93.9 ms per token. Profile: input 2.0, attention 20.5, FFN 6.4, PLE 6.3, head 58.6 ms. The head's floor from the PSRAM speed is 2.43 MB / 61 MB/s = 40 ms.
- First sentence: "Once upon a time, there was a little girl named Lily. She loved to play outside in the sunshine." Later it repeats itself ("a big tree with a tree").

Part C, own model, run on 2026-12-17:
- Needed `tokenizers==0.23.1`: version 1.0.0 fails with `cannot import name 'trainers'`.
- Data: 74,877,070 train tokens, 376,266 val tokens, 4.18 bytes per token. The tokenizer trained in about 15 seconds.
- Model: core 558,368, stream 3,145,728, table 25,165,824, total 28,869,920.
- Training: 5,000 steps (20.5M tokens) in 151 s on the RX 9070 XT. Train loss 2.2865, val loss 2.4339, **perplexity 11.40** (published model: 11.41).
- Sample on Eli (temperature 0.8): a complete story about Lily and her toy car, with slips like "toy toy" and "pretty and pretty".
- On the board: fp=88846743 (different from the reference, so it's my model), **10.43 tokens/s, 93.9 ms per token**, same profile as the reference (same shape, same speed).
- First sentence: "Once upon a time, there was a little girl named Lily. She loved to play outside and explore the world around her." Greedy decoding then falls into a loop ("I didn't mean to hurt you." over and over).

Level 4 done.
