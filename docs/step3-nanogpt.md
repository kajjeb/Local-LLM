# Step 3 (Level 3): build a small GPT from scratch with nanoGPT

Goal: train a GPT on Eli's GPU, starting from random weights, and watch it learn to write. Part A takes about half an hour and makes fake Shakespeare. Part B takes an evening and makes short children's stories, and is the warm-up for Level 4 (the ESP32-S3 model).

It won't be smart. The point is to see every part of an LLM: the **tokenizer**, **attention**, the training loop, and **sampling**.

Words in **bold** the first time are in [glossary.md](glossary.md).

## What nanoGPT is, and why this one
[nanoGPT](https://github.com/karpathy/nanoGPT) is Andrej Karpathy's small GPT code: `model.py` (the network, about 330 lines) and `train.py` (the training loop, about 340 lines). It goes with his video [Let's build GPT: from scratch, in code, spelled out](https://www.youtube.com/watch?v=kCc8FmEb1nY).

- **License:** MIT. Free to use, change and share; keep the copyright notice.
- **Dated:** the last code change was December 2024. In November 2025 Karpathy marked it deprecated and pointed to [nanochat](https://github.com/karpathy/nanochat), which builds a whole ChatGPT-style pipeline and is aimed at much bigger GPUs. For learning the parts, nanoGPT is still the clearer read, and it matches the video.
- **Does the old code still work?** I checked on 2026-12-16 with Python 3.14.6 and PyTorch 2.15.0 (on CPU, as my test machine has no AMD GPU): preparing the data, training, resuming and sampling all work with no code changes. You'll see one harmless `FutureWarning` about `torch.cuda.amp.GradScaler`; ignore it (on Eli it's switched off anyway, see the bfloat16 note in step 5).
- **What I couldn't test:** the two GPU speed-ups on the RX 9070 XT, `torch.compile` and fast attention. Step 5 tests them and has a fallback.

## 0. Before you start
Step 2 is done ([step2-pytorch-rocm.md](step2-pytorch-rocm.md)): Ubuntu boots, and `scripts/check_gpu.py` shows the GPU. Every terminal below starts with:
```bash
cd ~/Local-LLM && git pull && source .venv/bin/activate
```
The prompt starts with `(.venv)`. `git pull` fetches the files this guide adds.

In Ubuntu **Settings > Power**, set **Automatic Suspend** to Off, so a long run isn't paused when you walk away.

## 1. Get nanoGPT
```bash
git clone https://github.com/karpathy/nanoGPT.git ~/nanoGPT
cd ~/nanoGPT
git checkout 3adf61e
```
`3adf61e` is the last commit (November 2025), so you get exactly the code I tested. nanoGPT lives in its own folder, next to `~/Local-LLM`, not inside it.

## 2. Install the extra packages
```bash
python -m pip install requests tiktoken
sudo apt install build-essential python3.14-dev nvtop
```
- `requests` downloads the Shakespeare text. `tiktoken` is OpenAI's GPT-2 tokenizer, used in part B.
- `build-essential` (the C compiler) and `python3.14-dev` (Python's header files) are needed by `torch.compile` in step 5. It builds small GPU programs on your PC the first time it runs.
- `nvtop` shows the GPU's load and VRAM in a terminal, like Task Manager. Despite the name, it works with AMD cards.

nanoGPT's README also lists `transformers`, `datasets` and `wandb`. You don't need them here. **wandb** is an online logging service with an account, so it stays off (`wandb_log = False`, the default).

## 3. Part A: prepare the Shakespeare data
```bash
cd ~/nanoGPT
python data/shakespeare_char/prepare.py
```
You should see:
```
length of dataset in characters: 1,115,394
all the unique characters:
 !$&',-.3:;?ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz
vocab size: 65
train has 1,003,854 tokens
val has 111,540 tokens
```
This is the simplest possible **tokenizer**: each of the 65 characters gets a number (a = 39, b = 40, ...), and the whole text becomes one long list of numbers in `train.bin` and `val.bin`. 90% is for training; the last 10% (**validation** data) is kept aside to check whether the model learned Shakespeare in general or just memorised the training part.

This is the only internet step in part A. Training and sampling run offline.

## 4. First GPU run: a short test
```bash
python train.py config/train_shakespeare_char.py --compile=False --max_iters=500 --log_interval=1 --out_dir=out-test
```
Leave `nvtop` running in a second terminal to watch the GPU work.

What you should see:
- `number of parameters: 10.67M`: the model is about 10.7 million **parameters**.
- `step 0: train loss 4.2..., val loss 4.2...`. That's the random starting point: with 65 equally likely characters the loss is ln(65) = 4.17. See "Loss and NeuroEvo's fitness" below.
- One `iter` line every 10 steps, with the loss falling and the time per step in ms.
- By step 500, val loss around 1.6 to 1.8.

Note the `time ...ms` on the iter lines. This first test runs without `torch.compile`, so you have a speed to compare in step 5. Ignore the `mfu` number: it compares your speed to an NVIDIA A100's peak, not to the RX 9070 XT.

**Why `--log_interval=1`:** the GPU works in the background while Python races ahead queuing work. nanoGPT only waits for the GPU on the lines it prints, and it reads the clock *before* that wait. With the default (print every 10th step) the `time` shows only how fast Python queues work, which looks far too fast (and `mfu` can show impossible values like 80%). Printing every step makes each `time` include the GPU's real work.

## 5. The full Shakespeare run
```bash
python train.py config/train_shakespeare_char.py
```
Same as step 4, but with `torch.compile` on and 5,000 steps.

- At the start it prints `compiling the model...` and sits for a minute or two while it builds GPU code. That's normal.
- The `time ...ms` here is not the real speed (see the note in step 4). Time the whole run instead with a clock, or check the real speed afterwards with:
  ```bash
  python train.py config/train_shakespeare_char.py --max_iters=200 --log_interval=1 --eval_interval=1000 --out_dir=out-speed
  ```
  and compare its `time` with step 4. Note both numbers for the Results section.
- Expected total: about 5 to 15 minutes (my estimate; Karpathy's A100 takes 3).
- Expected end: **val loss about 1.47**. The train loss goes lower than the val loss near the end: that's **overfitting**, the model starting to memorise. The config only saves a **checkpoint** when the val loss improves, so you keep the best one.

nanoGPT picks **bfloat16** by itself when the GPU supports it, which the RX 9070 XT does. That halves memory use and speeds things up.

If `torch.compile` fails (a long error mentioning `triton`, `inductor` or `hip`), run without it. Everything still works, just slower:
```bash
python train.py config/train_shakespeare_char.py --compile=False
```
and paste me the first and last 20 lines of the error. If you see a warning that mentions `TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL`, PyTorch is telling you it fell back to slower attention on this chip. Paste it too. It doesn't stop the run.

## 6. Make it write
```bash
python sample.py --out_dir=out-shakespeare-char
```
It prints 10 samples of 500 characters, separated by `---------------`. Expect something like:
```
ANGELO:
And cowards it be strawn to my bed,
And thrust the gates of my threats,
Because he that ale away, and hang'd
An one with him.
```
Names, line breaks and the play layout are right; the meaning is not. It learned all that from 1 MB of text, one character at a time, with no idea what a word is.

Try a start text and a different **temperature**:
```bash
python sample.py --out_dir=out-shakespeare-char --start="ROMEO:" --num_samples=3 --temperature=0.5
python sample.py --out_dir=out-shakespeare-char --start="ROMEO:" --num_samples=3 --temperature=1.2
```
Low temperature: safer, more repetitive. High: more creative, more nonsense.

**Part A is done** when the val loss is near 1.5 and the samples look like a play.

## 7. Find the parts in the code
Open the files in a text editor (or VS Code) and find each part. This is the "see every part" goal.

| Part | Where | What it does |
| --- | --- | --- |
| Tokenizer | `data/shakespeare_char/prepare.py`, `stoi` and `itos` | Characters to numbers and back. |
| **Embedding** | `model.py`, `wte` and `wpe` in `GPT.__init__` | Turns each token number into a list of 384 numbers, plus one for its position. |
| Attention | `model.py`, `class CausalSelfAttention` | Each position looks back at earlier ones and picks what matters. "Causal" = it can't look ahead. |
| MLP | `model.py`, `class MLP` | A small 2-layer network, like NeuroEvo's, applied at each position. |
| Block | `model.py`, `class Block` | Attention + MLP. The config stacks 6 of them (`n_layer = 6`). |
| Loss | `model.py`, `F.cross_entropy` in `GPT.forward` | How surprised the model was by the real next character. |
| Training loop | `train.py`, from `while True:` | Get a batch, compute the loss, backprop, optimizer step, repeat. |
| Sampling | `model.py`, `def generate` | Predict the next token, pick one at random by probability, add it, repeat. |

Karpathy's video builds these same pieces from an empty file, in the same order.

## Loss and NeuroEvo's fitness
Both are a single number that says how good the network is. NeuroEvo's fitness goes **up** and is improved by evolution: try random changes, keep the best. Here the loss goes **down** and is improved by backprop: work out exactly which way to nudge every one of the 10.7M weights, and nudge all of them a little, every step.

The loss used is **cross-entropy**: on average, how surprised the model is by the real next token. A model guessing at random among 65 characters scores ln(65) = 4.17, which is exactly where step 0 starts. 1.47 means it's down to about e^1.47 ≈ 4.3 likely choices per character instead of 65.

Evolution with 10.7M weights would be hopeless: random changes almost never help. Backprop is why LLMs can be trained at all.

## 8. Part B: TinyStories, sized for 16 GB
Now a model 5 times bigger, on 2 GB of real text, with a real tokenizer.

- **Data:** [TinyStories](https://huggingface.co/datasets/roneneldan/TinyStories) (Microsoft Research, 2023): millions of short stories in simple English, written by GPT-4. License CDLA-Sharing-1.0 (free to use; if you share the data itself, share it under the same license). Downloads without an account. It's the same dataset the Level 4 ESP32 model was trained on.
- **Tokenizer:** GPT-2's (`tiktoken`), with 50,257 tokens: whole words and word pieces instead of characters.
- **Model:** about 51M parameters: 8 layers, 512 numbers wide, 512 tokens of context. Settings and comments are in [configs/train_tinystories_eli.py](../configs/train_tinystories_eli.py). About half the parameters are the token table (50,304 tokens x 512); Level 4 will need a smaller vocabulary to fit the ESP32.

Prepare the data (internet needed once; 2.2 GB download, then about 10 to 30 minutes of tokenizing):
```bash
cd ~/Local-LLM
python scripts/prepare_tinystories.py ~/nanoGPT/data/tinystories
```
It shows the download, then a running count of stories and tokens. At the end it prints `train.bin: ... tokens` (I expect roughly 500 million) and an example of a sentence split into GPT-2 tokens, so you can see what a token is. Send me the token counts.

Disk use: about 2.3 GB of text and 1 GB of `.bin` files, plus about 0.6 GB per checkpoint.

## 9. Time it before the long run
```bash
cd ~/nanoGPT
python train.py ~/Local-LLM/configs/train_tinystories_eli.py --max_iters=50 --log_interval=1 --eval_interval=1000 --out_dir=out-ts-test
```
(If step 5 needed `--compile=False`, add it here and in step 10 too.)

- `step 0: ... loss 10.9`: random guessing among 50,304 tokens, ln(50,304) = 10.8.
- Note the `time ...ms` of the last iter lines. Each step handles 65,536 tokens. Multiply by 10,000 steps for the full run: 1,000 ms per step means about 3 hours.
- Watch VRAM in `nvtop`. It should stay well under 16 GB.

If it says `out of memory` (`HIP out of memory` or `OutOfMemoryError`), halve the batch and double the accumulation; the result is the same, just slower:
```bash
... --batch_size=16 --gradient_accumulation_steps=8
```
If the full run would take more than one evening, send me the ms per step and I'll size it down.

## 10. The long run
```bash
python train.py ~/Local-LLM/configs/train_tinystories_eli.py
```
- Every 500 steps it prints `train loss` and `val loss` and saves a checkpoint to `out-tinystories`.
- Expect the val loss to fall fast to about 2.5, then slowly toward 1.5 or lower (my estimate for this size).
- Stop any time with **Ctrl+C**. Continue later from the last checkpoint with:
```bash
python train.py ~/Local-LLM/configs/train_tinystories_eli.py --init_from=resume
```
You can check samples (step 11) from any saved checkpoint, even mid-run, from a second terminal.

## 11. Read its stories
```bash
python sample.py --out_dir=out-tinystories --start="Once upon a time" --num_samples=3 --max_new_tokens=300
```
After a few thousand steps you should get short, mostly grammatical stories with names, a small problem and a happy ending. Text after `<|endoftext|>` is the model starting a new story.

**Level 3 is done** when you have Shakespeare samples (part A) and TinyStories samples (part B), and you can point to each part of the table in step 7.

## If something goes wrong
- `ModuleNotFoundError: No module named 'requests'` (or `tiktoken`): the venv isn't active, or step 2 was skipped. Run `source ~/Local-LLM/.venv/bin/activate` and redo step 2.
- `torch.compile` errors: see step 5. Run with `--compile=False`.
- Training is very slow (seconds per step in part A): PyTorch may be on the CPU. Rerun `python ~/Local-LLM/scripts/check_gpu.py`.
- `HIP out of memory`: close other GPU programs, then use the smaller batch from step 9.
- The val loss stops falling and goes up while the train loss keeps falling: overfitting. Normal in part A; the best checkpoint is kept.
- Anything else: paste the full error message.

## Sources
- [karpathy/nanoGPT](https://github.com/karpathy/nanoGPT) (MIT license; deprecation note in its README, November 2025)
- [Let's build GPT: from scratch, in code, spelled out](https://www.youtube.com/watch?v=kCc8FmEb1nY) (Karpathy's video)
- [roneneldan/TinyStories](https://huggingface.co/datasets/roneneldan/TinyStories) (dataset and license) and the paper [TinyStories: How Small Can Language Models Be and Still Speak Coherent English?](https://arxiv.org/abs/2305.07759)

## Results
To fill in after the run:
Part A, run on 2026-12-15:
- Step 4, no compile: 5.70 ms per step as printed (every 10th step, so not the real GPU time; to recheck with `--log_interval=1`).
- Step 5, with compile: 4.00 ms as printed (peaks 4.86), same caveat. Real speed, measured with `--log_interval=1`: **31 ms per step** (about 37 TFLOPS by nanoGPT's estimate, shown as mfu 12% of an A100). So the 5,000 steps take about 2.5 minutes plus the evaluations.
- Best val loss about 1.47, around steps 1750 to 2250; best checkpoint saved at step 1750. Then overfitting: at step 5000 train loss 0.626, val loss 1.706.
- Sample: looks like a play (names in capitals, line breaks, verse).

Part B, run on 2026-12-16:
- train.bin: 541,469,395 tokens from 2,717,495 stories (1,083 MB). The run read about 655M tokens, 1.2 passes.
- 450 ms per step (measured with `--log_interval=1`), so 10,000 steps took about 1 h 20 min. No out-of-memory.
- Loss: 10.9 at step 0, 7.1 at step 50, and at step 10,000 **train 1.138, val 1.167**. Train and val stayed close: no overfitting, unlike part A.
- Sample (start "Once upon a time"): a complete story about a boy, Tim, and a girl, Sue, whose toy kayak blows away and is brought back by a bird. It then wrote `<|endoftext|>` and began a new story. Its limit shows in the next one: "They played with the stick and the stick all day."

Level 3 done.
