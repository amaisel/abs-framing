# Analysis plan: what robot umpires did to catcher framing

*Written 2026-12-20, before any 2026 pitch-level data was loaded. Changes made after seeing data are logged at the bottom with a reason.*

## Background

In 2026 MLB adopted the Automated Ball-Strike (ABS) challenge system. Human umpires still call every pitch, but the batter, pitcher or catcher can challenge a call by tapping their cap. Hawk-Eye then rules against a two-dimensional zone, 17 inches wide, from 27% to 53.5% of the batter's measured height, at the middle of the plate. Each team starts a game with two challenges and keeps a challenge when it wins. In extra innings a team with none left gets one per inning. ([MLB.com](https://www.mlb.com/news/abs-challenge-system-mlb-2026))

Catcher framing, getting borderline pitches called strikes, was worth 15 to 25 runs a season to the best catchers before 2026. Early-season reporting found top framers' value down about 20% ([ESPN, May 2026](https://africa.espn.com/mlb/story/_/id/48807610/mlb-2026-abs-automated-balls-strikes-system-early-numbers-lessons-analytics)). That figure compares the top 30 framers of one year with the top 30 of the next, so part of the drop is regression to the mean that would have happened anyway. Separating that out is the main job of this study.

## Questions

1. **Framing.** How much of an elite framer's run value survived ABS, once normal year-to-year regression is netted out? How much of the loss came from stolen strikes being challenged away, and how much from the umpires' first calls changing?
2. **Challenges.** Given the opportunities they faced, how many runs did teams leave on the table by challenging too often, too rarely, or at the wrong moments? Who decides best: batters, catchers or pitchers?

The study ends in a verdict for a front office: what an elite framer is worth now in runs and wins, and what challenge rule a team should coach.

## Data

* Statcast pitch-level data from Baseball Savant, seasons 2021 to 2026 (regular season), pulled with `pybaseball`. Only called pitches (`called_strike`, `ball`, `blocked_ball`) are used for framing.
* The catcher is `fielder_2`.
* Pitch-level ABS challenge events for 2026: who challenged, the original call, and whether it was overturned. The source is Savant's ABS data. The exact endpoint will be confirmed on first load and recorded in `src/absframing/fetch.py`.

**Measurement change.** From 2026, Statcast reports `plate_x` and `plate_z` at the middle of the plate (front of plate before), and `sz_top` and `sz_bot` are the ABS zone (operator-set before) ([CSV docs](https://baseballsavant.mlb.com/csv-docs)). Every call-probability model below is fit within a season, so framing is always measured against that season's own geometry. Cross-season comparisons are made on framing *runs*, never on raw locations.

## Definitions

* **Expected call.** For each season, a gradient-boosted classifier gives P(called strike) from location relative to that season's zone, count, batter side and pitcher hand. For 2026 it is fit on the umpire's **initial** call (final call with overturns undone).
* **Run value of a strike.** Average `delta_run_exp` for a called strike minus that for a called ball, by count, estimated per season.
* **Initial framing** for a catcher-season: Σ (initial call − expected call) × run value of a strike, over called pitches.
* **Net framing** (2026 only): initial framing minus the runs lost when an opposing batter's challenge overturns a strike the catcher received. Overturns won by the catcher's own team are *challenge skill* and are credited separately, following Savant's accounting ([ABS metrics](https://baseballsavant.mlb.com/abs-metrics-documentation)).
* **Framing rate** = framing runs per 1,000 called pitches. Catcher-seasons need at least 2,000 called pitches.

## Design 1: framing persistence, difference in differences

Unit: catcher. For each pair of consecutive seasons (t, t+1) with both seasons qualifying:

> rate(t+1) = α + β · rate(t) + γ · Post + δ · rate(t) · Post + ε

where Post marks the 2025→2026 pair. Placebo pairs are 2021→22, 22→23, 23→24 and 24→25.

* β is ordinary persistence: how much of a framer's edge carries to next year with human umpires. 1 − β is regression to the mean.
* **δ is the estimand**: the change in persistence caused by ABS. β + δ is the share of an elite framer's edge that still exists under ABS. Two versions are estimated: with initial framing as the 2026 outcome (umpires and catchers adapting) and with net framing (adapting plus challenges).
* Inference: catcher-cluster bootstrap, 2,000 draws. Report δ with a 95% interval.
* Event-study check: fit β separately for each pair. The pre-ABS βs should be stable. If they trend, the trend is reported and the main estimate compares 2025→26 with the mean of the last two pre pairs only.
* **What an elite framer is worth.** Take catchers in the top decile of 2025 rate. Their predicted 2026 value with no ABS is α + β · rate(2025), and their actual 2026 value is observed. The gap, converted at about 10 runs per win, is the headline.

Threats and how they are handled:

* *Selection into playing time.* Teams may have benched poor framers less in 2026 because framing mattered less. Check: compare the qualifying rate and innings shares of 2025's top and bottom framers in 2026 vs earlier pairs.
* *Pitch-mix and zone changes.* Pitchers threw fewer pitches in the zone in 2026 (47.3% vs 50.6%, ESPN). The expected-call model conditions on location, so a framer is not credited for where pitches land. The number of borderline pitches per game is reported each season.
* *Umpire changes.* If umpires call the ABS zone more tightly, the spread in initial framing shrinks for everyone. That is part of the ABS effect, and the decomposition below separates it out.

## Decomposition of the 2026 framing change

For 2025's top-decile framers, split the drop in value into:

1. **Regression to the mean**, from the placebo βs.
2. **First-call change**: the gap between predicted and actual initial framing.
3. **Challenged away**: the gap between initial and net framing.

## Design 2: challenge policy

Each team has one shared pool of challenges for batters, pitcher and catcher. A **challenge opportunity** is a called pitch, with no swing, that goes against a side holding at least one challenge.

* **Win probability of a challenge**, p, from the signed distance between the pitch and the nearest edge of the ABS zone. The 2026 coordinates are already ABS-measured. p is fit by logistic regression on pitches that were actually challenged, separately by role, so it describes how accurately each role reads the pitch.
* **Run value of a flip** comes from the base-out-count state, the 2026 `delta_run_exp` for a ball vs a strike in the same state.
* **Value of holding a challenge**, ΔV(inning, challenges left). It comes from backward induction over the 2026 stream of opportunities. With a retained challenge on success, it is optimal to challenge when p · RV > (1 − p) · ΔV. The breakeven is therefore p* = ΔV / (ΔV + RV), the same form as Savant's 0.2 / (0.2 + RV) rule with ΔV set to 0.2 runs. Here ΔV is estimated instead of assumed.
* **Runs left on the table** for each team and role = expected value of the optimal threshold policy on the same opportunities, minus the expected value of the challenges actually made. It is split into bad challenges (negative EV) and missed ones (positive EV that went unchallenged).

Limits stated up front: p is a model of what players can see, fit on selected pitches; ΔV assumes opportunities later in the game look like the 2026 average; and the study cannot see dugout signals.

## Outputs

* `results/` tables: framing by catcher-season, persistence estimates by pair, decomposition, challenge EV by team and role.
* Four figures: persistence slope by season pair; top-framer value before and after; breakeven curve; runs left on the table by team.
* `docs/writeup.md`, a one-page summary for a hiring manager.

## Change log

Entries are dated and were written after the 2026 data was loaded. Nothing above this section was changed.

* **2026-12-20, challenge data source.** Pitch-level challenges are not in the Statcast CSV. They are in Savant's game feed (`/gf?game_pk=`): each challenged pitch has `is_abs_challenge` and an `abs_challenge` block with the challenger type and `is_overturned`. `scripts/fetch_abs_challenges.py` reads all 2,429 regular-season games and writes `data/abs_challenges_2026.csv`. Check against Savant's ABS leaderboard: batters 4,766 challenges and 2,328 overturns (Savant: 4,766 and 2,328); fielders 5,790 and 3,357 (Savant: 5,792 and 3,358). The feed's `pitch_call` and Statcast's `description` are the final call, as `prep` assumed.
* **2026-12-20, zone check.** The rebuilt ABS zone agrees with the outcome of all 10,546 matched challenges (100%). ABS is deterministic given the pitch, so the planned p, a logistic regression of "overturned" on distance among challenged pitches, would be a step function. **Deviation:** p is instead a model of what players can see. The probit of "challenged" on the oriented margin is read as a threshold rule on a noisy view, m̂ = m + N(0, σ). The belief that a challenge wins is P(m > 0 | m̂), with 2026 opportunities as the prior. It is fit by side (defense, offense) rather than by role, because pitchers made only 179 challenges; they are pooled with catchers. The probit treats every reason not to challenge as noise, so σ is overstated and the benchmark below is conservative.
* **2026-12-20, runs left on the table.** Scoring each decision on its own, with the real challenge state, let the benchmark lose 3.3 challenges per team-game when a team only has 2. **Deviation:** the benchmark is now a replay of every 2026 game (20 draws of perception noise) that tracks each team's challenges as they are won and lost, and scores runs from overturns. The same replay at the threshold players actually used gives 10,039 challenges and 5,460 overturns against the real 10,543 and 5,680, so the replay is calibrated. The one-at-a-time scoring is kept as a diagnostic.
* **2026-12-20, elite gap.** Net framing loses the batter-won overturns for every catcher, so the raw elite gap for net framing mixes a league-wide shift (−1.25 runs per 1,000 called pitches) with what elite framers lost. **Addition:** the gap is also reported relative to the whole field. Top decile of 2025 is only 5 catchers who qualified in both seasons; the gap is reported with that caveat.
* **2026-12-20, pre-trend.** The pre-ABS slopes are 0.62, 0.61, 0.48 and 0.60, with no trend, so the main estimate uses all four pre pairs as planned.
* **2026-12-20, data types.** pybaseball now returns pandas nullable dtypes; `fetch.load_seasons` converts them to NumPy types. No change to the analysis.
* **2026-12-20, after an independent review (GPT-6.2 Sol).** (1) The replay at players' fitted thresholds matched challenge counts but earned 745 runs against the real 988, because a constant threshold reads leverage-seeking as noise. **Deviation:** the perception probit now includes z = logit(dV / (dV + RV)), fitted in two passes (dV, then z, then dV again). The replay now matches counts and overturns within 2% and runs within 3% (fielders) and 10% (batters). This supersedes the calibration numbers in the entry above. (2) The "actual" baseline uses the recorded overturn, not the rebuilt zone. (3) A sensitivity table scales perception noise by 0.75–1.5 (`results/sensitivity_sigma.csv`), and calibration by inning is in `results/calibration_by_inning.csv`. (4) The posterior bins winners and losers apart, and a breakeven that can't be reached means "never challenge". (5) The fetch script fails without writing a CSV if any game feed fails, rejects a challenge with no true/false result, and dedupes on the pitch key. (6) The write-up reports the challenge accounting (10,556 in the feed: 10,546 on called pitches, 6 on automatic pitch-clock calls, 4 logged by Statcast as fouls; 3 of the 10,546 have a challenger whose side doesn't match the call), corrects the early-inning breakeven, and states the verdicts as point estimates.
* **2026-12-22, second review pass.** (1) The write-up now shows the pre-registered raw elite gap (−10.0 runs a season net, −2.4 first calls) next to the field-relative measure, with a decomposition (`results/decomposition.csv`). It leads with the field-relative measure because batter-won overturns lower every catcher's net framing (−6.9 runs per catcher-season), which the plan didn't anticipate. That choice was made after seeing the data. (2) Added a pre-ABS placebo for the elite gap (`results/elite_placebo.csv`), `gap_vs_field_share` in `summary.json`, the elite before/after figure (`fig_elite.png`, the planned fourth figure) and game-bootstrap intervals for team runs left (`challenges_team_intervals.csv`). (3) **Deviation:** the planned split of runs left into bad and missed challenges is dropped. In a path-dependent replay, a burned challenge's cost shows up later as missed overturns, so the two aren't separable. The replay is split by side and inning instead. (4) The fetch script now identifies itself, runs 2 workers and pauses between requests.
* **2026-12-22, fixes from that review.** (1) The elite group was the top decile of catchers qualified in *both* seasons (5). The plan says the top decile of 2025 qualifiers: 7 catchers, all of whom qualified in 2026. `elite_gap`, the placebo and the decomposition now use the plan's definition. This supersedes "only 5 catchers" in the elite-gap entry above. (2) `gap_vs_field_share` now divides by the predicted edge over the field, not the predicted rate. (3) **Bug fix:** `hold_value` took its arrival rate from pitches against a side that still held a challenge, which understates arrivals late in games and so understates dV. The rate now counts all called pitches per inning. The effect was small (192 vs 193 runs left).
* **2026-12-22, third review (code).** All of these were added after the results above had been seen. (1) **Exclusions:** 4 regular-season games played without ABS (Mexico City, Field of Dreams, Little League Classic; `hasAbs = false` in the game feed) and pitches thrown by position players (rules bar challenges then) are dropped from the challenge model. Position players pitching are pitchers with 50+ plate appearances as a batter in 2026, counted over all pitches, other than Ohtani; `summary.json` records how many challenges fell on excluded pitches. (2) **Elite-gap uncertainty:** a catcher-cluster bootstrap of the field-relative elite gap (`results/elite_bootstrap.csv`). It treats each catcher-season's framing as fixed, so it covers which catchers were sampled, not error in the expected-call model or run values. The gap is also shown at top-share cutoffs from 10% to 30% (`results/elite_by_cutoff.csv`), against the field without the top group (`gap_vs_others`), and with the fielding side credited for the calls its own challenges won back (`frame_withdef`; this credits pitchers' challenges to the catcher too). (3) **Attention variant** (`results/perception_attention.csv`, `results/challenges_by_side_attention.csv`): P(challenge) = λ·Φ(a + b·m + c·z), where λ is the chance a player considers a challenge at all, fitted on pitches within 12 inches of the edge so that λ is identified. Runs left are reported against two benchmarks: one as inattentive as the players, and one that considers every call. (4) **Bug fix:** the replay's observed policy applied the probit's stakes coefficient to stakes from the second-pass dV, but the probit was fitted on stakes from the first pass. The observed policy now uses the first-pass stakes. This changes the calibration and `left_vs_observed` figures, not runs left against actual play. (5) `perception.csv` reports the 50% threshold at z = 0 (`m50_at_z0`) and at the median z (`m50_typical`). (6) `fetch.load_seasons` keeps only regular-season called pitches, season by season, to save memory; tests show it gives the same table. (7) `tests/test_headline.py` covers the elite gap, decomposition, bootstrap, placebo, loader, eligibility rule and attention fit.
* **2026-12-22, rerun and write-up review.** (1) The second-review entry's figures (−10.0, −2.4 and −6.9 runs) came from the old five-catcher elite group; with the plan's seven-catcher group they are −10.8, −2.8 and −7.2 runs a season for the group (`results/decomposition.csv`). (2) League-wide runs left moved from 192 to 191 with the exclusions and the stakes fix in the entry above. (3) **Addition, after the results were seen:** the noise sensitivity split by side (`results/sensitivity_sigma_by_side.csv`), because the pooled replay error tied at scales 0.75 and 1.0. (4) The write-up drops the borderline-calls-per-game figure, which wasn't a finding, names MLB's 2025 change to umpire grading as a confounder, and marks the main pieces added after the results were seen.
* **2026-12-22, before publication.** Descriptive additions, all made after the results were seen; no estimate changed. (1) Spread of season framing totals, and the 2026-to-2025 ratio with a catcher bootstrap (`results/league_spread.csv`, `total_spread_ratio` in `summary.json`), because the earlier write-up said the spread "barely moved", which is true of rates only when 2025 is the comparison. (2) Correlation with Savant's published framing runs (`results/savant_check.csv`) and the names of the elite group (`results/elite_catchers.csv`). (3) **Correction:** the plan describes net framing as following Savant's accounting. Savant scores framing on the umpire's first call, which matches this study's initial framing. Taking batter-won overturns off the catcher is this study's own choice. (4) The elite gap under five random seeds of the expected-call model (`results/elite_by_seed.csv`). (5) The full write-up moved to `docs/mlb-details.md` behind a shorter one.
* **2026-12-23, corrections to the write-ups.** No estimate changed. (1) The write-up said the 2.8-run elite gap was relative to "other catchers". It is relative to the whole field, the elite seven included. The headline stays, now described that way, with the gap against the other 41 (−3.3 runs) beside it. (2) The write-ups now say the challenge model isn't the planned one, and how the gap moved: 142 runs at first, then 193 after the independent-review changes of 2026-12-20, now 191. (3) `results/savant_check.csv` gains the slope of this study's framing runs on Savant's (1.02 to 1.16). (4) `fig_persistence.png` and `fig_breakeven.png` were redrawn from the committed tables with clearer labels.
