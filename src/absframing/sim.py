"""Synthetic Statcast-shaped data with known framing effects.

Used by the tests and by ``scripts/run_study.py --synthetic`` to show the
pipeline recovers effects that were put in on purpose.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from .zone import strike_margin_in

TEAMS = [f"T{i:02d}" for i in range(30)]


def simulate(
    seasons=range(2021, 2027),
    abs_year: int = 2026,
    n_catchers: int = 40,
    called_per_catcher: int = 3000,
    rho: float = 0.8,
    skill_sd_in: float = 0.6,
    umpire_scale_in: float = 0.8,
    abs_skill_shrink: float = 0.6,
    batter_sigma_in: float = 1.5,
    batter_m50_in: float = 1.0,
    seed: int = 0,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Returns (pitches, challenges, true_skill).

    A catcher's skill is how many inches they stretch the zone; it follows an
    AR(1) across seasons. In ``abs_year`` umpires respond to skill only
    ``abs_skill_shrink`` as much (umpires adapt), and batters challenge
    strikes with probit noise ``batter_sigma_in``.
    """
    rng = np.random.default_rng(seed)
    seasons = list(seasons)
    skill = np.zeros((len(seasons), n_catchers))
    skill[0] = rng.normal(0, skill_sd_in, n_catchers)
    for t in range(1, len(seasons)):
        skill[t] = rho * skill[t - 1] + rng.normal(0, skill_sd_in * np.sqrt(1 - rho**2), n_catchers)
    true_skill = pd.DataFrame(
        [(y, 100000 + c, skill[t, c]) for t, y in enumerate(seasons) for c in range(n_catchers)],
        columns=["game_year", "fielder_2", "skill_in"],
    )

    frames, chal = [], []
    game_pk = 1
    pitches_per_game = 150
    for t, year in enumerate(seasons):
        n = n_catchers * called_per_catcher
        catcher = np.repeat(np.arange(n_catchers), called_per_catcher)
        games = catcher * 10_000 + np.arange(n) % called_per_catcher // pitches_per_game
        _, game_idx = np.unique(games, return_inverse=True)
        gpk = game_pk + game_idx
        game_pk = gpk.max() + 1
        order = np.arange(n) % pitches_per_game
        sz_top = rng.normal(3.4, 0.12, n)
        sz_bot = rng.normal(1.6, 0.08, n)
        x = rng.normal(0, 0.85, n)
        z = rng.normal(2.5, 0.85, n)
        balls = rng.integers(0, 4, n)
        strikes = rng.integers(0, 3, n)
        m = strike_margin_in(x, z, sz_top, sz_bot)
        k = abs_skill_shrink if year == abs_year else 1.0
        p_call = norm.cdf((m + k * skill[t, catcher]) / umpire_scale_in)
        call_init = (rng.random(n) < p_call).astype(int)
        rv = 0.10 + 0.05 * strikes + 0.03 * balls
        g_home = rng.integers(0, 30, game_idx.max() + 1)
        g_away = (g_home + 1 + rng.integers(0, 29, game_idx.max() + 1)) % 30
        home, away = g_home[game_idx], g_away[game_idx]
        top = order % 2 == 0
        df = pd.DataFrame({
            "game_pk": gpk, "game_date": f"{year}-06-01", "game_year": year, "game_type": "R",
            "at_bat_number": order // 4 + 1, "pitch_number": order % 4 + 1,
            "inning": np.minimum(order // 16 + 1, 9), "inning_topbot": np.where(top, "Top", "Bot"),
            "home_team": np.array(TEAMS)[home], "away_team": np.array(TEAMS)[away],
            "balls": balls, "strikes": strikes, "outs_when_up": rng.integers(0, 3, n),
            "on_1b": np.where(rng.random(n) < 0.3, 1.0, np.nan), "on_2b": np.nan, "on_3b": np.nan,
            "stand": np.where(rng.random(n) < 0.4, "L", "R"), "p_throws": np.where(rng.random(n) < 0.3, "L", "R"),
            "plate_x": x, "plate_z": z, "sz_top": sz_top, "sz_bot": sz_bot,
            "fielder_2": 100000 + catcher, "batter": 1, "pitcher": 2,
        })
        call_final = call_init.copy()
        if year == abs_year:
            u = rng.random(n)
            bat = (call_init == 1) & (u < 0.25 * norm.cdf((-m - batter_m50_in) / batter_sigma_in))
            fld = (call_init == 0) & (u < 0.25 * norm.cdf((m - batter_m50_in) / batter_sigma_in))
            over = (bat & (m < 0)) | (fld & (m > 0))
            call_final[over] = 1 - call_final[over]
            idx = np.flatnonzero(bat | fld)
            chal.append(pd.DataFrame({
                "game_pk": gpk[idx], "at_bat_number": df["at_bat_number"].to_numpy()[idx],
                "pitch_number": df["pitch_number"].to_numpy()[idx],
                "challenger_role": np.where(bat[idx], "batter", "catcher"), "overturned": over[idx],
            }))
        df["description"] = np.where(call_final == 1, "called_strike", "ball")
        df["delta_run_exp"] = np.where(call_final == 1, -rv / 2, rv / 2) + rng.normal(0, 0.02, n)
        frames.append(df)
    challenges = pd.concat(chal, ignore_index=True) if chal else pd.DataFrame()
    return pd.concat(frames, ignore_index=True), challenges, true_skill
