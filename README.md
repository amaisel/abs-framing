# What robot umpires did to catcher framing

In 2026 MLB put the Automated Ball-Strike (ABS) challenge system in every park. Umpires still call each pitch, but a batter, pitcher or catcher can challenge, and Hawk-Eye rules. That threatens one of the most valuable hidden skills in baseball, catcher framing: getting borderline pitches called strikes.

Early-season reporting found elite framers' value down about 20%. That number compares one year's top framers with the next year's, so part of the "drop" is regression to the mean that happens every year. This study measures the drop that ABS actually caused, and asks whether teams are using their challenges well.

**Status:** run on real Statcast data, 2021–2026. Results: [one-page write-up](docs/writeup.md). The [analysis plan](docs/analysis-plan.md) was written before any 2026 data was loaded; its change log lists every deviation.

## Questions

1. **How much of an elite framer's value survived ABS?** A difference-in-differences on year-over-year framing persistence. Four pre-ABS season pairs (2021→22 to 2024→25) set the normal rate of regression, and 2025→26 is the treated pair. The drop is split into regression to the mean, umpires' first calls changing, and strikes challenged away.
2. **Are teams challenging at the right moments?** A dynamic-programming model values a held challenge by inning and challenges left. The model gives a breakeven of dV / (dV + runs at stake), the same form as Baseball Savant's rule of thumb, but with dV estimated instead of fixed at 0.2 runs. Every 2026 game is replayed under that rule, tracking challenges as they are won and lost, and compared with what teams actually did, by side and inning. (The planned split into bad and missed challenges isn't well defined once the replay is path-dependent; see the plan's change log.)

## Method in brief

| Piece | How |
|---|---|
| Expected call | Gradient-boosted P(strike) per season on location relative to the zone, count and handedness, cross-fit by game. For 2026, fit on the umpire's initial call. |
| Run value of a strike | Per season from Statcast `delta_run_exp`, by count (framing) and by base-out-count state (challenges). |
| Framing | Σ (call − expected call) × run value, per catcher-season, at least 2,000 called pitches. *Net* framing removes stolen strikes that batters' challenges reversed. |
| ABS truth | The 2026 zone rebuilt exactly from `sz_top`, `sz_bot` and mid-plate `plate_x`/`plate_z`, with a ball touching the zone counting as a strike. |
| Player perception | A probit of "challenged" on distance from the zone edge. Its slope gives how precisely each side reads pitches, in inches. |
| Inference | Catcher-cluster bootstrap. Event-study slopes by season pair to check the pre-trend. |

## Run it

```bash
pip install -e ".[dev]"
pytest -q                                   # 11 tests, about 10 seconds
python scripts/run_study.py --synthetic     # whole pipeline on simulated data with known effects
```

On real data (needs network access to baseballsavant.mlb.com):

```bash
python -c "from pathlib import Path; from absframing.fetch import fetch_season; [fetch_season(y, Path('data')) for y in range(2021, 2027)]"
python scripts/fetch_abs_challenges.py --data-dir data     # 2026 challenges from Savant's game feed
python scripts/run_study.py --data-dir data
```

The simulation plants a known effect (umpires respond to framing skill 40% less in the ABS season), and the pipeline recovers it. The persistence slope falls from about 0.75 to about 0.5, with a bootstrap interval that excludes zero.

## Layout

```
src/absframing/
  zone.py         ABS zone geometry and signed distance to the edge
  prep.py         called pitches, initial vs final call, game state
  callmodel.py    expected-call model, cross-fit within season
  runvalue.py     run value of a strike by count and by state
  framing.py      catcher framing, initial and net
  persistence.py  difference in differences on persistence, elite-framer gap
  challenges.py   challenges held, opportunities, perception, hold value, scoring
  sim.py          synthetic data with planted effects
  fetch.py        Statcast download via pybaseball
docs/analysis-plan.md
```

Data: [Baseball Savant](https://baseballsavant.mlb.com) Statcast, via [pybaseball](https://github.com/jldbc/pybaseball), and Savant's game feed. Data © MLB Advanced Media; raw data is not redistributed here, only derived tables. Not affiliated with MLB.

## Study 2: robot umpire versus umpire with challenges, Triple-A

In 2023 and the first half of 2024, Triple-A had the robot call every pitch Tuesday to Thursday and an umpire with challenges call the rest of the week; from late June 2024 every game used challenges. Comparing the weekday gap in those split weeks with the same gap in challenge-only weeks, robot games had about 1.1 more walks per 100 plate appearances (95% interval 0.7 to 1.5) and 0.8 fewer strikeouts (0.3 to 1.3). [Write-up](docs/triple-a/writeup.md) · [analysis plan](docs/triple-a/analysis-plan.md), locked before any effect estimate was looked at. Code: `src/absframing/aaa.py`, `scripts/triple_a/`.
