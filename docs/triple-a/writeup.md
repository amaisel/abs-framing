# What happens when a robot calls every pitch?

*Triple-A baseball, 2023–2025: a robot umpire compared with a human umpire whose calls can be challenged.*

**In weeks when Triple-A split its games, batters walked about 1.1 more times per 100 plate appearances when the robot called every pitch than when an umpire called them with challenges available (95% interval 0.7 to 1.5), and struck out about 0.8 fewer times (0.3 to 1.3).** Intentional walks are excluded from the numerator and from plate appearances in all three plate appearance rates. Against the 10.8% walk rate of 2025, that is a rise of roughly 7% to 14%. Runs may have risen too, but the range includes no change (−0.03 to +0.49 per 27 outs).

This matters because Triple-A tried both systems side by side before MLB chose challenges for 2026.

![Extra walks in robot-called games: the main estimate and ten checks](../../results/triple_a/fig_walks.png)

**The plan came first.** The [analysis plan](analysis-plan.md) was locked in commit `cf24fcf`, before any effect estimate was looked at. The script that produced the results records the plan's fingerprint (SHA-256) in [`summary.json`](../../results/triple_a/summary.json), and the plan file hasn't changed since. Three reviews by separate AI agents came before the lock. Their notes, which the plan mentions by file path, aren't in this repository.

## The natural experiment

From 2023 to June 24, 2024, Triple-A split each week: the robot (the Automated Ball-Strike system) called every pitch on Tuesday to Thursday, and an umpire called Friday to Sunday, with each team able to challenge three calls. From June 25, 2024, and all of 2025, every game used the umpire with challenges, so 2023–2024 split weeks are compared with challenge-only weeks in 2024–2025. Robot days and umpire days differ for other reasons too (rotations, weekends, travel), so the comparison is a difference in differences: the Tuesday–Thursday gap in split weeks, minus the same gap in challenge-only weeks. Called pitches confirm the schedule: 99% of scheduled robot games have the call pattern of a robot game, against 6.9% of umpire games in split weeks and 5.4% in challenge-only weeks (the pattern's own misreading rate).

Data: Baseball Savant's Triple-A pitch data. 6,688 games were downloaded; 6,460 games (12,920 team-games) are in the analysis, after leaving out 2023 games before each park's split format started.

## Question 1: what the robot changes

| Outcome (per team-game) | 2025 level | Robot minus umpire | 95% interval |
|---|---|---|---|
| **Walks per plate appearance** (primary) | 10.83% | **+1.09 points** | +0.70 to +1.47 |
| Strikeouts per plate appearance | 22.65% | −0.77 points | −1.26 to −0.27 |
| Runs per 27 outs | 5.44 | +0.23 | −0.03 to +0.49 |
| Pitches per plate appearance | 3.91 | +0.013 | −0.008 to +0.035 |

Walks is the one main test, chosen in advance. The other three are adjusted for running several tests (Holm's method): strikeouts p = 0.007, runs p = 0.16, pitches p = 0.22. Standard errors are clustered by series. Under the design and its assumptions, the runs interval extends from a drop of 0.03 runs per 27 outs to a rise of 0.49. For pitches, see the failed placebo below.

The ten pre-specified checks (`q1_robustness.csv`):
- **Walks:** all nine non-placebo robustness versions give +0.93 to +1.11 points with intervals above zero, including six-game series only, games 1–3 as the robot days, a scheduling gap allowed to vary by month, and dropping the 12 days seen before the plan. 2024 alone, with one zone and the same season on both sides, gives +0.95 (+0.26 to +1.63).
- **Strikeouts:** all nine non-placebo robustness versions give −0.75 to −0.88 points. The two versions that rest on 2024 alone have intervals that include zero (2024 only: −0.75, −1.59 to +0.09).
- **Placebo (2025, with early-season weeks treated as fake split weeks):** walks +0.34 (−0.30 to +0.97), strikeouts +0.07 (−0.81 to +0.95), runs per 27 outs −0.16 (−0.58 to +0.25). None is distinguishable from zero, but the walk placebo's interval allows a calendar drift of up to about 1 point, so the main walk estimate leans on the assumption that the Tuesday–Thursday gap doesn't change with the season; the by-month check, which tests that directly, gives +1.11.
- **The placebo fails for pitches per plate appearance:** −0.050 (−0.088 to −0.012). Under the plan's rule this means the weekday gap in pitches is not stable over the calendar, so the main pitches estimate is more uncertain than its interval shows.

## Question 2: does the robot erase catcher framing?

On the calls themselves, yes. On umpire days, a catcher 1 standard deviation better at framing got 2.1 more strikes per 100 close called pitches (SE 0.19). On robot days that edge disappeared: the change was −2.0 (−2.7 to −1.3). This is a descriptive check that the framing measure works.

On what happened in the plate appearances, the effects are too small to pin down:
- **Walks (the confirmatory test):** on umpire days, a 1-SD better framer's pitchers walked 0.22 fewer batters per 100 plate appearances (SE 0.12). The robot changed that by −0.08 (−0.47 to +0.31). That interval contains both no change and full cancellation of the 0.22 benefit (+0.22), so this question is unanswered for walks.
- **Strikeouts:** better framers got 0.50 more strikeouts per 100 plate appearances on umpire days, and the robot cut that by 0.69 (0.17 to 1.21; Holm p = 0.02). It is labeled suggestive rather than settled because the version with framing averaged over each team's catchers, which no daily lineup choice can move, gives a cut of 0.34 (−0.13 to +0.82).
- **Runs per 27 outs:** robot change +0.18 (−0.07 to +0.43).

Teams did not appear to start their better framer on umpire days. The difference in differences in best-framer share (late minus early in split weeks, minus the same in challenge weeks) was −0.7 points, under the plan's 5-point trigger, so the headline uses each game's catcher, as fixed before the results.

## What to keep in mind

- **Estimand:** this is the effect of a scheduled robot game in a week that also had umpire games. Players who face both systems every week may play each one differently than under one system all season. It is also the effect of the zones Triple-A gave the robot; a bigger or smaller zone could change it.
- **Seen before the plan:** walk and strikeout rates over 12 days had been looked at: a raw gap of 1.2 walk points and −0.6 strikeout points. Walks became the primary outcome after that look. The estimate barely moves without those days (+1.08). Stage 1 also fit the question 2 model to get its standard error; the estimate was discarded without being looked at.
- **Zone changes:** the robot's zone top moved from 51% to 53.5% of batter height between 2023 and 2024 ([Wikipedia](https://en.wikipedia.org/wiki/Automated_Ball-Strike_System)). From September 5, 2023, the zone was also [set from each batter's hips and back knee](https://www.espn.com/mlb/story/_/id/38301651/triple-robot-strike-zone-get-bigger-starting-tuesday) instead of height, and the pitch clock became a flat 17 seconds. So the split weeks cover three robot zones. The 2024-only estimate is close to the pooled one, and leaving out games from September 5, 2023 on gives +1.04 walks (+0.64 to +1.43) and −0.73 strikeouts (−1.24 to −0.22). That last check was added after the results were seen and isn't in the results tables.
- **Data:** Savant may be missing a few tracked games, for example only 2 games on July 7, 2024. That would bias the estimate only if gaps differed between robot and umpire days.
- **Challenges on the comparison side:** the International League allowed two challenges per team after June 24, 2024, against three in split weeks, so challenge-only weeks are not exactly the umpire days of split weeks.
- **Framing measure:** framing uses final calls, so overturned challenges are hidden. That and measurement noise pull the question 2 slopes toward zero.

## Reproduce

```bash
pip install -e ".[dev]"
python scripts/triple_a/fetch_aaa.py --out data/aaa/raw --seasons 2023 2024 2025   # ~30 min, Baseball Savant
python scripts/triple_a/prepare.py      # stage 1: no outcome comparisons
python scripts/triple_a/analyze.py      # stage 2: refuses unless the plan is final and committed
python scripts/triple_a/figure.py       # the figure above, from the committed tables
```

The library versions behind the published tables weren't recorded. With the versions in [`requirements-tested.txt`](../../requirements-tested.txt), a rerun from freshly downloaded data matches the question 1 tables exactly. Question 2 shifts slightly (walks −0.073 instead of −0.081 per 100 plate appearances, runs +0.19 instead of +0.18), which is about what reordering the input rows does to the framing model on its own. No conclusion changes.
