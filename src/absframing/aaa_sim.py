"""Synthetic Triple-A pitch rows with planted effects, for tests and dry runs.

Teams play six-game series, Tuesday to Sunday. In split weeks the robot calls
games 1-3 and an umpire games 4-6; from June 25, 2024 and all of 2025 the
umpire calls every game. Planted effects:

* every season, early games have ``schedule_bb`` more walks per plate
  appearance (a scheduling effect the design must remove);
* robot games have ``robot_bb`` more walks per plate appearance;
* on umpire days, a catcher 1 SD better at framing lowers walks by
  ``framing_bb`` (the robot ignores framing).
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from .aaa import SPLIT_END_2024
from .zone import strike_margin_in


def _season_tuesdays(season: int, weeks: int) -> list[dt.date]:
    d = dt.date(season, 4, 2)
    d += dt.timedelta(days=(1 - d.weekday()) % 7)
    return [d + dt.timedelta(weeks=i) for i in range(weeks)]


def simulate_aaa(seasons=(2023, 2024, 2025), weeks: int = 24, n_teams: int = 8, pa_per_side: int = 36,
                 base_bb: float = 0.11, schedule_bb: float = 0.004, robot_bb: float = 0.015,
                 framing_bb: float = 0.01, robot_noise_in: float = 0.0, seed: int = 0) -> pd.DataFrame:
    """``robot_noise_in`` blurs robot calls as seen through Statcast's zone (which
    is not exactly the ABS zone before 2026), so robot games agree imperfectly."""
    rng = np.random.default_rng(seed)
    teams = [f"A{i:02d}" for i in range(n_teams)]
    rows = []
    game_pk = 100000
    for season in seasons:
        # One catcher per team per season, with framing skill in SD units.
        catchers = {t: (season * 100 + i, rng.normal()) for i, t in enumerate(teams)}
        for w, tue in enumerate(_season_tuesdays(season, weeks)):
            order = list(rng.permutation(teams))
            for h, a in zip(order[::2], order[1::2]):
                for pos in range(1, 7):
                    date = tue + dt.timedelta(days=pos - 1)
                    split = season == 2023 or (season == 2024 and date <= SPLIT_END_2024)
                    robot = split and pos <= 3
                    game_pk += 1
                    score = {"Top": 0, "Bot": 0}
                    for half, off, dfn in (("Top", a, h), ("Bot", h, a)):
                        cid, skill = catchers[dfn]
                        p_bb = base_bb + schedule_bb * (pos <= 3) + robot_bb * robot
                        if not robot:
                            p_bb -= framing_bb * skill
                        for ab in range(pa_per_side):
                            ab_no = ab * 2 + (half == "Bot") + 1
                            outcome = rng.random()
                            ev = "walk" if outcome < p_bb else ("strikeout" if outcome < p_bb + 0.22 else "field_out")
                            if ev == "field_out" and rng.random() < 0.12:
                                score[half] += 1
                            if ev == "walk" and rng.random() < 0.3:
                                score[half] += 1
                            n_p = int(rng.integers(1, 7))
                            for pn in range(1, n_p + 1):
                                x = rng.normal(0, 0.9)
                                z = rng.normal(2.5, 0.8)
                                margin = float(strike_margin_in(x, z, 3.4, 1.6))
                                if robot:
                                    strike = margin + rng.normal(0, robot_noise_in) > 0 if robot_noise_in else margin > 0
                                else:
                                    strike = margin + 0.4 * skill + rng.normal(0, 1.5) > 0
                                last = pn == n_p
                                rows.append((
                                    game_pk, date.isoformat(), "R", h, a, 1 + ab // 4, half, ab_no, pn,
                                    cid, "R", "R", min(pn - 1, 3), min(pn - 1, 2), ab % 4 if ab % 4 < 3 else 2,
                                    "called_strike" if strike else "ball",
                                    ev if last else None, x, z, 3.4, 1.6,
                                ))
                    # Final scores on every row of the game.
                    for i in range(len(rows) - 1, -1, -1):
                        if rows[i][0] != game_pk:
                            break
                        rows[i] = rows[i] + (score["Bot"], score["Top"])
    cols = ["game_pk", "game_date", "game_type", "home_team", "away_team", "inning", "inning_topbot",
            "at_bat_number", "pitch_number", "fielder_2", "stand", "p_throws", "balls", "strikes", "outs_when_up",
            "description", "events", "plate_x", "plate_z", "sz_top", "sz_bot",
            "post_home_score", "post_away_score"]
    return pd.DataFrame(rows, columns=cols)
