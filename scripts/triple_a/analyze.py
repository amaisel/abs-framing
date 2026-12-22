"""Stage 2 of the Triple-A study: run the locked analysis plan.

    python scripts/triple_a/analyze.py --derived data/aaa/derived --prep results/triple_a/prep \
        --out results/triple_a

Refuses to run unless the plan's status line reads "Status: final", so no
outcome comparison happens before the plan is locked. Records the plan's
last commit in summary.json. Needs the tables ``prepare.py`` wrote.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from absframing import aaa

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "docs" / "triple-a" / "analysis-plan.md"
Z = norm.ppf(0.975)
SEEN_DAYS = [("2023-06-06", "2023-06-11"), ("2024-05-14", "2024-05-19")]
PSEUDO_SPLIT_END_2025 = dt.date(2025, 6, 23)


def plan_is_final(path: Path) -> bool:
    head = path.read_text().splitlines()[:5]
    return any(line.strip().startswith("**Status: final") for line in head)


def plan_commit(path: Path) -> str:
    try:
        return subprocess.run(["git", "log", "-1", "--format=%H", "--", str(path)], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def row(r: dict, **extra) -> dict:
    out = dict(r)
    out["ci_low"] = r["estimate"] - Z * r["se"]
    out["ci_high"] = r["estimate"] + Z * r["se"]
    out["p"] = float(2 * norm.sf(abs(r["estimate"] / r["se"]))) if r["se"] > 0 else float("nan")
    out.update(extra)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--derived", type=Path, default=Path("data/aaa/derived"))
    ap.add_argument("--prep", type=Path, default=Path("results/triple_a/prep"))
    ap.add_argument("--out", type=Path, default=Path("results/triple_a"))
    ap.add_argument("--plan", type=Path, default=PLAN, help="only for tests on synthetic data")
    a = ap.parse_args(argv)
    if not plan_is_final(a.plan):
        raise SystemExit(f"{a.plan} is not marked 'Status: final'; lock the plan before running outcomes.")
    a.out.mkdir(parents=True, exist_ok=True)

    games = pd.read_parquet(a.derived / "games.parquet")
    tg = pd.read_parquet(a.derived / "team_games.parquet")
    thr = float(json.loads((a.prep / "schedule_checks.json").read_text())["robot_threshold_agree_close"])
    df = aaa.analysis_frame(tg, games)

    # ---- question 1: primary (walks, confirmatory) and secondary (Holm across the three)
    q1 = [row(aaa.estimate_did(df, o), label=aaa.OUTCOME_LABEL[o], primary=(o == aaa.PRIMARY))
          for o in aaa.OUTCOMES]
    adj = aaa.holm({r["outcome"]: r["p"] for r in q1 if not r["primary"]})
    for r in q1:
        r["p_holm_secondary"] = adj.get(r["outcome"], float("nan"))
    q1 = pd.DataFrame(q1)
    q1.to_csv(a.out / "q1_primary.csv", index=False)

    # ---- first stage, descriptive only (the call-pattern cut misses some robot games)
    aaa.compliance_table(games, thr).to_csv(a.out / "compliance.csv", index=False)

    # ---- question 1: robustness (pre-specified)
    agree = df["game_pk"].map(games.set_index("game_pk")["agree_close"])
    contra = df["split"] & agree.notna() & ((agree >= thr) != df["early"])
    dates = pd.to_datetime(df["game_date"])
    seen = np.zeros(len(df), bool)
    for lo, hi in SEEN_DAYS:
        seen |= dates.between(lo, hi).to_numpy()
    placebo = df[df["season"] == 2025].copy()
    placebo["split"] = placebo["series_start"] <= PSEUDO_SPLIT_END_2025
    placebo["period"] = np.where(placebo["split"], "split", "challenge")
    placebo["block"] = "2025_" + placebo["period"]
    rob = []
    for o in aaa.OUTCOMES:
        variants = {
            "1 standard six-game series only": (df[df["standard_series"]], {}),
            "2 games 1-3 of the series define early": (df, {"early_col": "early_pos"}),
            "3 scheduling gap by season (identified from 2024 only)": (df, {"early_by_season": True}),
            "4 2024 only": (df[df["season"] == 2024], {}),
            "5 scheduling gap by calendar month": (df, {"early_by_month": True}),
            "6 no doubleheader games": (df[~df["doubleheader"]], {}),
            "7 cluster by park-season": (df, {"cluster": "venue_season"}),
            "8 without the 12 days already seen": (df[~seen], {}),
            "9 drop split games whose call pattern contradicts the schedule (descriptive)": (df[~contra], {}),
            "10 placebo: 2025, fake split for series starting through June 23": (placebo, {}),
        }
        for name, (d, kw) in variants.items():
            rob.append(row(aaa.estimate_did(d, o, **kw), variant=name))
    pd.DataFrame(rob).to_csv(a.out / "q1_robustness.csv", index=False)

    # ---- question 2: framing
    called = pd.read_parquet(a.derived / "called.parquet")
    ump = called["umpire_called"]
    k = aaa.shrink_constant(called, ump)
    fr = aaa.framing_leave_one_out(called, ump, k)
    d2 = aaa.q2_frame(df, fr)
    q2 = []
    for o in ("bb_rate", "k_rate", "runs_per27"):
        q2.append(row(aaa.estimate_q2(d2, o), label=aaa.OUTCOME_LABEL[o], primary=(o == aaa.PRIMARY),
                      clustering="catcher and series"))
        q2.append(row(aaa.estimate_q2(d2, o, cluster2=None), label=aaa.OUTCOME_LABEL[o], primary=False,
                      clustering="catcher only"))

    # Mechanism: close called pitches, strike above expected, against framing.
    cp = called.merge(
        d2[["game_pk", "catcher", "F", "split", "block", "venue_season", "month", "early", "series_key"]]
        .rename(columns={"catcher": "fielder_2"}), on=["game_pk", "fielder_2"], how="inner")
    margin = aaa.strike_margin_in(cp["plate_x"], cp["plate_z"], cp["sz_top"], cp["sz_bot"])
    cp = cp[np.abs(margin) < aaa.CLOSE_IN].reset_index(drop=True)
    X = aaa.q2_design(cp)
    b, se = aaa.wls_cluster(cp["call"] - cp["p_strike"], X, np.ones(len(cp)),
                            cp["fielder_2"].astype(str), cp["series_key"].astype(str))
    q2.append(row({"outcome": "called_strike_above_expected_close", "estimate": float(b["F_early_split"]),
                   "se": float(se["F_early_split"]), "umpire_day_slope": float(b["F"] + b["F_split"]),
                   "n_team_games": int(cp["game_pk"].nunique()), "n_clusters": int(cp["fielder_2"].nunique())},
                  label="called strikes above expected per close pitch (mechanism)", primary=False,
                  clustering="catcher and series"))
    pd.DataFrame(q2).to_csv(a.out / "q2_framing.csv", index=False)

    # Who caught: did teams start their better framer on umpire days? (descriptive)
    cs = d2.groupby(["season", "defense_team", "catcher"])["framing_loo"].mean().reset_index()
    best = cs.loc[cs.groupby(["season", "defense_team"])["framing_loo"].idxmax(), ["season", "defense_team", "catcher"]]
    d2 = d2.merge(best.rename(columns={"catcher": "best_catcher"}), on=["season", "defense_team"], how="left")
    d2["top_framer"] = d2["catcher"].eq(d2["best_catcher"])
    q2_sel = d2.groupby(["period", "early"]).agg(team_games=("F", "size"), mean_F=("F", "mean"),
                                                  top_framer_share=("top_framer", "mean")).reset_index()
    all_tg = df.groupby(["period", "early"]).size().rename("all_team_games").reset_index()
    q2_sel.merge(all_tg, on=["period", "early"]).to_csv(a.out / "q2_catcher_selection.csv", index=False)

    summary = {
        "plan_commit": plan_commit(a.plan),
        "robot_threshold_agree_close": thr,
        "framing_shrink_k": k,
        "n_team_games": int(len(df)), "n_team_games_q2": int(len(d2)),
    }
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(q1.to_string())
    print(pd.DataFrame(q2).to_string())
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
