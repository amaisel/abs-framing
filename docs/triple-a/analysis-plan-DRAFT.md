# DRAFT, UNFINISHED: robot vs umpire in Triple-A

*Stopped 2026-12-22 mid-planning. Not a pre-registration yet: thresholds, model and power are not set.*

## Questions
1. What does a full robot zone change (walks, strikeouts, runs, pitches per plate appearance), compared with an umpire plus challenges?
2. Does a catcher's framing skill help his pitchers on umpire days and stop helping on robot days?

## Design
- Until June 24 2024, a robot called the first three games of each series and an umpire (with challenges) called the last three. From June 25 2024 every game used challenges.
- Order in the series is not random (rotations, weekends, rest). Compare early minus late games in the split period with the same gap in the challenge-only period (July-September 2024, and 2025), which acts as the placebo.
- Measure framing only on umpire days, leaving out the game being scored. Cluster by catcher and by series.

## Results seen before this plan was finished
- Pooled over 12 days (June 6-11 2023, May 14-19 2024): walk rate 11.6% on robot days vs 10.4% on umpire days; strikeout rate 22.1% vs 22.7%. No uncertainty was computed. Disclose this in the final plan.
- Nothing else about outcomes was looked at. No power calculation was run.

## Coverage (called-pitch agreement with the zone only)
- Games downloaded: 2,224 (2023), 2,232 (2024), 1,002 (2025, through about June 15). No failed days.
- A crude rule (over 92% of close calls match the zone) marks Tue-Thu games as robot and Fri-Sun as umpire in most cases. In 2023, 331 of 391 series had both kinds; in 2024 before June 25, 179 of 195.
- The rule misfires: it also flags 44 of the later, challenge-only games (18 in 2024, 26 in 2025), and 341 games sit in an ambiguous band (88-95%). Combine it with day in series.
- Not checked: strike-zone definition changes and challenge allotments by season and league.

## Next steps
1. Finish the 2025 download. 2. Settle the game classifier. 3. Compute power using 2025 only, printing standard errors and not estimates. 4. Fix outcomes and models, mark this plan final, then run.
