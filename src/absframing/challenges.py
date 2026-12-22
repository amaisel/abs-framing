"""Design 2: how well did teams use their challenges?

Pipeline:
1. ``add_challenge_state``: replay each game to know how many challenges each
   team held before every called pitch.
2. ``opportunities``: called pitches that went against a side still holding a
   challenge, with the oriented margin (positive = the challenger is right).
3. ``fit_perception``: a probit of "challenged" on the oriented margin, by side.
   Read as a threshold rule on a noisy view of the pitch: the player sees
   m_hat = m + e, e ~ N(0, sigma), and challenges when m_hat > t. The probit
   slope is 1/sigma and the 50% point is t.
4. ``add_belief``: the chance a challenge wins given what the player saw,
   q(m_hat) = P(m > 0 | m_hat), with the 2026 opportunities as the prior.
   ABS itself is deterministic given the pitch, so all uncertainty is the
   player's.
5. ``hold_value``: backward induction for the value of holding a challenge,
   dV(inning, challenges left), given the 2026 stream of opportunities.
6. ``simulate_policies``: replay every 2026 game with the best threshold a
   player with the same eyesight could use (challenge iff q(m_hat) >
   dV / (dV + RV)), tracking each team's challenges as they are won and lost,
   and score runs gained from overturns. The same replay with the threshold
   players actually used checks that the model reproduces real behaviour.
   (``evaluate`` scores decisions one at a time on the real challenge state;
   it ignores that a more aggressive policy runs out of challenges, so it is
   kept as a diagnostic only.)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm

START_CHALLENGES = 2

# 2026 regular-season games played without ABS (Savant's game feed has
# hasAbs = false): Mexico City (Apr 25-26), Field of Dreams (Aug 13) and the
# Little League Classic (Aug 23). No challenges were possible in them.
NO_ABS_GAMES_2026 = {825093, 825094, 823669, 823745}
TWO_WAY_PITCHERS = {660271}  # Ohtani: bats and pitches as a regular
LAST_STAGE = 9
MIN_PA_HITTER = 50


def batter_pa(df: pd.DataFrame) -> pd.Series:
    """Plate appearances per batter. Pass every pitch of the season (not only
    called pitches): a plate appearance with no called pitch still counts."""
    return df.drop_duplicates(["game_pk", "at_bat_number"]).groupby("batter").size()


def challengeable(df: pd.DataFrame, pa: pd.Series | None = None,
                  min_pa: int = MIN_PA_HITTER) -> pd.Series:
    """Called pitches on which a challenge was allowed: an ABS game, and not a
    position player pitching (the rules forbid challenges then). A position
    player pitching is a pitcher with ``min_pa``+ plate appearances as a batter
    that season, other than known two-way players. ``pa`` is ``batter_pa`` on
    the full season; without it, plate appearances are counted from ``df``,
    which undercounts when ``df`` holds only called pitches."""
    if pa is None:
        pa = batter_pa(df)
    hitters = set(pa[pa >= min_pa].index) - TWO_WAY_PITCHERS
    return ~df["game_pk"].isin(NO_ABS_GAMES_2026) & ~df["pitcher"].isin(hitters)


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


def add_stakes(opp: pd.DataFrame, dv: pd.DataFrame) -> pd.DataFrame:
    """Add ``z`` = logit of the breakeven dV / (dV + RV): how much is at stake
    in holding versus using a challenge on this pitch."""
    opp = opp.drop(columns=["dV", "z"], errors="ignore").merge(
        dv[["stage", "left", "dV"]], on=["stage", "left"], how="left")
    be = (opp["dV"] / (opp["dV"] + opp["rv"])).clip(1e-4, 1 - 1e-4)
    opp["z"] = np.log(be / (1 - be))
    return opp


def fit_perception(opp: pd.DataFrame, window_in: float = 6.0) -> pd.DataFrame:
    """Probit of challenging on the oriented margin, per side.

    P(took) = Phi(a + b*m + c*z): a threshold rule m_hat > t(z) on a noisy view
    m_hat = m + N(0, sigma), with sigma = 1/b and t(z) = -(a + c*z)/b. When
    ``opp`` has the stakes column ``z`` (see ``add_stakes``) the threshold moves
    with the breakeven, so players who wait for big moments are not read as
    having poor eyesight; without it, c = 0.
    """
    rows = []
    for side, g in opp.groupby("side"):
        g = g[g["m"].abs() <= window_in]
        cols = ["m", "z"] if "z" in g.columns else ["m"]
        X = sm.add_constant(g[cols].to_numpy())
        res = sm.Probit(g["took"].astype(int).to_numpy(), X).fit(disp=False)
        a, b = res.params[0], res.params[1]
        c = res.params[2] if len(cols) == 2 else 0.0
        zmed = float(np.median(g["z"])) if "z" in g.columns else 0.0
        rows.append({"side": side, "a": a, "b": b, "c": c, "sigma": 1.0 / b,
                     "m50_at_z0": -a / b, "m50_typical": -(a + c * zmed) / b, "n": len(g)})
    return pd.DataFrame(rows)


def fit_perception_attention(opp: pd.DataFrame, window_in: float = 12.0) -> pd.DataFrame:
    """Robustness variant: P(took) = lam * Phi(a + b*m + c*z).

    ``lam`` is the chance a player considers challenging at all. The plain
    probit has lam = 1, so it reads every obvious miss left alone as poor
    eyesight; here such misses can be inattention instead. ``lam`` is only
    pinned down by pitches far enough from the edge that an attentive player
    would nearly always challenge, so the window is wider than the plain
    probit's (12 inches by default). ``converged`` and ``loglik_gain`` (over
    the same model with lam fixed near 1) are reported; a negative gain means
    the optimizer did not reach the plain probit's fit.
    """
    from scipy.optimize import minimize

    base = fit_perception(opp, window_in).set_index("side")  # start values
    rows = []
    for side, g in opp.groupby("side"):
        g = g[g["m"].abs() <= window_in]
        y = g["took"].astype(int).to_numpy()
        m, z = g["m"].to_numpy(), g["z"].to_numpy() if "z" in g.columns else np.zeros(len(g))

        def nll(th):
            a, b, c, t = th
            lam = 1.0 / (1.0 + np.exp(-t))
            pr = np.clip(lam * norm.cdf(a + b * m + c * z), 1e-12, 1 - 1e-12)
            return -(y * np.log(pr) + (1 - y) * np.log(1 - pr)).sum()

        r0 = base.loc[side]
        start = [r0["a"], r0["b"], r0["c"], 3.0]
        res = minimize(nll, start, method="Nelder-Mead", options={"maxiter": 4000, "xatol": 1e-6, "fatol": 1e-4})
        a, b, c, t = res.x
        lam = 1.0 / (1.0 + np.exp(-t))
        zmed = float(np.median(z))
        rows.append({"side": side, "a": a, "b": b, "c": c, "lam": lam, "sigma": 1.0 / b,
                     "m50_at_z0": -a / b, "m50_typical": -(a + c * zmed) / b,
                     "n": len(g), "converged": bool(res.success),
                     "loglik_gain": nll(list(start[:3]) + [30.0]) - res.fun})
    return pd.DataFrame(rows)


GRID = np.arange(-20.0, 20.0 + 1e-9, 0.05)


def posterior_curve(m: np.ndarray, sigma: float, grid: np.ndarray = GRID) -> np.ndarray:
    """q(m_hat) = P(m > 0 | m_hat) on ``grid``, with the empirical m as prior."""
    bins = np.append(grid - 0.025, grid[-1] + 0.025)
    win, edges = np.histogram(m[m > 0], bins=bins)  # winners and losers binned apart,
    lose, _ = np.histogram(m[m <= 0], bins=bins)  # so the bin at zero is split exactly
    centers = 0.5 * (edges[:-1] + edges[1:])
    k = norm.pdf((grid[:, None] - centers[None, :]) / sigma)
    num = k @ win
    den = k @ (win + lose)
    q = np.divide(num, den, out=np.zeros_like(num), where=den > 0)
    return np.maximum.accumulate(q)  # monotone in m_hat


def add_belief(opp: pd.DataFrame, perception: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Add ``sigma``, a simulated view ``m_hat`` and the belief ``p`` = q(m_hat)."""
    rng = np.random.default_rng(seed)
    opp = opp.copy()
    sig = perception.set_index("side")["sigma"]
    opp["sigma"] = opp["side"].map(sig)
    opp["m_hat"] = opp["m"] + opp["sigma"] * rng.standard_normal(len(opp))
    opp["p"] = 0.0
    for side, g in opp.groupby("side"):
        q = posterior_curve(g["m"].to_numpy(), sig[side])
        opp.loc[g.index, "p"] = np.interp(g["m_hat"], GRID, q)
    return opp


def _threshold(q: np.ndarray, breakeven: np.ndarray) -> np.ndarray:
    """Smallest m_hat at which q(m_hat) reaches each breakeven."""
    idx = np.searchsorted(q, breakeven, side="left")
    t = GRID[np.clip(idx, 0, len(GRID) - 1)]
    return np.where(idx >= len(GRID), np.inf, t)  # never reachable: never challenge


def hold_value(
    opp: pd.DataFrame, team_games: int, slots: int = 40, max_draws: int = 20000, seed: int = 0,
    arrivals: pd.Series | None = None,
) -> pd.DataFrame:
    """Value of holding n challenges at the middle of each inning, by backward induction.

    Opportunities arrive in ``slots`` steps per inning with the 2026 arrival
    rate; each draws (p, RV) from that inning's empirical pool, which mixes
    offense and defense because the two share one pool of challenges.
    ``arrivals`` (called pitches per stage, whatever challenges were held)
    sets the arrival rate; without it the rate counts only pitches against a
    side that still held a challenge, which understates it late in games.
    """
    rng = np.random.default_rng(seed)
    n_max = START_CHALLENGES
    V = np.zeros(n_max + 1)  # value after the last stage
    rows = []
    for stage in range(LAST_STAGE, 0, -1):
        pool = opp[opp["stage"] == stage]
        rate = (arrivals[stage] if arrivals is not None else len(pool)) / team_games
        q = min(rate / slots, 1.0)
        if len(pool) > max_draws:
            pool = pool.iloc[rng.choice(len(pool), max_draws, replace=False)]
        p, rv = pool["p"].to_numpy(), pool["rv"].to_numpy()
        lam = pool["lam"].to_numpy() if "lam" in pool.columns else 1.0
        mid = None
        for s in range(slots, 0, -1):
            new = V.copy()
            for n in range(1, n_max + 1):
                go = p * rv + p * V[n] + (1 - p) * V[n - 1]
                new[n] = (1 - q) * V[n] + q * (lam * np.maximum(V[n], go) + (1 - lam) * V[n]).mean()
            V = new
            if s == slots // 2:
                mid = V.copy()
        for n in range(1, n_max + 1):
            rows.append({"stage": stage, "left": n, "dV": mid[n] - mid[n - 1],
                         "opps_per_team_game": rate})
    return pd.DataFrame(rows).sort_values(["stage", "left"]).reset_index(drop=True)


def evaluate(opp: pd.DataFrame, dv: pd.DataFrame) -> pd.DataFrame:
    """Score actual decisions and the best feasible threshold on real outcomes.

    For each opportunity: ``payoff`` = RV if a challenge would win, else -dV.
    ``p_opt`` is the chance a player with the side's eyesight would challenge
    under the best rule, Phi((m - t*) / sigma), with t* where q(m_hat) equals
    the breakeven dV / (dV + RV). ``p_obs`` is the same chance at the
    threshold players actually used (the probit's 50% point).
    """
    opp = opp.merge(dv[["stage", "left", "dV"]], on=["stage", "left"], how="left")
    opp["payoff"] = np.where(opp["wins"], opp["rv"], -opp["dV"])
    opp["breakeven"] = opp["dV"] / (opp["dV"] + opp["rv"])
    opp["t_opt"] = np.nan
    for side, g in opp.groupby("side"):
        q = posterior_curve(g["m"].to_numpy(), g["sigma"].iloc[0])
        opp.loc[g.index, "t_opt"] = _threshold(q, g["breakeven"].to_numpy())
    opp["p_opt"] = norm.cdf((opp["m"] - opp["t_opt"]) / opp["sigma"])
    opp["ev_taken"] = np.where(opp["took"], opp["payoff"], 0.0)
    opp["ev_best"] = opp["p_opt"] * opp["payoff"]
    opp["ev_oracle"] = np.maximum(opp["payoff"], 0.0)
    gap = (opp["p_opt"] - opp["took"].astype(float)) * opp["payoff"]
    opp["lost_missed"] = np.where(opp["wins"], gap, 0.0)  # winnable calls left alone
    opp["lost_bad"] = np.where(~opp["wins"], gap, 0.0)  # challenges burned on right calls
    return opp


def summarize(ev: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = ev.groupby(by).agg(
        opportunities=("payoff", "size"),
        challenges=("took", "sum"),
        optimal_challenges=("p_opt", "sum"),
        overturns=("ev_taken", lambda x: int((x > 0).sum())),
        ev_taken=("ev_taken", "sum"),
        ev_best=("ev_best", "sum"),
        ev_oracle=("ev_oracle", "sum"),
        lost_bad=("lost_bad", "sum"),
        lost_missed=("lost_missed", "sum"),
    ).reset_index()
    g["runs_left"] = g["ev_best"] - g["ev_taken"]
    return g


def simulate_policies(
    post: pd.DataFrame, perception: pd.DataFrame, dv: pd.DataFrame,
    opp_prior: pd.DataFrame, n_sims: int = 20, seed: int = 0,
    dv_stakes: pd.DataFrame | None = None, inattentive: tuple[str, ...] = ("optimal", "observed"),
) -> pd.DataFrame:
    """Replay 2026 under two threshold policies and return runs gained by team and side.

    ``post`` is every 2026 called pitch, in game order, with ``call_initial``,
    ``margin_in``, ``rv_state``, ``inning`` and team columns. ``opp_prior`` is
    the opportunity table whose margins give the prior for q(m_hat).
    Policies: ``optimal`` (breakeven from ``dv``) and ``observed`` (the
    probit's threshold t(z) = -(a + c*z)/b). ``dv_stakes`` is the dV whose
    stakes ``z`` the probit was fitted on (see ``add_stakes``); it defaults to
    ``dv``. Each pitch's noise draw is shared by the two policies.

    If ``perception`` has ``lam`` (see ``fit_perception_attention``), a player
    considers each call with that probability, under the policies named in
    ``inattentive``; the others consider every call.
    """
    rng = np.random.default_rng(seed)
    post = post.sort_values(["game_pk", "at_bat_number", "pitch_number"])
    sig = perception.set_index("side")["sigma"]
    pa = perception.set_index("side")
    off = post["call_initial"].to_numpy() == 1  # strike called: batting side may challenge
    side_name = np.where(off, "offense", "defense")
    m = np.where(off, -post["margin_in"], post["margin_in"]).astype(float)
    rv = post["rv_state"].abs().to_numpy(dtype=float)
    stage = post["inning"].clip(upper=LAST_STAGE).astype(int).to_numpy()
    inning = post["inning"].astype(int).to_numpy()
    sigma = np.where(off, sig["offense"], sig["defense"])
    wins = m > 0

    # Optimal threshold for 1 and 2 challenges left, per pitch.
    q = {sd: posterior_curve(opp_prior.loc[opp_prior["side"] == sd, "m"].to_numpy(), sig[sd])
         for sd in ("defense", "offense")}
    dvt = dv.set_index(["stage", "left"])["dV"]
    dvs = (dv if dv_stakes is None else dv_stakes).set_index(["stage", "left"])["dV"]
    t_opt = np.zeros((len(post), START_CHALLENGES + 1))
    t_obs = np.zeros((len(post), START_CHALLENGES + 1))
    for n in range(1, START_CHALLENGES + 1):
        keys = list(zip(stage, [n] * len(stage)))
        d = dvt.loc[keys].to_numpy()
        be = d / (d + rv)
        ds = dvs.loc[keys].to_numpy()
        bs = np.clip(ds / (ds + rv), 1e-4, 1 - 1e-4)  # same as add_stakes
        zz = np.log(bs / (1 - bs))
        for sd in ("defense", "offense"):
            mask = side_name == sd
            t_opt[mask, n] = _threshold(q[sd], be[mask])
            t_obs[mask, n] = -(pa.loc[sd, "a"] + pa.loc[sd, "c"] * zz[mask]) / pa.loc[sd, "b"]

    # Challenger team: 0 = home, 1 = away. Defense is home in the top half.
    top = post["inning_topbot"].eq("Top").to_numpy()
    team_idx = np.where(off, np.where(top, 1, 0), np.where(top, 0, 1)).astype(int)
    games = post["game_pk"].to_numpy()

    z = rng.standard_normal((len(post), n_sims))
    lam = np.where(off, pa["lam"].get("offense", 1.0), pa["lam"].get("defense", 1.0)) if "lam" in pa else np.ones(len(post))
    attend_draw = rng.random((len(post), n_sims)) < lam[:, None]
    attend = {k: attend_draw if k in inattentive else np.ones_like(attend_draw) for k in ("optimal", "observed")}
    gained = {k: np.zeros((len(post), n_sims)) for k in ("optimal", "observed")}
    took = {k: np.zeros((len(post), n_sims), dtype=bool) for k in ("optimal", "observed")}
    sims = np.arange(n_sims)
    left = {k: np.full((2, n_sims), START_CHALLENGES) for k in gained}
    last_game, last_inning = None, 0
    for i in range(len(post)):
        if games[i] != last_game:
            last_game, last_inning = games[i], 0
            for k in left:
                left[k][:] = START_CHALLENGES
        if inning[i] != last_inning:
            if inning[i] >= 10:
                for k in left:
                    left[k][left[k] == 0] = 1
            last_inning = inning[i]
        mh = m[i] + sigma[i] * z[i]
        t = team_idx[i]
        for k in left:
            L = left[k][t]
            thr = t_opt[i, L] if k == "optimal" else t_obs[i, L]
            go = (L > 0) & (mh > thr) & attend[k][i]
            took[k][i] = go
            if wins[i]:
                gained[k][i] = go * rv[i]
            else:
                left[k][t] = L - go

    base = pd.DataFrame({
        "team": np.where(team_idx == 0, post["home_team"], post["away_team"]),
        "side": side_name,
        "stage": stage,
        "game_pk": games,
    })
    out = []
    for k in gained:
        b = base.copy()
        b["policy"] = k
        b["challenges"] = took[k].mean(axis=1)
        b["overturns"] = (took[k] & wins[:, None]).mean(axis=1)
        b["runs"] = gained[k].mean(axis=1)
        out.append(b)
    actual = base.copy()
    actual["policy"] = "actual"
    tk = np.where(off, post["challenger_role"].eq("batter"),
                  post["challenger_role"].isin(["catcher", "pitcher"]))
    won = tk & post["overturned"].to_numpy(dtype=bool)  # recorded result, not the rebuilt zone
    actual["challenges"] = tk.astype(float)
    actual["overturns"] = won.astype(float)
    actual["runs"] = np.where(won, rv, 0.0)
    actual["zone_mismatch"] = (won != (tk & wins)).astype(float)
    out.append(actual)
    return pd.concat(out, ignore_index=True)


def compare_policies(sim: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Runs gained per policy, side by side, and runs left vs the optimal policy."""
    g = sim.groupby(by + ["policy"])[["challenges", "overturns", "runs"]].sum().unstack("policy")
    g.columns = [f"{a}_{b}" for a, b in g.columns]
    g["runs_left"] = g["runs_optimal"] - g["runs_actual"]
    return g.reset_index()


def team_intervals(sim: pd.DataFrame, n_boot: int = 1000, seed: int = 0) -> pd.DataFrame:
    """Game-bootstrap interval for each team's runs left (optimal minus actual).

    Resamples a team's games with replacement. It captures which pitches and
    outcomes a team happened to get, not uncertainty in the model itself.
    """
    rng = np.random.default_rng(seed)
    g = sim.groupby(["team", "game_pk", "policy"])["runs"].sum().unstack("policy")
    g["left"] = g["optimal"] - g["actual"]
    rows = []
    for team, t in g.groupby(level="team"):
        x = t["left"].to_numpy()
        boot = x[rng.integers(0, len(x), (n_boot, len(x)))].sum(axis=1)
        rows.append({"team": team, "runs_left": x.sum(), "lo90": np.percentile(boot, 5),
                     "hi90": np.percentile(boot, 95), "sd": boot.std()})
    return pd.DataFrame(rows)
