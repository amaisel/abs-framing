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
    """Spread of framing rates among qualified catchers, by season."""
    q = cs[cs["qualified"]]
    return q.groupby("game_year").agg(
        catchers=("fielder_2", "size"),
        sd_init=("frame_init_rate", "std"),
        sd_net=("frame_net_rate", "std"),
        p90_init=("frame_init_rate", lambda s: s.quantile(0.9)),
        p90_net=("frame_net_rate", lambda s: s.quantile(0.9)),
    ).reset_index()
