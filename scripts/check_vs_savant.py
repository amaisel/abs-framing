"""Outside check: this study's framing runs against Savant's published ones.

Reads ``results/catcher_seasons.csv``, pulls Savant's catcher framing
leaderboard for 2021-2026 (qualified catchers), and writes
``results/savant_check.csv`` (correlation and slope by season) and
``results/elite_catchers.csv`` (names of 2025's top-decile framers).

    python scripts/check_vs_savant.py
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

URL = "https://baseballsavant.mlb.com/catcher_framing?year={}&team=&min=q&type=catcher&sort=4,1"
HEADERS = {"User-Agent": "absframing/0.1 (research)"}


def savant_framing(year: int) -> pd.DataFrame:
    req = urllib.request.Request(URL.format(year), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        html = r.read().decode("utf-8")
    start = html.index("const data = ") + len("const data = ")
    data, _ = json.JSONDecoder().raw_decode(html[start:])
    df = pd.DataFrame(data)[["id", "name", "rv_tot"]]
    df["id"] = df["id"].astype(int)
    df["rv_tot"] = df["rv_tot"].astype(float)
    return df


def main(results: Path = Path("results")) -> None:
    cs = pd.read_csv(results / "catcher_seasons.csv")
    rows, names = [], {}
    for year in sorted(cs["game_year"].unique()):
        sv = savant_framing(int(year))
        names.update(dict(zip(sv["id"], sv["name"])))
        m = cs[(cs["game_year"] == year) & cs["qualified"]].merge(sv, left_on="fielder_2", right_on="id")
        rows.append({"year": int(year), "catchers": len(m),
                     "corr_initial_framing_vs_savant": float(np.corrcoef(m["frame_init"], m["rv_tot"])[0, 1]),
                     # runs here per run on Savant: above 1 means a larger scale
                     "slope_on_savant": float(np.polyfit(m["rv_tot"], m["frame_init"], 1)[0])})
        time.sleep(1)
    pd.DataFrame(rows).to_csv(results / "savant_check.csv", index=False)

    q = cs[(cs["game_year"] == 2025) & cs["qualified"]]
    top = q[q["frame_init_rate"] >= q["frame_init_rate"].quantile(0.9)].copy()
    top["name"] = top["fielder_2"].map(names)
    nxt = cs[cs["game_year"] == 2026].set_index("fielder_2")
    top["frame_init_rate_2026"] = top["fielder_2"].map(nxt["frame_init_rate"])
    top["frame_net_rate_2026"] = top["fielder_2"].map(nxt["frame_net_rate"])
    cols = ["fielder_2", "name", "frame_init_rate", "frame_init_rate_2026", "frame_net_rate_2026"]
    top.sort_values("frame_init_rate", ascending=False)[cols].rename(
        columns={"frame_init_rate": "frame_init_rate_2025"}).to_csv(results / "elite_catchers.csv", index=False)
    print(pd.DataFrame(rows))


if __name__ == "__main__":
    main()
