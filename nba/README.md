# nbabet — NBA betting model

Moneyline, spread, total and player-prop (points, rebounds, assists, PRA) probabilities for NBA games, compared with
SportsGameOdds prices.

## Setup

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
| `nbabet usage` | Objects used this month and left (free call). | 0 |
| `nbabet status` | Row counts. | 0 |

Every API command accepts `--dry-run` (prints the request and an object estimate, spends nothing) and `--max-objects`
(a hard cap for that run), and logs what it used to `data/usage_log.jsonl`.

Example crontab for odds snapshots (three a day, then closing lines each morning):

```cron
0 11,16,18 * * *  cd /path/to/repo/nba && uv run nbabet collect --days 1 >> data/cron.log 2>&1
30 9 * * *        cd /path/to/repo/nba && uv run nbabet close --days 2 >> data/cron.log 2>&1
```

With about 8 games a day, three `collect` runs use ~24 objects a day (~700 a month during the season), within the
free 2,500.
