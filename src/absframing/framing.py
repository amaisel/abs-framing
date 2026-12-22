"""Catcher framing runs, before and after challenges."""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_CALLED = 2000


def add_framing(df: pd.DataFrame) -> pd.DataFrame:
    """Per-pitch framing runs.

    * ``frame_init``: (initial call - expected call) x run value of a strike.
    * ``frame_net``: the same, but where the batting side's challenge overturned
      the call, the overturned call counts. Overturns won by the fielding side
      are challenge skill, not framing, and are left out here.
    * ``challenge_def``: runs the fielding side gained from its own overturns.
    """
    df = df.copy()
    rv = df["rv_count"]
    batter_flip = df["overturned"] & df["challenger_role"].eq("batter")
    defense_flip = df["overturned"] & df["challenger_role"].isin(["catcher", "pitcher"])
    net_call = np.where(batter_flip, df["call_final"], df["call_initial"])
    df["frame_init"] = (df["call_initial"] - df["p_strike"]) * rv
    df["frame_net"] = (net_call - df["p_strike"]) * rv
    df["challenge_def"] = np.where(defense_flip, (df["call_final"] - df["call_initial"]) * rv, 0.0)
    return df


def catcher_seasons(df: pd.DataFrame, min_called: int = MIN_CALLED) -> pd.DataFrame:
    g = df.groupby(["game_year", "fielder_2"]).agg(
        n_called=("call_initial", "size"),
        frame_init=("frame_init", "sum"),
        frame_net=("frame_net", "sum"),
        challenge_def=("challenge_def", "sum"),
    ).reset_index()
    g["frame_withdef"] = g["frame_net"] + g["challenge_def"]
    for col in ("frame_init", "frame_net", "frame_withdef"):
        g[f"{col}_rate"] = 1000.0 * g[col] / g["n_called"]
    g["qualified"] = g["n_called"] >= min_called
    return g


def league_spread(cs: pd.DataFrame) -> pd.DataFrame:
    """Spread of framing among qualified catchers, by season: rates per 1,000
    called pitches, and season totals in runs (first calls), which also move
    with playing time."""
    q = cs[cs["qualified"]]
    return q.groupby("game_year").agg(
        catchers=("fielder_2", "size"),
        sd_init=("frame_init_rate", "std"),
        sd_net=("frame_net_rate", "std"),
        p90_init=("frame_init_rate", lambda s: s.quantile(0.9)),
        p90_net=("frame_net_rate", lambda s: s.quantile(0.9)),
        sd_init_runs=("frame_init", "std"),
        top7_init_runs=("frame_init", lambda s: s.nlargest(7).mean()),
        max_init_runs=("frame_init", "max"),
    ).reset_index()


def total_spread_ratio(cs: pd.DataFrame, year: int, prev: int, n_boot: int = 2000, seed: int = 0) -> dict:
    """Ratio of the spread (SD) of season framing totals in ``year`` to ``prev``,
    first calls, qualified catchers. The interval resamples catchers, keeping
    each catcher's two seasons together."""
    q = cs[cs["qualified"] & cs["game_year"].isin([year, prev])]
    w = q.pivot(index="fielder_2", columns="game_year", values="frame_init")
    a, b = w[year].to_numpy(), w[prev].to_numpy()
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        i = rng.integers(0, len(w), len(w))
        draws.append(np.nanstd(a[i], ddof=1) / np.nanstd(b[i], ddof=1))
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return {"year": year, "prev": prev, "ratio": float(np.nanstd(a, ddof=1) / np.nanstd(b, ddof=1)),
            "lo95": float(lo), "hi95": float(hi)}
