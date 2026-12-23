# MLB study: methods, checks and full results

*The detail behind the [write-up](writeup.md). Data: 2.2 million called pitches, 2021–2026. The [plan](analysis-plan.md) was written before any 2026 pitch data was loaded, though early-2026 news coverage of framing had been read. Every deviation is in its change log, and the main pieces added after the results were seen are marked below. Numbers come from the tables in `results/`, except the challenge-data counts, which are in the plan's change log.*

## 1. Framing

For each season, a catcher's framing rate is regressed on the same catcher's rate the season before. The sample is qualified catchers (2,000+ called pitches): 243 pairs and 85 catchers. Before ABS, about 57% of the edge carried into the next season, steady across pairs (0.62, 0.61, 0.48, 0.60).

| 2026 outcome | Carry-over | Change vs before (95% CI, catcher bootstrap) |
|---|---|---|
| Umpire's first call | 0.40 | −0.16 (−0.41 to +0.17) |
| After batters' successful challenges | 0.33 | −0.23 (−0.46 to +0.08) |

![Share of a catcher's framing edge that carried into the next season, by pair of seasons](../results/fig_persistence.png)

This compares one ABS season with history. It can't separate ABS from anything else that changed around the same time, and the bootstrap doesn't capture a shock common to the whole season.

**One such change is umpire grading.** In 2025, a new labor agreement cut the buffer MLB allows when grading umpires' ball and strike calls [from two inches to three-quarters of an inch](https://www.cbssports.com/mlb/news/mlb-changed-its-evaluation-of-umpires-leading-to-fewer-called-strikes-on-edges-of-zone-per-report). That gives umpires a reason to call the edges more strictly, which could shrink framing without ABS. In this data the first-call spread fell from 1.28 to 1.12 runs per 1,000 called pitches between 2024 and 2025, before ABS arrived. Umpires may still have been adjusting in 2026, and this study can't separate that from ABS.

**Spread by season** (first calls, qualified catchers; the totals were added after the results were seen, `results/league_spread.csv`):

| Season | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (ABS) |
|---|---|---|---|---|---|---|
| Spread of rates (SD, runs per 1,000 called pitches) | 1.30 | 1.36 | 1.41 | 1.28 | 1.12 | 1.11 |
| Spread of season totals (SD, runs) | 6.3 | 7.0 | 7.8 | 6.8 | 7.1 | 5.0 |
| Average total of that season's top seven, runs | 11.9 | 11.9 | 13.1 | 13.6 | 14.0 | 8.1 |

The two measures disagree about 2026. Rates say most of the narrowing came in 2025. Season totals say it came in 2026, when the best catcher saved 10.5 runs, against 15.5 or more in every earlier season. Totals give more weight to regulars who catch the most, and regulars' rates did move closer together in 2026. The 2026 spread of totals is 70% of the 2025 spread (95% interval 51% to 105%, catcher bootstrap, `total_spread_ratio` in `summary.json`), so this too is suggestive, not settled. One catcher's 31.5-run season in 2025 drives part of it: without him the ratio is 84%.

**Outside check.** This study's first-call framing runs correlate 0.95 to 0.98 with Baseball Savant's published framing runs in every season, 56 to 63 catchers a year. The scale is larger here: a one-run difference between catchers on Savant is 1.02 to 1.16 runs in this study, depending on the season (`scripts/check_vs_savant.py`, `results/savant_check.csv`).

**Elite framers: the planned measure and why it isn't the headline.** The plan's headline was the raw gap for 2025's top-decile framers: their actual 2026 net framing minus a no-ABS prediction. Seven catchers made the top decile of 2025's 64 qualifiers (Bailey, Hedges, Kirk, Heineman, Wells, Raleigh and Moreno), and all seven qualified again in 2026. Their 2025 rate of 1.96 runs per 1,000 called pitches was predicted to regress to 1.09. They posted −0.60 after challenges, a raw gap of **−10.8 runs a season (1.1 wins, 155% of the predicted rate)**. On first calls alone, the raw gap is −2.8 runs (41% of the predicted rate).

Most of the raw net gap isn't about elite framers. Batter-won overturns cost *every* catcher, and the plan's measure didn't anticipate that. The split, added after the results were seen, in runs per season for this group (rows are rounded). "The field" here and below is all 48 catchers who qualified in both 2025 and 2026, including these seven:

| Component | Runs |
|---|---|
| Regression to the mean (not in the gap) | −5.5 |
| League-wide loss to batter challenges, at this group's workload | −7.2 |
| League-wide first-call shift, at this group's workload | −0.7 |
| Elite first-call change vs the field | −2.2 |
| Elite loss to challenges vs the field | −0.7 |

The last four rows add up to the raw gap of −10.8. A team choosing between catchers can only buy the last two, **−2.8 runs a season (0.3 wins, 40% of the predicted edge over the field)**, so I lead with them. That choice of headline was made after seeing the data. Because the field includes the seven, it slightly understates their gap to everyone else: against the other 41 catchers it is −3.3 runs, or −2.5 on first calls (`gap_vs_others` in `summary.json`). I kept the field version as the headline because it was logged first and the other tables here use it. The 95% catcher-bootstrap interval is −7.9 to +2.5 runs, and −7.2 to +3.2 for the first-call part alone. It covers which catchers were sampled, not error in the call model or run values. Refitting the call model with five random seeds moves the −2.8 between −1.9 and −3.6 (`results/elite_by_seed.csv`, also added afterwards). This interval, the cutoff table and the own-side credit below were added after the results were seen.

The same first-call calculation run on seasons before ABS (also added afterwards) gives −0.3 runs (2023), −2.6 (2024) and +2.4 (2025). The 2026 first-call figure of −2.2 is inside that range.

The size of the loss depends on who counts as elite:

| Share of 2025 qualifiers | Catchers | Net gap vs the field, runs per season | First calls only |
|---|---|---|---|
| Top 10% (the plan's definition) | 7 | −2.8 | −2.2 |
| Top 15% | 9 | −1.8 | −0.9 |
| Top 20% | 11 | −1.5 | −0.8 |
| Top 25% | 13 | −1.1 | −0.3 |
| Top 30% | 16 | −0.7 | +0.1 |

Crediting catchers with the calls their own side won back doesn't change the picture: that gap is −3.6 runs (−8.9 to +1.8).

![Elite framers](../results/fig_elite.png)

Playing time doesn't settle it. In 2026, 2025's top-decile and bottom-decile framers each caught a record share of called pitches (12.0% and 9.1%).

## 2. Challenge policy

**Not the planned model.** The plan called for a logistic regression of challenge results on distance, and for scoring each decision on its own. Both were replaced after the 2026 data was loaded: the zone settles every challenge exactly, so that regression would only be a step function, and scoring decisions one at a time let a team lose more challenges than it has. The first version of the replacement put the gap at 142 runs. After those results were seen, an outside review led to a term for the stakes, along with smaller fixes, and the gap became 193. Later fixes made it 191.

**Data.** Savant's game feed lists 10,556 challenges. Batter totals match Savant's ABS leaderboard exactly (4,766 challenges, 2,328 overturns). Fielder totals are two challenges and one overturn short. Ten challenges sit on pitches with no called-pitch record: six automatic pitch-clock calls and four that Statcast logs as fouls. The rebuilt ABS zone agrees with the recorded result on all of the remaining 10,546. Three of those are batter challenges where Statcast records a ball, so the challenge is on the wrong side of the call. The replay drops them and uses 10,543. A later fix also leaves out 1,728 pitches where no challenge was possible (four games played without ABS, and position players pitching). None of the recorded challenges fell on those pitches.

**Model.** A player challenges when their noisy view of the pitch clears a threshold. The threshold rises with what is at stake in keeping the challenge. Fitted this way, fielders read the pitch to within about ±1.9 inches and batters ±3.1. These likely overstate the noise, because the fit counts every reason not to challenge as noise, and a less noisy view would mean larger gaps below. Holding a team's last challenge is worth about 0.15 runs in the 1st inning, 0.10 in the 5th and 0.05 in the 8th. With both challenges in hand, spending one costs about half as much (0.08, 0.05 and 0.02). So for a flip worth 0.10 runs, a team with both challenges should act in the 1st at about a 46% chance of winning, and at 59% if it is down to its last. In the 8th those fall to about 18% and 32%.

![Chance of winning needed to challenge, by runs at stake, in the 5th inning](../results/fig_breakeven.png)

**Replay.** Every 2026 game is replayed on its real pitch stream, tracking each team's challenges as they are won and lost. At players' own fitted thresholds, the replay comes within 1% of the season's real challenge counts. For overturns it comes within 1.2% for fielders and 0.9% for batters. It earns 1.2% fewer runs than fielders did and 9.6% fewer than batters did, so batters choose their spots better than the model can see. By inning the fit is looser: batters' replayed challenges run 13% low in the 1st, 16% high in the 8th and 24% high in the 9th.

| | Challenges, actual → best | Runs, actual → best |
|---|---|---|
| Fielding side | 5,784 → 7,993 | 563 → 669 |
| Batting side | 4,759 → 6,959 | 425 → 510 |

The gap is 191 runs league-wide, about 6 per team: 107 from fielding sides and 85 from batting sides. The batting-side figure is the least certain: the replay already earns 10% fewer batter runs than batters really did, and the attention test below moves it anywhere from 12 to 145. Fielding sides leave 118 runs in innings 1–5, are within 3 runs of the benchmark in each of the 6th to 8th, and beat it by 14 in the 9th. Batters fall short through the 8th, but the late-inning batter figures are the least reliable because the fit there is loosest.

**How far to trust it.** The result depends on two assumptions. The first is how noisy the players' view is (this test was added after the first results, at an outside review):

| Noise scale | 0.75 | 1.0 (fitted) | 1.25 | 1.5 |
|---|---|---|---|---|
| Replay at players' thresholds (actual: 988 runs) | 941 | 941 | 864 | 744 |
| Runs left vs actual | 456 | 191 | 20 | −102 |

In total, the replay misses real runs by 5% at both 0.75 and 1.0. That tie is errors cancelling out. Split by side (added after the pooled result was seen), the fitted scale is closer for both:

| Noise scale | 0.75 | 1.0 (fitted) | 1.25 | 1.5 |
|---|---|---|---|---|
| Fielding side: replay error in runs | +2% | −1% | −11% | −24% |
| Fielding side: runs left vs actual | 241 | 107 | 11 | −64 |
| Batting side: replay error in runs | −14% | −10% | −14% | −25% |
| Batting side: runs left vs actual | 215 | 85 | 9 | −38 |

Challenge counts are within 0.5% of real at the fitted scale and off by 14% to 35% at the others, but that is expected, since the fit is built to match them. It confirms the fit, not the scale. On runs, which the fit doesn't target, the fitted scale is closest on each side, but for fielders 0.75 is only slightly worse and would more than double their gap. At 1.25 the gap nearly vanishes on both sides. The replay also can't tell inattention from noise, which is what the attention test below is for.

The second, also added after the main results were seen, is whether players consider a challenge on every pitch. If they sometimes don't, the model fits slightly better. The gap is then 116 runs (about 4 per team) against a benchmark that overlooks pitches as often as players do, and 270 (about 9 per team) against one that considers every call. The batting side moves most, from 12 runs to 145, while the fielding side stays between 104 and 125. So the fielding-side gap holds up better on this test, but not on the noise test, where both sides move about as much.

Within the main model, the best rule beats players' own fitted rule by at least 141 runs at every noise scale.

![Runs left by team](../results/fig_runs_left.png)

By team, the gap runs from −1.9 to 12.8 runs, with game-bootstrap intervals (added after the results were seen) of about ±4 runs. Twenty-one teams' 90% intervals sit above zero, but the order is mostly noise.

## Limits

- The replay keeps the real pitch stream. In a real game an overturn changes the count and the pitches that follow.
- One team's overturn gain is its opponent's loss. Per-team figures assume the other teams keep 2026 behaviour.
- Players' thresholds depend only on the stakes, not on count, hitter or dugout signals.
- Team intervals cover game-to-game luck, not model error.
- Framing is measured against a within-season model of the umpire's first call. It isn't adjusted for pitcher or umpire.

## Reproduce

`scripts/run_study.py --data-dir data` rebuilds everything in `results/` except the two Savant tables (`scripts/check_vs_savant.py`) and the seed table (`scripts/seed_check.py`). The library versions behind the published tables weren't recorded; `requirements-tested.txt` lists a set that passes the tests, but the MLB study hasn't been rerun from raw data with it. Data © MLB Advanced Media; derived tables only.
