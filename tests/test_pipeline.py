import numpy as np
import pandas as pd
import pytest

from absframing import callmodel, challenges, framing, persistence, prep, runvalue
from absframing.sim import simulate
from absframing.zone import PLATE_HALF_WIDTH_FT, strike_margin_in


# ---------- zone ----------

def test_center_is_strike_and_far_is_ball():
    m = strike_margin_in([0.0, 2.0], [2.5, 2.5], [3.4, 3.4], [1.6, 1.6])
    assert m[0] > 0 and m[1] < 0


def test_edge_is_ball_radius_inside():
    # Ball center exactly one radius outside the plate edge is on the boundary.
    x = PLATE_HALF_WIDTH_FT + 1.45 / 12
    assert abs(strike_margin_in(x, 2.5, 3.4, 1.6)) < 1e-9
    # Left and right are symmetric.
    assert strike_margin_in(-x, 2.5, 3.4, 1.6) == pytest.approx(0.0, abs=1e-9)


def test_corner_is_rounded():
    r = 1.45 / 12
    d = r / np.sqrt(2) + 0.001
    m = strike_margin_in(PLATE_HALF_WIDTH_FT + d, 3.4 + d, 3.4, 1.6)
    assert m < 0  # outside the rounded corner even though each axis alone is within r


# ---------- challenge bookkeeping ----------

def _game(rows):
    df = pd.DataFrame(rows, columns=["at_bat_number", "inning", "inning_topbot", "challenger_role", "overturned"])
    df["game_pk"] = 1
    df["pitch_number"] = 1
    df["home_team"], df["away_team"] = "NYY", "BOS"
    df["defense_team"] = np.where(df["inning_topbot"].eq("Top"), "NYY", "BOS")
    df["offense_team"] = np.where(df["inning_topbot"].eq("Top"), "BOS", "NYY")
    return df


def test_challenges_kept_on_win_lost_on_loss_and_refilled_in_extras():
    df = _game([
        (1, 1, "Top", "batter", True),     # BOS wins: keeps 2
        (2, 1, "Top", "batter", False),    # BOS loses: 1
        (3, 2, "Top", "catcher", False),   # NYY loses: 1
        (4, 3, "Top", "batter", False),    # BOS loses: 0
        (5, 4, "Top", None, False),
        (6, 10, "Top", None, False),       # extras: BOS back to 1
    ])
    out = challenges.add_challenge_state(df)
    assert out["off_left"].tolist() == [2, 2, 1, 1, 0, 1]
    assert out["def_left"].tolist() == [2, 2, 2, 1, 1, 1]


# ---------- end to end on synthetic data ----------

@pytest.fixture(scope="module")
def pipeline():
    raw, ch, skill = simulate(n_catchers=30, called_per_catcher=2500, seed=1)
    df = prep.called_pitches(raw, ch)
    df = runvalue.add_strike_value(df)
    df = callmodel.add_expected_call(df)
    df = framing.add_framing(df)
    return df, framing.catcher_seasons(df), skill


def test_initial_call_undoes_overturns(pipeline):
    df, _, _ = pipeline
    flipped = df[df["overturned"]]
    assert len(flipped) > 0
    assert (flipped["call_initial"] != flipped["call_final"]).all()
    assert (df.loc[~df["overturned"], "call_initial"] == df.loc[~df["overturned"], "call_final"]).all()


def test_strike_value_positive(pipeline):
    df, _, _ = pipeline
    assert (df["rv_count"] > 0).all()


def test_framing_tracks_true_skill(pipeline):
    _, cs, skill = pipeline
    m = cs.merge(skill, on=["game_year", "fielder_2"])
    pre = m[m["game_year"] < 2026]
    assert np.corrcoef(pre["frame_init_rate"], pre["skill_in"])[0, 1] > 0.8


def test_batter_challenges_only_lower_net_framing(pipeline):
    _, cs, _ = pipeline
    post = cs[cs["game_year"] == 2026]
    # Net framing removes stolen strikes that batters challenged away.
    assert (post["frame_net"] <= post["frame_init"] + 1e-9).all()


def test_did_detects_the_injected_drop(pipeline):
    _, cs, _ = pipeline
    pairs = persistence.build_pairs(cs, 2026, "frame_init_rate")
    res = persistence.fit_did(pairs, n_boot=200)
    assert 0.5 < res.beta_pre < 0.95
    assert res.delta < 0 and res.ci_delta[1] < 0.05


def test_hold_value_falls_late_in_game(pipeline):
    df, _, _ = pipeline
    post = challenges.add_challenge_state(df[df["game_year"] == 2026])
    opp = challenges.opportunities(post)
    perc = challenges.fit_perception(opp)
    opp = challenges.add_belief(opp, perc)
    dv = challenges.hold_value(opp, 2 * post["game_pk"].nunique(), slots=20, max_draws=5000)
    last = dv[dv["left"] == 1].set_index("stage")["dV"]
    assert last[1] > last[9] > 0
    two = dv[dv["left"] == 2].set_index("stage")["dV"]
    assert (two <= last + 1e-12).all()  # the second challenge is worth less than the last one
    ev = challenges.evaluate(opp, dv)
    s = challenges.summarize(ev, ["side"])
    assert np.allclose(s["runs_left"], s["lost_bad"] + s["lost_missed"])
    sim = challenges.simulate_policies(post, perc, dv, opp, n_sims=5)
    cmp = challenges.compare_policies(sim, ["side"])
    # Two lost challenges per team per game at most (plus extra-inning refills).
    games = post["game_pk"].nunique()
    lost = cmp["challenges_optimal"] - cmp["overturns_optimal"]
    assert lost.sum() <= 2 * 2 * games * 1.05
    assert (cmp["runs_optimal"] >= 0).all()


def test_posterior_is_monotone_and_centered():
    m = np.random.default_rng(1).normal(0, 4, 20000)
    q = challenges.posterior_curve(m, sigma=2.0)
    assert np.all(np.diff(q) >= 0)
    assert abs(np.interp(0.0, challenges.GRID, q) - 0.5) < 0.05
    assert np.interp(6.0, challenges.GRID, q) > 0.95
