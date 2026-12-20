"""Turn raw Statcast rows into the called-pitch table the analysis uses."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .zone import strike_margin_in

CALLED = {"called_strike": 1, "ball": 0, "blocked_ball": 0}
PITCH_KEY = ["game_pk", "at_bat_number", "pitch_number"]
CHALLENGE_COLUMNS = PITCH_KEY + ["challenger_role", "overturned"]
ROLES = ("batter", "catcher", "pitcher")

STATCAST_COLUMNS = [
    "game_pk", "game_date", "game_year", "game_type", "at_bat_number", "pitch_number",
    "inning", "inning_topbot", "home_team", "away_team", "balls", "strikes",
    "outs_when_up", "on_1b", "on_2b", "on_3b", "stand", "p_throws",
    "plate_x", "plate_z", "sz_top", "sz_bot", "description", "delta_run_exp",
    "fielder_2", "batter", "pitcher",
]


def validate_challenges(ch: pd.DataFrame) -> pd.DataFrame:
    missing = set(CHALLENGE_COLUMNS) - set(ch.columns)
    if missing:
        raise ValueError(f"challenge table missing columns: {sorted(missing)}")
    bad = set(ch["challenger_role"].unique()) - set(ROLES)
    if bad:
        raise ValueError(f"unknown challenger_role values: {sorted(bad)}")
    if ch.duplicated(PITCH_KEY).any():
        raise ValueError("more than one challenge on the same pitch")
    out = ch[CHALLENGE_COLUMNS].copy()
    out["overturned"] = out["overturned"].astype(bool)
    return out


def called_pitches(raw: pd.DataFrame, challenges: pd.DataFrame | None = None) -> pd.DataFrame:
    """Regular-season called pitches with initial and final calls.

    ``description`` holds the final call. Where a challenge overturned the
    call, the umpire's initial call was the opposite.
    """
    df = raw.loc[raw["game_type"].eq("R") & raw["description"].isin(CALLED)].copy()
    df = df.dropna(subset=["plate_x", "plate_z", "sz_top", "sz_bot", "fielder_2"])
    df["call_final"] = df["description"].map(CALLED).astype(int)

    df["challenged"] = False
    df["challenger_role"] = pd.NA
    df["overturned"] = False
    if challenges is not None and len(challenges):
        ch = validate_challenges(challenges)
        df = df.drop(columns=["challenged", "challenger_role", "overturned"]).merge(
            ch, on=PITCH_KEY, how="left", validate="one_to_one"
        )
        df["challenged"] = df["challenger_role"].notna()
        df["overturned"] = df["overturned"].fillna(False).astype(bool)

    df["call_initial"] = np.where(df["overturned"], 1 - df["call_final"], df["call_final"])
    df["defense_team"] = np.where(df["inning_topbot"].eq("Top"), df["home_team"], df["away_team"])
    df["offense_team"] = np.where(df["inning_topbot"].eq("Top"), df["away_team"], df["home_team"])
    df["z_rel"] = (df["plate_z"] - df["sz_bot"]) / (df["sz_top"] - df["sz_bot"])
    df["margin_in"] = strike_margin_in(df["plate_x"], df["plate_z"], df["sz_top"], df["sz_bot"])
    df["bases"] = (
        df["on_1b"].notna().astype(int)
        + 2 * df["on_2b"].notna().astype(int)
        + 4 * df["on_3b"].notna().astype(int)
    )
    df["fielder_2"] = df["fielder_2"].astype(int)
    return df.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
