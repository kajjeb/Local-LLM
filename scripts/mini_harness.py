"""
mini_harness.py: a tiny LLM harness, to see what OpenCode, Pi or Hermes do inside.

A harness is the code around a model: it builds the prompt, gives the model
tools, runs the tools the model asks for, feeds the results back, and loops
until the model answers or a limit is hit. This one is about 60 lines of logic.

It talks to LM Studio's local server (Model Server page > server on), so it
works fully offline. It uses only Python's standard library: nothing to install.

    python3 scripts/mini_harness.py --model openai/gpt-oss-20b "Roll 2d6 for my attack"

Two tools, picked to point at Level 5 (the AI RPG):
  - roll_dice: real random dice, so the model can't fudge the roll.
  - read_note: reads a .txt file, only from the world/ folder next to this script.
"""

import argparse, json, pathlib, random, sys, time, urllib.error, urllib.request

WORLD = pathlib.Path(__file__).parent / "world"   # the only folder the model may read
MAX_STEPS = 6                                     # limit: stop a model stuck in a loop

TOOLS = [
    {"type": "function", "function": {
        "name": "roll_dice", "description": "Roll dice, e.g. 2d6 is two six-sided dice.",
        "parameters": {"type": "object", "properties": {
            "count": {"type": "integer"}, "sides": {"type": "integer"}},
            "required": ["count", "sides"]}}},
    {"type": "function", "function": {
        "name": "read_note", "description": "Read a game note, e.g. tavern.txt.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}},
                       "required": ["name"]}}},
]


def roll_dice(count, sides):
    count, sides = max(1, min(int(count), 20)), max(2, min(int(sides), 100))
    rolls = [random.randint(1, sides) for _ in range(count)]
    return {"rolls": rolls, "total": sum(rolls)}


def read_note(name):
    path = (WORLD / name).resolve()
    if path.parent != WORLD.resolve() or path.suffix != ".txt":
        return {"error": "only .txt files directly inside world/ may be read"}
    if not path.exists():
        return {"error": f"no note called {name}",
                "notes": sorted(p.name for p in WORLD.glob("*.txt"))}
    return {"text": path.read_text(encoding="utf-8")[:4000]}


def ask_model(url, model, messages):
    body = json.dumps({"model": model, "messages": messages, "tools": TOOLS}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)["choices"][0]["message"]
    except urllib.error.HTTPError as e:                # server answered with an error
        sys.exit(f"LM Studio said {e.code}: {e.read().decode(errors='replace')[:500]}\n"
                 "Check the --model ID against http://127.0.0.1:1234/v1/models")
    except OSError as e:                               # nothing listening, or it hung up
        sys.exit(f"Can't reach {url} ({getattr(e, 'reason', e)}).\n"
                 "Is LM Studio's server running? Model Server page > server on.")


def run_tool(name, raw_args):
    """Run one tool call. A bad call becomes an error message the model can read."""
    tool = {"roll_dice": roll_dice, "read_note": read_note}.get(name)
    try:
        args = json.loads(raw_args or "{}")
        return args, (tool(**args) if tool else {"error": f"unknown tool {name}"})
    except (ValueError, TypeError) as e:
        return raw_args, {"error": f"bad arguments: {e}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--model", default="qwen/qwen3-14b")
    ap.add_argument("--url", default="http://127.0.0.1:1234/v1/chat/completions")
    ap.add_argument("--instructions", help="text file with your own fixed instructions (system prompt)")
    a = ap.parse_args()

    system = ("You are the game master of a small fantasy tavern game. "
              "Use roll_dice for every chance. Use read_note to look up places and people. Be brief.")
    if a.instructions:                                     # same rules for every run: easy to compare models
        system = pathlib.Path(a.instructions).read_text(encoding="utf-8").strip()
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": a.task},
    ]
    for step in range(1, MAX_STEPS + 1):
        t0 = time.time()
        reply = ask_model(a.url, a.model, messages)       # 1. ask the model
        print(f"[step {step}] model answered in {time.time() - t0:.1f} s")
        messages.append(reply)
        calls = reply.get("tool_calls") or []
        if not calls:                                      # 2. no tool wanted: done
            print(f"\n[step {step}] answer:\n{reply.get('content')}")
            return
        for call in calls:                                 # 3. run each tool it asked for
            name = call["function"]["name"]
            args, result = run_tool(name, call["function"]["arguments"])
            print(f"[step {step}] tool {name}({args}) -> {result}")
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(result)})   # 4. feed result back, loop
    print(f"\nStopped after {MAX_STEPS} steps without a final answer (the limit did its job).")


if __name__ == "__main__":
    main()
