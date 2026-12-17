# Level 2: make a local model answer from my own notes

Goal: ask gpt-oss-20b a question on Eli and get an answer that comes from **my notes**, with the file it came from, fully offline. Part A takes 10 minutes and needs no code. Part B takes an evening and shows every part from the inside. Part C points it at real notes, safely.

This guide uses **made-up test notes** only ([scripts/test_notes/](../scripts/test_notes/)). Real notes, and anything from work or clients, never go in this repo.

Words in **bold** the first time are in [glossary.md](glossary.md).

## Which way: RAG or LoRA?

The brief names two ways. **RAG** (*retrieval-augmented generation*): before answering, a small program searches my notes and pastes the best pieces into the prompt. **LoRA**: train a small add-on to a model on my notes, so the knowledge goes into the weights.

| | RAG | LoRA |
| --- | --- | --- |
| Learns *facts* from my notes (a temperature, a date, a setting) | ✅ Reliably: it reads them at answer time | 🔶 Poorly: facts blur, and it can **hallucinate** with confidence |
| Says where an answer came from | ✅ Yes, by file name | ❌ No |
| When notes change | Re-index: seconds | Train again: an hour or more |
| Training | None | PyTorch on Ubuntu, hours of setup and runs |
| Data needed | The notes as they are | Hundreds of example question/answer pairs, written or generated |
| Changes the *style* (my tone, my report format) | A little, through the prompt | ✅ Yes, this is what it's good at |
| Model | Any, including gpt-oss-20b in LM Studio on Windows (162 tok/s) | A smaller model (about 1-4B) trained on Ubuntu, then converted to run in LM Studio |
| Privacy | Notes stay files on disk, sent only to the local model | Notes end up *inside* the trained file: never share that file |

**Recommendation: RAG first.** The goal "the model knows my notes" is about facts: what I measured, which setting, what went wrong last time. RAG does exactly that, shows its source so I can check it, works with the fast model I already have, and needs no training. LoRA is the right tool later if I want the model to *write like me* (report style, wording), and it combines with RAG: LoRA for the voice, RAG for the facts. Part D at the end says when and how.

## 0. Before you start
- Level 1 is done: LM Studio on **Windows** runs gpt-oss-20b on the GPU with the Vulkan engine.
- The mini harness worked ([harness-comparison.md](harness-comparison.md), section 2), so Python (`py`) and the repo are on Windows too.
- In the repo folder: `git pull`, to get this guide, `scripts/notes_rag.py` and `scripts/test_notes/`.

Everything here runs on Windows, because LM Studio is there. Commands use `py` and back-slashes; on Ubuntu it would be `python3` and slashes.

## Part A: no code, LM Studio's own document chat (10 minutes)

LM Studio can already read a file you attach to a chat. If the file fits in the **context**, it pastes the whole file into the prompt; if it's too long, it switches to RAG and pastes only the parts that match ([LM Studio docs: Chat with Documents](https://lmstudio.ai/docs/app/basics/rag)). It takes `.txt`, `.pdf` and `.docx`.

1. Load gpt-oss-20b. Start a **new chat** and ask:
   `What tip temperature do I use for lead-free solder on the bench 2 station?`
   It doesn't know your bench, so it gives a general answer (often 350-400 °C) or guesses.
2. Start another new chat. Attach `scripts\test_notes\soldering-station.md` (the paperclip button, or drag the file into the message box). LM Studio may only show `.txt`: if so, copy the file to `soldering-station.txt` first. Ask the same question.
3. **You should see:** 345 °C with the 2.4 mm chisel tip. That number exists only in the test note, so the answer came from the file.

That's RAG in one click. Its limits: one chat at a time, you choose the files by hand, and you can't see what it picked. Part B builds the same thing yourself, for a whole folder.

## Part B: your own RAG in one small script (an evening)

[scripts/notes_rag.py](../scripts/notes_rag.py) is about 100 lines, standard-library Python, nothing to install, same style as the mini harness. It does three things:

1. **index**: cuts every `.txt` and `.md` note into **chunks** of about 800 characters, and turns each chunk into an **embedding**: a list of 768 numbers that stands for what the text is *about*. Texts about the same thing get numbers that point the same way.
2. **search**: turns the question into an embedding too, and scores every chunk by **cosine similarity** (1.0 = same direction, 0 = unrelated). The top 4 win.
3. **answer**: pastes those 4 chunks into the prompt, with the rule "answer from these notes only, name the file, or say *Not in my notes*", and asks gpt-oss-20b.

The embeddings come from a second, tiny model: an **embedding model**. It doesn't chat; it only turns text into numbers.

### B1. Get the embedding model
1. LM Studio > **Discover** (magnifying glass). Search `nomic-embed-text-v1.5`, and download the GGUF version from `nomic-ai` (about 84 MB). LM Studio may already have it built in: check **My Models** first.
2. **Model Server** page > server on (as for the mini harness). Load **both** gpt-oss-20b and the embedding model. The embedding model is small: VRAM goes up by well under 1 GB.
3. Open `http://127.0.0.1:1234/v1/models` in a browser. **You should see** two IDs, like `gpt-oss-20b` and `text-embedding-nomic-embed-text-v1.5`. Those are the script's defaults. If yours differ, add `--model <id>` to `ask`, or `--embed-model <id>` to `index`.

Why nomic-embed-text v1.5: open (Apache-2.0), small, runs offline in LM Studio, and good at English search. It was trained with a label in front of each text (`search_document:` for notes, `search_query:` for questions); the script adds them for you.

### B2. Index the test notes
```
py scripts\notes_rag.py index scripts\test_notes
```
**You should see** something like:
```
5 notes -> 5 chunks -> 768 numbers each, in 0.4 s. Saved C:\Users\<you>\notes_rag_index.json
```
The test notes are short, so each note is one chunk. The index file is saved in your **home folder**, not in the repo, because with real notes it holds their text. Indexing another folder later replaces it.

### B3. Look at the search on its own
```
py scripts\notes_rag.py search "What tip temperature for lead-free solder?"
```
**You should see** the four best chunks with their scores, soldering first:
```
  0.7..  soldering-station.md: # Soldering station (bench 2)
  0.5..  ...
```
(Your exact numbers will differ. What matters is that the right note is clearly on top.)
Try a question with *different words* than the note, such as `"how hot should the iron be"`. It still finds the soldering note: the embedding matches meaning, not exact words. That's the difference from Windows search or `grep`.

### B4. Ask, with and without notes
```
py scripts\notes_rag.py ask "How long did the Heron battery last, and what fixed the jumpy readings?"
py scripts\notes_rag.py ask --no-notes "How long did the Heron battery last, and what fixed the jumpy readings?"
```
**With notes, you should see** the chunks it found, then an answer like *41 days [heron-sensor.md] ... the median of 7 readings [heron-sensor.md]*. **Without notes** the model has never heard of Heron: it says so, or makes something up. That second answer is a **hallucination**, and it's why the sources in brackets matter.

### B5. A question the notes can't answer
```
py scripts\notes_rag.py ask "What firmware version is on the Grebe gateway?"
```
The notes name Grebe but not its firmware. **You should see** *Not in my notes*. If it invents a version instead, write that down: it's the most important thing to know about a RAG setup before trusting it.

### B6. Score it: five questions
Make a small test, like a validation set in Level 3. Ask these, and tick each answer that is right *and* names the right file:

| # | Question | Right answer |
| --- | --- | --- |
| 1 | What hydration was my best loaf? | 72 % (bread-log.txt) |
| 2 | Which steps do I calibrate the thickness gauge on? | 5 mm and 20 mm, check on 10 mm (ndt-practice-notes.md) |
| 3 | Why shouldn't I use the wet sponge? | It cools the tip and cracks the plating (soldering-station.md) |
| 4 | How high is the Heron sensor mounted? | 12 cm above the full line (heron-sensor.md) |
| 5 | What's the bread starter called? | Bubbles (bread-log.txt) |

5/5 is the target. If one fails, run `search` with the same question: if the right note isn't in the top 4, the search is the problem; if it is, the chat model is.

## Part C: your own notes, safely

1. Put the notes in a folder **outside** the repo, e.g. `C:\Users\<you>\Documents\my-notes`. Only `.txt` and `.md` are read. For PDF or Word files, use Part A, or save them as text first.
2. Check it stays offline: **unplug the network cable / turn Wi-Fi off**, then run the commands. Everything still works, because the script only talks to `127.0.0.1` (this PC). That's the proof that no note leaves Eli.
3. Index and ask:
   ```
   py scripts\notes_rag.py index C:\Users\<you>\Documents\my-notes
   py scripts\notes_rag.py ask "..."
   ```
4. When notes change, run `index` again.
5. Never commit real notes or the index file. The index lives in your home folder for that reason; `git status` in the repo should stay clean.

Tips when results are poor:
- Notes split by blank lines search better: one topic per paragraph.
- Ask with the words your notes use (LM Studio's docs give the same tip).
- Change `TOP_K` (more chunks in the prompt) or `CHUNK_CHARS` at the top of the script. With gpt-oss-20b at 8K context, up to about 15 chunks fit.

## Part D: later, LoRA for style (not now)

Do this only if RAG answers have the right facts but the wrong *voice*, e.g. you want answers in your own report format. Rough plan, to be its own guide:
- On Ubuntu, in the Step 2 PyTorch ROCm venv: Hugging Face `transformers` and `peft` (the official LoRA library).
- A small open model, about 1-4B parameters, so training fits in 16 GB without tricks.
- A few hundred examples of "question → answer in my style", made from test text first.
- Convert the result to GGUF and load it in LM Studio, then keep RAG in front of it for facts.

The model file it produces contains what it learned from the notes, so it stays on Eli like the notes themselves.

## Results on Eli

Run on 2026-12-17 (Windows, LM Studio, gpt-oss-20b + nomic-embed-text v1.5, the made-up test notes). Karl's summary: **every RAG step worked as the guide describes.**

| Check | Result |
| --- | --- |
| Parts A and B, all steps | ✅ Worked as described |
| B6: five test questions | ✅ Passed |
| Time per `ask` (search + answer) | About 1 s |

About one second per question means the extra search costs almost nothing: the embedding of the question and the cosine scores take a few milliseconds, and most of the time is gpt-oss-20b writing the answer at ~160 tokens/s.

**Not done yet:** Part C (real notes) and Part D (LoRA, optional, for style only).

Before the Eli run, the script was also tested against a fake server that answers like LM Studio: wrong model ID, server off, and chunking of long notes give the right messages.
