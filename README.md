# Robot umpires: what they changed

[![tests](https://github.com/amaisel/abs-framing/actions/workflows/tests.yml/badge.svg)](https://github.com/amaisel/abs-framing/actions/workflows/tests.yml)

Baseball has tried two ways to automate the strike zone. In one, a robot calls every pitch. In the other, an umpire makes the call and players can challenge it. Triple-A used both in the same weeks, and MLB adopted challenges in 2026. These two studies ask what each one changed.

## What I found

**1. In Triple-A, a robot calling every pitch meant more walks.** In weeks when Triple-A split its games between the two systems, batters walked about **1.1 more times per 100 plate appearances** in robot games (95% interval 0.7 to 1.5), a rise of roughly 10%. They also struck out about 0.8 fewer times (0.3 to 1.3). Both rates exclude intentional walks from plate appearances. [Read the write-up](docs/triple-a/writeup.md).

![Extra walks in robot-called games: the main estimate and ten checks](results/triple_a/fig_walks.png)

**2. One season of challenges hasn't clearly ended catcher framing.** Framing is the skill of receiving a borderline pitch so the umpire calls it a strike. MLB's best framers of 2025 lost about 2.8 runs in 2026, relative to the average regular catcher, beyond the usual year-to-year slip, but the 95% interval runs from a 7.9-run loss to a 2.5-run gain. [Read the write-up](docs/writeup.md).

**3. MLB teams probably challenged too little.** Against a rule that weighs each challenge against saving it for later, teams left about 6 runs each on the table. Depending on how well players can see the pitch, it could be anywhere from about 15 down to none, or teams may even have beaten the rule. [Same write-up](docs/writeup.md#2-teams-probably-challenged-too-little-especially-early-in-games).

## How far to trust each one

| | Design | Main weakness |
|---|---|---|
| Triple-A walks | A natural experiment: the robot called Tuesday to Thursday and umpires called Friday to Sunday. The weekday gap is compared with the same gap in weeks when every game used challenges. | Assumes that gap doesn't change with the time of year. A direct check supports this, but a placebo test isn't precise enough to rule out a shift. |
| MLB framing | The best framers' 2026 results against the slip seen in four earlier pairs of seasons. | One season and seven catchers, with no group untouched by the change to compare with. MLB also changed how it grades umpires in 2025. |
| MLB challenges | A replay of every 2026 game under a better rule. | Rests on an estimate of how clearly players see the pitch. |

Both analysis plans were written before the results: [Triple-A](docs/triple-a/analysis-plan.md), [MLB](docs/analysis-plan.md). Some things had been seen first, and the plans say so: walk and strikeout rates from 12 days of Triple-A games, and early-2026 news coverage of framing. Changes made afterwards are logged and labeled. The largest is the MLB challenge model, which was redesigned after the 2026 data was loaded. [Full MLB methods and checks](docs/mlb-details.md).

I built this with AI coding agents. Separate agents that hadn't done the work reviewed the plans, code and write-ups.

## Run it

```bash
pip install -e ".[dev]"                     # add -r requirements-tested.txt for the tested versions (Python 3.13)
pytest -q                                   # 38 tests, about a minute
python scripts/run_study.py --synthetic     # the MLB pipeline on simulated data with a known effect, into results/synthetic
```

On real data (Baseball Savant, about an hour of downloads for the MLB study and 30 minutes for Triple-A):

```bash
# MLB
python -c "from pathlib import Path; from absframing.fetch import fetch_season; [fetch_season(y, Path('data')) for y in range(2021, 2027)]"
python scripts/fetch_abs_challenges.py --data-dir data
python scripts/run_study.py --data-dir data
python scripts/check_vs_savant.py           # compare with Savant's own framing numbers

# Triple-A
python scripts/triple_a/fetch_aaa.py --out data/aaa/raw --seasons 2023 2024 2025
python scripts/triple_a/prepare.py          # builds tables without comparing outcomes
python scripts/triple_a/analyze.py          # runs only if the plan is final and committed
```

## Layout

```
docs/            write-ups, methods and analysis plans
results/         every table and figure (Triple-A in results/triple_a)
scripts/         command-line steps (Triple-A in scripts/triple_a)
src/absframing/
  zone, prep, callmodel, runvalue, framing   pitches, expected calls and framing runs
  persistence                                year-to-year slip and the best framers' gap
  challenges                                 the value of holding a challenge, and the replay
  aaa, aaa_sim                               the Triple-A study
  sim                                        simulated MLB data with planted effects
  fetch                                      Statcast download
tests/
```

Data: [Baseball Savant](https://baseballsavant.mlb.com), partly through [pybaseball](https://github.com/jldbc/pybaseball). Data © MLB Advanced Media. Raw data is not included, only derived tables. Not affiliated with MLB. Code is under the [MIT license](LICENSE).
