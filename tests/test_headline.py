"""Tests for the functions behind the headline numbers in docs/writeup.md.

The elite-gap tests use a hand-built catcher table where every pre-ABS pair
follows y = 0.5 x exactly, so each figure can be worked out by hand.
"""
import numpy as np
import pandas as pd
import pytest

from absframing import callmodel, challenges, fetch, framing, persistence, prep, runvalue
from absframing.sim import simulate

N_CALLED = 5000
DROP_TOP_INIT = 0.4   # elite first-call loss, runs per 1,000 called
LEAGUE_NET = 0.1      # every catcher's loss to batter challenges
DROP_TOP_NET = 0.05   # extra challenge loss for the elite group


def _catchers() -> pd.DataFrame:
    rows = []
    r = np.arange(1, 21) / 10.0  # 20 catchers
    for c, rc in zip(range(1, 21), r):
        top = c >= 19  # the two highest 2025 rates make the top decile
        for year, k in ((2023, 1.0), (2024, 0.5), (2025, 0.25), (2026, 0.125)):
            init = rc * k
            net = init
            if year == 2026:
                init -= DROP_TOP_INIT * top
                net = init - LEAGUE_NET - DROP_TOP_NET * top
            rows.append({"fielder_2": c, "game_year": year, "qualified": True, "n_called": N_CALLED,
                         "frame_init_rate": init, "frame_net_rate": net, "frame_withdef_rate": net})
    return pd.DataFrame(rows)


@pytest.fixture
def cs():
    return _catchers()


def test_elite_gap_matches_hand_calculation(cs):
    g = persistence.elite_gap(persistence.build_pairs(cs, 2026, "frame_init_rate"), cs=cs)
    assert g["n_top"] == 2 and g["n_top_season"] == 2
    assert g["gap_rate"] == pytest.approx(-0.4)
    assert g["gap_field_rate"] == pytest.approx(-0.04)          # 2 of 20 catchers lost 0.4
    assert g["gap_vs_field_rate"] == pytest.approx(-0.36)
    assert g["gap_vs_field_runs_per_season"] == pytest.approx(-1.8)  # -0.36 * 5,000 / 1,000
    assert g["gap_vs_others_runs_per_season"] == pytest.approx(-2.0)
    edge = 0.125 * (1.95 - 1.05)                                  # predicted edge over the field
    assert g["gap_vs_field_share"] == pytest.approx(0.36 / edge)


def test_decomposition_adds_up_to_raw_net_gap(cs):
    gi = persistence.elite_gap(persistence.build_pairs(cs, 2026, "frame_init_rate"), cs=cs)
    gn = persistence.elite_gap(persistence.build_pairs(cs, 2026, "frame_net_rate"), cs=cs)
    d = persistence.decomposition(gi, gn, N_CALLED).set_index("component")["runs_per_1000_called"]
    assert gn["gap_rate"] == pytest.approx(-(DROP_TOP_INIT + LEAGUE_NET + DROP_TOP_NET))
    assert d.drop("regression to the mean").sum() == pytest.approx(gn["gap_rate"])
    assert d["first-call change vs field"] == pytest.approx(-0.36)
    assert d["challenged away vs field"] == pytest.approx(-DROP_TOP_NET * (1 - 2 / 20))
    assert d["league-wide loss to batter challenges"] == pytest.approx(-LEAGUE_NET - DROP_TOP_NET * 2 / 20)


class _NoResample:
    """Stands in for numpy's generator: 'resamples' every catcher once, in order."""

    def choice(self, keys, size, replace):
        return np.asarray(keys)


def test_elite_bootstrap_without_resampling_equals_point(cs, monkeypatch):
    monkeypatch.setattr(persistence.np.random, "default_rng", lambda seed=None: _NoResample())
    for outcome in ("frame_init_rate", "frame_net_rate"):
        b = persistence.elite_bootstrap(cs, 2026, outcome, n_boot=3)
        assert b["draws"] == 3
        assert b["runs_lo95"] == pytest.approx(b["runs_point"])
        assert b["runs_hi95"] == pytest.approx(b["runs_point"])
        assert b["share_lo95"] == pytest.approx(b["share_point"])


def test_elite_bootstrap_interval_contains_point(cs):
    rng = np.random.default_rng(0)
    cs = cs.assign(frame_init_rate=cs["frame_init_rate"] + rng.normal(0, 0.05, len(cs)))
    cs["frame_net_rate"] = cs["frame_init_rate"] - LEAGUE_NET * cs["game_year"].eq(2026)
    b = persistence.elite_bootstrap(cs, 2026, "frame_net_rate", n_boot=300)
    assert b["draws"] > 150  # draws with fewer than 2 of the 2 top catchers are skipped
    assert b["runs_lo95"] < b["runs_point"] < b["runs_hi95"]


def test_placebo_is_zero_when_nothing_changed(cs):
    p = persistence.elite_placebo(cs, 2024, 2025).set_index("placebo_year")
    assert 2024 not in p.index  # no earlier pairs to fit on
    assert p.loc[2025, "gap_vs_field_runs_per_season"] == pytest.approx(0.0, abs=1e-12)


# ---------- data loading and challenge eligibility ----------

def test_load_seasons_called_only_is_equivalent(tmp_path):
    raw, _, _ = simulate(seasons=[2025], n_catchers=6, called_per_catcher=300, seed=3)
    extra = raw.head(40).copy()
    extra.loc[extra.index[:20], "game_type"] = "S"
    extra.loc[extra.index[20:], "description"] = "swinging_strike"
    extra["pitch_number"] += 1000
    df = pd.concat([raw, extra], ignore_index=True).convert_dtypes()  # nullable, as pybaseball returns
    df.loc[df.index[5], "game_type"] = pd.NA
    df.to_parquet(tmp_path / "statcast_2025.parquet", index=False)
    a = prep.called_pitches(fetch.load_seasons(tmp_path, [2025], called_only=True))
    b = prep.called_pitches(fetch.load_seasons(tmp_path, [2025], called_only=False))
    pd.testing.assert_frame_equal(a, b)


def test_challengeable_drops_no_abs_games_and_position_players_pitching():
    no_abs = next(iter(challenges.NO_ABS_GAMES_2026))
    df = pd.DataFrame({"game_pk": [1, 1, no_abs, 2], "pitcher": [10, 99, 10, 660271]})
    pa = pd.Series({99: 120, 10: 2, 660271: 500})  # 99 is a regular hitter; 660271 is two-way
    assert challenges.challengeable(df, pa=pa).tolist() == [True, False, False, True]
    assert challenges.challengeable(df, pa=pa, min_pa=200).tolist() == [True, True, False, True]


# ---------- challenge model on synthetic data ----------

@pytest.fixture(scope="module")
def post2026():
    raw, ch, _ = simulate(n_catchers=30, called_per_catcher=2500, seed=1)
    df = prep.called_pitches(raw, ch)
    df = runvalue.add_strike_value(df)
    df = callmodel.add_expected_call(df)
    df = framing.add_framing(df)
    post = challenges.add_challenge_state(df[df["game_year"] == 2026])
    return post, challenges.opportunities(post)


def test_attention_fit_recovers_planted_lam(post2026):
    # The simulator challenges with probability 0.25 * Phi((m - 1) / 1.5).
    _, opp = post2026
    pa = challenges.fit_perception_attention(opp).set_index("side")
    assert pa["converged"].all()
    assert (pa["loglik_gain"] > 0).all()
    assert pa["lam"].between(0.15, 0.35).all()
    assert pa["sigma"].between(1.0, 2.2).all()
    plain = challenges.fit_perception(opp).set_index("side")
    assert (plain["sigma"] > pa["sigma"]).all()  # the plain probit reads inattention as noise


def test_replay_stakes_and_attention_switches(post2026):
    post, opp = post2026
    perc = challenges.fit_perception(opp)
    o = challenges.add_belief(opp, perc)
    dv = challenges.hold_value(o, 2 * post["game_pk"].nunique(), slots=20, max_draws=5000)
    base = challenges.simulate_policies(post, perc, dv, o, n_sims=3)
    same = challenges.simulate_policies(post, perc, dv, o, n_sims=3, dv_stakes=dv)
    pd.testing.assert_frame_equal(base, same)

    asleep = perc.assign(lam=1e-6)
    s = challenges.simulate_policies(post, asleep, dv, o, n_sims=3, inattentive=("observed",))
    c = challenges.compare_policies(s, ["side"])
    assert (c["challenges_observed"] == 0).all()
    assert (c["challenges_optimal"] > 0).all()
    assert np.allclose(c["runs_left"], c["runs_optimal"] - c["runs_actual"])


def test_total_spread_ratio_and_league_totals():
    rows = [{"fielder_2": c, "game_year": y, "qualified": True, "frame_init": k * v,
             "frame_init_rate": v, "frame_net_rate": v}
            for y, k in ((2025, 2.0), (2026, 1.0)) for c, v in enumerate(range(-5, 6))]
    cs = pd.DataFrame(rows)
    r = framing.total_spread_ratio(cs, 2026, 2025, n_boot=50)
    # every catcher's total halves, so the ratio is 0.5 in every resample
    assert r["ratio"] == pytest.approx(0.5) and r["lo95"] == pytest.approx(0.5) and r["hi95"] == pytest.approx(0.5)
    sp = framing.league_spread(cs).set_index("game_year")
    assert sp.loc[2025, "max_init_runs"] == 10 and sp.loc[2025, "top7_init_runs"] == pytest.approx(4.0)
