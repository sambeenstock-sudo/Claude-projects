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
- **Home-field advantage**: set to zero at neutral and international sites, plus a travel-distance
  penalty for the away team.
- **Bye weeks and rest**: a bonus coming off a bye, a penalty on a short week, and a capped
  per-day rest edge.
- **Quarterbacks**: each QB is valued from his EPA per game. A backup or new starter shifts the
  line by the value gap to the team's usual QB. A starting QB on the injury report is charged
  his value over a replacement-level backup.
- **Other missing key players**: players with at least 60% of recent snaps who are listed
  Out/Doubtful/Questionable cost Elo by position, snap share and status. Penalties are capped per
  unit.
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
arrive, and opens on the current week. The sidebar shows **Results through …** so you can see how
current it is. To pull the latest scores, lines and injuries right now, click **🔄 Refresh data**.

**Pre-game numbers lock at kickoff.** Every time you open a week, the model's prediction and the
Vegas line for games that haven't started are saved to `data/snapshots.json`, and each save
overwrites the previous one. From kickoff on, the app shows the last pre-kickoff save and never
recalculates it, so live odds and later model updates can't change it. If you never opened the
app before a game, it shows the model's pre-game number (the model never uses in-game scores)
with nflverse's closing line.

## Pages

| Page | What it shows |
|---|---|
| **This Week** | Pick, win %, model spread, and Vegas no-vig %, with a per-game "why" breakdown |
| **Model vs Vegas** | Dumbbell chart and table of model vs. Vegas, with edge, EV/$100, Kelly, and value flags |
| **Power Ratings** | All 32 teams: rating, preseason prior, in-season form, prior weight, QB, and rating history |
| **Injuries** | Auto-pulled report, Elo cost per team/player, and an editable manual-override table |
| **Backtest** | Log loss, Brier score, accuracy, ATS record and calibration vs. Vegas closing lines, for any range of seasons |
| **How the model works** | The formulas, using the current settings |

Every model constant can be changed live under **Model settings** in the sidebar. The backtest
re-runs with your settings, so you can check whether a change actually helps.

## Data sources

| Data | Source | Fallback |
|---|---|---|
| Schedules, scores, rest days, starting QBs, historical closing lines | nflverse (`nflreadpy`) | — |
| QB EPA per game, snap counts | nflverse | — |
| Current Vegas lines | ESPN public API (scoreboard + per-game odds, median across books) | lines published in nflverse schedules |
| Injury reports | ESPN public API | official NFL injury report via nflverse |

ESPN's endpoints are unofficial. If they fail, the app says so and switches to the fallback
automatically.

## Command line

```bash
pytest                                              # unit tests
python -m nfl_elo.model.backtest --seasons 2015-2025   # season-by-season backtest vs Vegas
```

## Backtest (default settings)

The defaults were tuned for log loss on 2008–2019 and then checked on 2020–2025, which the tuning
never saw:

| 2020–2025 | Model | Vegas close |
|---|---|---|
| Log loss | 0.628 | 0.607 |
| Brier | 0.220 | 0.210 |
| Straight-up accuracy | 63.6% | 66.7% |

Closing lines are very efficient, so a pure Elo model shouldn't be expected to beat them. Treat
large edges as a prompt to investigate (injury news, a QB change, early-season noise), not as
automatic bets.

## Layout

```
app.py                  Streamlit entrypoint (st.navigation)
views/                  one file per page
nfl_elo/config.py       ModelConfig: every tunable constant
nfl_elo/odds.py         odds / probability / EV math
nfl_elo/ui.py           cached loaders + sidebar controls shared by pages
nfl_elo/data/           nflverse + ESPN clients, disk cache
nfl_elo/model/          elo engine, adjustments, injuries, predict, backtest
tests/                  pytest suite
```
