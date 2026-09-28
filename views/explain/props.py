import streamlit as st

from nfl_elo.yards import model as ym

st.markdown("""
### Stat props

**Expected value = team volume × player share × efficiency.**

| Piece | How it's estimated |
|---|---|
| **Team volume** (carries, targets, pass attempts) | the team's recent volume, what the opponent usually faces, and game script (favorites run more) |
| **Player share** | his recent share of that volume (recent games weigh more), shrunk toward his position's average |
| **Efficiency** | yards (or catches, completions, TDs, INTs) per carry / target / attempt, shrunk hard toward the position average, adjusted for the opponent; wind, rain and snow lower passing |

Every prop uses this frame:

| Prop | Volume | Rate |
|---|---|---|
| Rushing / receiving / passing yards | carries / targets / attempts | yards per |
| Receptions | targets | catch rate |
| Rush attempts, pass attempts | carries / attempts | 1 (volume × share) |
| Completions | pass attempts | completion % |
| Passing TDs, interceptions | pass attempts | TD / INT rate, priced with a negative binomial (small counts) |
| Rush + rec yards | the two yardage projections added | spread measured on past games |
| Longest reception / rush | expected catches / carries | best of N gains drawn from his position's real distribution, stretched by his yards per touch |

**Over/under chances** come from how actual results compared with similar past projections, so zero-catch games,
blowouts and early exits happen at their real rates. Holdout 2024-26: every prop lands over the model's median
48-51% of the time (counts like passing TDs are lumpier), and outside the 10th-90th percentile range close to 20%.
Books set lines near the **median**, so compare the line with the median, not the mean.

**Injuries:** an injured player's share is handed to teammates (same position first for carries and pass attempts).
""")
st.markdown(f"Stats modeled: {', '.join(v['label'] for v in ym.STATS.values())}.")
st.markdown("""
### Fantasy (PPR)

The projection is the sum of the stat and TD models' expectations, scored PPR (passing TDs = the TD model's team
passing TDs × the QB's share of attempts; fumbles per touch by position). Floor / ceiling are the 10th / 90th
percentile of how real scores spread around projections of the same size. **Matchup** grades the opponent by PPR
points allowed to the position (this season, shrunk toward last season). **Rest of season** re-scales this week's
per-game projection for each remaining opponent.

### Parlays

Legs from different games multiply. Same-game legs are priced with their correlation: a score simulation for sides
and totals, the TD game simulation for scorers, and measured links between yardage props and game results.

### Alt lines, halves and season odds

- **Alt spreads / totals**: model and market-implied fair prices for every alternate line (key numbers included).
- **1st half / 1st quarter**: fitted on every game since 2016 from the full-game margin and total, with the real
  lumpy spread of outcomes (1H margin ≈ 0.54 × full game; 1Q ≈ 0.21).
- **Season odds**: 10,000 simulated seasons with the Elo model, rating uncertainty and in-season rating updates;
  playoffs seeded 1-7 per conference.

### Best bets, line moves and arbitrage

- **Best bets** ranks every priced bet by EV at the best available price, and flags new +EV bets after each odds
  refresh.
- **Line moves** compare the opening line with the current one; a move toward the model's number is the same signal
  as closing-line value.
- **Arbitrage & middles** (Sportsbook odds page) scan per-book prices for guaranteed returns and windows where both
  sides win.
""")
