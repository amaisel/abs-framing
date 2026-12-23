# Did challenges kill catcher framing?

**Not in one season, as far as the data can show. And teams probably didn't challenge enough, though how much that cost them is uncertain.**

In 2026 MLB let batters, pitchers and catchers challenge ball and strike calls, with a camera system (ABS) making the final ruling. Umpires still make the first call on every pitch. That puts pressure on *framing*, the way a catcher receives a borderline pitch so the umpire calls it a strike. From 2021 to 2025, by my estimate, it was worth 12 to 14 runs a season to the average top-seven framer.

Early reports said the best framers had lost about 20% of their value. But last year's leaders almost always slip the next year, with or without a rule change. This study asks how much further they slipped than usual, using 2.2 million called pitches from 2021 to 2026.

## 1. The best framers lost some value, but it could be chance

The seven best framers of 2025 slipped further than usual in 2026. After allowing for the usual slip, they lost about **2.8 runs a season** relative to the average regular catcher, or 0.3 wins. (That average covers the 48 catchers who qualified in both seasons, these seven included. Against the other 41 alone, the loss is 3.3 runs.) The 95% range runs **from a loss of 7.9 runs to a gain of 2.5**, so no loss at all is still plausible.

![2025's best framers: actual 2025 rate, the rate expected in 2026 without challenges, and what happened](../results/fig_elite.png)

*Most of the drop in the last bar isn't about elite framers. Overturned calls lowered every catcher's framing, by about 7 runs a season for someone who catches as much as these seven.*

Three reasons for caution:

- **The estimate is fragile.** It shrinks from 2.8 runs for the top 10% of framers to 0.7 for the top 30%, and refitting the model behind it moves it between 1.9 and 3.6. Also, the part that comes from umpires' first calls (2.2 runs) is no bigger than the 2.6-run dip in 2024, before challenges existed.
- **Something else changed.** In 2025 MLB began [grading umpires more strictly](https://www.cbssports.com/mlb/news/mlb-changed-its-evaluation-of-umpires-leading-to-fewer-called-strikes-on-edges-of-zone-per-report) on pitches at the edge of the zone, which could also shrink framing. This study can't separate the two.
- **Other measures disagree.** Season totals point to a decline: the top seven of 2026 averaged 8 runs on first calls, against 12 to 14 in each of the five seasons before. But rates per pitch had already bunched together in 2025, a year before challenges, and the shrinking of totals is itself within the range of chance.

**For a front office:** don't write framing off yet. Look again after 2027.

## 2. Teams probably challenged too little, especially early in games

I replayed every 2026 game with a rule that challenges whenever the likely gain beats the value of saving the challenge for later. The rule beat what teams actually did by about **191 runs across the league, or 6 per team** (0.6 wins). More than half of that came from the fielding side, which held its challenges too long in the first five innings.

The size depends on how well players can really see the pitch, which has to be estimated. Other reasonable settings give anywhere **from about 15 runs per team down to nothing**, and at the haziest view I tested, teams did better than the rule. The batting side's share is the shakier one: it nearly disappears if hitters simply don't think to challenge every pitch.

![Runs each team left on the table, with ranges](../results/fig_runs_left.png)

*The ranges overlap, so this isn't a ranking of teams.*

This isn't the model I planned. I redesigned it after loading the 2026 data, and revising it after the first results moved the gap from 142 runs to 193 (now 191).

**For a front office:** this is a good reason to study your own club's challenge decisions. It isn't 6 runs to bank.

## How it was done

- **Framing:** a model estimates how often each pitch would be called a strike from its location, the count and the batter's and pitcher's hands. Framing is the difference between that and what the umpire called, in runs. My numbers correlate 0.95 to 0.98 with Baseball Savant's published ones in every season, but run about 2% to 16% larger.
- **Usual slip:** measured on the four pairs of seasons before challenges. There is no untreated group of catchers, so this compares one season with history. It is not proof of cause.
- **Challenges:** 10,556 from Baseball Savant's game feed (its leaderboard lists two more). My rebuilt strike zone agrees with every ruling that could be matched to a pitch.
- **Plan first:** the [analysis plan](analysis-plan.md) was written before any 2026 pitch data was loaded, after reading early-season news coverage. Its headline measure turned out to include losses shared by every catcher, so I lead with a different one and [report both](mlb-details.md#1-framing).

[Methods, checks and full results](mlb-details.md) · Data © MLB Advanced Media; derived tables only.
