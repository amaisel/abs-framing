"""How much the elite-framer gap moves with the random seed of the expected-call model.

The model's early stopping uses a random validation split, so a new seed gives slightly
different framing runs, and can change who makes the top decile. Writes results/elite_by_seed.csv.

    python scripts/seed_check.py --data-dir data
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from absframing import callmodel, framing, persistence, prep, runvalue
from absframing.fetch import load_challenges, load_seasons

ABS_YEAR = 2026


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--seeds", type=int, default=5)
    a = ap.parse_args()
    raw = load_seasons(a.data_dir, range(2021, ABS_YEAR + 1))
    df = prep.called_pitches(raw, load_challenges(a.data_dir / f"abs_challenges_{ABS_YEAR}.csv"))
    df = runvalue.add_strike_value(df)
    rows = []
    for seed in range(a.seeds):
        cs = framing.catcher_seasons(framing.add_framing(callmodel.add_expected_call(df, seed=seed)))
        for outcome in ("frame_init_rate", "frame_net_rate"):
            pairs = persistence.build_pairs(cs, ABS_YEAR, outcome)
            g = persistence.elite_gap(pairs, cs=cs)
            rows.append({"seed": seed, "outcome": outcome, "n_top": g["n_top"],
                         "gap_vs_field_runs_per_season": g["gap_vs_field_runs_per_season"],
                         "delta_persistence": persistence.fit_did(pairs, n_boot=1).delta})
    out = pd.DataFrame(rows)
    out.to_csv(a.out / "elite_by_seed.csv", index=False)
    print(out)


if __name__ == "__main__":
    main()
