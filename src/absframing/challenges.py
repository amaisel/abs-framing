"""Design 2: how well did teams use their challenges?

Pipeline:
1. ``add_challenge_state``: replay each game to know how many challenges each
   team held before every called pitch.
2. ``opportunities``: called pitches that went against a side still holding a
   challenge, with the oriented margin (positive = the challenger is right).
3. ``fit_perception``: a probit of "challenged" on the oriented margin, by side.
   Its slope measures how sharply players read the pitch: perception noise
   sigma = 1/slope (inches). Belief that a challenge wins is Phi(margin/sigma).
4. ``hold_value``: backward induction for the value of holding a challenge,
   dV(inning, challenges left), given the 2026 stream of opportunities.
5. ``evaluate``: expected value of each decision against the optimal rule
   challenge iff p*RV > (1-p)*dV, which is a breakeven of dV / (dV + RV).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm

START_CHALLENGES = 2
LAST_STAGE = 9


def add_challenge_state(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``def_left`` and ``off_left``: challenges each side held before the pitch.

    Rules (2026): two per team per game, kept when the challenge wins. A team
    that starts an extra inning with none gets one for that inning.
    """
    df = df.sort_values(["game_pk", "at_bat_number", "pitch_number"]).copy()
    def_left = np.empty(len(df), dtype=int)
    off_left = np.empty(len(df), dtype=int)
    cols = ["game_pk", "inning", "defense_team", "offense_team", "challenger_role", "overturned"]
    left: dict = {}
    last_inning: dict = {}
    current_game = None
    for i, (game, inning, d, o, role, over) in enumerate(df[cols].itertuples(index=False, name=None)):
        if game != current_game:
            current_game = game
            left = {d: START_CHALLENGES, o: START_CHALLENGES}
            last_inning = {d: 0, o: 0}
        for team in (d, o):
            left.setdefault(team, START_CHALLENGES)
            if inning >= 10 and last_inning.get(team, 0) < inning and left[team] == 0:
                left[team] = 1
            last_inning[team] = inning
        def_left[i], off_left[i] = left[d], left[o]
        if isinstance(role, str):
            team = o if role == "batter" else d
            if not over:
                left[team] = max(left[team] - 1, 0)
    df["def_left"] = def_left
    df["off_left"] = off_left
    return df


def opportunities(df: pd.DataFrame) -> pd.DataFrame:
    """Called pitches a side could have challenged.

    Fielding side: a called ball, while it holds a challenge. Batting side: a
    called strike, while it holds one. Uses the umpire's initial call.
    """
    defense = df[(df["call_initial"] == 0) & (df["def_left"] > 0)].copy()
    defense["side"] = "defense"
    defense["team"] = defense["defense_team"]
    defense["left"] = defense["def_left"]
    defense["m"] = defense["margin_in"]
    defense["took"] = defense["challenger_role"].isin(["catcher", "pitcher"])

    offense = df[(df["call_initial"] == 1) & (df["off_left"] > 0)].copy()
    offense["side"] = "offense"
    offense["team"] = offense["offense_team"]
    offense["left"] = offense["off_left"]
    offense["m"] = -offense["margin_in"]
    offense["took"] = offense["challenger_role"].eq("batter")

    opp = pd.concat([defense, offense], ignore_index=True)
    opp["rv"] = opp["rv_state"].abs()
    opp["stage"] = opp["inning"].clip(upper=LAST_STAGE).astype(int)
    opp["wins"] = opp["m"] > 0
    return opp


def fit_perception(opp: pd.DataFrame, window_in: float = 6.0) -> pd.DataFrame:
    """Probit of challenging on the oriented margin, per side.

    Returns ``sigma`` (perception noise, inches) and ``m50`` (the margin at
    which the side challenges half the time; negative = aggressive).
    """
    rows = []
    for side, g in opp.groupby("side"):
        g = g[g["m"].abs() <= window_in]
        X = sm.add_constant(g[["m"]].to_numpy())
        res = sm.Probit(g["took"].astype(int).to_numpy(), X).fit(disp=False)
        a, b = res.params
        rows.append({"side": side, "a": a, "b": b, "sigma": 1.0 / b, "m50": -a / b, "n": len(g)})
    return pd.DataFrame(rows)


def add_belief(opp: pd.DataFrame, perception: pd.DataFrame) -> pd.DataFrame:
    opp = opp.copy()
    sigma = opp["side"].map(perception.set_index("side")["sigma"])
    opp["p"] = norm.cdf(opp["m"] / sigma)
    return opp


def hold_value(
    opp: pd.DataFrame, team_games: int, slots: int = 40, max_draws: int = 20000, seed: int = 0
) -> pd.DataFrame:
    """Value of holding n challenges at the middle of each inning, by backward induction.

    Opportunities arrive in ``slots`` steps per inning with the 2026 arrival
    rate; each draws (p, RV) from that inning's empirical pool, which mixes
    offense and defense because the two share one pool of challenges.
    """
    rng = np.random.default_rng(seed)
    n_max = START_CHALLENGES
    V = np.zeros(n_max + 1)  # value after the last stage
    rows = []
    for stage in range(LAST_STAGE, 0, -1):
        pool = opp[opp["stage"] == stage]
        rate = len(pool) / team_games
        q = min(rate / slots, 1.0)
        if len(pool) > max_draws:
            pool = pool.iloc[rng.choice(len(pool), max_draws, replace=False)]
        p, rv = pool["p"].to_numpy(), pool["rv"].to_numpy()
        mid = None
        for s in range(slots, 0, -1):
            new = V.copy()
            for n in range(1, n_max + 1):
                go = p * rv + p * V[n] + (1 - p) * V[n - 1]
                new[n] = (1 - q) * V[n] + q * np.maximum(V[n], go).mean()
            V = new
            if s == slots // 2:
                mid = V.copy()
        for n in range(1, n_max + 1):
            rows.append({"stage": stage, "left": n, "dV": mid[n] - mid[n - 1],
                         "opps_per_team_game": rate})
    return pd.DataFrame(rows).sort_values(["stage", "left"]).reset_index(drop=True)


def evaluate(opp: pd.DataFrame, dv: pd.DataFrame, oracle: bool = False) -> pd.DataFrame:
    """Expected value of challenging (vs not) for each opportunity, and what was done."""
    opp = opp.merge(dv[["stage", "left", "dV"]], on=["stage", "left"], how="left")
    p = opp["wins"].astype(float) if oracle else opp["p"]
    opp["ev"] = p * opp["rv"] - (1 - p) * opp["dV"]
    opp["breakeven"] = opp["dV"] / (opp["dV"] + opp["rv"])
    opp["optimal"] = opp["ev"] > 0
    opp["ev_taken"] = np.where(opp["took"], opp["ev"], 0.0)
    opp["ev_best"] = np.maximum(opp["ev"], 0.0)
    opp["lost_bad"] = np.where(opp["took"] & (opp["ev"] < 0), -opp["ev"], 0.0)
    opp["lost_missed"] = np.where(~opp["took"] & (opp["ev"] > 0), opp["ev"], 0.0)
    return opp


def summarize(ev: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = ev.groupby(by).agg(
        opportunities=("ev", "size"),
        challenges=("took", "sum"),
        optimal_challenges=("optimal", "sum"),
        ev_taken=("ev_taken", "sum"),
        ev_best=("ev_best", "sum"),
        lost_bad=("lost_bad", "sum"),
        lost_missed=("lost_missed", "sum"),
    ).reset_index()
    g["runs_left"] = g["ev_best"] - g["ev_taken"]
    return g
