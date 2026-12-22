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


def _plain_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """pybaseball returns pandas nullable dtypes (Int64, Float64, string).

    Their ``pd.NA`` breaks plain-Python comparisons downstream, so convert to
    NumPy dtypes: float64 for numbers (NaN for missing), object for text.
    """
    for col in df.columns:
        dt = df[col].dtype
        if pd.api.types.is_numeric_dtype(dt) and pd.api.types.is_extension_array_dtype(dt):
            df[col] = df[col].astype("float64")
        elif pd.api.types.is_string_dtype(dt):
            df[col] = df[col].astype(object).where(df[col].notna(), None)
    for col in ("game_pk", "game_year", "at_bat_number", "pitch_number"):
        if col in df.columns:
            df[col] = df[col].astype("int64")
    return df


def load_seasons(data_dir: Path, years, called_only: bool = True) -> pd.DataFrame:
    """Load the cached seasons. With ``called_only`` (the default), keep only the
    rows ``prep.called_pitches`` uses, regular-season balls and called strikes,
    season by season before concatenating, so six seasons fit in less memory."""
    from .prep import CALLED

    parts = []
    for y in years:
        d = _plain_dtypes(pd.read_parquet(data_dir / f"statcast_{y}.parquet"))
        if called_only:
            d = d.loc[d["game_type"].eq("R") & d["description"].isin(CALLED)]
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


def load_challenges(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)
