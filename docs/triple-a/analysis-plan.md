# Analysis plan: robot umpire versus umpire with challenges, Triple-A 2023–2025

**Status: draft, not final.** Thresholds that come from called pitches and the power table are filled in after `scripts/triple_a/prepare.py` runs; then the plan is reviewed and marked final. `scripts/triple_a/analyze.py` refuses to run until it is.

Written 2026-12-22. Change log at the end.

## What was seen before this plan

- An earlier draft (commit `a9e317e`) pooled 12 days, June 6–11 2023 and May 14–19 2024, and looked at walk and strikeout rates by who called the game: walks 11.6% of plate appearances on robot days versus 10.4% on umpire days, strikeouts 22.1% versus 22.7%. No uncertainty was computed. Those days are inside the analysis window, so one robustness check drops them.
- That draft also looked at called-pitch agreement with the zone by game (who called the game, not what happened in it), for 2023, 2024 and part of 2025.
- Nothing else about outcomes has been looked at. Stage 1 (`prepare.py`) prints only called-pitch checks, outcome levels in 2025, and the spread of 2025 early-minus-late gaps across series, never their mean.

## Background

Sources, checked 2026-12-22:
- 2023: ABS in all Triple-A parks. In the International League from April 25, the robot called Tuesday–Thursday games and an umpire with challenges called Friday–Sunday games; three challenges per team per game, kept when successful ([MiLB, Durham, Apr 28 2023](https://www.milb.com/durham/news/bulls-begin-abs-challenge-games)). The Pacific Coast League used ABS from opening day; its early-season format is not clear from sources, so each park's start date is set from its called pitches (below).
- 2024: in six-game series the robot called games 1–3 and an umpire with challenges games 4–6; from June 25 every game used challenges ([MLB.com, Jun 18 2024](https://www.mlb.com/news/triple-a-abs-challenge-system)). The International League tried two challenges instead of three.
- The zone: 17 inches wide, judged at the middle of the plate; top at 51% of the batter's height in 2023 and 53.5% in 2024, bottom at 27% ([Wikipedia](https://en.wikipedia.org/wiki/Automated_Ball-Strike_System); [Baseball America](https://baseballamerica.com/?p=48584)). Season fixed effects absorb this; it changes the robot's zone between seasons, so the 2023 and 2024 effects can differ.
- 2025: challenge-only. Challenge counts by league are not confirmed; they only affect the comparison period.

## Questions

1. **What does a robot calling every pitch change, compared with an umpire plus challenges?** Walks, strikeouts, runs and pitches per plate appearance.
2. **Does a catcher's framing help his pitchers on umpire days and stop helping on robot days?**

## Estimand

The effect of a game being *scheduled* for the robot rather than an umpire with challenges, inside the split weeks (intent to treat). This is not the effect of switching a whole league to the robot: players who face the robot three days a week may play the umpire days differently too, and the reverse.

## Data

Baseball Savant minor-league pitch rows, Triple-A regular season, 2023–2025, downloaded one day at a time by `scripts/triple_a/fetch_aaa.py`. Raw data stays out of the repository; derived tables without outcomes are committed.

## Series, periods and who called the game

- **Series:** consecutive games between the same home and away team. A new series starts when the pairing changes, after a gap of 3 or more days, or after a 2-day gap landing on a Tuesday (the usual Monday off day); a 2-day gap on another weekday is a rainout inside the series. Games are numbered within the series by date and then game id, doubleheaders counting twice. **Early** = games 1–3.
- **Periods:** *split* = 2024 through June 24, and 2023 from each park's split start; *challenge* = 2024 from June 25, and all of 2025; *excluded* = 2023 games before the park's split start.
- **Who called the game (check only):** for each game, the share of close called pitches (within 2 inches of the zone edge, using `absframing.zone`) whose call matches the rebuilt zone. Savant's `sz_top`/`sz_bot` are not exactly the ABS zone, so robot games fall short of 100%. A game looks robot-called when this share is at or above the 99th percentile of challenge-period games (threshold: **[from prepare.py]**).
- **2023 split start, per park:** the first series in which the early games' mean share is at or above the threshold and at least 0.10 above the late games' mean. Both numbers use called pitches only.
- **Why not classify games by call pattern alone:** that rule also flags umpire games in challenge-only weeks (the draft found 44 such games in 2024–2025) and leaves many games in between. Treatment is therefore taken from the schedule, and the call pattern is used only to report how often the schedule was followed (the first stage).

## Outcomes (team-game level)

Each game gives two rows, one per batting team. Plate appearances are rows ending a plate appearance (stolen bases, pickoffs, wild pitches and similar are not).

| | Outcome | Weight |
|---|---|---|
| Primary | Walks per plate appearance (intentional walks excluded) | plate appearances |
| Secondary | Strikeouts per plate appearance | plate appearances |
| Secondary | Runs per team-game | none |
| Secondary | Pitches per plate appearance (completed plate appearances) | plate appearances |

## Model, question 1

Weighted least squares on team-games:

y = early + early×split + fixed effects (season×period, park×season, calendar month) + error

`early` is the early-minus-late gap shared by all periods (rotations, weekends, travel). `early×split` is the extra gap in split weeks: the robot-minus-umpire effect. Standard errors are clustered by series. Report each estimate with a 95% interval; Holm-adjust p-values across the four outcomes. The first stage (robot-looking share, early minus late, split minus challenge) is reported, and the effect divided by it as a scaled version.

Interpretation rules: report ranges, not verdicts. If an interval includes zero, say which effects it rules out, not that there is no effect.

## Model, question 2

- **Framing:** an expected-strike model (gradient boosting on location, count and handedness, `absframing.callmodel`) fit each season on umpire-called pitches only, cross-fit by game. A catcher's framing in a game is his called strikes above expected per called pitch on umpire-called pitches in the same season, **leaving that game out**, shrunk by n/(n+k), with k estimated from called pitches (noise variance over skill variance). Standardized to SD units within season. Calls are final calls: challenges that overturned a call cannot be seen in this data, which dilutes framing on challenge days.
- **Sample:** team-games where one catcher caught at least 80% of the pitches and has at least 300 umpire-called pitches elsewhere that season.
- **Model:** the question 1 model plus F, F×early, F×split and F×early×split (F = framing, SD units). F×early×split is the change in a 1-SD framer's effect when the robot calls the game, beyond the early-versus-late change in challenge-only weeks. Clustered by catcher.
- **Outcomes:** walks per plate appearance allowed (primary for question 2), strikeouts and runs allowed (secondary). Mechanism check: on close called pitches, called strikes above expected against F with the same terms; the robot should remove the framing slope.

## Robustness (all pre-specified)

1. Standard six-game Tuesday–Sunday series only.
2. Early defined as Tuesday–Thursday instead of games 1–3.
3. Scheduling gap allowed to differ by season.
4. 2024 only (split versus challenge weeks in one season, one zone).
5. Doubleheader games dropped.
6. Clustering by park-season.
7. The 12 days already seen dropped.
8. Split games whose call pattern contradicts the schedule dropped. This conditions on what happened after assignment, so it is descriptive only.
9. **Placebo:** 2025 alone with a fake split through June 24. Should be near zero.

## Power (2025 only, standard errors, no estimates)

From `results/triple_a/prep/power.json`: the spread across 2025 series of the early-minus-late gap, scaled to the number of split and challenge series; checked against a fake-split fit on 2025 rescaled the same way. Smallest effect detectable 80% of the time at two-sided 5% = 2.8 × SE.

**[table from prepare.py]**

## Known limits

- Assignment is by schedule within a week, not random. The design removes a constant early-versus-late gap; it cannot remove a gap that only exists in split weeks for other reasons.
- The split period is spring and early summer; the challenge period runs later into the summer in 2024. Month fixed effects absorb level differences, not differences in the early-late gap by month.
- Players who see both systems each week may adapt; the estimate is for that mixed world.
- Framing is measured on final calls with challenge overturns hidden, and with noise; the question 2 slope is attenuated toward zero.

## Change log

- 2026-12-22: plan written from the draft in `a9e317e`. Game classification moved from call pattern alone to the schedule, with the call pattern as a compliance check, because the call-pattern rule flagged umpire games in challenge-only weeks.
