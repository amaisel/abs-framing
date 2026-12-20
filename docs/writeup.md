# Did the robot umpire kill catcher framing?

*A one-page summary of the first season of the ABS challenge system (2026), from 2.2 million called pitches, 2021–2026. The plan was written before the 2026 data was loaded: [analysis-plan.md](analysis-plan.md). Deviations are listed in its change log.*

## Verdict for a front office

**Don't write framing off. Price it with a modest discount, and check again after 2027.** In 2026 umpires still made the first call on every pitch, and challenges touched 2.8% of called pitches. Among regulars, the spread in first-call framing barely moved (1.12 to 1.11 runs per 1,000 called pitches). After batters' successful challenges it fell to 1.02. The best single estimate is that an elite framer kept about 70% of their expected edge over the field. That is a point estimate from one season and five catchers. It cannot rule out no loss, or a much larger one.

**Challenge policy is a likely edge, but its size depends on how well players see the pitch.** Under the fitted model, teams left about 6 runs each on the table, mostly by holding challenges too long early in games. If players see the pitch 25% worse than the model assumes, the gap shrinks to almost nothing. Treat it as a reason to study your own club's challenge data, not as a number to bank.

## Finding 1: framing still carries over, possibly a little less

For each season, a catcher's framing rate is regressed on the same catcher's rate the season before. The sample is qualified catchers (2,000+ called pitches): 243 pairs and 85 catchers. Before ABS, about 57% of the edge carried into the next season, steady across pairs (0.62, 0.61, 0.48, 0.60). Into 2026:

| 2026 outcome | Carry-over | Change vs before (95% CI, catcher bootstrap) |
|---|---|---|
| Umpire's first call | 0.40 | −0.16 (−0.41 to +0.17) |
| After batters' successful challenges | 0.33 | −0.23 (−0.46 to +0.08) |

There is only one ABS season, so this compares 2026 with history. It does not isolate ABS from anything else that changed in 2026, and the bootstrap does not capture a shock common to the whole season. **Elite framers:** the top decile of 2025 among catchers who qualified in both seasons is five catchers. They were expected to post 1.31 runs per 1,000 called pitches with no ABS. Against the field's own shortfall, they lost 0.30 on first calls and 0.41 after challenges. That is about 2.5 runs a season, or 31% of the expected edge. No interval is reported for a group of five.

![Persistence](../results/fig_persistence.png)

On playing time: six of 2025's seven bottom-decile framers qualified again in 2026 and caught 9.1% of called pitches. That is the most of any season pair (2.7–6.8% before). This describes what happened. It does not show what teams believed.

## Finding 2: challenge policy

**Data.** Savant's game feed lists 10,556 challenges. Batter totals match Savant's ABS leaderboard exactly (4,766 challenges, 2,328 overturns). Fielder totals are two challenges and one overturn short. Ten challenges sit on pitches with no called-pitch record: six automatic pitch-clock calls and four that Statcast logs as fouls. The remaining 10,546 are used. The rebuilt ABS zone agrees with the recorded result on all of them.

**Model.** A player is assumed to challenge when their noisy view of the pitch clears a threshold, and the threshold rises when more is at stake in keeping the challenge. Fitted that way, fielders read the pitch to about ±1.9 inches and batters to about ±3.2. Holding a team's last challenge is worth about 0.14 runs in the 1st inning, 0.09 in the 5th and 0.04 in the 8th. Against a typical flip worth about 0.10 runs, a challenge is worth making at about a 58% chance of winning in the 1st, and about 30% in the 8th.

**Replay.** Every 2026 game is replayed with the historical pitch stream, tracking each team's challenges as they are won and lost. At players' own fitted thresholds, the replay matches the real challenge and overturn counts within 2%. It also matches the runs within 3% for fielders, but earns 10% fewer than real batters did. Batters pick their spots better than the model can see.

| | Challenges, actual → best | Runs, actual → best |
|---|---|---|
| Fielding side | 5,784 → 8,138 | 563 → 666 |
| Batting side | 4,759 → 7,199 | 425 → 515 |

The gap is 193 runs league-wide, about 6 per team. Most of it comes from the fielding side holding challenges in innings 1–5. Late in games, real teams already match or beat the benchmark. The result is sensitive to the noise estimate:

| Noise scale | 0.75 | 1.0 | 1.25 | 1.5 |
|---|---|---|---|---|
| Runs left vs actual | 455 | 193 | 20 | −103 |

Within the model, the best rule beats players' own fitted rule by at least 148 runs at every scale. Whether that becomes a real-world edge depends on how well players actually see the pitch.

![Runs left by team](../results/fig_runs_left.png)

## Limits

- The replay is a fixed-stream benchmark. An overturn in real life changes the count and the pitches that follow, and the replay does not.
- One team's gain from an overturn is its opponent's loss. Per-team figures assume the other teams keep playing as they did in 2026.
- Players' thresholds are modelled as depending on what is at stake, not on the count, the hitter or dugout signals.
- Team rankings are not validated on held-out games.
- Framing is measured against a within-season model of the umpire's first call. Borderline calls per game held steady at about 32.

*Code and tables: `scripts/run_study.py --data-dir data` reproduces everything in `results/`.*
