"""Stage 1 of the Triple-A study: build tables and check power, without opening outcomes.

    python scripts/triple_a/prepare.py --raw data/aaa/raw --derived data/aaa/derived \
        --out results/triple_a/prep

What it writes to ``--out`` (small, meant to be committed):

* games.csv: every game with its series, series position, period and the
  share of close called pitches that match the rebuilt zone. No outcomes,
  and no pitch counts (they move with walks).
* agreement_hist.csv, compliance.csv, split_start_2023.csv, schedule_checks.json,
  coverage.csv: called-pitch and schedule checks of who called each game and
  whether any days are missing.
* power.json: question 1 standard errors and smallest detectable effects
  from 2025 (challenge-only) spread; question 2 standard errors from the
  full design with the estimate thrown away. It prints spreads, outcome
  levels and standard errors only, never an early-versus-late difference or
  any effect estimate.

What it writes to ``--derived`` (not committed; raw data is MLB's): games.parquet,
team_games.parquet and called.parquet, used by ``analyze.py``. Do not open
team_games.parquet before the plan is final.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

from absframing import aaa

SEASONS = (2023, 2024, 2025)
# The 2025 fake split ends on a Monday so no series is cut (periods go by series start).
PSEUDO_SPLIT_END_2025 = dt.date(2025, 6, 23)

# 2023 league start dates for the split format (Baseball America, 2023): the
# Pacific Coast League from Opening Day, the International League from April 25.
PCL_2023 = {"ABQ", "ELP", "LV", "OKC", "RNO", "RR", "SAC", "SL", "SUG", "TAC"}
PCL_START_2023 = dt.date(2023, 3, 31)
IL_START_2023 = dt.date(2023, 4, 25)


def pseudo_2025(df: pd.DataFrame) -> pd.DataFrame:
    """2025 alone, with a fake split period (series starting through June 23)."""
    d = df[df["season"] == 2025].copy()
    d["split"] = d["series_start"] <= PSEUDO_SPLIT_END_2025
    d["period"] = np.where(d["split"], "split", "challenge")
    d["block"] = "2025_" + d["period"]
    d["early_split"] = (d["early"] & d["split"]).astype(int)
    return d


def n_series(df: pd.DataFrame, mask) -> int:
    s = df[mask].groupby("series_key")["early"].agg(["min", "max"])
    return int(((~s["min"].astype(bool)) & s["max"].astype(bool)).sum())  # series with both halves


def coverage(games: pd.DataFrame) -> pd.DataFrame:
    """Dates that look short: no games on a non-Monday inside the season, or under half the usual count.

    MLB's schedule service can't be reached from here, so this is the check
    that no day's download came back empty or cut off.
    """
    per_day = games.groupby("game_date").size().rename("games")
    out = []
    for season, x in per_day.groupby(lambda d: d.year):
        days = pd.date_range(x.index.min(), x.index.max()).date
        full = x.reindex(days, fill_value=0)
        typical = full[full > 0].median()
        for d, n in full.items():
            if (n == 0 and d.weekday() != 0) or (0 < n < typical / 2):
                out.append({"season": season, "date": d, "games": int(n), "typical": float(typical)})
    return pd.DataFrame(out, columns=["season", "date", "games", "typical"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", type=Path, default=Path("data/aaa/raw"))
    ap.add_argument("--derived", type=Path, default=Path("data/aaa/derived"))
    ap.add_argument("--out", type=Path, default=Path("results/triple_a/prep"))
    ap.add_argument("--pcl", nargs="*", default=None, help="override the 2023 PCL home-team codes")
    a = ap.parse_args(argv)
    a.derived.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    pcl = set(a.pcl) if a.pcl is not None else PCL_2023

    raw = aaa.load_raw(a.raw, SEASONS)
    games = aaa.assign_series(aaa.game_table(raw)).merge(aaa.zone_agreement(raw), on="game_pk", how="left")

    # 2024 split dates are documented, so they set the robot/umpire cut.
    provisional = aaa.label_periods(games)
    thr, gap = aaa.separating_threshold(provisional)

    # 2023: documented league dates; the call-pattern check can only move a
    # park's start later, or drop the park's 2023 if no pattern is found.
    detected = aaa.detect_split_start_2023(provisional, thr, min_gap=gap / 2)
    homes_2023 = sorted(games.loc[games["season"] == 2023, "home_team"].unique())
    start_rows, starts = [], {}
    for h in homes_2023:
        doc = PCL_START_2023 if h in pcl else IL_START_2023
        det = detected.get(h)
        use = max(doc, det) if det is not None else None
        if use is not None:
            starts[h] = use
        start_rows.append({"home_team": h, "league": "PCL" if h in pcl else "IL", "documented": doc,
                           "detected": det, "used": use,
                           "detected_minus_documented_days": (det - doc).days if det is not None else None})
    games = aaa.label_periods(games, starts)
    games.to_parquet(a.derived / "games.parquet")

    keep = ["game_pk", "game_date", "season", "home_team", "away_team", "doubleheader", "series_id",
            "series_start", "series_pos", "series_len", "standard_series", "early", "early_pos",
            "period", "agree_all", "agree_close"]
    games[keep].to_csv(a.out / "games.csv", index=False)
    pd.DataFrame(start_rows).to_csv(a.out / "split_start_2023.csv", index=False)
    coverage(games).to_csv(a.out / "coverage.csv", index=False)

    bins = [0, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.92, 0.94, 0.96, 0.98, 1.0001]
    h = games.assign(bin=pd.cut(games["agree_close"], bins, right=False).astype(str))
    h.groupby(["season", "period", "early", "bin"]).size().rename("games").reset_index().to_csv(
        a.out / "agreement_hist.csv", index=False)
    aaa.compliance_table(games, thr).to_csv(a.out / "compliance.csv", index=False)

    g = games.dropna(subset=["agree_close"]).copy()
    g["robot_like"] = aaa.classify_robot(g["agree_close"], thr)
    checks = {
        "robot_threshold_agree_close": thr,
        "median_gap_2024_split_early_minus_late": gap,
        "games_by_season": {str(k): int(v) for k, v in games.groupby("season").size().items()},
        "games_by_period": {f"{s}_{p}": int(n) for (s, p), n in games.groupby(["season", "period"]).size().items()},
        "games_no_close_calls": int(games["agree_close"].isna().sum()),
        "standard_series_share": float(games["standard_series"].mean()),
        "position_vs_weekday_agree_share": float((games["early"] == games["early_pos"]).mean()),
        "challenge_games_robot_like_share": float(g[g["period"].eq("challenge")]["robot_like"].mean()),
        "split_early_robot_like_share": float(g[g["split"] & g["early"]]["robot_like"].mean()),
        "split_late_robot_like_share": float(g[g["split"] & ~g["early"]]["robot_like"].mean()),
        "parks_2023_used": len(starts), "parks_2023_total": len(homes_2023),
        "split_rule_fit_by_season": {
            str(s): {
                "weekday_tue_thu": float((x["robot_like"] == x["early"]).mean()),
                "series_games_1_3": float((x["robot_like"] == x["early_pos"]).mean()),
            } for s, x in g[g["split"]].groupby("season")
        },
    }
    (a.out / "schedule_checks.json").write_text(json.dumps(checks, indent=2, default=str))

    # ----- outcomes: built and saved, never compared across series halves here
    tg = aaa.team_games(raw)
    tg.to_parquet(a.derived / "team_games.parquet")
    df = aaa.analysis_frame(tg, games)

    power = {"note": ("Question 1: spreads and levels from 2025 only. Question 2: standard errors from the "
                      "full design with the estimate discarded. No early-versus-late difference or effect "
                      "estimate is written out."),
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
        d = c25.dropna(subset=[o])
        level = float(np.average(d[o], weights=aaa.outcome_weights(d, o)))
        se = max(se_a, se_p)
        power["q1"][o] = {"label": aaa.OUTCOME_LABEL[o], "level_2025": level,
                          "sd_series_contrast_2025": sd, "n_series_2025": n,
                          "se_analytic": se_a, "se_pseudo_design_rescaled": se_p,
                          "mde": aaa.mde(se), "mde_pct_of_level": 100 * aaa.mde(se) / level}

    # Called pitches for question 2 (kept for analyze.py), expected strikes fit
    # on umpire-called pitches only.
    called = aaa.called_pitch_table(raw)
    del raw
    called = called.merge(games[["game_pk", "period", "early"]], on="game_pk")
    called = called[called["period"].ne("excluded")].reset_index(drop=True)
    ump = ~(called["period"].eq("split") & called["early"])
    called = aaa.add_expected_strike(called, ump)
    called["umpire_called"] = ump.to_numpy()
    keep_c = ["game_pk", "game_year", "fielder_2", "call", "p_strike", "plate_x", "plate_z",
              "sz_top", "sz_bot", "umpire_called"]
    called[keep_c].to_parquet(a.derived / "called.parquet")
    k = aaa.shrink_constant_split_half(called, ump)
    k_mom = aaa.shrink_constant(called, ump)
    fr = aaa.framing_leave_one_out(called, ump, k)
    d2 = aaa.q2_frame(df, fr)
    sel, sel_gap = aaa.catcher_selection(d2, df)  # catcher identity and framing only, no outcomes
    sel.to_csv(a.out / "q2_catcher_selection.csv", index=False)
    power["q2_selection_gap_top_framer_share"] = sel_gap
    power["q2"] = {"shrink_k_split_half": k, "shrink_k_moments": k_mom, "n_team_games": int(len(d2)), "n_catchers": int(d2["catcher"].nunique()),
                   "note": "SE of the change in a 1-SD framer's effect on robot days; full design, estimate discarded."}
    for o in ("bb_rate", "runs_per27"):
        se = aaa.estimate_q2(d2, o)["se"]
        power["q2"][o] = {"label": aaa.OUTCOME_LABEL[o], "se": se, "mde_per_sd_framing": aaa.mde(se)}

    (a.out / "power.json").write_text(json.dumps(power, indent=2, default=str))
    print(json.dumps(checks, indent=2, default=str))
    print(pd.DataFrame(start_rows).to_string())
    print(json.dumps(power, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
