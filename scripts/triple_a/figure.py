"""Draw the walk estimate and its robustness checks from the committed tables.

    python scripts/triple_a/figure.py     # writes results/triple_a/fig_walks.png
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

INK, MUTED, ACCENT, PRE = "#1f2328", "#6e7781", "#d1495b", "#3b6ea5"
LABELS = {
    "1": "Six-game series only",
    "2": "First three games count as robot games",
    "3": "Weekday gap may differ by season",
    "4": "2024 only",
    "5": "Weekday gap may differ by month",
    "6": "No doubleheaders",
    "7": "Errors grouped by park and season",
    "8": "Without the 12 days seen before the plan",
    "9": "Without games that don't match the schedule",
    "10": "Placebo: 2025, when no game used the robot",
}


def main(results: Path = Path("results/triple_a")) -> None:
    main_row = pd.read_csv(results / "q1_primary.csv").set_index("outcome").loc["bb_rate"]
    rob = pd.read_csv(results / "q1_robustness.csv")
    rob = rob[rob["outcome"] == "bb_rate"]
    rows = [("Main estimate", main_row, ACCENT)]
    for _, r in rob.iterrows():
        k = r["variant"].split(" ")[0]
        rows.append((LABELS[k], r, MUTED if k == "10" else PRE))

    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    for i, (_, r, color) in enumerate(rows):
        ax.plot([100 * r["ci_low"], 100 * r["ci_high"]], [-i, -i], color=color, linewidth=2.2, alpha=0.6)
        ax.plot(100 * r["estimate"], -i, "o", color=color, markersize=6)
    ax.set_yticks([-i for i in range(len(rows))], [x[0] for x in rows], fontsize=8.5)
    ax.axvline(0, color=MUTED, linewidth=0.9)
    ax.set_xlabel("Extra walks per 100 plate appearances in robot games (95% interval)", color=INK, fontsize=9)
    ax.set_title("Robot-called games had about one more walk per 100 plate appearances",
                 loc="left", fontsize=10.5, color=INK, x=-0.55)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=INK, length=0)
    ax.grid(axis="x", color="#eaeef2", linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(results / "fig_walks.png", dpi=160)


if __name__ == "__main__":
    main()
