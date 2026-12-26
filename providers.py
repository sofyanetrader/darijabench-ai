"""Optional paid API runner. The default is a local preview, with no network I/O."""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from darijabench import RULES, SPLITS, VERSION, questions, dumps

KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}


def prompt(text):
    return RULES + "\n\nRequest (quoted as JSON)\n" + json.dumps(text, ensure_ascii=False)


def request_spec(provider, model, query, key):
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise ValueError("Supply a bare model ID without path components")
    if provider == "openai":
        return ("https://api.openai.com/v1/responses", {"Authorization": "Bearer " + key},
                {"model": model, "input": query, "store": False, "max_output_tokens": 512})
    if provider == "anthropic":
        return ("https://api.anthropic.com/v1/messages",
                {"x-api-key": key, "anthropic-version": "2023-06-01"},
                {"model": model, "max_tokens": 512, "messages": [{"role": "user", "content": query}]})
    if provider == "gemini":
        return (f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                {"x-goog-api-key": key}, {"contents": [{"role": "user", "parts": [{"text": query}]}],
                "generationConfig": {"maxOutputTokens": 512}})
    raise ValueError("Unknown provider")


def extract(provider, data):
    if provider == "openai":
        pieces = [piece["text"] for message in data.get("output", [])
                  if message.get("type") == "message" for piece in message.get("content", [])
                  if piece.get("type") == "output_text"]
    elif provider == "anthropic":
        pieces = [p["text"] for p in data.get("content", []) if p.get("type") == "text"]
    elif provider == "gemini":
        first = (data.get("candidates") or [{}])[0]
        pieces = [p["text"] for p in first.get("content", {}).get("parts", [])
                  if not p.get("thought") and "text" in p]
    else:
        raise ValueError("Unknown provider")
    return "".join(pieces).strip()


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def classify(provider, model, query, key):
    url, headers, payload = request_spec(provider, model, query, key)
    req = urllib.request.Request(url, headers={**headers, "Content-Type": "application/json"},
                                 data=dumps(payload).encode())
    opener = urllib.request.build_opener(NoRedirects)
    with opener.open(req, timeout=90) as response:
        data = json.load(response)
    if "error" in data:
        raise RuntimeError("API response contained an error")
    return extract(provider, data)


def completed(path, rows, settings):
    seen = set()
    allowed = {r["id"] for r in rows}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                record = json.loads(line)
                qid = record.get("id")
                if (any(record.get(k) != v for k, v in settings.items())
                        or qid not in allowed or qid in seen or not line.endswith("\n")
                        or not isinstance(record.get("prediction"), str)):
                    raise ValueError("Existing file is incomplete or incompatible with this run")
                seen.add(qid)
    return seen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=KEYS)
    parser.add_argument("model", help="A model ID supported by your account")
    parser.add_argument("out", type=Path)
    parser.add_argument("--split", choices=SPLITS, default="core")
    parser.add_argument("--limit", default=3, type=int, help="Maximum number of NEW requests this run")
    parser.add_argument("--delay", default=1.0, type=float, help="Seconds between requests")
    parser.add_argument("--live", action="store_true", help="Send prompts and incur provider charges")
    args = parser.parse_args()
    if args.limit < 1 or not 0 <= args.delay <= 3600:
        parser.error("Use a positive limit and a delay from 0 to 3600 seconds")
    request_spec(args.provider, args.model, "", "")
    rows = questions(args.split)
    settings = dict(provider=args.provider, model=args.model, version=VERSION, split=args.split)
    seen = completed(args.out, rows, settings)
    todo = [r for r in rows if r["id"] not in seen][:args.limit]
    print(f"{len(todo)} prompts selected, {len(seen)} already saved, {len(rows)} total")
    if not todo:
        return
    if not args.live:
        print("Preview only. No requests sent. First prompt follows.\n")
        print(prompt(todo[0]["text"]))
        return
    key = os.environ.get(KEYS[args.provider])
    if not key:
        parser.error("Set " + KEYS[args.provider] + " in your environment")
    with args.out.open("a", encoding="utf-8", newline="\n") as f:
        for i, row in enumerate(todo, start=1):
            if i > 1:
                time.sleep(args.delay)
            answer = classify(args.provider, args.model, prompt(row["text"]), key)
            result = dict(id=row["id"], prediction=answer,
                          utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), **settings)
            print(dumps(result), file=f, flush=True)
            print(f"{i}/{len(todo)}", row["id"], flush=True)


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as exc:
        sys.exit(f"Provider HTTP error {exc.code}. Earlier rows are saved. Check quota, model, and key.")
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        sys.exit(str(exc))
