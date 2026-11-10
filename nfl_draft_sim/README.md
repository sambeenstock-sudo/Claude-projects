# 2027 NFL Draft Simulator (Streamlit)

A local mock-draft simulator for the 2027 NFL Draft:

- **Live draft order** from 2026 results (nflverse), with NFL tiebreakers: strength of schedule, then
  division/conference tiebreakers, then a coin toss. A standings page explains every tiebreak.
- **You're the GM** for one or more teams. You pick 1–7 rounds.
- **CPU teams** draft from a consensus big board, weighted by their roster needs and positional value, with
  adjustable randomness.
- **Trades:** you can trade picks (2027–2029) and any player under contract through 2027. CPU teams evaluate
  each offer and accept or decline it. Difficulty is adjustable. CPU teams also call you with trade-up offers.
- **Draft room** with the board in big-board order, filters for position and school, and name search.
- **Summary:** pick-by-pick grades from board value and need fit, trade grades, an overall grade, copyable
  text, and a downloadable PNG card.

## Highlights added later
- **Draft order odds:** 4,000 simulations of the rest of the 2026 season and playoffs give each team's
  probability for every pick. Remaining games use Vegas spreads where posted, otherwise power ratings fit to
  every 2026 spread. Setup offers four orders: current standings, projected (most likely), one simulated
  season, or current standings with playoff teams moved to 19–32.
- **CPU-to-CPU trades:** about 2–4 trade-ups in round 1 and fewer later, priced like real deals, with a 🚨
  alert in the draft room. They can be turned off on the Setup page.
- **Trade tools:** counter-offers when the CPU rejects you, **Shop a pick** (all 31 teams bid; 🔥 marks
  teams that covet a player at that slot) and **What would it take?** (the cheapest package the owner accepts).
- **Pick clock:** optional (30s–10:00) for your picks, with a live countdown. At 0:00 the best available
  player for your needs is auto-picked.
- **League data editors** (Big Board Lab → League data): traded picks, comp picks, expiring contracts, star
  rating overrides and QB situations.

## Run it

```bash
cd nfl_draft_sim
pip install -r requirements.txt
streamlit run app.py
```

Run the tests with `pytest tests`.

## Data

| What | Source | Notes |
|---|---|---|
| Results / schedule | nflverse `schedules/games.csv` | Live, cached 6h; falls back to `data/cache/` offline |
| Rosters | nflverse `rosters/roster_2026.csv` | Each player's latest weekly row |
| Depth charts | nflverse `depth_charts_2026.csv` | Latest snapshot per team |
| Snap counts | nflverse `snap_counts_2025/2026` | Drives player role and rating |
| QB stats | nflverse `stats_player_reg_2025/2026` | EPA/play adjusts QB ratings |
| Vegas spreads | nflverse `games.csv` `spread_line` | Power ratings for the season projection |
| Star ratings | `data/rating_overrides.csv` | ~85 elite veterans the heuristic undersells |
| Big board | `data/boards/*.csv` | **Every CSV here is averaged into a consensus** (`rank,name,pos,school`) |
| Traded picks | `data/pick_trades.csv` | Supports conditions like `earlier_of:DAL;GB` |
| Comp picks | `data/comp_picks_2027.csv` | Projected, editable |
| Expiring deals | `data/expiring_contracts_2026.csv` | Veterans not under contract for 2027 |
| Prospect bios | ESPN college rosters (live) + `data/prospect_bios.csv` | Height/weight/class; curated injury notes with severity always win |
| QB situations | `data/qb_situations.csv` | Optional overrides of the auto-detected QB status (franchise/young/bridge/open) |
| School logos | `data/school_logos.csv` | All FBS programs → ESPN logo URLs (CFBD-style names; aliases in `data_sources.SCHOOL_ALIASES`) |
| NFL logos | `team_meta.csv` `logo` column | From nflverse `teams_colors_logos.csv` |

### Big Board Lab (in the app)
- **Import a board:** paste a board copied from any site (one player per line, or table rows) or upload a CSV.
  It's saved to `data/boards/` as a new source.
- **Sources & weights:** weight trusted or recent boards higher (`data/boards/weights.json`). A player missing
  from a shorter board is placed just past its end, never better than his average elsewhere.
- **My board:** edit, re-rank or add players and save as the `my_board` source.
- **Bios & injuries:** edit heights, weights and injury notes. Severity changes how far CPU teams slide a player.

With several sources, every player gets a best–worst rank range. Each CPU team then sees its own version of the
board, with noise sized to that disagreement (about 12% when only one board lists a player). Injured players
slide on some teams' boards.

### Improving the big board
`data/boards/seed_consensus.csv` was seeded in November 2026. The top ~60 follow public consensus boards
(NFL Mock Draft Database consensus, Tankathon, Kiper, Jordan Reid, Tice, Draft Countdown, PFF and
position rankings). Below the top ~170 names it is filled
with clearly labeled `Depth Prospect` placeholders, so that 7-round drafts never run out of players. To get
a true multi-source consensus, export or copy other boards (PFF, The Athletic, NFL.com, ...) into
`data/boards/<source>.csv` with columns `rank,name,pos,school`. The app averages them. A player missing from
a board is ranked at that board's length + 25.

## How the models work

- **Player ratings (40–97):** a heuristic. Snap share over the last two seasons (or depth-chart role)
  sets the base, then draft capital, experience, an age curve by position, and EPA/play for QBs adjust it.
  Rookie contracts come from draft year and round. Veterans are assumed under contract unless they're
  listed as expiring.
- **QB situations:** a team is `young` if it has a 1st/2nd-round QB within his first 3 seasons, and
  `franchise` if its starter is rated 81+ and 34 or younger. Either caps QB need near zero, so teams like
  Carolina (Young), New Orleans (Shough) or Tennessee (Ward) don't draft QBs early. Otherwise the team is
  `bridge` or `open`.
- **Needs (0–1):** compare each team's projected 2027 starters to the league at that position.
  Starters past their peak age add need, as do expiring contracts. QB need is absolute. Every rookie
  drafted at a position this draft sharply lowers that need.
- **CPU picks:** `board value × (0.75 + 0.5·need) × posValue^0.3`, with penalties for reaches and for QBs
  when the team already has a starter. The pick is sampled from the top 6 using a softmax whose temperature
  is the randomness setting.
- **Trade value:** two charts, selectable on the Setup page. **Market** (the default) is a Jimmy Johnson-style
  chart. Real draft-day trades are still priced close to it, and the test suite checks it against the
  2021 PHI 12→10, 2021 SF 12→3, 2022 NO 16→11 and 2023 HOU 12→3 deals. **Analytics** is a flatter
  Fitzgerald–Spielberger-shaped chart. Future picks are projected from current standings and discounted
  25% per year (market) or 15% per year (analytics). Players are converted to pick-equivalent value from
  rating, position, age and contract.
- **CPU trade-up offers:** the CPU team's pick plus the 1–3-pick package that best covers about 1.02–1.10×
  the market value of your pick (+10% when a QB-needy team is chasing a QB). Current-year picks are
  preferred, and future firsts are a last resort.
- **CPU acceptance:** a CPU team accepts when what it receives beats what it gives by a margin set by
  difficulty (about 1% on Easy, about 18% on Brutal), with small deterministic noise. Players at its need
  positions are worth more to it. Piles of lesser assets have diminishing returns, and teams protect
  their starting QB.
- **Grades:** each pick is graded on chart value at the player's board rank versus the slot used, plus need
  fit. Trades are graded on value received versus value given.
