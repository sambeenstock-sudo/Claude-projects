# nbabet — NBA betting model

Moneyline, spread, total and player-prop (points, rebounds, assists, PRA) probabilities for NBA games, compared with
SportsGameOdds prices.

## Web app (no commands needed)

1. Install [uv](https://docs.astral.sh/uv/) once. On Windows, in PowerShell:
   `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
2. Double-click **`nba/run_app.bat`** (Mac/Linux: `nba/run_app.sh`). The first start installs everything. Then the
   app opens at <http://localhost:8502>. It runs on 8502, so the NFL app on 8501 can run at the same time.
3. On **Setup & data**:
   - paste your SportsGameOdds key;
   - press **Set up**. This takes about 4 minutes and uses no API objects. It loads the history that ships in
     `nba/seed/` (box scores since 2015-16 and the Jan–Jun 2026 odds) and trains both models.
4. On game days, open **Today's picks**, pick the date and press **Update everything**. It fetches last night's results, refreshes
   box scores, grades your bets and pulls today's odds, using about 1 API object per game. Then:
   - tick the bets you take and press **Log**;
   - list injured players under **Who's out?**;
   - change markets, minimum EV and stake size under **Bet rules**.

| Page | What it shows |
|---|---|
| Today's picks | The Update button, ranked bets (best book per bet, calibrated chance, EV, stake), who's out, bet rules |
| All props | Every priced points / rebounds / assists / combo prop at every book, with filters |
| Model vs Vegas | Each game's model vs Vegas card (logos, win %, moneylines, spreads, totals, spread pick); **Fetch Vegas lines** for the date shown |
| My bets | Record, profit, ROI, closing-line value, cumulative profit chart; grade or remove bets |
| Model scorecard | This season's finished games graded: straight up, against the spread, over/under, log loss vs Vegas, lines moving toward the model; week by week |
| Power ratings | Every team's net rating (offense/defense per 100), pace, Elo, record, last 10; rating history chart |
| Season odds | 10,000 simulated seasons: projected wins, top-6 / play-in / playoff / #1 seed / Finals / title chances with fair odds; win-total tool with EV |
| Backtest | The walk-forward results by market, calibration chart, full report; re-run button |
| Setup & data | API key, objects left, first-time setup, retrain models, refresh box scores |

**On your phone:** while the app runs on your PC, open `http://<your-PC's-IP>:8502` on the same Wi-Fi. The terminal
window prints this as the "Network URL". If Windows Firewall asks, allow Python on private networks.

**Network:** the app needs `api.sportsgameodds.com` for odds and `github.com` for box scores. If a work network blocks
the odds site, run it at home. The page then says it couldn't reach the API.

If the app shows `KeyError: '__reduce_cython__'` or another import error, a package install was cut short:
close every app window, then in PowerShell run `nba\run_app.bat repair` (reinstalls the packages). The launcher keeps
its Python environment in `%LOCALAPPDATA%\nbabet\venv` because Windows' 260-character path limit breaks packages
when the project sits deep inside Downloads.

While the app is open it holds the database, so close it before running `nbabet` commands in a terminal.

## Command line setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/) (or pip + venv).

```bash
cd nba
uv sync                      # pip alternative: python -m venv .venv && .venv/bin/pip install -e . pytest ruff
cp .env.example .env         # then put your key in it
```

`.env`:

```
SPORTSGAMEODDS_API_KEY=your-key
```

`.env` and `data/` are gitignored; never commit the key.

## Commands

| Command | What it does | SGO objects |
|---|---|---|
| `nbabet sync-stats 2024-25 2025-26` | Box scores. Tries nba_api (stats.nba.com) first, falls back to ESPN box scores from the sportsdataverse releases on GitHub (`--source espn` to go straight there). ESPN rows include starters, DNPs, positions and tip times, plus team box scores. | 0 |
| `nbabet collect [--days 2]` | Snapshot of pre-tip odds for upcoming games (consensus + every book; append-only so line movement is kept). | 1 per game |
| `nbabet close [--days 3]` | Closing lines, settled results and box scores for finished games. | 1 per game |
| `nbabet backfill --start YYYY-MM-DD --end YYYY-MM-DD` | Same as `close` for a date range. Probes access first; asks before large pulls. | 1 per game |
| `nbabet reingest` | Rebuild closing lines, results and box scores from the raw API cache after a parser change. | 0 |
| `nbabet train-team` | Fit the team model (Elo + ratings + availability -> LightGBM/ridge margin and total). | 0 |
| `nbabet games` | Model vs market spread, total and win chance for upcoming games (after `collect`). | 0 |
| `nbabet train-props` | Fit the props model (minutes × per-minute rates, negative binomial) and its model+market calibration on graded prop lines. | 0 |
| `nbabet props [--out "A,B"] [--min-ev 0.02]` | Price every points / rebounds / assists / combo prop at every book for upcoming games. Players expected to sit go in `data/expected_out.csv` (`player,team`) or `--out`. | 0 |
| `nbabet backtest [--book draftkings] [--min-ev 0.02]` | Walk-forward backtest at a real book's opening prices; writes `reports/backtest.md` and CSVs, and the team-market calibrator used by `picks`. About 6 minutes. | 0 |
| `nbabet picks --date today [--markets ast,reb,ra] [--min-ev 0.04] [--log]` | Ranked bets for a date from the latest collected odds: best book per selection, calibrated chance, EV, ¼-Kelly stake (capped at 3%). Writes `reports/picks_<date>.csv`; `--log` appends to the bet log `data/bets.csv`. `--markets all` includes team markets and every prop. | 0 |
| `nbabet grade` | Grades the bet log after `close`: result at each bet's own line, profit, CLV against the consensus close; prints record, ROI, mean CLV and share of bets that beat the close. | 0 |
| `nbabet update [--day YYYY-MM-DD] [--max-objects 60]` | The web app's **Update everything**: the season schedule, results of finished games, this season's box scores (ESPN; SportsGameOdds results fill in until ESPN has a game), grading, then the odds for the chosen day (default today) and the model's pre-game numbers for the scorecard. | ~1 per game |
| `nbabet setup` | First run on a new machine: load `seed/*.parquet` and train both models. | 0 |
| `nbabet seed-export` | Rewrite `seed/` from the current database (trimmed to the markets the models use, ~18 MB). | 0 |
| `nbabet usage` | Objects used this month and left (free call). | 0 |
| `nbabet status` | Row counts. | 0 |

Every API command accepts `--dry-run` (prints the request and an object estimate, spends nothing) and `--max-objects`
(a hard cap for that run), and logs what it used to `data/usage_log.jsonl`.

## Daily workflow

```bash
uv run nbabet close --days 2            # morning: last night's results, closing lines, box scores
uv run nbabet sync-stats 2026-27        # refresh box scores (ESPN; free)
uv run nbabet grade                     # settle yesterday's bets: ROI and CLV
uv run nbabet collect --days 1          # today's odds (1 object per game)
echo "player,team" > data/expected_out.csv   # list anyone ruled out (optional; e.g. "Joel Embiid,PHI")
uv run nbabet picks --date today --log  # ranked bets, logged for grading
```

Re-fit the models every few weeks (`train-team`, `train-props`, then `backtest` to refresh the team calibrator).

Example crontab (three odds snapshots a day, closing lines each morning):

```cron
0 11,16,18 * * *  cd /path/to/repo/nba && uv run nbabet collect --days 1 >> data/cron.log 2>&1
30 9 * * *        cd /path/to/repo/nba && uv run nbabet close --days 2 >> data/cron.log 2>&1
```

With about 8 games a day, three `collect` runs use ~24 objects a day (~700 a month during the season), within the
free 2,500.

## How the model works

- **Team model**: an Elo rating with margin of victory, home court and back-to-backs; opponent-adjusted offensive
  and defensive ratings per 100 possessions (also re-built with 3-point shooting at the league rate, since hot and cold
  shooting is mostly luck), pace, rest, 3-in-4 nights and travel; **lineup strength** from player ratings (each
  player's game score and plus-minus per minute, carried across teams, weighted by expected minutes), so trades,
  signings and injuries count right away; the usual minutes and points of missing rotation players; and, for margins,
  win % so far and how far into the season it is. LightGBM and ridge regression (averaged) give the expected home
  margin and total; the errors are normal with SDs fit on held-out games. What's in and what was tried and dropped:
  `reports/team_model_experiments.md`.
- **Who's out**: ESPN's injury report (refreshed by Update everything) takes Out / Doubtful / suspended players off
  the expected lineups; add anyone else on Today's picks. Knowing tonight's lineups is worth more to the model than
  any other input.
- **Props**: expected minutes (LightGBM on recent and season minutes, role, rest, blowout risk, missing teammates)
  times per-minute rates (season / recent / career blended toward the position average, opponent's allowance to the
  position, pace, missing teammates' usage). Counts are negative binomial with a shared minutes draw, so
  points + rebounds + assists are simulated jointly and combos stay consistent.
- **What gets bet**: a per-market logistic calibration of logit(model) and logit(market) fit on graded lines; the
  model is a nudge on the market, not a replacement for it. EV and Kelly use the calibrated chance and the book's
  price (pushes refunded).
- **No leakage**: every feature uses games that tipped before the one being predicted (tests change later games and
  check earlier features don't move); odds snapshots are pre-tip only; the backtest refits month by month on earlier
  data and uses only availability known before the opening line.

## Backtest (Feb - Jun 2026, `reports/backtest.md`)

Bets at DraftKings opening prices, ¼ Kelly, EV >= 2%, closing-line value against the de-vigged consensus close:

| Markets | Bets | ROI | Beat the close | Value at the close |
|---|---|---|---|---|
| Assists | 680 | -1.0% | 69% | +1.9% |
| Rebounds | 682 | +10.3% | 72% | +1.9% |
| Rebounds + assists | 130 | -4.6% | 70% | +5.7% |
| Points, PRA, P+R, P+A | 2,407 | +0.2% | 59-65% | -0.8% to -3.7% |
| Moneyline / spread | 485 | -19% / -18% | 49% / 51% | -4.7% / -4.4% |
| Totals | 43 | -17% | 74% | +3.3% (too few bets to read) |
| All | 4,427 | -2.0% | 64% | -1.4% |

(Re-run after the October 2026 team-model upgrade. The backtest bets at opening prices with the previous game's lineups,
so it can't show what the live injury feed adds.)

"Value at the close" is the EV of our price at the closing fair chance, which is the most reliable signal over a
few months. Only assists, rebounds and reb+ast clear the vig, and their value grows with the model's EV, so `picks`
bets those three at EV >= 4% by default. That choice was made on this same window: watch the CLV from `grade`
before trusting it with money. Team markets showed no edge.

## Limitations

- **API tier**: the free SportsGameOdds plan allows 2,500 objects a month and 10 requests a minute. That covers three
  odds snapshots a day in season, but not line-movement tracking through the day; some bookmaker odds are withheld on
  historical events.
- **Short, single-season test**: SGO's open/close prices are trustworthy only from about 2026-01-16 (before that the
  "close" is the final in-game line), so every market result is from Jan - Jun 2026: ~700 games and ~50k props.
- **Availability**: the model learns from who actually played. Live picks know ESPN's injury report (Out / Doubtful /
  suspended) and what you add on Today's picks; the backtest used "who played / sat the previous game". ESPN's report
  couldn't be checked from where this was built (the host is blocked there) and has no history to backtest; if it
  can't be reached the manual list is all there is. Late scratches and minutes limits are where the market knows more
  than the model.
- **Data sources**: stats.nba.com / cdn.nba.com are blocked on some networks (including where this was built), so box
  scores come from ESPN via the sportsdataverse GitHub releases; nba_api is tried first when reachable.
- **Season openers** lean on last season's minutes and roles; trades and rotation changes take a few games to show.
- **The key**: a SportsGameOdds key also appears in the history of the NFL app in this repo (`nfl_elo/data/sgo.py`).
  Rotate it in your SportsGameOdds account and keep the new one only in `.env`.
- This is a research tool. Positive backtest CLV over five months is weak evidence; bet small, track `grade`.
