"""Stage 2 of the Triple-A study: run the locked analysis plan.

    python scripts/triple_a/analyze.py --raw data/aaa/raw --derived data/aaa/derived \
        --out results/triple_a

Refuses to run unless docs/triple-a/analysis-plan.md says "Status: final", so
no outcome comparison happens before the plan is locked. Needs the tables
``prepare.py`` wrote.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from absframing import aaa

PLAN = Path(__file__).resolve().parents[2] / "docs" / "triple-a" / "analysis-plan.md"
Z = norm.ppf(0.975)


def row(r: dict, **extra) -> dict:
    out = dict(r)
    out["ci_low"] = r["estimate"] - Z * r["se"]
    out["ci_high"] = r["estimate"] + Z * r["se"]
    out["p"] = float(2 * norm.sf(abs(r["estimate"] / r["se"]))) if r["se"] > 0 else float("nan")
    out.update(extra)
    return out


def contradicts_schedule(df: pd.DataFrame, games: pd.DataFrame, thr: float) -> pd.Series:
    g = games.set_index("game_pk")["agree_close"]
    robot_like = df["game_pk"].map(g) >= thr
    return df["split"] & (robot_like != df["early"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", type=Path, default=Path("data/aaa/raw"))
    ap.add_argument("--derived", type=Path, default=Path("data/aaa/derived"))
    ap.add_argument("--prep", type=Path, default=Path("results/triple_a/prep"))
    ap.add_argument("--out", type=Path, default=Path("results/triple_a"))
    ap.add_argument("--plan", type=Path, default=PLAN)
    a = ap.parse_args(argv)
    if "Status: final" not in a.plan.read_text():
        raise SystemExit(f"{a.plan} is not marked 'Status: final'; lock the plan before running outcomes.")
    a.out.mkdir(parents=True, exist_ok=True)

    games = pd.read_parquet(a.derived / "games.parquet")
    tg = pd.read_parquet(a.derived / "team_games.parquet")
    checks = pd.read_csv(a.prep / "schedule_checks.csv", index_col=0)["value"]
    thr = float(json.loads(checks["robot_threshold_agree_close"]))
    df = aaa.analysis_frame(tg, games)

    # ---- question 1: primary
    q1 = [row(aaa.estimate_did(df, o), label=aaa.OUTCOME_LABEL[o], primary=(o == "bb_rate"))
          for o in aaa.OUTCOMES]
    adj = aaa.holm({r["outcome"]: r["p"] for r in q1})
    for r in q1:
        r["p_holm"] = adj[r["outcome"]]
    q1 = pd.DataFrame(q1)
    q1.to_csv(a.out / "q1_primary.csv", index=False)

    # ---- compliance (who actually called the game, from called pitches)
    comp = aaa.compliance_table(games, thr)
    comp.to_csv(a.out / "compliance.csv", index=False)
    s = comp.set_index(["period", "early"]).groupby(level=["period", "early"]).apply(
        lambda x: np.average(x["robot_like"], weights=x["games"]))
    first_stage = (s[("split", True)] - s[("split", False)]) - (s[("challenge", True)] - s[("challenge", False)])

    # ---- question 1: robustness (pre-specified)
    dates = pd.to_datetime(df["game_date"])
    seen = (dates.between("2023-06-06", "2023-06-11") | dates.between("2024-05-14", "2024-05-19")).to_numpy()
    rob = []
    for o in aaa.OUTCOMES:
        variants = {
            "standard six-game series only": (df[df["standard_series"]], {}),
            "Tuesday-Thursday defines early": (df, {"early_col": "weekday_early"}),
            "scheduling gap by season": (df, {"early_by_season": True}),
            "2024 only": (df[df["season"] == 2024], {}),
            "no doubleheader games": (df[~df["doubleheader"]], {}),
            "cluster by park-season": (df, {"cluster": "venue_season"}),
            "without the 12 days already seen (2023-06-06..11, 2024-05-14..19)": (df[~seen], {}),
            "drop split games whose call pattern contradicts the schedule (biased; descriptive)":
                (df[~contradicts_schedule(df, games, thr)], {}),
        }
        for name, (d, kw) in variants.items():
            rob.append(row(aaa.estimate_did(d, o, **kw), variant=name))
        # Placebo: 2025 alone, fake split through June 24. Should be near zero.
        p = df[df["season"] == 2025].copy()
        p["split"] = pd.to_datetime(p["game_date"]).dt.date <= pd.Timestamp("2025-06-24").date()
        p["period"] = np.where(p["split"], "split", "challenge")
        p["block"] = "2025_" + p["period"]
        rob.append(row(aaa.estimate_did(p, o), variant="placebo: 2025, fake split through June 24"))
    pd.DataFrame(rob).to_csv(a.out / "q1_robustness.csv", index=False)

    # ---- question 2: framing
    raw = aaa.load_raw(a.raw)
    called = aaa.called_pitch_table(raw).merge(games[["game_pk", "period", "early"]], on="game_pk")
    called = called[called["period"].ne("excluded")].reset_index(drop=True)
    ump = ~(called["period"].eq("split") & called["early"])
    called = aaa.add_expected_strike(called, ump)
    k = aaa.shrink_constant(called, ump)
    fr = aaa.framing_leave_one_out(called, ump, k)
    d2 = aaa.q2_frame(df, fr)
    q2 = [row(aaa.estimate_q2(d2, o), label=aaa.OUTCOME_LABEL[o], primary=(o == "bb_rate"))
          for o in ("bb_rate", "k_rate", "runs")]

    # Mechanism: close called pitches, strike above expected, against framing.
    cp = called.merge(
        d2[["game_pk", "catcher", "F", "split", "block", "venue_season", "month", "early"]].rename(
            columns={"catcher": "fielder_2", "early": "early_g"}),
        on=["game_pk", "fielder_2"], how="inner")
    margin = aaa.strike_margin_in(cp["plate_x"], cp["plate_z"], cp["sz_top"], cp["sz_bot"])
    cp = cp[np.abs(margin) < aaa.CLOSE_IN]
    cp = cp.assign(resid=cp["call"] - cp["p_strike"], early=cp["early_g"]).reset_index(drop=True)
    X = aaa.q2_design(cp.assign(pa=1.0))
    b, se = aaa.wls_cluster(cp["resid"], X, np.ones(len(cp)), cp["fielder_2"].astype(str))
    q2.append(row({"outcome": "called_strike_above_expected_close", "estimate": float(b["F_early_split"]),
                   "se": float(se["F_early_split"]), "umpire_day_slope": float(b["F"] + b["F_split"]),
                   "n_team_games": int(cp["game_pk"].nunique()), "n_clusters": int(cp["fielder_2"].nunique())},
                  label="called strikes above expected per close pitch (mechanism)", primary=False))
    pd.DataFrame(q2).to_csv(a.out / "q2_framing.csv", index=False)

    summary = {
        "robot_threshold_agree_close": thr,
        "first_stage_robot_like_share": float(first_stage),
        "q1_primary_scaled_by_first_stage": {
            r["outcome"]: {"estimate": r["estimate"] / first_stage, "se": r["se"] / first_stage}
            for r in q1.to_dict("records")},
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
