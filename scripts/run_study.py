"""Run the whole study and write tables and figures to ``results/``
(``results/synthetic/`` for simulated data).

    python scripts/run_study.py --synthetic            # demo on simulated data
    python scripts/run_study.py --data-dir data        # real Statcast (see README)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from absframing import callmodel, challenges, framing, persistence, prep, runvalue  # noqa: E402

ABS_YEAR = 2026
YEARS = range(2021, 2027)

INK, MUTED, ACCENT, PRE = "#1f2328", "#6e7781", "#d1495b", "#3b6ea5"


def load(args):
    if args.synthetic:
        from absframing.sim import simulate

        raw, ch, _ = simulate(seed=args.seed)
        return raw, ch
    from absframing.fetch import load_challenges, load_seasons

    raw = load_seasons(Path(args.data_dir), YEARS)
    ch_path = Path(args.data_dir) / f"abs_challenges_{ABS_YEAR}.csv"
    ch = load_challenges(ch_path) if ch_path.exists() else None
    if ch is None:
        print(f"warning: {ch_path} not found; 2026 initial calls equal final calls")
    return raw, ch


def load_batter_pa(args):
    """2026 plate appearances per batter from every pitch, not only called ones."""
    if args.synthetic:
        return None
    full = pd.read_parquet(Path(args.data_dir) / f"statcast_{ABS_YEAR}.parquet",
                           columns=["game_pk", "game_type", "at_bat_number", "batter"])
    full = full[full["game_type"].astype(object).eq("R")]
    return challenges.batter_pa(full)


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(axis="y", color="#eaeef2", linewidth=0.8)
    ax.set_axisbelow(True)


def fig_slopes(slopes: pd.DataFrame, out: Path):
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    colors = [ACCENT if p else PRE for p in slopes["post"]]
    labels = [f"{pair}\n(ABS, after challenges)" if post else pair
              for pair, post in zip(slopes["pair"], slopes["post"])]
    ax.bar(labels, slopes["beta"], color=colors, width=0.6)
    for i, b in enumerate(slopes["beta"]):
        ax.text(i, b + 0.02, f"{b:.2f}", ha="center", color=INK, fontsize=9)
    ax.set_ylim(0, slopes["beta"].max() + 0.08)  # room for the value labels
    ax.set_ylabel("Persistence slope", color=INK)
    ax.set_title("How much of a catcher's framing edge carries into next season",
                 loc="left", fontsize=10, color=INK)
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def fig_breakeven(dv: pd.DataFrame, out: Path):
    import numpy as np

    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    rv = np.linspace(0.02, 0.6, 100)
    for left, color, label in ((2, PRE, "2 challenges left"), (1, ACCENT, "1 challenge left")):
        d = dv[(dv["stage"] == 5) & (dv["left"] == left)]["dV"].iloc[0]
        ax.plot(rv, d / (d + rv), color=color, linewidth=2, label=f"{label}, 5th inning")
    ax.plot(rv, 0.2 / (0.2 + rv), color=MUTED, linestyle="--", linewidth=1.2, label="Savant's rule (0.2 runs to hold)")
    ax.set_xlabel("Runs at stake if the call flips", color=INK)
    ax.set_ylabel("Win chance needed to challenge", color=INK)
    ax.set_title("When a challenge is worth it: the chance of winning needed", loc="left", fontsize=10, color=INK)
    ax.legend(frameon=False, fontsize=8)
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def fig_runs_left(ti: pd.DataFrame, out: Path):
    d = ti.sort_values("runs_left")
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    y = range(len(d))
    ax.errorbar(d["runs_left"], y, xerr=[d["runs_left"] - d["lo90"], d["hi90"] - d["runs_left"]],
                fmt="o", color=ACCENT, ecolor="#e8a3ad", elinewidth=2, markersize=4)
    ax.set_yticks(list(y), d["team"])
    ax.axvline(0, color=MUTED, linewidth=0.8)
    ax.set_xlabel("Runs below the benchmark challenge policy, 2026 (90% game-bootstrap interval)",
                  color=INK, fontsize=8)
    ax.set_title("Runs each team left on the table with ABS challenges\n"
                 "Intervals overlap heavily: treat the order as noise", loc="left", fontsize=10, color=INK)
    ax.tick_params(axis="y", labelsize=7)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(colors=MUTED)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def fig_elite(cs: pd.DataFrame, top_ids, gap: dict, out: Path):
    """2025's top framers: their 2025 rate, the no-ABS prediction for 2026, and
    2026 first-call and net rates."""
    c = cs[cs["fielder_2"].isin(top_ids) & (cs["game_year"] == ABS_YEAR)]
    vals = [gap["rate_prev"], gap["rate_predicted"], c["frame_init_rate"].mean(), c["frame_net_rate"].mean()]
    labels = ["2025 actual", "2026 predicted\n(no ABS)", "2026 first calls", "2026 after\nbatter challenges"]
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.bar(labels, vals, color=[PRE, MUTED, ACCENT, ACCENT], width=0.6)
    for i, v in enumerate(vals):
        ax.text(i, v + (0.05 if v >= 0 else -0.15), f"{v:.2f}", ha="center", color=INK, fontsize=9)
    ax.set_ylim(min(0, min(vals)) - 0.25, max(0, max(vals)) + 0.25)  # room for the value labels
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_ylabel("Framing runs per 1,000 called pitches", color=INK, fontsize=8)
    ax.set_title(f"2025's top-decile framers (n = {gap['n_top']}), before and after ABS",
                 loc="left", fontsize=10, color=INK)
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out", default=None, help="default: results, or results/synthetic with --synthetic")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--sims", type=int, default=20)
    args = ap.parse_args()
    out = Path(args.out or ("results/synthetic" if args.synthetic else "results"))
    out.mkdir(parents=True, exist_ok=True)

    raw, ch = load(args)
    df = prep.called_pitches(raw, ch)
    df = runvalue.add_strike_value(df)
    df = callmodel.add_expected_call(df, seed=args.seed)
    df = framing.add_framing(df)

    cs = framing.catcher_seasons(df)
    cs.to_csv(out / "catcher_seasons.csv", index=False)
    spread = framing.league_spread(cs)
    spread.to_csv(out / "league_spread.csv", index=False)

    sel = persistence.selection_check(cs, ABS_YEAR)
    sel.to_csv(out / "selection_check.csv", index=False)
    border = df.assign(borderline=df["margin_in"].abs() <= 2.0).groupby("game_year").agg(
        called=("borderline", "size"), borderline_share=("borderline", "mean"),
        games=("game_pk", "nunique")).reset_index()
    border["borderline_per_game"] = border["called"] * border["borderline_share"] / border["games"]
    border.to_csv(out / "borderline.csv", index=False)
    summary = {"called_pitches": int(len(df)), "league_spread": spread.to_dict("records"),
               "total_spread_ratio": framing.total_spread_ratio(cs, ABS_YEAR, ABS_YEAR - 1, n_boot=args.boot,
                                                                seed=args.seed),
               "selection_check": sel.to_dict("records"), "borderline": border.to_dict("records")}
    for outcome in ("frame_init_rate", "frame_net_rate"):
        pairs = persistence.build_pairs(cs, ABS_YEAR, outcome)
        did = persistence.fit_did(pairs, n_boot=args.boot, seed=args.seed)
        slopes = persistence.slope_by_pair(pairs)
        gap = persistence.elite_gap(pairs, cs=cs)
        tag = outcome.replace("_rate", "").replace("frame_", "")
        slopes.to_csv(out / f"slopes_{tag}.csv", index=False)
        summary[f"did_{tag}"] = did.as_dict()
        summary[f"elite_gap_{tag}"] = gap
        if tag == "net":
            fig_slopes(slopes, out / "fig_persistence.png")

    # Elite gap: bootstrap intervals, sensitivity to the cutoff, and the version
    # that credits the catcher's own side for the calls it won back.
    summary["elite_gap_withdef"] = persistence.elite_gap(
        persistence.build_pairs(cs, ABS_YEAR, "frame_withdef_rate"), cs=cs)
    boots = [persistence.elite_bootstrap(cs, ABS_YEAR, o, n_boot=args.boot, seed=args.seed)
             for o in ("frame_init_rate", "frame_net_rate", "frame_withdef_rate")]
    pd.DataFrame(boots).to_csv(out / "elite_bootstrap.csv", index=False)
    summary["elite_bootstrap"] = boots
    cut_rows = []
    for share in (0.10, 0.15, 0.20, 0.25, 0.30):
        for o in ("frame_init_rate", "frame_net_rate"):
            g = persistence.elite_gap(persistence.build_pairs(cs, ABS_YEAR, o), top_share=share, cs=cs)
            cut_rows.append({"top_share": share, "outcome": o, "n_top": g["n_top"],
                             "gap_vs_field_runs_per_season": g["gap_vs_field_runs_per_season"],
                             "gap_vs_field_share": g["gap_vs_field_share"]})
    pd.DataFrame(cut_rows).to_csv(out / "elite_by_cutoff.csv", index=False)

    # Pre-ABS placebo for the elite gap, and the three-way decomposition.
    placebo = persistence.elite_placebo(cs, 2023, ABS_YEAR - 1)
    placebo.to_csv(out / "elite_placebo.csv", index=False)
    summary["elite_placebo"] = placebo[["placebo_year", "n_top", "gap_vs_field_runs_per_season",
                                        "gap_vs_field_share"]].to_dict("records")
    pairs_net = persistence.build_pairs(cs, ABS_YEAR, "frame_net_rate")
    post_pairs = pairs_net[pairs_net["post"].eq(1)]
    q25 = cs[(cs["game_year"] == ABS_YEAR - 1) & cs["qualified"]]["frame_init_rate"]
    top = post_pairs[post_pairs["x"] >= q25.quantile(0.9)]
    n_top_called = top["n_called_next"].mean()
    decomp = persistence.decomposition(summary["elite_gap_init"], summary["elite_gap_net"], n_top_called)
    decomp.to_csv(out / "decomposition.csv", index=False)
    summary["decomposition"] = decomp.to_dict("records")
    fig_elite(cs, top["fielder_2"], summary["elite_gap_init"], out / "fig_elite.png")

    post = df[df["game_year"] == ABS_YEAR]
    if post["challenged"].any():
        ok = challenges.challengeable(post, pa=load_batter_pa(args))
        excl = post.loc[~ok]
        summary["excluded_from_challenges"] = {
            "pitches": int(len(excl)), "challenged_among_them": int(excl["challenged"].sum()),
            "challenged_among_them_by_role": excl.loc[excl["challenged"], "challenger_role"].value_counts().to_dict(),
            "no_abs_games": int(post["game_pk"].isin(challenges.NO_ABS_GAMES_2026).groupby(post["game_pk"]).any().sum()),
        }
        if summary["excluded_from_challenges"]["challenged_among_them"]:
            print("warning: challenges recorded on pitches treated as not challengeable:",
                  summary["excluded_from_challenges"])
        post = post[ok]
        post = challenges.add_challenge_state(post)
        opp = challenges.opportunities(post)
        # Two passes: a first fit gives dV; the stakes it implies then enter the
        # perception probit, so players' leverage-dependent thresholds are not
        # read as noise, and dV is recomputed with the sharper beliefs.
        team_games = 2 * post["game_pk"].nunique()
        arrivals = post["inning"].clip(upper=challenges.LAST_STAGE).value_counts()
        perc = challenges.fit_perception(opp)
        opp = challenges.add_belief(opp, perc)
        dv = challenges.hold_value(opp, team_games, arrivals=arrivals)
        dv_stakes = dv  # the stakes z the probits below are fitted on
        opp = challenges.add_stakes(opp, dv_stakes)
        perc = challenges.fit_perception(opp)
        opp = challenges.add_belief(opp, perc)
        dv = challenges.hold_value(opp, team_games, arrivals=arrivals)
        sim = challenges.simulate_policies(post, perc, dv, opp, n_sims=args.sims, seed=args.seed,
                                           dv_stakes=dv_stakes)
        perc.to_csv(out / "perception.csv", index=False)
        dv.to_csv(out / "hold_value.csv", index=False)
        by_team = challenges.compare_policies(sim, ["team"]).sort_values("runs_left")
        by_side = challenges.compare_policies(sim, ["side"])
        by_team.to_csv(out / "challenges_by_team.csv", index=False)
        by_side.to_csv(out / "challenges_by_side.csv", index=False)
        # Calibration: the replay at players' own fitted thresholds against what
        # happened, by inning. Sensitivity: the benchmark with eyesight scaled.
        challenges.compare_policies(sim, ["side", "stage"]).to_csv(out / "calibration_by_inning.csv", index=False)
        sens, sens_side = [], []
        for scale in (0.75, 1.0, 1.25, 1.5):
            p2 = perc.assign(sigma=perc["sigma"] * scale, b=perc["b"] / scale, a=perc["a"] / scale,
                             c=perc["c"] / scale)
            o2 = challenges.add_belief(opp, p2)
            dv2 = challenges.hold_value(o2, team_games, arrivals=arrivals)
            s2 = challenges.simulate_policies(post, p2, dv2, opp, n_sims=args.sims, seed=args.seed,
                                              dv_stakes=dv_stakes)
            sens_side.append(challenges.compare_policies(s2, ["side"]).assign(sigma_scale=scale))
            r = s2.groupby("policy")["runs"].sum()
            sens.append({"sigma_scale": scale, "runs_actual": r["actual"], "runs_observed": r["observed"],
                         "runs_optimal": r["optimal"], "left_vs_actual": r["optimal"] - r["actual"],
                         "left_vs_observed": r["optimal"] - r["observed"]})
        pd.DataFrame(sens).to_csv(out / "sensitivity_sigma.csv", index=False)
        pd.concat(sens_side, ignore_index=True).to_csv(out / "sensitivity_sigma_by_side.csv", index=False)
        # Robustness: players sometimes don't consider a challenge at all.
        # Two benchmarks: one as inattentive as the players (runs left then
        # excludes, by construction, runs lost to inattention), and one that
        # considers every call (it values holding with lam = 1).
        pa_att = challenges.fit_perception_attention(opp)
        pa_att.to_csv(out / "perception_attention.csv", index=False)
        o3 = challenges.add_belief(opp, pa_att)
        dv3_full = challenges.hold_value(o3, team_games, arrivals=arrivals)
        o3["lam"] = o3["side"].map(pa_att.set_index("side")["lam"])
        dv3 = challenges.hold_value(o3, team_games, arrivals=arrivals)
        att_rows = []
        for bench, dv_b, inatt in (("inattentive", dv3, ("optimal", "observed")),
                                   ("attentive", dv3_full, ("observed",))):
            s3 = challenges.simulate_policies(post, pa_att, dv_b, opp, n_sims=args.sims, seed=args.seed,
                                              dv_stakes=dv_stakes, inattentive=inatt)
            att_rows.append(challenges.compare_policies(s3, ["side"]).assign(benchmark=bench))
        att = pd.concat(att_rows, ignore_index=True)
        att.to_csv(out / "challenges_by_side_attention.csv", index=False)
        summary["perception_attention"] = pa_att.to_dict("records")
        summary["challenges_by_side_attention"] = att.to_dict("records")
        summary["sensitivity_sigma"] = sens
        fig_breakeven(dv, out / "fig_breakeven.png")
        ti = challenges.team_intervals(sim, seed=args.seed)
        ti.to_csv(out / "challenges_team_intervals.csv", index=False)
        summary["team_runs_left_sd_mean"] = float(ti["sd"].mean())
        fig_runs_left(ti, out / "fig_runs_left.png")
        summary["perception"] = perc.to_dict("records")
        summary["challenges_by_side"] = by_side.to_dict("records")

    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print(json.dumps({k: v for k, v in summary.items() if k.startswith(("did", "elite"))}, indent=2, default=float))


if __name__ == "__main__":
    main()
