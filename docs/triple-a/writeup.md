# Robot umpire versus umpire with challenges: Triple-A, 2023–2024

**In weeks when Triple-A split its games, batters walked about 1.1 more times per 100 plate appearances when the robot called every pitch than when an umpire called them with challenges available (95% interval 0.7 to 1.5), and struck out about 0.8 fewer times (0.3 to 1.3).** On a 10.8% walk rate that is roughly a 10% rise. Runs and pitches per plate appearance may have gone up too, but their intervals include zero.

Plan: [analysis-plan.md](analysis-plan.md), locked at commit `cf24fcf` after three independent reviews, before any effect estimate was computed. Results: `results/triple_a/`.

## The natural experiment

From 2023 to June 24, 2024, Triple-A split each week: the robot (the Automated Ball-Strike system) called every pitch on Tuesday to Thursday, and an umpire called Friday to Sunday, with each team able to challenge three calls. From June 25, 2024, and all of 2025, every game used the umpire with challenges. Robot days and umpire days differ for other reasons too (rotations, weekends, travel), so the comparison is a difference in differences: the Tuesday–Thursday gap in split weeks, minus the same gap in challenge-only weeks. Called pitches confirm the schedule: 99% of scheduled robot games, and about 6% of umpire games, have the call pattern of a robot game. The 6% is about the pattern's own misreading rate.

Data: Baseball Savant's Triple-A pitch data, 6,688 games and 12,920 team-games in the analysis.

## Question 1: what the robot changes

| Outcome (per team-game) | 2025 level | Robot minus umpire | 95% interval |
|---|---|---|---|
| **Walks per plate appearance** (primary) | 10.83% | **+1.09 points** | +0.70 to +1.47 |
| Strikeouts per plate appearance | 22.65% | −0.77 points | −1.26 to −0.27 |
| Runs per 27 outs | 5.44 | +0.23 | −0.03 to +0.49 |
| Pitches per plate appearance | 3.91 | +0.013 | −0.008 to +0.035 |

Walks is the one confirmatory test. The other three are adjusted for multiple testing (Holm): strikeouts p = 0.007, runs p = 0.16, pitches p = 0.22. Standard errors are clustered by series.

All ten pre-specified checks agree (`q1_robustness.csv`):
- **Walks:** every version gives +0.93 to +1.11 points, including six-game series only, games 1–3 as the robot days, 2024 alone, a scheduling gap allowed to vary by month, and dropping the 12 days seen before the plan.
- **Strikeouts:** every version gives −0.75 to −0.88 points.
- **Placebo:** treating early 2025 as fake split weeks gives +0.34 points for walks (SE 0.32) and +0.07 for strikeouts. Both are within the noise.

## Question 2: does the robot erase catcher framing?

On the calls themselves, yes. On umpire days, a catcher 1 standard deviation better at framing got 2.1 more strikes per 100 close called pitches (SE 0.19). On robot days that edge disappeared: the change was −2.0 (−2.7 to −1.3). This is a descriptive check that the framing measure works.

On what happened in the plate appearances, the effects are too small to pin down:
- **Walks (the confirmatory test):** on umpire days, a 1-SD better framer's pitchers walked 0.22 fewer batters per 100 plate appearances (SE 0.12). The robot changed that by −0.08 (−0.47 to +0.31). The data cannot tell whether the robot removes this small benefit.
- **Strikeouts:** better framers got 0.50 more strikeouts per 100 plate appearances on umpire days, and the robot cut that by 0.69 (0.17 to 1.21; Holm p = 0.02). With framing averaged over each team's catchers, the version that no daily lineup choice can move, the cut is 0.34 (−0.13 to +0.82). Treat it as suggestive.
- **Runs per 27 outs:** robot change +0.18 (−0.07 to +0.43).

Teams did not appear to start their better framer on umpire days: the best-framer share moved 0.7 points between halves of the week, and the plan's threshold for concern was 5. So the headline uses each game's catcher, as fixed before the results.

## What to keep in mind

- **Estimand:** this is the effect of a scheduled robot game in a week that also had umpire games. Players who face both systems every week may play each one differently than under one system all season.
- **Seen before the plan:** walk and strikeout rates over 12 days had been looked at: a raw gap of 1.2 walk points and −0.6 strikeout points. Walks became the primary outcome after that look. The estimate barely moves without those days (+1.08).
- **Zone changes:** the robot's zone top moved from 51% to 53.5% of batter height between 2023 and 2024. The 2024-only estimate (+0.95 walk points) is close to the pooled one.
- **Data:** Savant may be missing a few tracked games, for example only 2 games on July 7, 2024. That would bias the estimate only if gaps differed between robot and umpire days.
- **Framing measure:** framing uses final calls, so overturned challenges are hidden. That and measurement noise pull the question 2 slopes toward zero.

## Reproduce

```bash
pip install -e ".[dev]"
python scripts/triple_a/fetch_aaa.py --out data/aaa/raw --seasons 2023 2024 2025   # ~30 min, Baseball Savant
python scripts/triple_a/prepare.py      # stage 1: no outcome comparisons
python scripts/triple_a/analyze.py      # stage 2: refuses unless the plan is final and committed
```
