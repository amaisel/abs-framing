"""Design 1: did framing persist less from year to year once ABS arrived?

Year-over-year regressions on catchers who qualify in both seasons:

    rate(t+1) = a + b*rate(t) + c*Post + d*rate(t)*Post

Post marks the pair whose second season is the ABS season. ``d`` is the
change in persistence in that pair beyond ordinary regression to the mean.
With one ABS season it can't be separated from anything else new that year.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

RUNS_PER_WIN = 10.0


def build_pairs(cs: pd.DataFrame, post_year: int, post_outcome: str = "frame_init_rate") -> pd.DataFrame:
    """Consecutive-season pairs of qualified catchers.

    ``x`` is the first season's initial framing rate. ``y`` is the second
    season's initial rate, except in the post pair, where ``post_outcome``
    chooses initial or net framing.
    """
    q = cs[cs["qualified"]].set_index(["fielder_2", "game_year"])
    rows = []
    for (catcher, year), r in q.iterrows():
        nxt = (catcher, year + 1)
        if nxt not in q.index:
            continue
        r2 = q.loc[nxt]
        post = int(year + 1 == post_year)
        rows.append({
            "fielder_2": catcher,
            "year": year,
            "pair": f"{year}-{str(year + 1)[-2:]}",
            "post": post,
            "x": r["frame_init_rate"],
            "y": r2[post_outcome] if post else r2["frame_init_rate"],
            "n_called_next": r2["n_called"],
        })
    return pd.DataFrame(rows)


def _ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(X, y, rcond=None)[0]


def _design(p: pd.DataFrame) -> np.ndarray:
    x, post = p["x"].to_numpy(), p["post"].to_numpy()
    return np.column_stack([np.ones(len(p)), x, post, x * post])


@dataclass
class DidResult:
    beta_pre: float
    delta: float
    ci_delta: tuple[float, float]
    beta_post: float
    ci_beta_post: tuple[float, float]
    n_pairs: int
    n_catchers: int

    def as_dict(self) -> dict:
        return {
            "beta_pre": self.beta_pre, "delta": self.delta,
            "delta_lo": self.ci_delta[0], "delta_hi": self.ci_delta[1],
            "beta_post": self.beta_post,
            "beta_post_lo": self.ci_beta_post[0], "beta_post_hi": self.ci_beta_post[1],
            "n_pairs": self.n_pairs, "n_catchers": self.n_catchers,
        }


def fit_did(pairs: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> DidResult:
    """Point estimate plus a catcher-cluster bootstrap."""
    coef = _ols(_design(pairs), pairs["y"].to_numpy())
    rng = np.random.default_rng(seed)
    groups = {k: v.index.to_numpy() for k, v in pairs.groupby("fielder_2")}
    keys = np.array(list(groups))
    draws = []
    for _ in range(n_boot):
        pick = rng.choice(keys, size=len(keys), replace=True)
        idx = np.concatenate([groups[k] for k in pick])
        b = pairs.loc[idx]
        if b["post"].sum() < 3 or (1 - b["post"]).sum() < 3:
            continue
        draws.append(_ols(_design(b), b["y"].to_numpy()))
    draws = np.array(draws)
    delta_ci = tuple(np.percentile(draws[:, 3], [2.5, 97.5]))
    post_ci = tuple(np.percentile(draws[:, 1] + draws[:, 3], [2.5, 97.5]))
    return DidResult(
        beta_pre=coef[1], delta=coef[3], ci_delta=delta_ci,
        beta_post=coef[1] + coef[3], ci_beta_post=post_ci,
        n_pairs=len(pairs), n_catchers=len(keys),
    )


def slope_by_pair(pairs: pd.DataFrame) -> pd.DataFrame:
    """Event-study view: the persistence slope for each season pair on its own."""
    rows = []
    for pair, p in pairs.groupby("pair"):
        X = np.column_stack([np.ones(len(p)), p["x"]])
        a, b = _ols(X, p["y"].to_numpy())
        rows.append({"pair": pair, "post": int(p["post"].iloc[0]), "alpha": a, "beta": b, "n": len(p)})
    return pd.DataFrame(rows)


def elite_gap(pairs: pd.DataFrame, top_share: float = 0.10, cs: pd.DataFrame | None = None) -> dict:
    """For the top framers going into the ABS season: predicted rate with no
    ABS (from pre-period persistence) versus the rate they actually posted.

    With ``cs`` the cut is the top decile of *all* qualified catchers in the
    season before (the plan's definition); those who didn't qualify again
    can't be measured and drop out (``n_top_season`` counts them all).
    Without it, the cut is taken within the paired sample.
    """
    pre = pairs[pairs["post"].eq(0)]
    a, b = _ols(np.column_stack([np.ones(len(pre)), pre["x"]]), pre["y"].to_numpy())
    post = pairs[pairs["post"].eq(1)]
    n_top_season = None
    if cs is not None:
        prev_year = int(post["year"].iloc[0])
        q = cs[(cs["game_year"] == prev_year) & cs["qualified"]]["frame_init_rate"]
        cut = q.quantile(1 - top_share)
        n_top_season = int((q >= cut).sum())
    else:
        cut = post["x"].quantile(1 - top_share)
    top = post[post["x"] >= cut]
    predicted = a + b * top["x"]
    per_season_called = top["n_called_next"].mean()
    gap_rate = (top["y"] - predicted).mean()
    # The same gap for every catcher in the post pair. Net framing loses the
    # batter-won overturns for all catchers, so the elite loss that a team
    # would pay to avoid is the top group's gap minus the field's.
    field_gap = (post["y"] - (a + b * post["x"])).mean()
    rel = gap_rate - field_gap
    predicted_edge = predicted.mean() - (a + b * post["x"]).mean()  # over the field
    rest = post[post["x"] < cut]
    others_gap = (rest["y"] - (a + b * rest["x"])).mean()
    rel_others = gap_rate - others_gap
    return {
        "gap_vs_others_rate": rel_others,  # the field without the top group
        "gap_vs_others_runs_per_season": rel_others * per_season_called / 1000.0,
        "gap_field_rate": field_gap,
        "gap_vs_field_rate": rel,
        "gap_vs_field_runs_per_season": rel * per_season_called / 1000.0,
        "gap_vs_field_share": -rel / predicted_edge,  # share of the predicted edge over the field lost
        "n_top_season": n_top_season,
        "n_top": len(top),
        "rate_prev": top["x"].mean(),
        "rate_predicted": predicted.mean(),
        "rate_actual": top["y"].mean(),
        "gap_rate": gap_rate,
        "gap_runs_per_season": gap_rate * per_season_called / 1000.0,
        "gap_wins_per_season": gap_rate * per_season_called / 1000.0 / RUNS_PER_WIN,
        "share_of_predicted_lost": 1 - top["y"].mean() / predicted.mean(),
    }


def selection_check(cs: pd.DataFrame, post_year: int, share: float = 0.10) -> pd.DataFrame:
    """Did teams keep playing their best and worst framers? For each season, the
    top and bottom framing deciles among qualified catchers, and how many
    qualified again the next season with what share of called pitches."""
    rows = []
    for year in sorted(cs["game_year"].unique())[:-1]:
        q = cs[(cs["game_year"] == year) & cs["qualified"]]
        nxt = cs[cs["game_year"] == year + 1].set_index("fielder_2")
        total_next = nxt["n_called"].sum()
        for name, grp in (("top", q[q["frame_init_rate"] >= q["frame_init_rate"].quantile(1 - share)]),
                          ("bottom", q[q["frame_init_rate"] <= q["frame_init_rate"].quantile(share)])):
            ids = grp["fielder_2"]
            n_next = nxt.reindex(ids)["n_called"].fillna(0)
            rows.append({
                "pair": f"{year}-{str(year + 1)[-2:]}", "post": int(year + 1 == post_year), "group": name,
                "n": len(ids), "requalified": int((nxt.reindex(ids)["qualified"] == True).sum()),  # noqa: E712
                "share_called_next": n_next.sum() / total_next,
            })
    return pd.DataFrame(rows)


def elite_placebo(cs: pd.DataFrame, first_post: int, last_post: int,
                  outcome: str = "frame_init_rate") -> pd.DataFrame:
    """The elite-gap calculation run on pre-ABS seasons, each treated in turn as
    if it were the ABS season (only earlier seasons used as the "pre" period).
    Shows how big the gap gets with no ABS at all."""
    rows = []
    for year in range(first_post, last_post + 1):
        sub = cs[cs["game_year"] <= year]
        pairs = build_pairs(sub, year, outcome)
        if pairs["post"].eq(0).sum() < 10:
            continue
        g = elite_gap(pairs, cs=sub)
        rows.append({"placebo_year": year, **g})
    return pd.DataFrame(rows)


def decomposition(gap_init: dict, gap_net: dict, n_called: float) -> pd.DataFrame:
    """Split the 2025 top framers' change into regression to the mean, the
    first-call change (vs the field) and what batters' challenges took (vs the field).

    The rows other than regression to the mean add up to the pre-registered raw
    net gap (actual net rate minus the no-ABS prediction)."""
    parts = [
        ("field first-call shift", gap_init["gap_field_rate"]),
        ("regression to the mean", gap_init["rate_predicted"] - gap_init["rate_prev"]),
        ("first-call change vs field", gap_init["gap_vs_field_rate"]),
        ("challenged away vs field", gap_net["gap_vs_field_rate"] - gap_init["gap_vs_field_rate"]),
        ("league-wide loss to batter challenges", gap_net["gap_field_rate"] - gap_init["gap_field_rate"]),
    ]
    df = pd.DataFrame(parts, columns=["component", "runs_per_1000_called"])
    df["runs_per_season"] = df["runs_per_1000_called"] * n_called / 1000.0
    return df


def elite_bootstrap(cs: pd.DataFrame, post_year: int, outcome: str, n_boot: int = 2000,
                    seed: int = 0, top_share: float = 0.10) -> dict:
    """Catcher-cluster bootstrap of the field-relative elite gap (runs per season).

    The top-decile cutoff stays at its value in the real 2025 data; catchers are
    resampled with all their season pairs, and the pre-period fit is redone.
    The interval covers which catchers were sampled only: catcher-season
    framing values are taken as fixed, so uncertainty from the expected-call
    model and the run values is not in it. Draws with fewer than 2 top
    catchers or 10 pre-period pairs are skipped (``draws`` counts the rest).
    The share interval can be wide when the predicted edge is small; prefer
    the runs interval.
    """
    pairs = build_pairs(cs, post_year, outcome)
    q = cs[(cs["game_year"] == post_year - 1) & cs["qualified"]]["frame_init_rate"]
    cut = q.quantile(1 - top_share)
    rng = np.random.default_rng(seed)
    groups = {k: v.index.to_numpy() for k, v in pairs.groupby("fielder_2")}
    keys = np.array(list(groups))
    runs, share = [], []
    for _ in range(n_boot):
        idx = np.concatenate([groups[k] for k in rng.choice(keys, size=len(keys), replace=True)])
        b = pairs.loc[idx].reset_index(drop=True)
        pre, post = b[b["post"].eq(0)], b[b["post"].eq(1)]
        top = post[post["x"] >= cut]
        if len(top) < 2 or len(pre) < 10:
            continue
        a0, b0 = _ols(np.column_stack([np.ones(len(pre)), pre["x"]]), pre["y"].to_numpy())
        rel = (top["y"] - (a0 + b0 * top["x"])).mean() - (post["y"] - (a0 + b0 * post["x"])).mean()
        edge = (a0 + b0 * top["x"]).mean() - (a0 + b0 * post["x"]).mean()
        runs.append(rel * top["n_called_next"].mean() / 1000.0)
        share.append(-rel / edge)
    point = elite_gap(pairs, top_share=top_share, cs=cs)
    return {"outcome": outcome, "draws": len(runs), "n_boot": n_boot,
            "runs_point": point["gap_vs_field_runs_per_season"],
            "share_point": point["gap_vs_field_share"],
            "runs_lo95": float(np.percentile(runs, 2.5)), "runs_hi95": float(np.percentile(runs, 97.5)),
            "share_lo95": float(np.percentile(share, 2.5)), "share_hi95": float(np.percentile(share, 97.5))}
