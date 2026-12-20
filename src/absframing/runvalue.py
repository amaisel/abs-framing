"""Run value of a called strike over a called ball, from Statcast's delta_run_exp."""
from __future__ import annotations

import pandas as pd

COUNT = ["balls", "strikes"]
STATE = ["balls", "strikes", "outs_when_up", "bases"]


def strike_value(df: pd.DataFrame, by: list[str], min_n: int = 30) -> pd.DataFrame:
    """Mean delta_run_exp after a strike minus after a ball, per group.

    Positive numbers: a strike is worth this many runs to the defense. The
    final call is used, because delta_run_exp describes what actually happened.
    """
    g = df.groupby(by + ["call_final"])["delta_run_exp"].agg(["mean", "size"]).unstack("call_final")
    out = pd.DataFrame({
        "rv_strike": g[("mean", 0)] - g[("mean", 1)],
        "n": g[("size", 0)].fillna(0) + g[("size", 1)].fillna(0),
        "n_min": g[("size", 0)].combine(g[("size", 1)], min).fillna(0),
    })
    out.loc[out["n_min"] < min_n, "rv_strike"] = pd.NA
    return out.reset_index()


def add_strike_value(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``rv_count`` (by season and count) and ``rv_state`` (base-out-count,
    falling back to the count value where a state is thin)."""
    parts = []
    for _, season in df.groupby("game_year"):
        season = season.copy()
        rc = strike_value(season, COUNT).rename(columns={"rv_strike": "rv_count"})
        rs = strike_value(season, STATE).rename(columns={"rv_strike": "rv_state"})
        season = season.merge(rc[COUNT + ["rv_count"]], on=COUNT, how="left")
        season = season.merge(rs[STATE + ["rv_state"]], on=STATE, how="left")
        season["rv_state"] = season["rv_state"].fillna(season["rv_count"])
        parts.append(season)
    out = pd.concat(parts, ignore_index=True)
    out["rv_count"] = out["rv_count"].astype(float)
    out["rv_state"] = out["rv_state"].astype(float)
    return out
