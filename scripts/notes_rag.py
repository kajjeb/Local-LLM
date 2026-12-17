"""
notes_rag.py: a small RAG (retrieval-augmented generation) over a folder of notes.

RAG = the model looks things up in your notes before it answers. No training.
Three parts, all visible in this file:
  1. index: cut each note into chunks, turn each chunk into an embedding
     (a list of 768 numbers that stands for its meaning), save them to a file.
  2. search: turn the question into an embedding too, and find the chunks whose
     numbers point the same way (cosine similarity).
  3. answer: paste the best chunks into the prompt, ask the chat model to answer
     only from them and to name its sources.

It talks only to LM Studio's local server (127.0.0.1:1234), so it works offline.
Standard library only: nothing to install.

    python3 scripts/notes_rag.py index scripts/test_notes
    python3 scripts/notes_rag.py ask "What tip temperature for lead-free solder?"
    python3 scripts/notes_rag.py ask --no-notes "same question"   # compare without RAG
    python3 scripts/notes_rag.py search "same question"           # only show the chunks found

The index file holds the text of your notes. It is saved in your home folder,
outside the repo, so it can't be committed by mistake. One index at a time:
indexing another folder replaces it.
"""

import argparse, json, math, pathlib, sys, time, urllib.error, urllib.request

URL = "http://127.0.0.1:1234/v1"
INDEX = pathlib.Path.home() / "notes_rag_index.json"   # outside the repo, never committed
CHUNK_CHARS = 800      # about 200 tokens per chunk
TOP_K = 4              # how many chunks go into the prompt
# nomic-embed-text v1.5 was trained with these labels in front of the text.
DOC_PREFIX, QUERY_PREFIX = "search_document: ", "search_query: "


def post(path, payload):
    req = urllib.request.Request(URL + path, json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"LM Studio said {e.code}: {e.read().decode(errors='replace')[:500]}\n"
                 f"Check the model IDs against {URL}/models")
    except OSError as e:
        sys.exit(f"Can't reach {URL} ({getattr(e, 'reason', e)}).\n"
                 "Is LM Studio's server running? Model Server page > server on.")


def embed(texts, model):
    """One embedding (list of numbers) per text. Sent in batches of 32."""
    out = []
    for i in range(0, len(texts), 32):
        data = post("/embeddings", {"model": model, "input": texts[i:i + 32]})["data"]
        out += [d["embedding"] for d in sorted(data, key=lambda d: d["index"])]
    return out


def chunk(text):
    """Cut a note at blank lines into pieces of at most ~CHUNK_CHARS characters."""
    pieces, cur = [], ""
    for para in [p.strip() for p in text.split("\n\n") if p.strip()]:
        if cur and len(cur) + len(para) > CHUNK_CHARS:
            pieces.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}" if cur else para
        while len(cur) > CHUNK_CHARS * 1.5:            # one very long paragraph
            pieces.append(cur[:CHUNK_CHARS])
            cur = cur[CHUNK_CHARS:]
    return pieces + [cur] if cur else pieces


def cosine(a, b):
    """1.0 = same direction (same meaning), 0 = unrelated."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def cmd_index(a):
    folder = pathlib.Path(a.folder)
    files = sorted(p for p in folder.rglob("*") if p.suffix.lower() in (".txt", ".md"))
    if not files:
        sys.exit(f"No .txt or .md files in {folder}")
    chunks = [{"file": str(p.relative_to(folder)), "text": c}
              for p in files for c in chunk(p.read_text(encoding="utf-8", errors="replace"))]
    t0 = time.time()
    vectors = embed([DOC_PREFIX + c["text"] for c in chunks], a.embed_model)
    for c, v in zip(chunks, vectors):
        c["vector"] = [round(x, 5) for x in v]
    INDEX.write_text(json.dumps({"embed_model": a.embed_model, "chunks": chunks}), encoding="utf-8")
    print(f"{len(files)} notes -> {len(chunks)} chunks -> {len(vectors[0])} numbers each, "
          f"in {time.time() - t0:.1f} s. Saved {INDEX}")


def search(question):
    if not INDEX.exists():
        sys.exit("No index yet. Run: notes_rag.py index <notes folder>")
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    q = embed([QUERY_PREFIX + question], idx["embed_model"])[0]
    scored = sorted(((cosine(q, c["vector"]), c) for c in idx["chunks"]),
                    key=lambda s: s[0], reverse=True)
    return scored[:TOP_K]


def show(hits):
    for score, c in hits:
        first = c["text"].splitlines()[0][:70]
        print(f"  {score:.3f}  {c['file']}: {first}")


def cmd_search(a):
    show(search(a.question))


def cmd_ask(a):
    if a.no_notes:
        messages = [{"role": "user", "content": a.question}]
    else:
        hits = search(a.question)
        print("Chunks found (score, file):")
        show(hits)
        notes = "\n\n".join(f"[{c['file']}]\n{c['text']}" for _, c in hits)
        messages = [
            {"role": "system", "content":
             "Answer from the notes below only. After each fact, name its file in "
             "[brackets]. If the notes don't say, answer: Not in my notes.\n\n" + notes},
            {"role": "user", "content": a.question}]
    t0 = time.time()
    reply = post("/chat/completions", {"model": a.model, "messages": messages})
    print(f"\nAnswer ({time.time() - t0:.1f} s):\n{reply['choices'][0]['message']['content']}")


def main():
    ap = argparse.ArgumentParser(description="Ask questions about your own notes, offline.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("index", help="read a notes folder and build the index")
    p.add_argument("folder")
    p.add_argument("--embed-model", default="text-embedding-nomic-embed-text-v1.5")
    p.set_defaults(func=cmd_index)
    p = sub.add_parser("search", help="only show which chunks match")
    p.add_argument("question")
    p.set_defaults(func=cmd_search)
    p = sub.add_parser("ask", help="search, then let the chat model answer")
    p.add_argument("question")
    p.add_argument("--model", default="gpt-oss-20b")
    p.add_argument("--no-notes", action="store_true", help="ask without the notes, to compare")
    p.set_defaults(func=cmd_ask)
    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
