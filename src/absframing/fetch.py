"""Download Statcast pitches from Baseball Savant.

Pitches come from Savant's Statcast search through ``pybaseball``, a week at
a time, and are cached as one parquet file per season.

Pitch-level ABS challenges are not in the Statcast search CSV (as of the
2026 CSV docs). ``scripts/inspect_abs_source.py`` looks at Savant's game feed
for a 2026 game and reports the fields that describe challenges; the adapter
that writes ``data/abs_challenges_2026.csv`` in the schema of
``prep.CHALLENGE_COLUMNS`` is built from what it finds.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .prep import STATCAST_COLUMNS

SEASON_WINDOW = {  # generous; regular season is filtered by game_type later
    2021: ("2021-03-28", "2021-10-05"),
    2022: ("2022-04-05", "2022-10-07"),
    2023: ("2023-03-28", "2023-10-03"),
    2024: ("2024-03-18", "2024-10-01"),
    2025: ("2025-03-16", "2025-09-30"),
    2026: ("2026-03-24", "2026-10-05"),
}


def _weeks(start: str, end: str):
    d, stop = date.fromisoformat(start), date.fromisoformat(end)
    while d <= stop:
        e = min(d + timedelta(days=6), stop)
        yield d.isoformat(), e.isoformat()
        d = e + timedelta(days=1)


def fetch_season(year: int, data_dir: Path, overwrite: bool = False) -> Path:
    from pybaseball import cache, statcast

    cache.enable()
    data_dir.mkdir(parents=True, exist_ok=True)
    out = data_dir / f"statcast_{year}.parquet"
    if out.exists() and not overwrite:
        return out
    parts = []
    for s, e in _weeks(*SEASON_WINDOW[year]):
        chunk = statcast(start_dt=s, end_dt=e, verbose=False)
        if chunk is not None and len(chunk):
            parts.append(chunk[[c for c in STATCAST_COLUMNS if c in chunk.columns]])
    df = pd.concat(parts, ignore_index=True)
    df = df.drop_duplicates(["game_pk", "at_bat_number", "pitch_number"])
    df.to_parquet(out, index=False)
    return out


def load_seasons(data_dir: Path, years) -> pd.DataFrame:
    return pd.concat([pd.read_parquet(data_dir / f"statcast_{y}.parquet") for y in years], ignore_index=True)


def load_challenges(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)
