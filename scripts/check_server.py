"""
check_server.py: what does llama-server really hand to the model? Three checks, for the game on
llama-server (oldbeast). It reads your save but never changes it. LM Studio has no /apply-template,
so this does not work on Eli.

    python3 scripts/check_server.py              (--url http://127.0.0.1:8080 is the default)
    python3 scripts/check_server.py --show       also print the whole prompt the model receives
"""

import argparse, json, sys, urllib.error, urllib.request

import rpg_game as game

ARG_MARK, RESULT_MARK = "ZEBRA77", "LEMUR42"      # made-up words to look for in the final prompt


def ask(base, path, body=None):
    req = urllib.request.Request(base + path, json.dumps(body).encode() if body else None,
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:     # a sleeping model has to wake up first
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"{path}: the server said {e.code}: {e.read().decode(errors='replace')[:300]}")
    except OSError as e:
        sys.exit(f"Can't reach {base + path} ({getattr(e, 'reason', e)}). Is llama-server running?")


def chat(state):
    """The game's own system prompt, then one finished tool call, as in a real turn."""
    call = {"id": "check1", "type": "function",
            "function": {"name": "attack", "arguments": json.dumps({"target": ARG_MARK})}}
    return [{"role": "system", "content": game.system_prompt(state)},
            {"role": "user", "content": "I attack."},
            {"role": "assistant", "content": "", "tool_calls": [call]},
            {"role": "tool", "tool_call_id": "check1", "content": json.dumps({"result": RESULT_MARK})}]


def run(base, state, show=False, out=print):
    """Returns the number of failed checks."""
    failed = 0

    def verdict(ok, text):
        nonlocal failed
        failed += not ok
        out(("PASS  " if ok else "FAIL  ") + text)

    props = ask(base, "/props")
    window = props.get("default_generation_settings", {}).get("n_ctx") or 0
    out(f"Model file: {props.get('model_path', '?')}")

    prompt = ask(base, "/apply-template", {"messages": chat(state), "tools": game.TOOLS})["prompt"]
    if show:
        out(prompt)
    size = len(ask(base, "/tokenize", {"content": prompt, "add_special": True})["tokens"])
    room = window - size - game.MAX_TOKENS
    verdict(room > 0, f"context: window {window} tokens, game prompt {size}, answer up to {game.MAX_TOKENS}, "
                      f"{room} left for past turns and the lorebook")
    verdict(ARG_MARK in prompt, "tool arguments: what the model asked for is in the prompt")
    verdict(RESULT_MARK in prompt, "tool results: what the game answered is in the prompt")

    reply = ask(base, "/v1/chat/completions", {"messages": [{"role": "user", "content": "What is 17 + 25?"}],
                                               "max_tokens": 300})["choices"][0]["message"]
    text = reply.get("content") or ""
    thinking = bool(reply.get("reasoning_content")) or "<think>" in text or "<|channel>thought" in text
    verdict(not thinking, "thinking: " + ("ON (slower, and tool calls were worse with it)" if thinking else "off"))
    return failed


def main():
    ap = argparse.ArgumentParser(description="Check what llama-server gives the model.")
    ap.add_argument("--url", default="http://127.0.0.1:8080", help="llama-server address")
    ap.add_argument("--show", action="store_true", help="print the whole prompt")
    a = ap.parse_args()
    sys.exit(1 if run(a.url.rstrip("/"), game.load_game(False), a.show) else 0)


if __name__ == "__main__":
    main()
