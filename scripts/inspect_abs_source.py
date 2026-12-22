"""Find where Baseball Savant exposes pitch-level ABS challenges.

Downloads Savant's game feed for one 2026 game and prints every key path
whose name mentions ABS, challenges or reviews, with an example value.

    python scripts/inspect_abs_source.py 776543
"""
from __future__ import annotations

import json
import sys
import urllib.request

PATTERNS = ("abs", "challeng", "review", "overturn")


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list) and obj:
        yield from walk(obj[0], f"{path}[0]")
    else:
        yield path, obj


def main(game_pk: str) -> None:
    url = f"https://baseballsavant.mlb.com/gf?game_pk={game_pk}"
    req = urllib.request.Request(url, headers={"User-Agent": "absframing/0.1 (research)"})  # Savant 403s urllib default
    with urllib.request.urlopen(req, timeout=60) as r:
        feed = json.load(r)
    seen = set()
    for path, value in walk(feed):
        leaf = path.rsplit(".", 1)[-1].lower()
        if any(p in leaf for p in PATTERNS) and path not in seen:
            seen.add(path)
            print(f"{path} = {value!r}"[:200])
    if not seen:
        print("no ABS/challenge fields found; top-level keys:", list(feed)[:40])


if __name__ == "__main__":
    main(sys.argv[1])
