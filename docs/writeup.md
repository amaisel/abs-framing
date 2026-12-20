# Did the robot umpire kill catcher framing?

*One-page summary of the first season of the ABS challenge system (2026), from 2.2 million called pitches, 2021–2026. Plan written before the 2026 data was loaded: [analysis-plan.md](analysis-plan.md); deviations are in its change log.*

## Verdict for a front office

**Keep paying for framing, at a discount of about a third.** In 2026 umpires still made the first call on every pitch, and challenges touched only 2.8% of called pitches (10,556 of 371,385). The spread in framing among regulars barely moved, from 1.12 to 1.11 runs per 1,000 called pitches. Elite framers kept roughly 70% of the edge they would have had without ABS. The loss is real, about 2.5 runs a season for a top-decile framer against the field, but nowhere near "framing is dead".

**The cheaper win is challenge policy.** Teams left about 4.7 runs each (half a win) on the table in 2026, mostly by challenging too rarely. Batters are the worst offenders.

## Finding 1: framing still carries over, a little less

Each season, a catcher's framing rate is regressed on the catcher's rate the season before (qualified catchers, 2,000+ called pitches, 243 pairs, 85 catchers). Before ABS, 57% of a framer's edge carried into the next season, and that held steady (0.62, 0.61, 0.48, 0.60). Into 2026:

| 2026 outcome | Carry-over | Change caused by ABS (95% CI) |
|---|---|---|
| Umpire's first call | 0.40 | −0.16 (−0.41 to +0.17) |
| After batters' successful challenges | 0.33 | −0.23 (−0.46 to +0.08) |

The point estimates say ABS cut persistence by 30–40%, but one season of 48 catcher pairs can't rule out zero. **Elite framers** (top decile of 2025, five catchers) were expected to post 1.31 runs per 1,000 called pitches with no ABS. They posted 0.90 on first calls, 0.30 below the field's own shortfall, or about 1.8 runs a season. Batters' challenges took another 0.7 runs, for **about 2.5 runs (a quarter of a win) a season**.

![Persistence](../results/fig_persistence.png)

Teams seem to agree that framing matters less: six of 2025's seven worst framers qualified again in 2026 and caught 9.1% of called pitches, the most of any season pair (2.7–6.8% before).

## Finding 2: teams under-use challenges

The 2026 challenge data comes from Savant's game feed, and its totals match Savant's ABS leaderboard (batters: 4,766 challenges, 2,328 overturns). The rebuilt ABS zone predicts every one of the 10,546 matched challenge outcomes, so all of the uncertainty in a challenge sits with the player's eyes.

Players' choices are modelled as a noisy view of the pitch: fielders see it to about ±2.0 inches, batters to about ±3.3. The value of holding a challenge comes from backward induction over the 2026 stream of calls. It is about 0.25 runs early in the game for a team's last challenge, 0.17 in the 5th and 0.08 in the 8th. Against a typical flip worth about 0.1 runs, that puts the breakeven near 60% early and below 45% late. Savant's 0.2-run rule of thumb is about right early but too cautious late.

Every 2026 game was then replayed with the best rule a player with the same eyesight could use, tracking challenges as they are won and lost:

| | Challenges, actual → best | Overturns, actual → best | Runs left |
|---|---|---|---|
| Fielding side | 5,784 → 7,957 | 3,353 → 3,516 | 67 |
| Batting side | 4,759 → 7,077 | 2,327 → 2,670 | 75 |

The best rule challenges about 40% more often and wins less often, and it is a conservative benchmark: it treats every reason a player held back as poor eyesight. By team, the gap runs from −3.7 runs (Minnesota beat the benchmark) to 10.6 (Pittsburgh), and 27 of 30 teams fall short.

![Runs left by team](../results/fig_runs_left.png)

## Limits

One ABS season; the persistence interval is wide and the elite group is five catchers. The perception model can't see dugout signals or count-specific thresholds, which players clearly use: they earn more runs per overturn than a fixed threshold would. Framing value is measured against a within-season model of the umpire's first call, so it doesn't include any change in how pitchers attack the zone (the number of borderline calls per game held at about 32).

*Code and tables: `scripts/run_study.py --data-dir data` reproduces everything in `results/`.*
