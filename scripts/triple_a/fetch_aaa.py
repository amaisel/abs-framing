"""Download Triple-A regular-season pitch rows from Baseball Savant, one file per day.

    python scripts/triple_a/fetch_aaa.py --out data/aaa/raw --seasons 2023 2024 2025

Each day is saved as ``<out>/<YYYY-MM-DD>.csv.gz`` with only the columns the
study uses. Days already on disk are skipped, so the script can be rerun after
a failure. Days that fail after four tries are listed in ``<out>/FAILED.txt``
and the script exits with status 1.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import io
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COLUMNS = (
    "game_pk game_date game_type home_team away_team inning inning_topbot at_bat_number "
    "pitch_number batter pitcher fielder_2 stand p_throws balls strikes outs_when_up "
    "on_1b on_2b on_3b description events type plate_x plate_z sz_top sz_bot "
    "delta_run_exp home_score away_score post_home_score post_away_score "
    "bat_score post_bat_score woba_value woba_denom"
).split()

URL = (
    "https://baseballsavant.mlb.com/statcast-search-minors/csv?all=true&type=details"
    "&minors=true&hfLevel=AAA%7C&hfGT=R%7C&hfSea={season}%7C&player_type=pitcher"
    "&game_date_gt={day}&game_date_lt={day}"
)
# Wide windows: days with no games come back empty and are saved as empty files.
WINDOW = ("03-20", "09-30")


def days(season: int) -> list[str]:
    d = dt.date.fromisoformat(f"{season}-{WINDOW[0]}")
    end = dt.date.fromisoformat(f"{season}-{WINDOW[1]}")
    out = []
    while d <= end:
        out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def fetch_day(day: str, out: Path, pause: float) -> tuple[str, int | None, str]:
    path = out / f"{day}.csv.gz"
    if path.exists():
        return day, -1, "cached"
    url = URL.format(season=day[:4], day=day)
    err = ""
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research script)"})
            text = urllib.request.urlopen(req, timeout=180).read().decode("utf-8-sig")
            break
        except Exception as e:  # network errors and HTTP errors alike
            err = repr(e)
            time.sleep(5 * (attempt + 1))
    else:
        return day, None, err
    rows = list(csv.DictReader(io.StringIO(text)))
    if rows and "game_pk" not in rows[0]:
        return day, None, "response had no game_pk column"
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.rename(path)
    time.sleep(pause)
    return day, len(rows), "ok"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path("data/aaa/raw"))
    ap.add_argument("--seasons", type=int, nargs="+", default=[2023, 2024, 2025])
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--pause", type=float, default=0.5, help="seconds to wait after each download")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    todo = [d for s in a.seasons for d in days(s)]
    failed = []
    with ThreadPoolExecutor(a.threads) as pool:
        for day, n, msg in pool.map(lambda d: fetch_day(d, a.out, a.pause), todo):
            if n is None:
                failed.append(f"{day}\t{msg}")
                print("FAIL", day, msg, flush=True)
            elif n >= 0:
                print(day, n, flush=True)
    (a.out / "FAILED.txt").write_text("\n".join(failed) + ("\n" if failed else ""))
    print(f"done: {len(todo)} days, {len(failed)} failed", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
