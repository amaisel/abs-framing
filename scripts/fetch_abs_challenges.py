"""Build data/abs_challenges_2026.csv from Baseball Savant's game feed.

Statcast's search CSV has no challenge fields, but Savant's game feed
(``/gf?game_pk=...``) marks every challenged pitch with ``is_abs_challenge``
and an ``abs_challenge`` block (who challenged, whether it was overturned,
distance to the zone edge). This script reads the feed for every 2026
regular-season game in ``data/statcast_2026.parquet`` and writes one row per
challenged pitch in the ``prep.CHALLENGE_COLUMNS`` schema, plus a few extra
columns kept for checks.

    python scripts/fetch_abs_challenges.py --data-dir data

Raw per-game results are cached in ``data/gf_cache/`` so a rerun resumes.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from absframing.prep import CHALLENGE_COLUMNS, validate_challenges

URL = "https://baseballsavant.mlb.com/gf?game_pk={}"
# Savant refuses urllib's default User-Agent; identify the project instead.
HEADERS = {"User-Agent": "absframing/0.1 (research; +https://github.com/amaisel/abs-framing)"}
PAUSE_S = 0.5  # per request, per worker: keep the load on Savant light
ROLE = {"batter": "batter", "catcher": "catcher", "pitcher": "pitcher"}


def challenged_pitches(feed: dict) -> list[dict]:
    """Every challenged pitch in one game feed, deduplicated by play_id."""
    rows, seen = [], set()
    for side in ("team_home", "team_away"):
        for p in feed.get(side) or []:
            if p.get("is_abs_challenge") is not True:
                continue
            key = (p.get("game_pk"), p.get("ab_number"), p.get("pitch_number"))
            if key in seen:  # each pitch can appear under both teams
                continue
            seen.add(key)
            ch = p.get("abs_challenge") or {}
            if not isinstance(ch.get("is_overturned"), bool):
                raise ValueError(f"challenge without a true/false result: {key}")
            rows.append({
                "game_pk": int(p["game_pk"]),
                "at_bat_number": int(p["ab_number"]),
                "pitch_number": int(p["pitch_number"]),
                "challenger_role": ROLE.get(str(ch.get("challenging_player_type", "")).lower(),
                                            ch.get("challenging_player_type")),
                "overturned": ch["is_overturned"],
                "challenger_id": ch.get("challenging_player_id"),
                "challenge_team_id": ch.get("challenge_team_id"),
                "edge_distance": ch.get("edge_distance"),
                "pitch_call": p.get("pitch_call"),
                "inning": p.get("inning"),
                "half_inning": p.get("half_inning"),
                "catcher": p.get("catcher"),
            })
    return rows


def fetch_game(game_pk: int, cache: Path) -> list[dict]:
    path = cache / f"{game_pk}.json"
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(5):
        try:
            req = urllib.request.Request(URL.format(game_pk), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=90) as r:
                feed = json.load(r)
            rows = challenged_pitches(feed)
            path.write_text(json.dumps(rows))
            time.sleep(PAUSE_S)
            return rows
        except Exception:  # network hiccups; back off and retry
            time.sleep(2 ** attempt)
    raise RuntimeError(f"game feed failed for {game_pk}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    data = Path(args.data_dir)
    cache = data / "gf_cache"
    cache.mkdir(parents=True, exist_ok=True)

    sc = pd.read_parquet(data / "statcast_2026.parquet", columns=["game_pk", "game_type"])
    games = sorted(sc.loc[sc["game_type"].eq("R"), "game_pk"].astype(int).unique())
    print(f"{len(games)} regular-season games")

    rows, failed = [], []
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(fetch_game, g, cache): g for g in games}
        for i, f in enumerate(as_completed(futs), 1):
            try:
                rows.extend(f.result())
            except (RuntimeError, ValueError):
                failed.append(futs[f])
            if i % 200 == 0:
                print(f"  {i}/{len(games)} games, {len(rows)} challenges", flush=True)

    if failed:
        raise SystemExit(f"{len(failed)} game feeds failed, no CSV written; rerun to retry: {sorted(failed)}")
    ch = pd.DataFrame(rows).sort_values(["game_pk", "at_bat_number", "pitch_number"])
    validate_challenges(ch)
    extra = [c for c in ch.columns if c not in CHALLENGE_COLUMNS]
    ch[CHALLENGE_COLUMNS + extra].to_csv(data / "abs_challenges_2026.csv", index=False)
    print(f"wrote {len(ch)} challenges from {len(games)} games")
    print(ch.groupby("challenger_role")["overturned"].agg(["size", "sum", "mean"]))


if __name__ == "__main__":
    main()
