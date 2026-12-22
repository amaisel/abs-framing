"""Stage 1 of the Triple-A study: build tables and check power, without opening outcomes.

    python scripts/triple_a/prepare.py --raw data/aaa/raw --derived data/aaa/derived \
        --out results/triple_a/prep

What it writes to ``--out`` (small, meant to be committed):

* games.csv: every game with its series, series position, period and the
  share of close called pitches that match the rebuilt zone. No outcomes.
* agreement_hist.csv, compliance.csv, split_start_2023.csv, schedule_checks.csv:
  called-pitch checks of who called each game.
* power.json: standard errors and smallest detectable effects for the
  locked design, computed from 2025 (challenge-only) spread. It prints
  spreads and outcome levels only, never an early-versus-late difference,
  so no effect estimate is seen before the plan is final.

What it writes to ``--derived`` (not committed; raw data is MLB's): team_games.parquet,
games.parquet, used by ``analyze.py``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from absframing import aaa

SEASONS = (2023, 2024, 2025)
PSEUDO_SPLIT_END_2025 = pd.Timestamp("2025-06-24").date()


def robot_threshold(games: pd.DataFrame) -> float:
    """99th percentile of close-call agreement in challenge-only games.

    So about 1 umpire game in 100 looks robot-called. Called pitches only.
    """
    ch = games[games["period"].eq("challenge")]["agree_close"].dropna()
    return float(ch.quantile(0.99))


def pseudo_2025(df: pd.DataFrame) -> pd.DataFrame:
    """2025 alone, with a fake split period (games through June 24) for SE checks."""
    d = df[df["season"] == 2025].copy()
    d["split"] = pd.to_datetime(d["game_date"]).dt.date <= PSEUDO_SPLIT_END_2025
    d["period"] = np.where(d["split"], "split", "challenge")
    d["block"] = "2025_" + d["period"]
    d["early_split"] = (d["early"] & d["split"]).astype(int)
    return d


def n_series(df: pd.DataFrame, mask) -> int:
    s = df[mask].groupby("series_key")["early"].agg(["min", "max"])
    return int(((s["min"] == False) & (s["max"] == True)).sum())  # noqa: E712  series with both halves


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", type=Path, default=Path("data/aaa/raw"))
    ap.add_argument("--derived", type=Path, default=Path("data/aaa/derived"))
    ap.add_argument("--out", type=Path, default=Path("results/triple_a/prep"))
    ap.add_argument("--skip-q2-power", action="store_true", help="skip the slower framing power check")
    a = ap.parse_args(argv)
    a.derived.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)

    raw = aaa.load_raw(a.raw, SEASONS)
    games = aaa.assign_series(aaa.game_table(raw)).merge(aaa.zone_agreement(raw), on="game_pk", how="left")

    # Period labels: 2024/2025 come from the published calendar; 2023 starts per
    # park come from the called-pitch pattern, with a threshold set on
    # challenge-only games.
    provisional = aaa.label_periods(games)
    thr = robot_threshold(provisional)
    starts = aaa.detect_split_start_2023(games, thr)
    games = aaa.label_periods(games, starts)
    games.to_parquet(a.derived / "games.parquet")

    keep = ["game_pk", "game_date", "season", "home_team", "away_team", "doubleheader", "series_id",
            "series_pos", "series_len", "standard_series", "early", "weekday_early", "period",
            "n_called", "agree_all", "n_close", "agree_close"]
    games[keep].to_csv(a.out / "games.csv", index=False)

    bins = [0, 0.6, 0.7, 0.8, 0.85, 0.9, 0.92, 0.94, 0.96, 0.98, 1.0001]
    h = games.assign(bin=pd.cut(games["agree_close"], bins, right=False).astype(str))
    h.groupby(["season", "period", "early", "bin"]).size().rename("games").reset_index().to_csv(
        a.out / "agreement_hist.csv", index=False)
    comp = aaa.compliance_table(games, thr)
    comp.to_csv(a.out / "compliance.csv", index=False)
    pd.DataFrame(sorted(starts.items()), columns=["home_team", "split_start"]).to_csv(
        a.out / "split_start_2023.csv", index=False)

    g = games.dropna(subset=["agree_close"]).copy()
    g["robot_like"] = aaa.classify_robot(g["agree_close"], thr)
    checks = {
        "robot_threshold_agree_close": thr,
        "games_by_season": {str(k): int(v) for k, v in games.groupby("season").size().items()},
        "games_by_period": {f"{s}_{p}": int(n) for (s, p), n in games.groupby(["season", "period"]).size().items()},
        "games_no_close_calls": int(games["agree_close"].isna().sum()),
        "standard_series_share": float(games["standard_series"].mean()),
        "position_vs_weekday_agree_share": float((games["early"] == games["weekday_early"]).mean()),
        "challenge_games_robot_like": int(g[g["period"].eq("challenge")]["robot_like"].sum()),
        "split_late_games_robot_like": int(g[g["split"] & ~g["early"]]["robot_like"].sum()),
        "split_early_games_umpire_like": int(g[g["split"] & g["early"] & ~g["robot_like"]].shape[0]),
        "split_parks_2023": len(starts),
        "split_rule_fit_by_season": {
            str(s): {
                "position": float((x["robot_like"] == x["early"]).mean()),
                "weekday": float((x["robot_like"] == x["weekday_early"]).mean()),
            } for s, x in g[g["split"]].groupby("season")
        },
    }
    pd.Series({k: json.dumps(v, default=str) for k, v in checks.items()}).to_csv(
        a.out / "schedule_checks.csv", header=["value"])

    # ----- outcomes: built and saved, never compared across series halves here
    tg = aaa.team_games(raw)
    tg.to_parquet(a.derived / "team_games.parquet")
    df = aaa.analysis_frame(tg, games)

    power = {"note": "Spreads and levels from 2025 only. No early-versus-late difference is computed or printed.",
             "n_series_split": n_series(df, df["split"]),
             "n_series_challenge": n_series(df, df["period"].eq("challenge")),
             "n_team_games_analysis": int(len(df)), "q1": {}}
    c25 = df[df["season"] == 2025]
    ps = pseudo_2025(df)
    ps_split, ps_ch = n_series(ps, ps["split"]), n_series(ps, ~ps["split"])
    scale = np.sqrt((1 / power["n_series_split"] + 1 / power["n_series_challenge"]) / (1 / ps_split + 1 / ps_ch))
    for o in aaa.OUTCOMES:
        sd, n = aaa.series_contrast_sd(c25, o)
        se_a = aaa.analytic_se(sd, power["n_series_split"], power["n_series_challenge"])
        se_p = aaa.did_se_only(ps, o) * scale
        w = aaa.outcome_weights(c25.dropna(subset=[o]), o)
        level = float(np.average(c25[o].dropna(), weights=w))
        power["q1"][o] = {"label": aaa.OUTCOME_LABEL[o], "level_2025": level,
                          "sd_series_contrast_2025": sd, "n_series_2025": n,
                          "se_analytic": se_a, "mde_analytic": aaa.mde(se_a),
                          "se_pseudo_design_rescaled": se_p, "mde_pseudo_design": aaa.mde(se_p),
                          "mde_pct_of_level": 100 * aaa.mde(max(se_a, se_p)) / level}

    if not a.skip_q2_power:
        called = aaa.called_pitch_table(raw[pd.to_datetime(raw["game_date"]).dt.year == 2025])
        ump = pd.Series(True, index=called.index)
        called = aaa.add_expected_strike(called, ump)
        k = aaa.shrink_constant(called, ump)
        fr = aaa.framing_leave_one_out(called, ump, k)
        d = aaa.q2_frame(ps, fr)
        power["q2"] = {"shrink_k_2025": k, "n_team_games_2025": int(len(d)), "rescale_factor": float(scale),
                       "note": "Pseudo-design SE of the change in framing slope, 2025 only, rescaled to the real series counts."}
        for o in ("bb_rate", "runs"):
            r = aaa.estimate_q2(d, o)
            se = r["se"] * scale
            power["q2"][o] = {"se_rescaled": se, "mde_per_sd_framing": aaa.mde(se)}

    (a.out / "power.json").write_text(json.dumps(power, indent=2, default=str))
    print(json.dumps(checks, indent=2, default=str))
    print(json.dumps(power, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
