import datetime as dt

import numpy as np
import pandas as pd
import pytest

from absframing import aaa
from absframing.aaa_sim import simulate_aaa


def _games(rows):
    g = pd.DataFrame(rows, columns=["game_pk", "game_date", "home_team", "away_team"])
    g["game_date"] = pd.to_datetime(g["game_date"]).dt.date
    g["season"] = [d.year for d in g["game_date"]]
    g["doubleheader"] = g.duplicated(["home_team", "away_team", "game_date"], keep=False)
    return g


# ---------- series ----------

def test_series_split_on_tuesday_after_monday_off_but_not_on_rainout():
    # Tue-Sun series, then the same pairing again the next Tuesday.
    week1 = [(i, f"2024-05-{7 + i}", "H", "A") for i in range(6)]        # Tue 7 .. Sun 12
    week2 = [(10 + i, f"2024-05-{14 + i}", "H", "A") for i in range(6)]  # Tue 14 .. Sun 19
    s = aaa.assign_series(_games(week1 + week2))
    assert s["series_id"].nunique() == 2
    assert s["series_pos"].tolist() == [1, 2, 3, 4, 5, 6] * 2
    assert s["standard_series"].all()

    # Wednesday rained out: Tue then Thu is still one series.
    rain = [(1, "2024-05-07", "H", "A"), (2, "2024-05-09", "H", "A"), (3, "2024-05-10", "H", "A")]
    s = aaa.assign_series(_games(rain))
    assert s["series_id"].nunique() == 1
    assert s["series_pos"].tolist() == [1, 2, 3]
    assert not s["standard_series"].any()


def test_series_breaks_when_pairing_changes_and_doubleheader_counts_twice():
    rows = [(1, "2024-05-07", "H", "A"), (2, "2024-05-08", "H", "A"), (3, "2024-05-08", "H", "A"),
            (4, "2024-05-09", "A", "H")]
    s = aaa.assign_series(_games(rows)).set_index("game_pk")
    assert s.loc[1, "series_id"] == s.loc[3, "series_id"] != s.loc[4, "series_id"]
    assert s.loc[[1, 2, 3], "series_pos"].tolist() == [1, 2, 3]
    assert s.loc[4, "series_pos"] == 1


def test_period_boundary_2024_and_excluded_early_2023():
    rows = [(1, "2024-06-24", "H", "A"), (2, "2024-06-25", "H", "A"), (3, "2025-05-01", "H", "A"),
            (4, "2023-04-04", "H", "A"), (5, "2023-05-02", "H", "A")]
    g = aaa.label_periods(_games(rows), {"H": dt.date(2023, 4, 25)})
    assert g["period"].tolist() == ["split", "challenge", "challenge", "excluded", "split"]


# ---------- outcomes ----------

def test_team_games_counts_plate_appearances_walks_and_pitches():
    raw = pd.DataFrame({
        "game_pk": 1, "home_team": "H", "away_team": "A", "inning": 1,
        "inning_topbot": ["Top"] * 5 + ["Bot"] * 2,
        "at_bat_number": [1, 1, 1, 2, 3, 4, 4],
        "pitch_number": [1, 2, 3, 1, 1, 1, 2],
        "events": [None, None, "walk", "caught_stealing_2b", "strikeout", None, "single"],
        "fielder_2": [9, 9, 9, 9, 8, 7, 7],
        "post_home_score": 3, "post_away_score": 1,
        "outs_when_up": [0, 0, 0, 0, 1, 0, 0],
    })
    tg = aaa.team_games(raw).set_index("offense_team")
    a, h = tg.loc["A"], tg.loc["H"]
    assert (a["pa"], a["bb"], a["k"], a["pa_pitches"]) == (2, 1, 1, 4)  # caught stealing is no PA
    assert a["runs"] == 1 and h["runs"] == 3
    assert a["catcher"] == 9 and a["catcher_share"] == pytest.approx(0.8)
    assert h["pitches_per_pa"] == 2
    # Away's half is not the last one: 3 outs. Home's half ends the game: 0 outs before, single adds none.
    assert a["outs"] == 3 and h["outs"] == 0


def test_holm_matches_hand_calculation():
    out = aaa.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert out == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


# ---------- end to end on synthetic data ----------

@pytest.fixture(scope="module")
def sim():
    raw = simulate_aaa(weeks=24, n_teams=10, robot_bb=0.015, schedule_bb=0.004, framing_bb=0.01, seed=3)
    g = aaa.assign_series(aaa.game_table(raw)).merge(aaa.zone_agreement(raw), on="game_pk")
    g = aaa.label_periods(g, aaa.detect_split_start_2023(g, threshold=0.92))
    df = aaa.analysis_frame(aaa.team_games(raw), g)
    return raw, g, df


def test_call_pattern_separates_robot_from_umpire_games(sim):
    _, g, _ = sim
    t = aaa.compliance_table(g, 0.92).set_index(["season", "period", "early"])["robot_like"]
    assert t.loc[(2024, "split", True)] > 0.95
    assert t.loc[(2024, "split", False)] < 0.05
    assert t.loc[(2025, "challenge", True)] < 0.05


def test_did_recovers_planted_robot_effect_and_removes_schedule_effect(sim):
    _, _, df = sim
    r = aaa.estimate_did(df, "bb_rate")
    assert abs(r["estimate"] - 0.015) < 3 * r["se"]
    assert r["estimate"] - 2 * r["se"] > 0.004  # well clear of the naive early-late gap's extra 0.004
    k = aaa.estimate_did(df, "k_rate")
    assert abs(k["estimate"]) < 3 * k["se"]  # nothing planted in strikeouts


def test_power_helpers_return_spread_not_mean(sim):
    _, _, df = sim
    sd, n = aaa.series_contrast_sd(df[df["season"] == 2025], "bb_rate")
    assert sd > 0 and n > 10
    se = aaa.analytic_se(sd, 100, 300)
    assert aaa.mde(se) == pytest.approx(2.8016 * se, rel=1e-3)


def test_q2_robot_cancels_framing_slope(sim):
    raw, g, df = sim
    called = aaa.called_pitch_table(raw).merge(g[["game_pk", "period", "early"]], on="game_pk")
    ump = ~(called["period"].eq("split") & called["early"])
    called = aaa.add_expected_strike(called, ump)
    fr = aaa.framing_leave_one_out(called, ump, aaa.shrink_constant(called, ump))
    d = aaa.q2_frame(df, fr)
    r = aaa.estimate_q2(d, "bb_rate")
    assert r["umpire_day_slope"] < 0   # better framers allow fewer walks on umpire days
    assert r["estimate"] > 0           # and lose that edge when the robot calls the game


def test_leave_one_out_excludes_own_game():
    called = pd.DataFrame({
        "game_year": 2024, "fielder_2": 5, "game_pk": [1, 1, 2, 2],
        "call": [1, 1, 0, 0], "p_strike": [0.5, 0.5, 0.5, 0.5],
    })
    ump = pd.Series([True] * 4)
    fr = aaa.framing_leave_one_out(called, ump, shrink_k=0.0).set_index("game_pk")
    assert fr.loc[1, "framing_loo"] == pytest.approx(-0.5)  # only game 2 counts
    assert fr.loc[2, "framing_loo"] == pytest.approx(0.5)


def test_split_start_check_survives_a_blurry_robot():
    # Robot calls seen through a noisy zone overlap with umpire calls.
    raw = simulate_aaa(weeks=16, n_teams=8, robot_noise_in=0.8, seed=5)
    g = aaa.assign_series(aaa.game_table(raw)).merge(aaa.zone_agreement(raw), on="game_pk")
    g = aaa.label_periods(g)
    thr, gap = aaa.separating_threshold(g)
    early = g[(g["season"] == 2024) & g["split"] & g["early"]]["agree_close"].median()
    late = g[(g["season"] == 2024) & g["split"] & ~g["early"]]["agree_close"].median()
    assert late < thr < early
    starts = aaa.detect_split_start_2023(g, thr, min_gap=gap / 2)
    first_home = g[g["season"] == 2023].groupby("home_team")["series_start"].min()
    # Every park is found, within six weeks of its first home series (it is a check, not the start date used).
    assert set(starts) == set(first_home.index)
    for home, d in starts.items():
        assert (d - first_home[home]).days <= 42


def test_holiday_monday_opener_counts_as_robot_day():
    rows = [(1, "2024-05-27", "H", "A"), (2, "2024-05-28", "H", "A"), (3, "2024-05-31", "H", "A"),
            (4, "2024-06-03", "X", "Y"), (5, "2024-06-02", "X", "Y")]
    s = aaa.assign_series(_games(rows)).set_index("game_pk")
    assert s.loc[1, "early"] and s.loc[2, "early"] and not s.loc[3, "early"]  # Mon opener, Tue, Fri
    assert not s.loc[4, "early"]  # a Monday that is not game 1


def test_series_straddling_june_24_2024_takes_its_first_games_period():
    rows = [(1, "2024-06-23", "H", "A"), (2, "2024-06-24", "H", "A"), (3, "2024-06-25", "H", "A"),
            (4, "2024-06-25", "X", "Y")]
    g = aaa.label_periods(aaa.assign_series(_games(rows))).set_index("game_pk")
    assert g.loc[[1, 2, 3], "period"].tolist() == ["split"] * 3
    assert g.loc[4, "period"] == "challenge"


def test_intentional_walks_and_game_ending_outs():
    raw = pd.DataFrame({
        "game_pk": 1, "home_team": "H", "away_team": "A",
        "inning": [9, 9, 9, 9, 9],
        "inning_topbot": ["Top", "Top", "Top", "Bot", "Bot"],
        "at_bat_number": [1, 2, 3, 4, 5],
        "pitch_number": 1,
        "events": ["intent_walk", "strikeout", "grounded_into_double_play", "walk", "single"],
        "outs_when_up": [0, 0, 1, 0, 1],
        "fielder_2": 9, "post_home_score": [0, 0, 0, 0, 1], "post_away_score": 0,
    })
    tg = aaa.team_games(raw).set_index("offense_team")
    assert tg.loc["A", "pa"] == 2 and tg.loc["A", "bb"] == 0  # intentional walk is not a PA
    assert tg.loc["A", "outs"] == 3
    assert tg.loc["H", "outs"] == 1  # walk-off single with one out


def test_two_way_clustering_matches_hand_formula():
    rng = np.random.default_rng(0)
    n = 400
    c1, c2 = rng.integers(0, 20, n), rng.integers(0, 15, n)
    X = pd.DataFrame({"const": 1.0, "x": rng.normal(size=n)})
    y = 1 + 0.5 * X["x"] + rng.normal(size=n) + rng.normal(size=20)[c1]
    w = np.ones(n)
    _, se1 = aaa.wls_cluster(y, X, w, c1)
    _, se2 = aaa.wls_cluster(y, X, w, c2)
    _, se12 = aaa.wls_cluster(y, X, w, [f"{a}|{b}" for a, b in zip(c1, c2)])
    _, se_tw = aaa.wls_cluster(y, X, w, c1, c2)
    # V = V1 + V2 - V12 (same small-sample factors as the one-way fits)
    assert se_tw["x"] ** 2 == pytest.approx(se1["x"] ** 2 + se2["x"] ** 2 - se12["x"] ** 2, rel=1e-9)


def test_separating_threshold_is_midpoint_of_2024_split_medians():
    g = pd.DataFrame({"season": 2024, "period": "split", "early": [True, True, False, False],
                      "agree_close": [1.0, 0.9, 0.7, 0.8]})
    thr, gap = aaa.separating_threshold(g)
    assert thr == pytest.approx((0.95 + 0.75) / 2) and gap == pytest.approx(0.2)
