"""
Prepare the TinyStories dataset for nanoGPT (Level 3, part B).

Downloads TinyStoriesV2-GPT4 (train 2.2 GB, valid 22 MB) from Hugging Face
once, turns the text into GPT-2 tokens with tiktoken, and writes
train.bin and val.bin in the folder nanoGPT's train.py reads.

Usage (inside the venv):
    python scripts/prepare_tinystories.py ~/nanoGPT/data/tinystories

Needs internet only for this step. Training and sampling run offline.
Dataset license: CDLA-Sharing-1.0 (roneneldan/TinyStories on Hugging Face).
"""
import os
import sys
import urllib.request

import numpy as np

BASE_URL = "https://huggingface.co/datasets/roneneldan/TinyStories/resolve/main/"
FILES = {
    "train": "TinyStoriesV2-GPT4-train.txt",
    "val": "TinyStoriesV2-GPT4-valid.txt",
}
SEPARATOR = "<|endoftext|>"   # the line between two stories in these files
CHUNK_CHARS = 50_000_000      # read about 50 MB of text at a time to keep RAM low


def download(url, path):
    if os.path.exists(path):
        print(f"already have {os.path.basename(path)}")
        return
    print(f"downloading {os.path.basename(path)} ...")
    tmp = path + ".part"

    def progress(blocks, block_size, total):
        done = blocks * block_size
        if total > 0:
            print(f"\r  {done / 1e6:,.0f} of {total / 1e6:,.0f} MB", end="", flush=True)

    urllib.request.urlretrieve(url, tmp, progress)
    print()
    os.replace(tmp, path)


def read_stories(path):
    """Yield lists of stories, a chunk at a time, split on the separator line."""
    leftover = ""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        while True:
            text = f.read(CHUNK_CHARS)
            if not text:
                break
            parts = (leftover + text).split(SEPARATOR)
            leftover = parts.pop()  # may be a story cut in half: keep for next chunk
            yield [p.strip() for p in parts if p.strip()]
    if leftover.strip():
        yield [leftover.strip()]


def tokenize(txt_path, bin_path, enc):
    eot = enc.eot_token  # token 50256: "end of story", so the model learns where stories stop
    total_tokens = 0
    total_stories = 0
    tmp = bin_path + ".part"
    with open(tmp, "wb") as out:
        for stories in read_stories(txt_path):
            token_lists = enc.encode_ordinary_batch(stories, num_threads=os.cpu_count() or 4)
            for ids in token_lists:
                ids.append(eot)
            ids = np.fromiter((t for ids in token_lists for t in ids), dtype=np.uint16)
            ids.tofile(out)
            total_tokens += len(ids)
            total_stories += len(stories)
            print(f"\r  {total_stories:,} stories, {total_tokens:,} tokens", end="", flush=True)
    print()
    os.replace(tmp, bin_path)
    return total_tokens


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    out_dir = os.path.expanduser(sys.argv[1])
    os.makedirs(out_dir, exist_ok=True)

    import tiktoken
    enc = tiktoken.get_encoding("gpt2")  # GPT-2's tokenizer: 50,257 different tokens

    for split, name in FILES.items():
        txt_path = os.path.join(out_dir, name)
        download(BASE_URL + name, txt_path)
        bin_path = os.path.join(out_dir, f"{split}.bin")
        if os.path.exists(bin_path):
            print(f"already have {split}.bin")
            continue
        print(f"tokenizing {split} ...")
        n = tokenize(txt_path, bin_path, enc)
        print(f"{split}.bin: {n:,} tokens ({os.path.getsize(bin_path) / 1e6:,.0f} MB)")

    print("done. Example of how text becomes tokens:")
    example = "Once upon a time, there was a little cat."
    ids = enc.encode_ordinary(example)
    print(f"  {example!r}")
    print(f"  -> {ids}")
    print(f"  -> {[enc.decode([i]) for i in ids]}")


if __name__ == "__main__":
    main()
