# 🏈 NFL Elo Predictions

A Streamlit app that predicts NFL games with an Elo model and compares its probabilities to the
Vegas lines.

The model accounts for:

- **Preseason prior**: last season's final rating is regressed toward the league average and
  blended with last season's (regressed) record.
- **This season's results**: an in-season Elo "form" rating updates after every game, using a
  margin-of-victory multiplier. The rating actually used is `w·prior + (1−w)·form`, where
  `w = prior_games / (prior_games + games played)`. Early predictions lean on last season; later
  ones lean on this season.
- **Home-field advantage**: re-estimated after every game as a running average of what home teams actually
  gained beyond the rating gap (half-life ~400 games), so it follows the era: about 2 points before 2019, about
  1-1.5 since 2020. Zero at neutral and international sites. (A travel-distance penalty is still available under
  Model settings but defaults to 0: it added nothing on 2008-19 once home field was estimated this way.)
- **Bye weeks and rest**: a bonus coming off a bye, a penalty on a short week, and a capped
  per-day rest edge.
- **Quarterbacks**: each QB is valued from his EPA per game. A backup or new starter shifts the
  line by the value gap to the team's usual QB. A starting QB on the injury report is charged
  his value over a replacement-level backup.
- **Other missing key players**: players with at least 60% of recent snaps who are listed
  Out/Doubtful/Questionable cost Elo by position, snap share and status. Penalties are capped per
  unit. Their overall size was fitted by replaying every official injury report since 2016, and
  those historical penalties are part of the backtest.
- **Play-by-play efficiency**: opponent-adjusted passing EPA per play (garbage time removed,
  weighted toward recent games) adds to the rating gap, because it predicts better than wins alone.
- **Key numbers**: spread cover and push chances use the real distribution of NFL margins, where
  3 and 7 come up far more often than a bell curve says.
- **Vegas comparison**: vig-free implied probabilities from moneylines (or from the spread),
  plus edge, expected value per $100 and Kelly stake.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The first run downloads every game since 1999 plus QB game logs from nflverse (about 30 s). The
data is cached in `data/cache/`.

## Keeping it up to date

There's nothing to load by hand. Scores come from nflverse, which usually posts results a few hours
after games finish. The app re-checks every 1–3 hours, rebuilds the ratings whenever new results
arrive, and opens on the current week. The **Sportsbook odds** page shows **Results through …** so you can see how
current it is. To pull the latest scores, lines and injuries right now, click **Refresh all data now** there.

**Pre-game numbers lock at kickoff.** Every time you open a week, the model's prediction and the
Vegas line for games that haven't started are saved to `data/snapshots.json`, and each save
overwrites the previous one. From kickoff on, the app shows the last pre-kickoff save and never
recalculates it, so live odds and later model updates can't change it. If you never opened the
app before a game, it shows the model's pre-game number (the model never uses in-game scores)
with nflverse's closing line.

## Pages

The app opens on **Best bets**. Pages are grouped in the sidebar:

| Group | Page | What it shows |
|---|---|---|
| | **Best bets** | Every priced bet this week in five tabs: **ML / Spread** (by EV, no 7+ point underdogs), **Over / Under** (by EV, no unders on low totals), **Top TD bets** (most likely first), **Player yardage** and **Other props** (by EV); the three player tabs show starting-caliber players only (QB1, RB1 and a committee RB2, WR1-3, TE1, or 8+ projected touches, after injured players' touches are reassigned). Cards or a table, one-click "add to parlay" / "track bet", and an alert for new +EV bets since the last odds refresh |
| Games | **This week** | Game cards (logos, team colors) with badges for rest, travel, weather, QB/injury news, line movement and a model-confidence grade; compact one-line view or full odds boards, plus the "why" breakdown |
| | **Model vs Vegas** | Dumbbell chart, then cards or a table: edge, EV, Kelly, line move (open → now), best moneyline at any book |
| | **Over / under** | Game and team totals vs Vegas, weather, calibrated leans |
| | **Alt lines & halves** | Model and market-implied fair prices for every alternate spread/total; 1st-half and 1st-quarter lines |
| | **Season odds** | 10,000 simulated seasons: projected wins, playoff / division / #1 seed / conference / Super Bowl odds, playoff picture (odds if win / lose this week, biggest games), win-total calculator |
| Players | **TD scorers**, **Top TD bets** | Anytime / first / 2+ TD model vs book prices, with a last-6-games touches sparkline |
| | **Stat props** | Yards, receptions, rush/pass attempts, completions, passing TDs, INTs, rush+rec yards, longest reception/rush |
| | **Fantasy (PPR)** | Projections vs ESPN with matchup grades, start/sit comparisons and rest-of-season rankings |
| Betting | **SGP builder**, **Teasers**, **Bet tracker**, **Sportsbook odds** | Same-game parlays; teasers priced with key numbers; fake-money tracker with tabs, bankroll, Kelly stake suggestions and ROI / CLV by bet type, model edge, book and week; odds refresh, scheduled-refresh log, API budget, arbitrage & middles finder |
| Model & research | **Model scorecard** | This season's record: straight up, ATS, O/U, log loss vs Vegas, how often lines moved toward the model, TD and stat-prop grading |
| | **Power ratings**, **Team stats** | Elo ratings and history; EPA/play, success rate, pace, 3rd down, red zone, ATS and O/U records |
| | **Injuries** | Impact summary (Elo cost and who picks up the slack), full list and manual overrides |
| | **Backtest**, **How the models work** | Historical accuracy; every model explained on one page |

**Layout conventions:** every page has the same header (title, one-line summary, a **Settings** popover for that
page's options and a **How it works** popover), a row of summary cards, then the main content. The sidebar holds only
the season/week picker, **Model settings** and the parlay slip. Tables show their key columns; switch on **All
columns** for the rest, and click a row for the player breakdown. Missing values show as "—".

**Colors:** blue = model, orange = Vegas; green = good for you (positive edge/EV, wins), red = bad, amber = caution
(questionable, short week, wind). The theme (light and dark) is in `.streamlit/config.toml`.

Every Elo constant can be changed live under **Model settings** in the sidebar. The backtest re-runs with your
settings, so you can check whether a change actually helps.

## 🔢 Over / under (game totals and team totals)

The Elo model only predicts the *gap* between teams, so totals use a second model that rates each **offense and
defense in points**:

> team points = league average + own offense + opponent defense ± home/2 + QB change + (dome + wind)/2

Ratings update after every game (faster in a team's first 4 games), are regressed 40% toward average each offseason,
and adjust for the starting QB.

**Weather** (outdoor games, live Open-Meteo kickoff forecast, free, no key):

| Condition | Effect |
|---|---|
| Wind | −0.25 total pts per mph above 5 mph; passing −1.5% / receiving −1.2% efficiency per mph above 10 |
| Rain (measured on 129 rainy games, 2016–25) | −4.8 ± 1.1 total pts vs the model (−3.7 vs the closing line, so markets under-adjust); passing −16%, receiving −15%, rushing ≈ 0 |
| Snow (26 games, noisy) | −2.5 total pts; passing −7%, receiving −8% |

Each effect is applied × the forecast chance at kickoff. Past games' ratings are corrected for recorded rain and snow
(from play-by-play weather text), but projections only ever use forecasts, so backtests don't see weather that wasn't
known before kickoff. Cold was tested and adds nothing once wind is known.

- **Over / Under page:** model total vs Vegas total, a calibrated lean, edge vs the no-vig over/under price, EV, and
  the model's historical record at that size of disagreement. Also covers team totals (vs the Vegas implied team total,
  plus prices you fetch from The Odds API or type in) and a per-game breakdown.
- **Over/under explained:** every factor, the out-of-sample backtest, and what each factor is worth.
- **Power Ratings** now shows each team's offense and defense in points.
- The **TD model** uses these projected points for games with no Vegas line yet. This tested better than its old
  fallback.

**Backtest 2020–2025** (tuned on 2008–2019): RMSE 13.21 pts vs 13.08 for the Vegas closing total. Betting the lean
at real closing prices went 53.3% when the model disagreed by 3+ pts (333 bets, +2.5% ROI) and 56.8% at 4+ pts
(155 bets, +9.1% ROI). Those samples are too small to be conclusive. P(over) is calibrated, so a 3-point
disagreement is worth about 54%, not the ~59% a naive model would claim.

## 📥 Sportsbook odds (SportsGameOdds, with The Odds API as backup)

One button refreshes every price the app uses: **🔄 Refresh all odds** on the Sportsbook odds page (the same button
is on TD Scorers, Yardage props and Over / Under).

- **Source:** [SportsGameOdds](https://sportsgameodds.com). Game lines, team totals, anytime / first / 2+ TD and
  rushing / receiving / passing yards for every game in one call, from FanDuel, DraftKings, BetMGM, Caesars, ESPN BET,
  Bovada and others. The key is built in (`DEFAULT_API_KEY` in `nfl_elo/data/sgo.py`; `SGO_API_KEY` overrides it).
- **Cost:** billed per game returned, whatever the markets: a 16-game week costs 16 of the free plan's 2,500 games a
  month, so about 150 full refreshes a month. Games that have kicked off are never fetched.
- **Free-plan limit:** many props come without per-book prices, only SportsGameOdds' consensus price (shown with
  book "Consensus"). Checked against games that have both: the consensus sits within 0.35 percentage points of the
  median book price on average.
- **Backup:** The Odds API (500 credits/month, per market per game) is still available in an expander on the
  Sportsbook odds page. Some networks block it as a gambling site.

The betting pages (Sportsbook odds, TD pages, SGP builder, Yardage props) open on the **next week to bet** once 75% of
the current week's games have kicked off, and a week you pick in the sidebar carries over to every page. Player names
from the books are matched to the model by normalized name, with a fallback to a surname that's unique in that game
(so "Tank Dell" = Nathaniel Dell, "Ken Walker III" = Kenneth Walker III).

Game-line priority: an Odds API fetch from the last 24 hours (median across US books) > ESPN > an older Odds API fetch
> nflverse. Every page's line source label says which one it used.

## 📊 Fantasy points (PPR)

Weekly PPR projections for every QB, RB, WR and TE, built from the app's own models and compared with ESPN's weekly
projections (ESPN's projected stat line, scored with the same PPR formula).

- **Scoring:** 0.04/passing yd, 4/passing TD, −2/INT, 0.1/rushing or receiving yd, 6/rushing or receiving TD,
  1/reception, −2/fumble lost, 2/two-point conversion.
- **Pieces:** yards, receptions and interceptions from the stat-prop model; rushing + receiving TDs from the TD model;
  passing TDs = the TD model's team passing TDs × the QB's share of attempts; fumbles lost per touch by position.
  Questionable players are scaled by their chance to play.
- **Floor / ceiling:** 10th / 90th percentile of actual ÷ projected points in past games of the same size.
- **Backtest** (models fit 2017–2023, tested 2024–2026): average projection within 0.1–0.6 pts of the actual average for
  every position; average miss QB 6.4, RB 5.6, WR 5.6, TE 4.7 pts; ~10% of games land below the floor and ~10% above
  the ceiling, as intended. The scoring formula matches nflverse's official PPR totals to 0.002 pts.
- ESPN's projections come from its public fantasy API (`lm-api-reads.fantasy.espn.com`). If it can't be reached, the page
  shows the model projections on their own.

## 🎟️ Parlays (cross-game and same-game)

Press **➕ Add to parlay** on any game card (This Week, Model vs Vegas) or in the player breakdown on TD Scorers and
Yardage props. The slip follows you in the sidebar with the Vegas price (legs multiplied) and the model's fair price;
place it from the **Bet tracker**, where you can also type your book's own parlay/SGP price.

- **Different games** are independent, so their probabilities multiply.
- **Same game (SGP)** legs are priced with their correlation: simulated final scores for moneylines, spreads, totals and
  team totals (so "win and cover" is priced exactly), the TD game simulation for TD legs, and yardage links measured on
  2017–2025 games (e.g. a QB over his passing median goes with the game over ×1.24 and with a teammate's receiving
  over ×1.17; an RB's rushing over goes with his team winning ×1.16). Impossible combos (both teams to win, over and
  under) are flagged.

## 📒 Bet tracker

A fake-money tracker with an unlimited balance. Pick a game and a bet type (moneyline, spread, total, team total,
anytime / first / 2+ TD, rushing / receiving / passing yards, or other), enter an amount in $, and place it as a single
bet or add it to a parlay slip. Same-game parlays can be logged straight from the SGP builder.

Every bet is paid **two ways** so you can compare them:

- **Vegas payout**: stake × decimal Vegas odds (the multiplier, e.g. −110 → 1.91×).
- **Model payout**: stake × 1 ÷ model probability (the model's fair price).

Wins pay stake × multiplier, pushes and voids return the stake, and losses pay 0. For parlays, pushed or void legs drop
out and the multiplier is recomputed. **Total bet**, **total won (Vegas)** and **total won (model)** sit in big cards at
the top. You can filter and sort by result (won / lost / push / pending), bet type, team bet on, season, week or text,
and see breakdowns by bet type and by team plus a cumulative net chart for both payouts.

The form pre-fills the model's probability and the current price. After kickoff the **closing line** fills in automatically: nflverse closing lines and
prices for game markets, and the last pre-kickoff sportsbook fetch for TD props. Results grade themselves from final
scores and play-by-play (TD props where the player didn't play are marked void).

**Closing-line value (CLV)** = no-vig closing probability × your decimal odds − 1: the expected return of your bet if the
closing line is right. When the line moved (you took −3, it closed −4.5), the points are converted to probability too.
Consistently positive CLV shows your edges are real within a few dozen bets. Win/loss records take hundreds. The page
plots actual profit against CLV-expected profit, so you can see luck vs. skill, and breaks everything down by market.
Bets are stored locally in `data/bets.json`, and you can export them to CSV.

## 📏 Stat props

> expected yards = team volume (carries / targets / attempts) × player share × efficiency

- **Team volume:** team tendency + what the opponent faces + game script.
- **Share:** recent usage, shrunk to the position average. Injured players' shares go to teammates (only the handed-out
  part is capped at the team's remaining room; players' own shares are never scaled down).
- **Efficiency:** yards per carry / target / attempt, shrunk hard toward the position average and adjusted for the
  opponent's yards allowed.
- **Wind:** lowers passing and receiving (about −14% and −11% at 20 mph).

**Receptions** = team targets × target share × catch rate (shrunk to the position, adjusted for the opponent); **interceptions** = team pass attempts × the QB's INT rate (shrunk very hard) × the opponent's INT rate, with a negative-binomial count distribution. Holdout 2024–26: receptions average 3.05 predicted vs 3.07 actual and lines at every percentile go over at the predicted rate; P(1+ INT) 45.2% vs 44.4% actual, P(2+) 16.4% vs 15.8%.

P(over) comes from the real distribution of actual ÷ projected yards in past games, so zero-catch games and blowouts
happen at their true rates. **Holdout 2024–26:** lines at the model's 20/35/50/65/80th percentiles went over
82/67/52/36/19% (rushing), 77/66/51/35/20% (receiving) and 83/67/52/35/18% (passing). Book lines come from The Odds API
(player_rush_yds / player_reception_yds / player_pass_yds) or manual entry, with exact two-way de-vig. The tracker grades
yardage bets from box scores.

**Newer props** use the same frame: rush attempts and pass attempts (volume × share), completions (attempts ×
completion %), passing TDs (attempts × TD rate, negative binomial), rush + rec yards (sum, with its own measured
spread), and longest reception / rush (the best of N gains drawn from the position's real gain distribution, stretched
by the player's yards per touch, N = expected catches or carries). Holdout 2024–26:

| Prop | Avg actual | Avg projected | At or above the median (want ~50%) | Below 10th / above 90th pct (want 10% / 10%) |
|---|---|---|---|---|
| Rush attempts | 11.66 | 11.65 | 50.7% | 8.5% / 9.0% |
| Pass attempts | 30.28 | 30.41 | 49.6% | 7.1% / 6.8% |
| Completions | 19.52 | 19.73 | 50.3% | 6.8% / 6.9% |
| Passing TDs | 1.44 | 1.40 | (counts: 0/1/2 lumps) | — / 5.4% |
| Rush + rec yards | 50.3 | 50.0 | 51.0% | 7.2% / 8.9% |
| Longest reception | 16.3 | 16.7 | 50.4% | 2.9% / 10.0% |
| Longest rush | 13.0 | 13.0 | 49.0% | 6.9% / 9.9% |

## Prop edges shrunk toward the book

A model that disagrees with the book by 20–30 points on a prop is almost always missing news the market has. TD and
stat-prop edges and EV therefore use `w × model + (1 − w) × book` (the raw model % is still shown). `w` starts at
50% and is re-fit on the app's own graded pre-kickoff prices whenever the Model scorecard grades them (shrunk
toward 50% until a few hundred bets are graded).

## Teasers

6 / 6.5 / 7-point teasers on spreads and totals, each leg priced at its teased number with the key-number margin
model (model-centered and market-centered), with break-even per leg at your book's prices and Wong legs (favorites
−7.5 to −8.5, dogs +1.5 to +2.5) marked. Teasers go into the Bet tracker and are graded leg by leg; a pushed leg
drops to the price for one fewer team.

## Scheduled odds refresh

`python -m nfl_elo.scheduled` refreshes every market for the betting week and saves the model's pre-kickoff
numbers; `--pregame 100` does only games kicking off in the next 100 minutes (closing lines); `--dry-run` spends
nothing. On Windows, `powershell -ExecutionPolicy Bypass -File scripts\install_windows_tasks.ps1` schedules the
suggested runs (Tuesday and Friday full refreshes, pre-game refreshes before Thursday, Sunday and Monday games:
about 50 of the 2,500 monthly SportsGameOdds games a week). Runs are listed on the Sportsbook odds page.

## 1st half / 1st quarter and alternate lines

Quarter scores from play-by-play since 2016, fitted against the closing full-game line: 1H margin = 0.52 + 0.54 ×
full-game margin, 1H total = −0.64 + 0.52 × total; 1Q 0.21 / 0.20. Outcomes use the empirical residuals, so 0-0 first
quarters and 3/7-point halves come up at their real rates. Holdout 2024–26 (617 games): 1H margin MAE 7.6, 1H total
7.0; results over the model's median 47–51%, outside its 10–90% range 16–20%. Book 1H/1Q lines come from the same
SportsGameOdds refresh. Alternate spreads use the key-number margin model; the "market" price centers the same
distribution on the main Vegas line with the vig removed.

## Season odds

The rest of the regular season is simulated 10,000 times (about half a second): Elo game probabilities, a random
per-season strength offset per team (σ 35 Elo, adjustable) and in-season rating updates after every simulated game.
Four division winners and three wild cards per conference; the 1 seed has a bye and the better seed hosts.
The **Playoff picture** view conditions the same simulations on this week's results: each team's playoff and division
odds if it wins vs loses, and which games swing the whole league's playoff odds the most.

## 🎯 TD scorers (anytime touchdown props)

A separate model estimates each RB, WR, TE, QB and defense/special teams unit's chance to score a TD, and compares it
with sportsbook prices after removing the vig.

- **TD Scorers:** every player this week, with model %, fair odds, book fair %, best price, edge and EV. Includes a D/ST
  table, a "Why?" breakdown for any player, and an odds panel (fetch from The Odds API or type prices in).
- **Top TD Bets:** most likely scorers, best value against the books, and positive-EV longshots.
- **TD model explained:** every factor with its live fitted weight, an out-of-sample backtest with a calibration
  chart, and a factor-importance study.

**How it works.** A player's expected TDs = his team's expected rushing/receiving TDs × his share of the team's
opportunities (carry share, target share, red-zone/goal-line/end-zone usage and TD history, weighted toward recent
games), plus returns and a position baseline. This is adjusted for the injury report (26% of a newly injured player's expected
TDs goes to teammates at his position, fitted on 2017–2026 absences). Team TDs come from the Vegas implied team total, or from team form and opponent
defense when there's no line. All weights are fit by maximum likelihood on 2017–present play-by-play.

**First TD scorer and 2+ TDs** use the same expected-TD numbers (switch markets at the top of the TD pages).
2+ TDs = Poisson P(≥2) with a fitted correction for multi-TD games. First TD = the player's share of the game's total
expected TDs (both offenses and both D/STs) × P(any TD), which also gives the "no TD scorer" price. Book first-TD lists
are de-vigged by normalizing each book's whole list. Holdout check: first TD predicted 4.33% vs actual 4.42% per player;
2+ TDs 3.11% vs 3.28%.

**SGP builder** prices same-game parlays of TD scorers (anytime / 2+ / first TD) with the game total and winner.
Legs in a game are linked: teammates compete for TDs (two RBs on one team hit together ~30% less often than
independence says) and shootouts lift everyone. The price comes from a game simulation (shared pace factor, limited
scoring chances per team, TDs split by share), with per-pair corrections and player × over/under/winner lifts measured
on 2017–2023. On 2024–2026 games, treating teammates as independent overpriced same-team triples by 34%. The model was
within 5%. Enter your book's SGP price to see EV, and log the bet straight to the tracker.

**Backtest** (fit on 2017–2023, tested on 2024–2026): log loss 0.435, vs 0.488 for "everyone scores at the average rate"
and 0.572 for "recent TDs per game". It's well calibrated from 5% to 65%.

**Sportsbook odds.** Prices come from SportsGameOdds (see **📥 Sportsbook odds** above), with The Odds API as a backup.
You can also type prices in by hand, which is the only way to enter D/ST odds.

The first time you open a TD page, it downloads play-by-play for 2016 onward (~20 MB per season, one download per
season shared with the Elo efficiency ratings) and fits the model, which takes under a minute on a fast connection.
The fitted TD and yardage models are saved in `data/cache/`, so later app starts load them in about a second; they
refit automatically when new results arrive or the code changes.

```bash
python -m nfl_elo.td.backtest --train 2017-2023 --test 2024-2026   # TD model backtest from the command line
```

## 🎓 College football (FBS)

Switch **NFL / College** at the top of the sidebar. College covers FBS-vs-FBS games only, with data from
[CollegeFootballData](https://collegefootballdata.com) (key in `nfl_elo/cfb/data.py`, `CFBD_API_KEY` overrides). Pages:
**Best picks** (straight up, spreads, over/under, moneyline value), **This week** (game cards with the odds board and
parlay legs), **Power ratings** (plus conference strength), **Backtest** and **How the model works**. College bets go
in the same bet tracker and parlay slip as NFL bets, and grade automatically.

- **Elo**: last season's rating pulled 25% toward average, plus the 247 talent composite and returning production;
  a bigger K for each team's first games; margin of victory capped at 32; home field re-estimated from results
  (about 2.4 points now); opponent-adjusted PPA efficiency added to the rating gap. 23.5 Elo ≈ 1 point.
- **Spreads**: margin distribution fit on college games (σ ≈ 16.6). The pick is the side the model's margin favors;
  the cover % leans 90% on the line, because the line was the better guide on the tuning seasons.
- **Totals**: offense / defense ratings in points with a pace factor, learned game by game.
- **Lines**: median across the books CFBD reports. Broken moneylines (wrong favorite, absurd prices, or more than 15
  points of probability away from the spread) are replaced by the spread.
- **API budget**: the free plan has 1,000 calls a month. Past seasons are downloaded once; the current season
  refreshes every 6 hours (3 calls) or from the refresh button on Best picks. Calls left are shown on the pages.

Tuned on 2014–2021, checked on 2022–2025:

| 2022–2025 holdout | Model | Vegas close |
|---|---|---|
| Straight-up accuracy | 70.8% | 73.0% |
| Log loss (games with a line) | 0.551 | 0.520 |
| ATS vs closing spread | 48.8% | — |
| Over/under vs closing total | 50.4% | — |
| Totals RMSE | 16.15 | 15.74 |

The college model is good for straight-up picks and fair prices on every game, including ones nobody else models.
Its spread and total picks have not beaten the closing line at any size of disagreement, so moneyline EV uses only
25% model weight by default (adjustable under Settings on Best picks).

## Data sources

| Data | Source | Fallback |
|---|---|---|
| Schedules, scores, rest days, starting QBs, historical closing lines | nflverse (`nflreadpy`) | — |
| QB EPA per game, snap counts | nflverse | — |
| Current Vegas lines | ESPN public API (scoreboard + per-game odds, median across books) | lines published in nflverse schedules |
| Injury reports | ESPN public API | official NFL injury report via nflverse |
| College games, lines, talent, returning production, PPA | CollegeFootballData API | stale cached copy |

ESPN's endpoints are unofficial. If they fail, the app says so and switches to the fallback
automatically.

## Command line

```bash
pytest                                              # unit tests + every page (page tests need the local data cache)
pytest -m pages                                     # just the page-render tests
python -m nfl_elo.scheduled --dry-run               # scheduled odds refresh (see above)
python -m nfl_elo.model.backtest --seasons 2015-2025   # season-by-season backtest vs Vegas
python -m nfl_elo.yards.backtest                        # every stat prop, holdout calibration
python -m nfl_elo.halves                                # 1st half / 1st quarter holdout
```

## Backtest (default settings)

The defaults were tuned for log loss on 2008–2019 and then checked on 2020–2025, which the tuning
never saw:

| 2020–2025 | Model | Vegas close |
|---|---|---|
| Log loss | 0.6217 | 0.607 |
| Brier | 0.217 | 0.210 |
| Straight-up accuracy | 65.3% | 66.7% |

Log loss went from 0.6285 (Elo only) to 0.6280 with efficiency, 0.6265 with fitted injury history, 0.6234 with the
rolling home-field advantage (2008–19 unchanged at 0.6192, so it isn't overfitting the recent seasons), and 0.6217
with travel at 0 and QB value 16 Elo per EPA/game (both chosen on 2008–19, where they tie or help). Weather was
tested as a pull toward 50/50 on the win probability and made the holdout worse, so it's used only for totals and props.
Spread cover/push with key numbers: 3-way log loss 0.7739 → 0.7696 vs a plain bell curve.

Closing lines are very efficient, so a pure Elo model shouldn't be expected to beat them. Treat
large edges as a prompt to investigate (injury news, a QB change, early-season noise), not as
automatic bets.

## Layout

```
app.py                  Streamlit entrypoint (st.navigation, global CSS, sidebar slots)
.streamlit/config.toml  theme (light + dark)
views/                  one file per page; views/explain/ holds the explainer sections
nfl_elo/config.py       ModelConfig: every tunable constant
nfl_elo/odds.py         odds / probability / EV math
nfl_elo/ui/             data.py (cached loaders, week tables), design.py (page_header, metric_cards, chips, table,
                        badges, odds_editor), sidebar.py (week picker, settings, parlay slip); re-exported as ui.*
nfl_elo/blend.py        prop probabilities shrunk toward the book, weight re-fit on graded bets
nfl_elo/teasers.py      teaser legs and pricing
nfl_elo/scheduled.py    scheduled odds refresh CLI (+ scripts/ for Windows Task Scheduler)
nfl_elo/best_bets.py    every priced bet of the week + new-bet alerts
nfl_elo/arbs.py         arbitrage and middles across books
nfl_elo/halves.py       1st-half / 1st-quarter model
nfl_elo/futures.py      season simulation
nfl_elo/scorecard.py    this season's grading
nfl_elo/team_stats.py   season team stats from play-by-play
nfl_elo/data/           nflverse, ESPN, SportsGameOdds and Odds API clients, disk cache
nfl_elo/cfb/            college football: data (CFBD client), elo, totals, service (week table, picks, backtest), ui
views/cfb/              college pages
nfl_elo/model/          elo engine, adjustments, injuries (+ history), efficiency, margins, predict, backtest
tests/                  pytest suite
```
