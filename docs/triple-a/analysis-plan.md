# Analysis plan: robot umpire versus umpire with challenges, Triple-A 2023–2025

**Status: draft for review, not final.** `scripts/triple_a/analyze.py` refuses to run until this line reads "Status: final".

Written 2026-12-22 before any effect estimate was computed. Change log at the end.

## What was seen before this plan

1. **Outcomes, by the earlier draft (commit `a9e317e`):** walk and strikeout rates pooled over 12 days (June 6–11 2023, May 14–19 2024), by who called the game: walks 11.6% of plate appearances on robot days versus 10.4% on umpire days, strikeouts 22.1% versus 22.7%, no uncertainty. **Walks were made the primary outcome after this look**, which showed the larger gap. Dropping those days (robustness 8) does not undo that choice.
2. **Who called the game, by the earlier draft:** called-pitch agreement by game; 331 of 391 2023 series and 179 of 195 early-2024 series had both kinds of game; a call-pattern rule flagged 44 challenge-week games; 341 games fell in an 88–95% band.
3. **Stage 1 of this plan (`scripts/triple_a/prepare.py`, committed in `results/triple_a/prep/`):** called-pitch checks; 2025 outcome levels; the spread across 2025 series of the early-minus-late gap (its standard deviation, never its mean); standard errors of the question 2 effect from the full design (the estimate was computed inside the fit and thrown away, never printed or saved). No early-versus-late outcome difference has been seen.
4. **One design choice was made from stage 1's called-pitch checks:** which games count as robot-scheduled (see "Who was scheduled to call the game"). Those checks use only called pitches against the zone, not plate-appearance outcomes.

## Background

Sources, checked 2026-12-22:
- **2023:** ABS in every Triple-A park. The Pacific Coast League started on Opening Day and the International League on April 25. The robot called the first three games of each six-game series, and an umpire with challenges the last three; each team had three challenges, kept when successful ([Baseball America, 2023](https://baseballamerica.com/?p=48584); for one park's Tuesday–Thursday robot schedule, [MiLB, Durham, Apr 28 2023](https://www.milb.com/durham/news/bulls-begin-abs-challenge-games)).
- **2024:** the same split until June 24; from June 25 every game used challenges, with two challenges in the International League and three in the Pacific Coast League ([Baseball America, Jun 18 2024](https://baseballamerica.com/?p=1426147); [MLB.com, Jun 18 2024](https://www.mlb.com/news/triple-a-abs-challenge-system)).
- **2025:** the challenge system; 98.5% of Triple-A games had at least one challenge ([MLB.com, 2025 data](https://www.mlb.com/news/abs-challenge-system-statistical-breakdown-2025)). Stage 1's checks find no robot-day pattern in 2025.
- **The zone:** 17 inches wide, two-dimensional, judged at the middle of the plate ([Baseball America, 2023](https://baseballamerica.com/?p=48584)); top at 51% of the batter's height in 2023 and 53.5% in 2024, bottom at 27% ([Wikipedia](https://en.wikipedia.org/wiki/Automated_Ball-Strike_System)). Season fixed effects absorb level differences; the robot's zone differs between 2023 and 2024, so the effect may too (robustness 3 and 4 look at 2024 alone).

## Questions

1. **What does a robot calling every pitch change, compared with an umpire plus challenges?** Walks, strikeouts, runs and pitches per plate appearance.
2. **Does a catcher's framing help his pitchers on umpire days and stop helping on robot days?**

## Estimand

The effect of a game being *scheduled* for the robot rather than an umpire with challenges, inside the split weeks (intent to treat). This is not the effect of switching a whole league to the robot: players who face both systems every week may play each differently than they would under one system all season.

## Data

Baseball Savant minor-league pitch rows, Triple-A regular season, 2023–2025, one request per day (`scripts/triple_a/fetch_aaa.py`): 6,688 games, every day downloaded without a failure. MLB's schedule service can't be reached from the machine that ran this, so completeness was checked from the data: the only days with no games or under half the usual count are Monday holidays, the All-Star breaks, a few weather days, and June 27, 2023 (no games; the same on a second download). Raw data stays out of the repository.

## Series, periods and who was scheduled to call the game

- **Series:** consecutive games between the same home and away team. A new series starts when the pairing changes, after a gap of 3 or more days, or after a 2-day gap landing on a Tuesday (the usual Monday off day). Games are numbered within the series by date, then game id.
- **Who was scheduled to call the game (treatment):** **early = Tuesday, Wednesday or Thursday**; late = Friday through Monday. The sources say "first three games of the series", which is Tuesday–Thursday in a normal week. In stage 1's called-pitch checks the weekday rule matched the call pattern in 95.7% (2023) and 96.0% (2024) of split games, against 93.2% and 90.9% for "games 1–3 as played": when a series starts late or has rainouts and doubleheaders, the robot still worked Tuesday–Thursday. Games 1–3 is robustness 2.
- **Periods:** each series takes the period of its first game, so no series is cut in two. *Split* = 2024 series starting by June 24, and 2023 series from each park's start date; *challenge* = later 2024 series and all of 2025; *excluded* = 2023 series before the park's start.
- **2023 start dates:** the documented league dates (PCL March 31, IL April 25). A called-pitch check can only move a park's start later: a park's start is the later of its league date and the first of two consecutive home series in which the early games look robot-called and the late games don't (below). A park with no such pair would be dropped for 2023. In stage 1 all 30 parks were found; 9 matched their league date exactly and the other 21 were found 1 to 25 days later (median 7, often because the park was on the road at first), so 228 early-2023 games are excluded. Table: `results/triple_a/prep/split_start_2023.csv`.
- **Call pattern (a check, and the 2023 start rule):** for each game, the share of close called pitches (within 2 inches of the rebuilt zone's edge) whose call matches the zone. A game looks robot-called when this share is at least the midpoint between the median early and median late 2024 split game: **0.893** (medians 1.00 and 0.786). Savant's `sz_top`/`sz_bot` are not exactly the ABS zone, and before 2026 Statcast's `plate_x`/`plate_z` are not measured at mid-plate, so robot games are not at 100% and some umpire games look robot-called by chance.
- **First stage (stage 1):** robot-looking share 99.1% of early split games, 7.2% of late split games, 5.4% of challenge-week games (`compliance.csv`). Reported descriptively; the effect is not rescaled by it, because the call-pattern cut misclassifies some games in both directions.

## Outcomes (team-game level)

Each game gives two rows, one per batting team. A plate appearance is a row whose event ends one; stolen bases, pickoffs, wild pitches, truncated plate appearances and **intentional walks** are not plate appearances (an automatic intentional walk has no pitch).

| | Outcome | Weight |
|---|---|---|
| Primary | Walks per plate appearance | plate appearances |
| Secondary | Strikeouts per plate appearance | plate appearances |
| Secondary | Runs per 27 outs | outs |
| Secondary | Pitches per plate appearance (completed plate appearances) | plate appearances |

Runs per 27 outs handles 7-inning doubleheader games, extra innings and home teams that don't bat in the ninth. Outs are three per half-inning, except the game's last half-inning, which gets the outs before its last play plus the outs on that play. Extra innings start with a runner on second, which inflates runs per out slightly; this applies to robot and umpire games alike.

## Model, question 1

Weighted least squares on team-games:

y = early + early×split + fixed effects (season×period, park×season, calendar month) + error

`early` is the Tuesday–Thursday gap shared by all periods (rotations, weekends, travel). `early×split` is the extra gap in split weeks: the robot-minus-umpire effect. Standard errors clustered by series. Each estimate gets a 95% interval. Walks is the one confirmatory test, at two-sided 5%; the three secondary outcomes get Holm-adjusted p-values among themselves.

Interpretation rules: report ranges, not verdicts. If an interval includes zero, say which effects it rules out, not that there is no effect.

## Model, question 2

- **Framing:** an expected-strike model (gradient boosting on location, count and handedness, `absframing.callmodel`) fit each season on umpire-called pitches only (late split games and challenge-week games), cross-fit by game. A catcher's framing in a game is his called strikes above expected per called pitch on umpire-called pitches in the same season, **leaving that game out**, shrunk by n/(n+k). k is noise variance over skill variance per pitch, estimated from called pitches (stage 1: k = 629 pitches). It treats pitches as independent; umpire and pitcher effects within a game make k too small, so the measure is shrunk a little less than it should be. Framing is standardized to SD units within season. Calls are final calls: overturned challenges can't be seen in this data, which dilutes framing on umpire days.
- **Sample:** team-games where one catcher caught at least 80% of the pitches and has at least 300 umpire-called pitches elsewhere that season (stage 1: 12,333 team-games, 215 catchers).
- **Model:** the question 1 model plus F, F×early, F×split and F×early×split (F = framing). F×early×split is the change in a 1-SD framer's effect when the robot calls the game, beyond the Tuesday–Thursday change in challenge weeks; if the robot ignores framing, it should cancel the umpire-day slope (F + F×split, from late split games), which is also reported. Standard errors clustered two ways, by catcher and by series; catcher-only clustering is also reported.
- **Outcomes:** walks per plate appearance allowed (primary for question 2), strikeouts and runs per 27 outs allowed (secondary). **Mechanism check:** on close called pitches, called strikes above expected against the same terms; the robot should remove the framing slope.
- **Catcher choice check (descriptive):** teams could start their better framer on umpire days. Reported by period and early/late: the share of team-games caught by the team's best framer that season, mean framing, and the share of team-games that meet the sample rules.

## Robustness (all pre-specified)

1. Standard six-game Tuesday–Sunday series only.
2. Games 1–3 of the series as played define early.
3. Scheduling gap allowed to differ by season. 2023 has no challenge weeks, so this is identified from 2024 alone and is close to robustness 4.
4. 2024 only (split versus challenge weeks in one season and one zone).
5. Scheduling gap allowed to differ by calendar month. Split weeks are spring and early summer; challenge weeks run later in 2024 and all of 2025. This tests whether the Tuesday–Thursday gap moves with the calendar.
6. Doubleheader games dropped.
7. Clustering by park-season.
8. The 12 days already seen dropped.
9. Split games whose call pattern contradicts the schedule dropped. This conditions on what happened after scheduling, so it is descriptive only.
10. **Placebo:** 2025 alone, with series starting by June 23 treated as fake split weeks. Should be near zero.

## Power (stage 1: standard errors and detectable effects, no estimates)

From `results/triple_a/prep/power.json`. Question 1: the standard deviation across 345 2025 series of the early-minus-late gap, scaled to the real design (505 split and 537 challenge series with both halves), checked against a fake-split fit on 2025 rescaled the same way; the larger is used. Question 2: the standard error from the full design. Smallest effect detectable 80% of the time at two-sided 5% = 2.8 × SE.

| Outcome | 2025 level | SE | Detectable effect | As share of level |
|---|---|---|---|---|
| Walks per plate appearance | 10.83% | 0.19 points | **0.54 points** | 5.0% |
| Strikeouts per plate appearance | 22.65% | 0.26 points | 0.73 points | 3.2% |
| Runs per 27 outs | 5.44 | 0.125 | 0.35 runs | 6.5% |
| Pitches per plate appearance | 3.91 | 0.012 | 0.032 pitches | 0.8% |
| Q2: change in a 1-SD framer's effect on walks | | 0.20 points | 0.57 points | |
| Q2: same, runs per 27 outs | | 0.128 | 0.36 runs | |

Question 1 is well powered for walk effects of the size the 12-day look suggested (it showed 1.2 points). Question 2's outcome tests can only detect large framing effects; the mechanism check on called pitches has far more data.

## Known limits

- Scheduling is by weekday, not random. The design removes a Tuesday–Thursday gap common to all periods; it cannot remove a gap that exists only in split weeks for other reasons. Robustness 5 and the placebo address the calendar.
- Players who see both systems each week may adapt; the estimate is for that mixed world.
- The call-pattern check is noisy (zone not exactly ABS, locations not at mid-plate); it sets 2023 park start dates later where it is unsure, which drops data but uses no outcomes.
- Framing is measured on final calls, with overturns hidden and with noise; the question 2 slope is attenuated toward zero.
- Small details that are unlikely to matter: doubleheader order uses game id, suspended games span two dates, and relocated games keep the scheduled home team.

## Change log

- 2026-12-22, first version: written from the draft in `a9e317e`. Treatment taken from the schedule, with the call pattern only as a check, because the call-pattern rule alone flagged umpire games in challenge weeks.
- 2026-12-22, after the first independent review (`/mnt/project-files/abs-framing-triple-a/review-plan-round1.md`) and stage 1: 2023 start dates from league dates (the check can only move them later); robot/umpire cut moved from the 99th percentile of challenge games to the 2024 split-game midpoint; periods by series start; runs per 27 outs instead of runs per game; intentional walks out of plate appearances; walks confirmatory and Holm on the secondaries; first stage descriptive only; two-way clustering and a catcher-choice check for question 2; question 2 power from the full design; robustness 5 (by month) added; placebo boundary on a Monday; pitch counts kept out of committed tables; corrected citations. After stage 1's called-pitch checks: early defined by weekday (Tuesday–Thursday) instead of games 1–3, which becomes robustness 2.
