# Did the robot umpire kill catcher framing?

*A one-page summary of the first season of the ABS challenge system (2026), from 2.2 million called pitches, 2021–2026. The plan was written before the 2026 data was loaded: [analysis-plan.md](analysis-plan.md). Every deviation from it is listed in its change log. Every number below is in `results/`.*

## Verdict for a front office

**Framing survived its first ABS season mostly intact. Don't write it off, and look again after 2027.** Umpires still make the first call on every pitch, and challenges touched 2.8% of called pitches. Among regulars, the spread in first-call framing barely moved (1.12 to 1.11 runs per 1,000 called pitches). Against the rest of the field, 2025's best framers lost about 2.5 runs in 2026, or 31% of their predicted edge. The first-call part of that loss is within the range seen in seasons before ABS. One season and five catchers can't rule out no loss, or a much larger one.

**Challenge policy is a probable edge of uncertain size.** Under the best-fitting model, teams left about 6 runs each on the table, mostly by holding challenges too long early in games. That figure moves a lot with one assumption, how well players see the pitch. Use it to justify studying your own club's challenge decisions, not as runs to bank.

## Finding 1: framing still carries over, possibly a little less

For each season, a catcher's framing rate is regressed on the same catcher's rate the season before. The sample is qualified catchers (2,000+ called pitches): 243 pairs and 85 catchers. Before ABS, about 57% of the edge carried into the next season, steady across pairs (0.62, 0.61, 0.48, 0.60).

| 2026 outcome | Carry-over | Change vs before (95% CI, catcher bootstrap) |
|---|---|---|
| Umpire's first call | 0.40 | −0.16 (−0.41 to +0.17) |
| After batters' successful challenges | 0.33 | −0.23 (−0.46 to +0.08) |

This compares one ABS season with history. It can't separate ABS from anything else that changed in 2026, and the bootstrap doesn't capture a shock common to the whole season.

**Elite framers: the pre-registered measure and why it isn't the headline.** The plan's headline was the raw gap for 2025's top-decile framers: their actual 2026 net framing minus a no-ABS prediction. Five catchers were in the top decile and qualified in both seasons. Their 2025 rate of 2.34 runs per 1,000 called pitches was predicted to regress to 1.31. They posted −0.35 after challenges, a raw gap of **−10.0 runs a season (127% of the predicted edge)**. On first calls alone, the raw gap is −2.4 runs (31%).

Most of the raw net gap isn't about elite framers. Batter-won overturns cost *every* catcher, and the plan's measure didn't anticipate that. The split, in runs per season for this group:

| Component | Runs |
|---|---|
| Regression to the mean (not in the gap) | −6.3 |
| League-wide loss to batter challenges, every catcher | −6.9 |
| League-wide first-call shift, every catcher | −0.6 |
| Elite first-call change vs the field | −1.8 |
| Elite loss to challenges vs the field | −0.7 |

The last four rows add up to the raw gap of −10.0. A team choosing between catchers can only buy the last two, **−2.5 runs (31% of the predicted edge, so about 69% kept)**, so I lead with them. The same first-call calculation run on seasons before ABS gives −0.6 runs (2023), −2.6 (2024) and +1.0 (2025). The 2026 first-call figure of −1.8 is inside that range.

![Elite framers](../results/fig_elite.png)

Playing time doesn't settle it. In 2026, 2025's top-decile and bottom-decile framers each caught a record share of called pitches (12.0% and 9.1%).

## Finding 2: challenge policy

**Data.** Savant's game feed lists 10,556 challenges. Batter totals match Savant's ABS leaderboard exactly (4,766 challenges, 2,328 overturns). Fielder totals are two challenges and one overturn short. Ten challenges sit on pitches with no called-pitch record: six automatic pitch-clock calls and four that Statcast logs as fouls. The rebuilt ABS zone agrees with the recorded result on all of the remaining 10,546.

**Model.** A player challenges when their noisy view of the pitch clears a threshold. The threshold rises with what is at stake in keeping the challenge. Fitted this way, fielders read the pitch to about ±1.9 inches and batters to about ±3.2. Holding a team's last challenge is worth about 0.14 runs in the 1st inning, 0.09 in the 5th and 0.04 in the 8th. Against a typical flip worth 0.10 runs, a challenge pays at about a 58% chance of winning in the 1st and about 30% in the 8th.

**Replay.** Every 2026 game is replayed on its real pitch stream, tracking each team's challenges as they are won and lost. At players' own fitted thresholds, the replay comes within 1% of real challenge counts. For overturns it comes within 0.1% for fielders and 2.8% for batters. It earns 3.1% fewer runs than fielders did and 10.5% fewer than batters did, so batters choose their spots better than the model can see.

| | Challenges, actual → best | Runs, actual → best |
|---|---|---|
| Fielding side | 5,784 → 8,138 | 563 → 666 |
| Batting side | 4,759 → 7,199 | 425 → 515 |

The gap is 193 runs league-wide, about 6 per team. Fielding sides leave 121 runs in innings 1–5 and match or beat the benchmark from the 6th inning on. Batters fall short in every inning except the 9th, including 14 runs in the 8th. The result depends on the noise estimate:

| Noise scale | 0.75 | 1.0 | 1.25 | 1.5 |
|---|---|---|---|---|
| Replay at players' thresholds (actual: 988 runs) | 895 | 926 | 860 | 736 |
| Runs left vs actual | 455 | 193 | 20 | −103 |

The fitted scale of 1.0 reproduces real play best, and at 1.25 or more the replay no longer matches it. Within the model, the best rule beats players' own fitted rule by about 150 runs or more at every scale.

![Runs left by team](../results/fig_runs_left.png)

By team, the gap runs from −2.0 to 12.4 runs, with game-bootstrap intervals of about ±4 runs. 21 teams' 90% intervals sit above zero, but the order is mostly noise.

## Limits

- The replay keeps the real pitch stream. In a real game an overturn changes the count and the pitches that follow.
- One team's overturn gain is its opponent's loss. Per-team figures assume the other teams keep 2026 behaviour.
- Players' thresholds depend only on the stakes, not on count, hitter or dugout signals.
- Team intervals cover game-to-game luck, not model error.
- Framing is measured against a within-season model of the umpire's first call. Borderline calls per game held at about 32.

*Code and tables: `scripts/run_study.py --data-dir data` reproduces everything in `results/`. Data © MLB Advanced Media; derived tables only.*
