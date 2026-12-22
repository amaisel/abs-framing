"""Triple-A robot umpire study: full ABS versus an umpire with challenges.

From 2023 to June 24, 2024, Triple-A split each week: in the early games of a
series the robot called every pitch, in the late games an umpire called them
and teams could challenge. From June 25, 2024 every game used challenges. The
design compares the early-minus-late gap in split weeks with the same gap in
challenge-only weeks, where it can only come from scheduling (rotations,
weekends, travel).

Everything here works on Baseball Savant's minor-league pitch rows (the
columns that ``scripts/triple_a/fetch_aaa.py`` keeps). See
``docs/triple-a/analysis-plan.md`` for the locked analysis.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from .zone import strike_margin_in

CALLED = {"called_strike": 1, "ball": 0, "blocked_ball": 0}
CLOSE_IN = 2.0  # a called pitch within this many inches of the edge is "close"

# Last day of the split format in 2024 (all games used challenges from June 25).
SPLIT_END_2024 = dt.date(2024, 6, 24)

# Events that end a play without ending a plate appearance.
NON_PA_PREFIXES = (
    "caught_stealing", "pickoff", "stolen_base", "wild_pitch", "passed_ball",
    "balk", "other_advance", "other_out", "runner_", "game_advisory", "ejection",
    "defensive_indiff", "truncated_pa", "intent_walk",
)
# Outs recorded on the play that ends a game's last half-inning.
EVENT_OUTS = {
    "field_out": 1, "strikeout": 1, "force_out": 1, "fielders_choice_out": 1, "sac_fly": 1,
    "sac_bunt": 1, "other_out": 1, "grounded_into_double_play": 2, "double_play": 2,
    "strikeout_double_play": 2, "sac_fly_double_play": 2, "sac_bunt_double_play": 2,
    "triple_play": 3, "caught_stealing_2b": 1, "caught_stealing_3b": 1, "caught_stealing_home": 1,
    "pickoff_1b": 1, "pickoff_2b": 1, "pickoff_3b": 1, "pickoff_caught_stealing_2b": 1,
    "pickoff_caught_stealing_3b": 1, "pickoff_caught_stealing_home": 1,
}
WALK_EVENTS = {"walk"}  # intentional walks are left out entirely: no pitch decides them
STRIKEOUT_EVENTS = {"strikeout", "strikeout_double_play"}
HBP_EVENTS = {"hit_by_pitch"}

OUTCOMES = ["bb_rate", "k_rate", "runs_per27", "pitches_per_pa"]
PRIMARY = "bb_rate"
OUTCOME_LABEL = {
    "bb_rate": "walks per plate appearance",
    "k_rate": "strikeouts per plate appearance",
    "runs_per27": "runs per 27 outs",
    "pitches_per_pa": "pitches per plate appearance",
}
# Each outcome is a ratio; it is weighted by its denominator.
OUTCOME_WEIGHT = {"bb_rate": "pa", "k_rate": "pa", "runs_per27": "outs", "pitches_per_pa": "pa"}


# ---------------------------------------------------------------- games

def _is_pa(events: pd.Series) -> pd.Series:
    ev = events.fillna("")
    return ev.ne("") & ~ev.str.startswith(NON_PA_PREFIXES)


def game_table(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per game: date, teams, and whether it was a doubleheader game."""
    g = raw.groupby("game_pk").agg(
        game_date=("game_date", "first"),
        home_team=("home_team", "first"),
        away_team=("away_team", "first"),
        max_inning=("inning", "max"),
    ).reset_index()
    g["game_date"] = pd.to_datetime(g["game_date"]).dt.date
    g["home_team"] = g["home_team"].astype(str)
    g["away_team"] = g["away_team"].astype(str)
    g["season"] = [d.year for d in g["game_date"]]
    n_same_day = g.groupby(["home_team", "away_team", "game_date"])["game_pk"].transform("size")
    g["doubleheader"] = n_same_day > 1
    return g


def assign_series(games: pd.DataFrame) -> pd.DataFrame:
    """Group games into series and number them within each series.

    A series is consecutive games between the same home and away team. A new
    one starts when the pairing changes, after a gap of three or more days, or
    after a two-day gap that lands on a Tuesday (the usual Monday off day).
    A two-day gap on another weekday is a rainout inside the series.
    """
    g = games.sort_values(["home_team", "away_team", "game_date", "game_pk"]).copy()
    dates = pd.to_datetime(g["game_date"])
    same_pair = (g["home_team"].eq(g["home_team"].shift()) & g["away_team"].eq(g["away_team"].shift()))
    gap = (dates - dates.shift()).dt.days
    tuesday = dates.dt.day_of_week.eq(1)
    new = (~same_pair | (gap >= 3) | ((gap == 2) & tuesday)).fillna(True).to_numpy(dtype=bool)
    g["series_id"] = np.cumsum(new).astype(int)
    g["series_pos"] = g.groupby("series_id").cumcount() + 1
    g["series_len"] = g.groupby("series_id")["game_pk"].transform("size")
    g["series_start"] = pd.to_datetime(g.groupby("series_id")["game_date"].transform("min")).dt.date
    # Standard: six games on six straight days, Tuesday to Sunday, no doubleheader.
    first = dates.groupby(g["series_id"]).transform("min")
    span = (dates.groupby(g["series_id"]).transform("max") - first).dt.days
    g["standard_series"] = (
        g["series_len"].eq(6) & span.eq(5) & first.dt.day_of_week.eq(1)
        & ~g.groupby("series_id")["doubleheader"].transform("any")
    )
    # Who was scheduled to call the game. Called-pitch checks (outcome-blind)
    # fit the weekday rule best: the robot called Tuesday-Thursday games, and
    # a holiday Monday that opened a series.
    dow = dates.dt.day_of_week
    g["early"] = dow.isin([1, 2, 3]) | (dow.eq(0) & g["series_pos"].eq(1))
    g["early_pos"] = g["series_pos"] <= 3  # games 1-3 of the series: robustness
    return g.sort_values("game_pk").reset_index(drop=True)


def zone_agreement(raw: pd.DataFrame, close_in: float = CLOSE_IN) -> pd.DataFrame:
    """Share of called pitches whose call matches the rebuilt zone, by game.

    This uses called pitches only, never plate-appearance outcomes, so it can
    be looked at before the plan is locked. ``sz_top``/``sz_bot`` in minor-league
    data are not exactly the ABS zone, so even robot games fall short of 100%.
    """
    d = raw.loc[raw["description"].isin(CALLED.keys())].dropna(
        subset=["plate_x", "plate_z", "sz_top", "sz_bot"]
    )
    m = strike_margin_in(d["plate_x"], d["plate_z"], d["sz_top"], d["sz_bot"])
    call = d["description"].map(CALLED).to_numpy()
    agree = (m > 0).astype(int) == call
    close = np.abs(m) < close_in
    t = pd.DataFrame({"game_pk": d["game_pk"].to_numpy(), "agree": agree, "close": close})
    out = t.groupby("game_pk").agg(n_called=("agree", "size"), agree_all=("agree", "mean"))
    c = t[t["close"]].groupby("game_pk")["agree"].agg(n_close="size", agree_close="mean")
    return out.join(c).reset_index()


def label_periods(games: pd.DataFrame, split_start_2023: dict | None = None,
                  default_start_2023: dt.date | None = None) -> pd.DataFrame:
    """Add ``period``: "split" (robot early, umpire late), "challenge" or "excluded".

    Periods go by the date each series started, so no series is cut in two.
    2024 series starting on or before June 24 are split, later ones
    challenge-only. 2025 is challenge-only. For 2023, ``split_start_2023``
    maps a home team to the first date its park used the split format (from
    the league's documented start); series starting earlier are excluded, and
    teams not in the map use ``default_start_2023``.
    """
    g = games.copy()
    split_start_2023 = split_start_2023 or {}
    starts = g["series_start"] if "series_start" in g else g["game_date"]
    period = []
    for season, home, date in zip(g["season"], g["home_team"], starts):
        if season == 2023:
            start = split_start_2023.get(home, default_start_2023)
            period.append("split" if start is not None and date >= start else "excluded")
        elif season == 2024:
            period.append("split" if date <= SPLIT_END_2024 else "challenge")
        elif season >= 2025:
            period.append("challenge")
        else:
            period.append("excluded")
    g["period"] = period
    g["split"] = g["period"].eq("split")
    return g


# ---------------------------------------------------------------- outcomes

def team_games(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per game and batting team, with plate-appearance outcomes.

    Also names the fielding side's main catcher (the one behind the plate for
    the most pitches) and the share of pitches he caught.
    """
    cols = ["game_pk", "home_team", "away_team", "inning", "inning_topbot", "at_bat_number",
            "pitch_number", "events", "outs_when_up", "fielder_2", "post_home_score", "post_away_score"]
    r = raw[cols].copy()
    for c in ("home_team", "away_team", "inning_topbot"):
        r[c] = r[c].astype(object)
    r["off_home"] = r["inning_topbot"].eq("Bot")
    r["offense_team"] = np.where(r["off_home"], r["home_team"], r["away_team"])
    r["defense_team"] = np.where(r["off_home"], r["away_team"], r["home_team"])
    r["is_pa"] = _is_pa(r["events"])
    ev = r["events"].fillna("")
    r["bb"] = r["is_pa"] & ev.isin(WALK_EVENTS)
    r["k"] = r["is_pa"] & ev.isin(STRIKEOUT_EVENTS)
    r["hbp"] = r["is_pa"] & ev.isin(HBP_EVENTS)

    key = ["game_pk", "offense_team"]
    pitches = r.groupby(["game_pk", "at_bat_number"]).size().rename("n_pitches")
    pa_rows = r[r["is_pa"]].join(pitches, on=["game_pk", "at_bat_number"])
    agg = pa_rows.groupby(key).agg(
        pa=("is_pa", "size"), bb=("bb", "sum"), k=("k", "sum"), hbp=("hbp", "sum"),
        pa_pitches=("n_pitches", "sum"),
    )
    side = r.groupby(key).agg(
        off_home=("off_home", "first"), defense_team=("defense_team", "first"),
        runs_home=("post_home_score", "max"), runs_away=("post_away_score", "max"),
    )
    catch = (r.dropna(subset=["fielder_2"]).groupby(key + ["fielder_2"]).size()
             .rename("n").reset_index().sort_values(key + ["n"], ascending=[True, True, False]))
    tot = catch.groupby(key)["n"].transform("sum")
    catch["catcher_share"] = catch["n"] / tot
    catch = catch.drop_duplicates(key).set_index(key)[["fielder_2", "catcher_share"]]
    # Outs: three per half-inning, except the game's last half-inning, which
    # gets the outs before its last play plus the outs on that play.
    halves = r.sort_values(["game_pk", "inning", "at_bat_number", "pitch_number"])
    halves = halves.assign(_bot=halves["off_home"].astype(int))
    last_row = halves.groupby(["game_pk", "inning", "_bot"]).tail(1)
    order = last_row["inning"] * 2 + last_row["_bot"]
    final = order.eq(order.groupby(last_row["game_pk"]).transform("max"))
    last_outs = (last_row["outs_when_up"].fillna(0)
                 + last_row["events"].map(EVENT_OUTS).fillna(0)).clip(upper=3)
    last_row = last_row.assign(outs=np.where(final, last_outs, 3))
    outs = last_row.groupby(key)["outs"].sum().rename("outs")
    tg = side.join(agg).join(catch).join(outs).reset_index()
    tg[["pa", "bb", "k", "hbp", "pa_pitches"]] = tg[["pa", "bb", "k", "hbp", "pa_pitches"]].fillna(0)
    tg["runs"] = np.where(tg["off_home"], tg["runs_home"], tg["runs_away"])
    tg = tg.drop(columns=["runs_home", "runs_away"])
    with np.errstate(invalid="ignore", divide="ignore"):
        tg["bb_rate"] = tg["bb"] / tg["pa"]
        tg["k_rate"] = tg["k"] / tg["pa"]
        tg["pitches_per_pa"] = tg["pa_pitches"] / tg["pa"]
        tg["runs_per27"] = np.where(tg["outs"] > 0, 27.0 * tg["runs"] / tg["outs"], np.nan)
    tg = tg.rename(columns={"fielder_2": "catcher"})
    return tg[tg["pa"] > 0].reset_index(drop=True)


def analysis_frame(tg: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Team-games joined to their game's series position and period."""
    cols = ["game_pk", "game_date", "season", "home_team", "away_team", "doubleheader",
            "series_id", "series_start", "series_pos", "series_len", "standard_series", "early",
            "early_pos", "period", "split"]
    df = tg.merge(games[cols], on="game_pk", how="inner", validate="many_to_one")
    df = df[df["period"].ne("excluded")].copy()
    df["early_split"] = (df["early"] & df["split"]).astype(int)
    df["month"] = pd.to_datetime(df["game_date"]).dt.month
    df["venue_season"] = df["home_team"].astype(str) + "_" + df["season"].astype(str)
    df["block"] = df["season"].astype(str) + "_" + df["period"]
    df["series_key"] = df["season"].astype(str) + "_" + df["series_id"].astype(str)
    return df.reset_index(drop=True)


# ---------------------------------------------------------------- estimation

def _fe_matrix(df: pd.DataFrame, fe: list[str]) -> pd.DataFrame:
    parts = [pd.get_dummies(df[c].astype(str), prefix=c, drop_first=True, dtype=float) for c in fe]
    return pd.concat(parts, axis=1) if parts else pd.DataFrame(index=df.index)


def _cr1_meat(Xw: np.ndarray, u: np.ndarray, clusters, n: int, k: int) -> np.ndarray:
    codes, _ = pd.factorize(pd.Series(np.asarray(clusters)))
    G = codes.max() + 1
    scores = np.zeros((G, Xw.shape[1]))
    np.add.at(scores, codes, Xw * u[:, None])
    adj = G / (G - 1) * (n - 1) / max(n - k, 1)
    return adj * (scores.T @ scores)


def wls_cluster(y, X: pd.DataFrame, w, clusters, clusters2=None, return_cov: bool = False):
    """Weighted least squares with a cluster-robust (CR1) covariance.

    With ``clusters2``, two-way clustering (Cameron, Gelbach and Miller):
    V = V1 + V2 - V12, where V12 clusters on the intersection.
    """
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    Xa = X.to_numpy(float)
    sw = np.sqrt(w)
    Xw, yw = Xa * sw[:, None], y * sw
    XtX_inv = np.linalg.pinv(Xw.T @ Xw)
    beta = XtX_inv @ (Xw.T @ yw)
    u = yw - Xw @ beta
    n, k = Xa.shape[0], int(np.linalg.matrix_rank(Xw))
    meat = _cr1_meat(Xw, u, clusters, n, k)
    if clusters2 is not None:
        both = pd.Series(np.asarray(clusters)).astype(str) + "|" + pd.Series(np.asarray(clusters2)).astype(str)
        meat = meat + _cr1_meat(Xw, u, clusters2, n, k) - _cr1_meat(Xw, u, both, n, k)
    V = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    out = (pd.Series(beta, index=X.columns), pd.Series(se, index=X.columns))
    if return_cov:
        return out + (pd.DataFrame(V, index=X.columns, columns=X.columns),)
    return out


def did_design(df: pd.DataFrame, early_col: str = "early",
               fe: tuple[str, ...] = ("block", "venue_season", "month"),
               early_by_season: bool = False, early_by_month: bool = False) -> pd.DataFrame:
    """Design matrix for the early x split difference in differences.

    ``early`` is the gap every season shares (scheduling); ``early_split`` is
    the extra gap in split weeks, the robot-minus-umpire effect.
    """
    X = pd.DataFrame(index=df.index)
    X["const"] = 1.0
    early = df[early_col].astype(float)
    if early_by_season:
        for s in sorted(df["season"].unique()):
            X[f"early_{s}"] = early * df["season"].eq(s)
    elif early_by_month:
        for m in sorted(df["month"].unique()):
            X[f"early_m{m}"] = early * df["month"].eq(m)
    else:
        X["early"] = early
    X["early_split"] = early * df["split"].astype(float)
    return pd.concat([X, _fe_matrix(df, list(fe))], axis=1)


def outcome_weights(df: pd.DataFrame, outcome: str) -> np.ndarray:
    """Each ratio is weighted by its denominator (plate appearances or outs)."""
    col = OUTCOME_WEIGHT.get(outcome)
    return df[col].to_numpy(float) if col else np.ones(len(df))


def estimate_did(df: pd.DataFrame, outcome: str, cluster: str = "series_key", **design_kw) -> dict:
    d = df.dropna(subset=[outcome])
    X = did_design(d, **design_kw)
    b, se = wls_cluster(d[outcome], X, outcome_weights(d, outcome), d[cluster])
    return {"outcome": outcome, "estimate": float(b["early_split"]), "se": float(se["early_split"]),
            "n_team_games": int(len(d)), "n_clusters": int(d[cluster].nunique())}


def did_se_only(df: pd.DataFrame, outcome: str, cluster: str = "series_key", **design_kw) -> float:
    """Standard error of the effect, without returning the estimate.

    Used for the power check, which must not reveal estimates.
    """
    return estimate_did(df, outcome, cluster=cluster, **design_kw)["se"]


def holm(pvals: dict[str, float]) -> dict[str, float]:
    """Holm-adjusted p-values."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out, running = {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


# ---------------------------------------------------------------- power

def series_contrast_sd(df: pd.DataFrame, outcome: str) -> tuple[float, int]:
    """SD across series of the early-minus-late mean, and the series count.

    Only the spread is returned, never the mean, so it can be computed on
    challenge-only data before the plan is locked.
    """
    d = df.dropna(subset=[outcome])
    w = outcome_weights(d, outcome)
    t = d.assign(_w=w, _wy=w * d[outcome])
    g = t.groupby(["series_key", "early"])[["_w", "_wy"]].sum()
    m = (g["_wy"] / g["_w"]).unstack("early")
    m = m.dropna()
    diff = m[True] - m[False]
    return float(diff.std(ddof=1)), int(len(diff))


def mde(se: float, alpha_z: float = 1.959964, power_z: float = 0.841621) -> float:
    """Smallest true effect detected 80% of the time at two-sided 5%."""
    return (alpha_z + power_z) * se


def analytic_se(sd_contrast: float, n_split_series: int, n_challenge_series: int) -> float:
    """SE of the difference in early-minus-late gaps between two sets of series."""
    return sd_contrast * np.sqrt(1.0 / n_split_series + 1.0 / n_challenge_series)


# ---------------------------------------------------------------- framing (question 2)

def called_pitch_table(raw: pd.DataFrame) -> pd.DataFrame:
    d = raw.loc[raw["description"].isin(CALLED.keys())].dropna(
        subset=["plate_x", "plate_z", "sz_top", "sz_bot", "fielder_2"]).copy()
    d["call"] = d["description"].map(CALLED).astype(int)
    d["game_year"] = pd.to_datetime(d["game_date"]).dt.year
    d["z_rel"] = (d["plate_z"] - d["sz_bot"]) / (d["sz_top"] - d["sz_bot"])
    d["off_home"] = d["inning_topbot"].eq("Bot")
    d["offense_team"] = np.where(d["off_home"], d["home_team"], d["away_team"])
    d["fielder_2"] = d["fielder_2"].astype(int)
    return d


def add_expected_strike(called: pd.DataFrame, umpire_mask: pd.Series, seed: int = 0) -> pd.DataFrame:
    """P(strike) from location, count and handedness, fit on umpire-called pitches.

    Fit within each season with two-fold cross-fitting by game, so no game's
    own pitches shape its expectation. Robot-called pitches are scored by the
    same model but never used to fit it.
    """
    from . import callmodel

    out = called.copy()
    out["p_strike"] = np.nan
    for _, idx in out.groupby("game_year").groups.items():
        s = out.loc[idx]
        fold = (s["game_pk"].astype("int64") % 2).to_numpy()
        ump = umpire_mask.loc[idx].to_numpy()
        fit_df = s.rename(columns={"call": "call_initial"})
        p = np.empty(len(s))
        for k in (0, 1):
            train = fit_df[(fold != k) & ump]
            m = callmodel.fit(train, seed=seed)
            p[fold == k] = callmodel.predict(m, fit_df[fold == k])
        out.loc[idx, "p_strike"] = p
    return out


def framing_leave_one_out(called: pd.DataFrame, umpire_mask: pd.Series,
                          shrink_k: float) -> pd.DataFrame:
    """Each catcher's umpire-day framing in a season, leaving out one game.

    Returns one row per (game, catcher): called-strikes-above-expected per
    called pitch on umpire-called pitches in that season, excluding that
    game, shrunk toward zero by n / (n + shrink_k).
    """
    u = called[umpire_mask.to_numpy()].copy()
    u["resid"] = u["call"] - u["p_strike"]
    cg = u.groupby(["game_year", "fielder_2", "game_pk"]).agg(r=("resid", "sum"), n=("resid", "size"))
    cs = cg.groupby(level=["game_year", "fielder_2"]).sum().rename(columns={"r": "R", "n": "N"})
    allg = called.groupby(["game_year", "fielder_2", "game_pk"]).size().rename("_n").to_frame()
    j = allg.join(cg, how="left").fillna({"r": 0.0, "n": 0}).join(cs, on=["game_year", "fielder_2"])
    j[["R", "N"]] = j[["R", "N"]].fillna(0)
    n_loo = j["N"] - j["n"]
    with np.errstate(invalid="ignore", divide="ignore"):
        rate = (j["R"] - j["r"]) / n_loo
    j["framing_loo"] = np.where(n_loo > 0, rate * n_loo / (n_loo + shrink_k), 0.0)
    j["n_loo"] = n_loo
    return j.reset_index()[["game_year", "fielder_2", "game_pk", "framing_loo", "n_loo"]]


def shrink_constant_split_half(called: pd.DataFrame, umpire_mask: pd.Series, min_pitches: int = 400) -> float:
    """k from split-half reliability (odd versus even games), per called pitch.

    For catcher-seasons with at least ``min_pitches`` umpire-called pitches,
    r = correlation of called-strikes-above-expected rates in odd and even
    games. If reliability of a mean over n pitches is n / (n + k), then
    k = n_half (1 - r) / r with n_half the median half-season count. Unlike
    the moment estimate it allows for pitches being correlated within a game.
    """
    u = called[umpire_mask.to_numpy()].copy()
    u["resid"] = u["call"] - u["p_strike"]
    u["half"] = u["game_pk"].astype("int64") % 2
    h = u.groupby(["game_year", "fielder_2", "half"])["resid"].agg(["sum", "size"]).unstack("half").dropna()
    h = h[(h[("size", 0)] + h[("size", 1)]) >= min_pitches]
    r0 = h[("sum", 0)] / h[("size", 0)]
    r1 = h[("sum", 1)] / h[("size", 1)]
    r = float(np.corrcoef(r0, r1)[0, 1])
    n_half = float(np.median((h[("size", 0)] + h[("size", 1)]) / 2))
    return n_half * (1 - r) / max(r, 1e-6)


def shrink_constant(called: pd.DataFrame, umpire_mask: pd.Series) -> float:
    """Method-of-moments k = noise variance / skill variance, per called pitch.

    Uses only called pitches. Skill variance is the between-catcher variance
    of season rates minus the average sampling variance.
    """
    u = called[umpire_mask.to_numpy()].copy()
    u["resid"] = u["call"] - u["p_strike"]
    u["v"] = u["p_strike"] * (1 - u["p_strike"])
    cs = u.groupby(["game_year", "fielder_2"]).agg(R=("resid", "sum"), N=("resid", "size"), V=("v", "sum"))
    cs = cs[cs["N"] >= 200]
    rate = cs["R"] / cs["N"]
    samp = cs["V"] / cs["N"] ** 2
    skill_var = max(float(np.average((rate - np.average(rate, weights=cs["N"])) ** 2, weights=cs["N"])
                          - np.average(samp, weights=cs["N"])), 1e-8)
    per_pitch_noise = float((cs["V"] / cs["N"]).mean())
    return per_pitch_noise / skill_var


# ---------------------------------------------------------------- loading

# Plain object columns: pyarrow-backed strings give nullable booleans that
# numpy.where and cumsum reject.
RAW_DTYPES = {c: object for c in ("home_team", "away_team", "description", "events",
                                   "inning_topbot", "stand", "p_throws", "game_type", "game_date")}


def load_raw(raw_dir, seasons=(2023, 2024, 2025)) -> pd.DataFrame:
    """Read the per-day files written by ``scripts/triple_a/fetch_aaa.py``."""
    from pathlib import Path

    files = sorted(p for p in Path(raw_dir).glob("*.csv.gz") if int(p.name[:4]) in set(seasons))
    if not files:
        raise FileNotFoundError(f"no day files for {list(seasons)} in {raw_dir}")
    parts = []
    for p in files:
        d = pd.read_csv(p, dtype=RAW_DTYPES)
        if len(d):
            parts.append(d)
    raw = pd.concat(parts, ignore_index=True)
    del parts
    if "game_type" in raw:
        raw = raw[raw["game_type"].fillna("R").eq("R")]
    raw = raw.drop_duplicates(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
    # Low-cardinality text as categories to keep memory down (the full set fits in 4 GB).
    for c in ("home_team", "away_team", "inning_topbot", "stand", "p_throws", "game_type", "description"):
        if c in raw:
            raw[c] = raw[c].astype("category")
    return raw


# ---------------------------------------------------------------- regime checks

def classify_robot(agree_close: pd.Series, threshold: float) -> pd.Series:
    """Call-pattern guess of who called the game: robot if close-call agreement is high."""
    return agree_close >= threshold


def detect_split_start_2023(games: pd.DataFrame, threshold: float, min_gap: float = 0.10) -> dict:
    """Check only: first date each 2023 home park shows the split pattern.

    A home series shows the pattern when its early games' mean close-call
    agreement is at least ``threshold`` and exceeds its late games' mean by
    ``min_gap``. The start is the first of two such home series in a row.
    Uses called pitches only. The analysis takes 2023 start dates from the
    leagues' documented dates; this is compared against them.
    """
    g = games[(games["season"] == 2023)].dropna(subset=["agree_close"])
    s = g.groupby(["home_team", "series_id", "early"]).agg(
        start=("game_date", "min"), agree=("agree_close", "mean")).unstack("early").dropna()
    t = pd.DataFrame({
        "home_team": s.index.get_level_values("home_team"),
        "start": s[("start", True)].to_numpy(),
        "ok": ((s[("agree", True)] >= threshold)
               & (s[("agree", True)] - s[("agree", False)] >= min_gap)).to_numpy(),
    }).sort_values(["home_team", "start"])
    out = {}
    for home, x in t.groupby("home_team"):
        f, st = x["ok"].to_numpy(), x["start"].to_numpy()
        for i in range(len(f) - 1):
            if f[i] and f[i + 1]:
                out[home] = st[i]
                break
    return out


def separating_threshold(games: pd.DataFrame) -> tuple[float, float]:
    """Robot/umpire cut from 2024 split games, whose dates are documented.

    Returns (threshold, gap): the midpoint and the difference of the median
    close-call agreement in early versus late 2024 split games. Called pitches only.
    """
    g = games[(games["season"] == 2024) & games["period"].eq("split")].dropna(subset=["agree_close"])
    hi, lo = g[g["early"]]["agree_close"].median(), g[~g["early"]]["agree_close"].median()
    return float((hi + lo) / 2), float(hi - lo)


def compliance_table(games: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Share of games whose call pattern looks robot-called, by period and series half."""
    g = games.dropna(subset=["agree_close"]).copy()
    g["robot_like"] = classify_robot(g["agree_close"], threshold)
    t = g.groupby(["season", "period", "early"]).agg(
        games=("game_pk", "size"), robot_like=("robot_like", "mean"),
        agree_close_median=("agree_close", "median")).reset_index()
    return t


# ---------------------------------------------------------------- question 2 estimation

def q2_frame(df: pd.DataFrame, framing: pd.DataFrame, min_share: float = 0.8,
             min_loo_pitches: int = 300) -> pd.DataFrame:
    """Team-games with the fielding catcher's leave-one-game-out framing, standardized.

    Keeps team-games where one catcher caught at least ``min_share`` of pitches
    and has at least ``min_loo_pitches`` umpire-called pitches elsewhere that season.
    """
    f = framing.rename(columns={"fielder_2": "catcher", "game_year": "season"})
    d = df.merge(f, on=["season", "catcher", "game_pk"], how="inner", validate="one_to_one")
    d = d[(d["catcher_share"] >= min_share) & (d["n_loo"] >= min_loo_pitches)].copy()
    sd = d.groupby("season")["framing_loo"].transform("std")
    mu = d.groupby("season")["framing_loo"].transform("mean")
    d["F"] = (d["framing_loo"] - mu) / sd
    # Team-season average of the catchers' framing: unaffected by which
    # catcher a team picks on a given day (the catcher-choice check).
    team = d.groupby(["season", "defense_team"])["framing_loo"].transform("mean")
    d["F_team"] = (team - team.groupby(d["season"]).transform("mean")) / team.groupby(d["season"]).transform("std")
    d["team_season"] = d["defense_team"].astype(str) + "_" + d["season"].astype(str)
    return d.reset_index(drop=True)


def catcher_selection(d2: pd.DataFrame, all_team_games: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Did teams start their better framer on umpire days? Uses no outcomes.

    Best framer = the catcher with the highest mean framing on the team that
    season. Selection gap = (late minus early best-framer share in split
    weeks) minus (the same in challenge weeks).
    """
    cs = d2.groupby(["season", "defense_team", "catcher"])["framing_loo"].mean().reset_index()
    best = cs.loc[cs.groupby(["season", "defense_team"])["framing_loo"].idxmax(),
                  ["season", "defense_team", "catcher"]].rename(columns={"catcher": "best_catcher"})
    d = d2.merge(best, on=["season", "defense_team"], how="left")
    d["top_framer"] = d["catcher"].eq(d["best_catcher"])
    t = d.groupby(["period", "early"]).agg(team_games=("F", "size"), mean_F=("F", "mean"),
                                           top_framer_share=("top_framer", "mean")).reset_index()
    n = all_team_games.groupby(["period", "early"]).size().rename("all_team_games").reset_index()
    t = t.merge(n, on=["period", "early"])
    x = t.set_index(["period", "early"])["top_framer_share"]
    gap = float((x[("split", False)] - x[("split", True)]) - (x[("challenge", False)] - x[("challenge", True)]))
    return t, gap


def q2_design(d: pd.DataFrame, fe=("block", "venue_season", "month")) -> pd.DataFrame:
    X = did_design(d, fe=fe)
    F = d["F"].astype(float)
    e = d["early"].astype(float)
    s = d["split"].astype(float)
    X["F"] = F
    X["F_early"] = F * e
    X["F_split"] = F * s
    X["F_early_split"] = F * e * s
    return X


def estimate_q2(d: pd.DataFrame, outcome: str, cluster: str = "catcher",
                cluster2: str | None = "series_key", f_col: str = "F") -> dict:
    """Change in the framing slope when the robot calls the game (difference in differences).

    ``F_early_split`` is how much a 1-SD better framer's effect on the outcome
    changes in robot games, beyond the early-versus-late change in
    challenge-only weeks. If the robot ignores framing, it should cancel the
    slope seen in umpire games.
    """
    dd = d.dropna(subset=[outcome]).assign(F=lambda x: x[f_col])
    X = q2_design(dd)
    b, se, V = wls_cluster(dd[outcome], X, outcome_weights(dd, outcome), dd[cluster].astype(str),
                           dd[cluster2].astype(str) if cluster2 else None, return_cov=True)
    late_split = b["F"] + b["F_split"]
    late_se = np.sqrt(V.loc["F", "F"] + V.loc["F_split", "F_split"] + 2 * V.loc["F", "F_split"])
    return {"outcome": outcome, "estimate": float(b["F_early_split"]), "se": float(se["F_early_split"]),
            "umpire_day_slope": float(late_split), "umpire_day_slope_se": float(late_se),
            "n_team_games": int(len(dd)), "n_clusters": int(dd[cluster].nunique())}
