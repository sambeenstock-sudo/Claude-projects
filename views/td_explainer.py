import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.data.cache import cached_frame
from nfl_elo.td import backtest as tdb
from nfl_elo.td import model as tdm
from nfl_elo.td import ui as tui

ui.sidebar_config()
st.title("📖 How the TD model works")
fit, frames = tui.get_td_model()
L = fit.league
w_r = dict(zip(tdm.RUSH_FEATS, fit.w_rush))
w_p = dict(zip(tdm.REC_FEATS, fit.w_rec))
tc, fc, dc = fit.team_coef, fit.frac_coef, fit.dst_coef

st.markdown(f"""
The model answers one question for every player: **how many touchdowns should he expect in this game?**
It builds the answer in two layers and converts it to a probability:

1. **Team layer.** How many offensive TDs will his team score, and what share of them will be rushing vs. receiving?
2. **Player layer.** What share of those rushing and receiving TDs belongs to him, based on how he's used?
3. **Probability.** Expected TDs (λ) → P(at least one) = 1 − e^(−λ), then a light calibration step.

Every weight below is **fit by maximum likelihood** on every game from {min(fit.train_seasons)}–{max(fit.train_seasons)}
(~{int(frames['px']['completed'].sum()):,} player-games), not set by hand, and updates automatically as new games are played.
""")

# --------------------------------------------------------------------------- team layer
st.header("1 · Team layer: how many TDs will the offense score?")
with st.expander("**Vegas implied team total**: the biggest team-level factor", expanded=True):
    st.markdown(f"""
**What:** points the market expects the team to score: (game total ± spread) / 2. A 48-point total with the team
favored by 6 → 27 implied points.

**Why:** the betting market already folds in offense quality, defense, pace, weather and injuries.
Fitted elasticity **{tc[1]:.2f}**: a team implied for 10% more points is expected to score ≈{(1.1 ** tc[1] - 1):.0%} more
offensive TDs (high-scoring games convert more drives into TDs rather than field goals).

**Source:** ESPN or nflverse lines. If a game has no line yet, the model falls back to the Elo model's
predicted margin and uses the no-line team model below.
""")
with st.expander("**Team TD form** and **opponent TDs allowed**"):
    st.markdown(f"""
**What:** each offense's recent offensive TDs per game, and each defense's TDs allowed per game.
These are exponentially weighted (half-life {fit.cfg.team_halflife:g} games) and shrunk toward the league average
({L['off_td']:.2f}) until a team has played {fit.cfg.team_prior_games:g}+ games.

**Fitted weights:** with a Vegas line, team form **{tc[2]:.3f}** and opponent **{tc[3]:.3f}**. Both are essentially zero,
because the line already contains this information. **Without a line**, the fallback model gives them
**{fit.team_coef_noline[2]:.2f}** and **{fit.team_coef_noline[3]:.2f}**. These factors only matter when the market is silent.
""")
with st.expander("**Rushing vs. receiving split**: team tendency and game script"):
    st.markdown(f"""
**What:** the share of a team's TDs that come on the ground.
League average: **{L['rush_frac']:.0%}**.

- **Team tendency** (weighted recent rush-TD share): fitted weight **{fc[1]:.2f}**. Teams keep their identity, so a
  goal-line-rushing team keeps feeding its backs.
- **Game script** (spread): **{fc[2]:+.3f}** per touchdown of expected margin. This is small; favorites run a bit more.
- *Tested and removed:* the **opponent's** rush-TD tendency made out-of-sample predictions worse, so it's not used.
""")

# --------------------------------------------------------------------------- player layer
st.header("2 · Player layer: whose TDs are they?")
st.markdown(f"""
Each player's usage is measured as a **share of his team's opportunities**, weighted toward recent games
(half-life **{fit.cfg.player_halflife:g} games**) and shrunk toward his position's average when he has little history
({fit.cfg.player_prior_games:g} pseudo-game). His expected TDs are:

> λ = team rushing TDs × Σ(rushing weight × share) + team receiving TDs × Σ(receiving weight × share) + returns + role baseline
""")
FACTORS = [
    ("targets_sh", "Target share", w_p,
     "Fraction of the team's targets thrown his way. Volume is the single most predictive TD signal for pass catchers."),
    ("carries_sh", "Carry share", w_r,
     "Fraction of the team's carries. The workhorse back gets most rushing TDs simply by being on the field."),
    ("targets_ez_sh", "End-zone targets", w_p,
     "Share of targets where the throw reached the end zone (air yards ≥ distance to goal)."),
    ("targets_rz_sh", "Red-zone targets", w_p, "Share of targets inside the opponent's 20."),
    ("carries_rz_sh", "Red-zone carries", w_r, "Share of carries inside the 20."),
    ("carries_i10_sh", "Inside-10 carries", w_r, "Share of carries inside the 10."),
    ("carries_i5_sh", "Goal-line carries (inside the 5)", w_r, "Share of carries inside the 5 (the 'goal-line back')."),
    ("rush_td_sh", "Rushing TD history", w_r,
     "His share of the team's recent rushing TDs, beyond what his carries explain (e.g. a vulture back or sneak-happy QB)."),
    ("rec_td_sh", "Receiving TD history", w_p, "His share of the team's recent receiving TDs."),
]
md = ["| Factor | Applies to | Fitted weight | What it measures |", "|---|---|---|---|"]
for f, name, wmap, desc in FACTORS:
    md.append(f"| **{name}** | {'rushing' if wmap is w_r else 'receiving'} TDs | {wmap[f]:.3f} | {desc} |")
st.markdown("\n".join(md))
st.markdown(f"""
**How to read the weights:** a weight of 0.8 on target share means a player with 25% of targets gets
0.8 × 25% = 20% of his team's expected receiving TDs from that factor. **A weight of 0 does not mean red-zone usage
doesn't matter.** Red-zone and goal-line roles go to the same players who dominate overall volume, so once carry
and target share are known they add little new information. The factor-importance study below shows this directly.

- **Return and fumble-recovery TDs**: recent non-offensive TDs per game, weight **{fit.w_other:.2f}** (these are rare and mostly random).
- **Role baseline** by position: QB **{fit.w_pos[0]:.3f}**, RB {fit.w_pos[1]:.3f}, WR {fit.w_pos[2]:.3f}, TE {fit.w_pos[3]:.3f}
  × team expected TDs. This picks up QB sneaks and scrambles that carry share doesn't capture.
- **Opponent vs. position** (e.g. "this defense allows TDs to tight ends"): exponent **γ = {fit.gamma:.3f}**. Essentially zero,
  because positional TDs allowed is mostly noise week to week. It's measured and kept in the model, but it barely moves the numbers.
""")

st.header("3 · Availability, injuries and redistribution")
st.markdown(f"""
- **Injury report** (ESPN, or the official NFL report, plus your manual overrides on the Injuries page):
  Out / IR = 0% chance to play; **Doubtful = {fit.cfg.doubtful_play_prob:.0%}**; **Questionable = {fit.cfg.questionable_play_prob:.0%}**
  (change these in the sidebar). Model % = chance he plays × chance he scores if he plays.
- **Redistribution:** when a player is newly out (he played last game), **26%** of his expected TDs go to teammates at
  the same position, in proportion to their usage. For an absence that's already ongoing, nothing extra moves, because
  the backups' recent usage already shows their bigger role. Both numbers were fitted on 2017–2026 absences; the old
  "give them everything" rule predicted 33% TD rates for boosted backups who actually scored 24%.
- **Roster checks:** players on IR, released or traded (per the weekly nflverse rosters) are removed. Active players
  returning from injury, or new to a team, are added back using their most recent usage.
- **Overlap cap:** if returning players push a team's claimed rushing or receiving TDs far above the team total
  (beyond the historical 99th percentile: 1.17× rushing, 1.29× receiving), everyone is scaled down to that level.
""")

st.header("4 · Probability and calibration")
a, b = fit.calib
st.markdown(f"""
Expected TDs λ → **P(TD) = 1 − e^(−λ)** (a Poisson model: any number of TDs is possible, and we want P(≥1)).
A final two-parameter calibration, logit(p) → {a:.2f} + {b:.2f} × logit(p), corrects the Poisson model's slight tendency to
squeeze probabilities toward the middle. The backtest below checks that "30%" really means 30%.
""")

st.header("5 · Defense / special teams TD")
st.markdown(f"""
A separate Poisson model on each team's D/ST touchdowns (pick-sixes, fumble returns, kick and punt returns).
League average: **{L['dst_td']:.3f}** D/ST TDs per team-game.

| Factor | Fitted weight | Meaning |
|---|---|---|
| Opponent giveaways per game (INTs + lost fumbles) | {dc[1]:.2f} | Turnover-prone QBs and offenses give defenses more chances. This is the strongest D/ST signal |
| Own takeaways per game | {dc[2]:.2f} | Ball-hawking defenses create more return chances |
| Own recent D/ST TD rate | {dc[3]:.2f} | Return units and scheme; mostly noise, so the weight is small |
| Game script (spread) | {dc[4]:+.2f} per TD of margin | Leading teams face desperate, turnover-prone passing |
""")

st.header("6 · Sportsbook odds and removing the vig")
st.markdown(f"""
- **Where odds come from:** [The Odds API](https://the-odds-api.com) (free key; DraftKings, FanDuel, BetMGM, Caesars and more)
  or prices you type in yourself.
- **Two-way markets** (book lists Yes *and* No): fair % = P(Yes) / (P(Yes) + P(No)). This is exact.
- **Yes-only markets** (the norm for anytime TD): fair % = P(Yes) / (1 + margin). The margin is that book's own
  measured margin from any two-way props in the same pull (if it has ≥5), otherwise the sidebar setting
  (default {fit.cfg.one_way_margin:.0%}). This part is an estimate, and it's the main source of uncertainty in the "edge".
- **Consensus:** the median fair % across books. **EV** uses the *best* available price.
- **Kickoff lock:** once a game starts, its model % and prices are frozen at the last pre-kickoff values.
""")

# --------------------------------------------------------------------------- evidence
st.header("7 · Does it work? Out-of-sample backtest")
bt = tui.get_td_backtest()
m = bt["metrics"]
st.caption(f"Model fit on {bt['train'][0]}–{bt['train'][-1]} only, then scored on {bt['test_seasons'][0]}–"
           f"{bt['test_seasons'][-1]} games it never saw ({m['player_games']:,} player-games of players who took a snap).")
c = st.columns(4)
c[0].metric("Log loss: model", f"{m['model_logloss']:.4f}")
c[1].metric("vs. everyone at the average rate", f"{m['constant_logloss']:.4f}",
            delta=f"{(m['model_logloss'] - m['constant_logloss']):+.4f}", delta_color="inverse")
c[2].metric("vs. recent TDs per game", f"{m['naive_logloss']:.4f}",
            delta=f"{(m['model_logloss'] - m['naive_logloss']):+.4f}", delta_color="inverse")
c[3].metric("D/ST log loss", f"{m['dst_logloss']:.4f}", delta=f"{m['dst_logloss'] - m['dst_constant_logloss']:+.4f} vs avg",
            delta_color="inverse")

left, right = st.columns(2)
with left:
    cal = bt["calibration"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 0.7], y=[0, 0.7], mode="lines", name="Perfect",
                             line=dict(color="rgba(128,128,128,.6)", dash="dot", width=1), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=cal["predicted"], y=cal["actual"], mode="lines+markers", name="Model",
                             line=dict(color=ui.MODEL_COLOR, width=2), marker=dict(size=9), customdata=cal["n"],
                             hovertemplate="Predicted %{x:.1%}<br>Actual %{y:.1%}<br>%{customdata} player-games<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", title="Predicted chance to score")
    fig.update_yaxes(tickformat=".0%", title="Actually scored")
    st.markdown("**Calibration:** does 30% mean 30%?")
    st.plotly_chart(ui.style_fig(fig), width="stretch")
with right:
    st.markdown("**By position**")
    bp = bt["by_position"].rename(columns={"pos": "Pos", "n": "Player-games", "actual": "Scored",
                                           "predicted": "Predicted", "logloss": "Model log loss",
                                           "constant_logloss": "Baseline log loss"})
    st.dataframe(bp, hide_index=True, width="stretch", column_config={
        "Scored": st.column_config.NumberColumn(format="percent"),
        "Predicted": st.column_config.NumberColumn(format="percent"),
        "Model log loss": st.column_config.NumberColumn(format="%.4f"),
        "Baseline log loss": st.column_config.NumberColumn(format="%.4f")})

st.subheader("Factor-importance study")
st.markdown("Each factor group is removed, the model is refit, and we measure how much worse the out-of-sample "
            "predictions get. Bigger bars mean the factor matters more.")
ver = ui.data_version(ui.get_schedule())
name = f"td_importance_{ver[0]}"
from nfl_elo.data.cache import CACHE_DIR  # noqa: E402

have = (CACHE_DIR / f"{name}.parquet").exists()
if have or st.button("Run the study (about a minute)"):
    imp = cached_frame(name, 24 * 30, lambda: tdb.factor_importance(ui.get_schedule(), bt["train"], bt["test_seasons"]))
    imp = imp.sort_values("logloss_increase")
    fig = go.Figure(go.Bar(x=imp["logloss_increase"] * 1000, y=imp["factor"], orientation="h",
                           marker_color=[ui.MODEL_COLOR if v > 0.00005 else "rgba(128,128,128,.5)" for v in imp["logloss_increase"]],
                           hovertemplate="%{y}<br>+%{x:.2f} (×1000 log loss)<extra></extra>"))
    fig.update_xaxes(title="Out-of-sample log loss increase when removed (×1000)")
    st.plotly_chart(ui.style_fig(fig, height=80 + 32 * len(imp)), width="stretch")
    st.caption("Grey bars: removing the factor changes nothing (or helps slightly). Its information is already carried "
               "by other factors, or it's noise.")

st.header("8 · First TD scorer and 2+ TDs")
ex = bt["extra"]
st.markdown(f"""
Both come from the same expected-TD numbers, so nothing new has to be estimated per player.

- **2+ TDs:** P(2+) = 1 − e^(−λ)(1 + λ), where λ is the player's expected TDs. Multi-TD games are slightly more common
  than a pure Poisson process allows, so the result is scaled by a fitted **{fit.p2_scale:.2f}**.
- **First TD scorer:** all scorers in a game "race" to the first TD. With expected-TD rates λ for every player and both
  D/STs (total Λ for the game): P(player first) = λ / Λ × (1 − e^(−Λ)). "No touchdown scorer" = e^(−Λ).
  Who gets the opening kickoff isn't known in advance, so it's ignored.
- **Book prices:** first-TD lists are one big multi-way market, so each book's full list (including "No TD scorer") is
  normalized to 100%. 2+ TD prices are de-vigged like anytime TDs.

**Holdout check ({bt['test_seasons'][0]}–{bt['test_seasons'][-1]}, {ex['games']} games):**
2+ TDs predicted {ex['p2_pred']:.2%} vs actual {ex['p2_actual']:.2%} ·
first TD scorer predicted {ex['first_pred']:.2%} vs actual {ex['first_actual']:.2%} per player ·
no-TD games predicted {ex['no_td_pred']:.2%} vs actual {ex['no_td_actual']:.2%}.
""")
c1, c2 = st.columns(2)
for col, key, title in ((c1, "cal_first", "First TD scorer calibration"), (c2, "cal_2plus", "2+ TDs calibration")):
    cal = ex[key]
    f = go.Figure()
    hi = float(max(cal["predicted"].max(), cal["actual"].max())) * 1.1
    f.add_trace(go.Scatter(x=[0, hi], y=[0, hi], mode="lines", name="Perfect",
                           line=dict(color="rgba(128,128,128,.6)", dash="dot", width=1), hoverinfo="skip"))
    f.add_trace(go.Scatter(x=cal["predicted"], y=cal["actual"], mode="lines+markers", name="Model", customdata=cal["n"],
                           line=dict(color=ui.MODEL_COLOR, width=2), marker=dict(size=9),
                           hovertemplate="Predicted %{x:.1%}<br>Actual %{y:.1%}<br>%{customdata} player-games<extra></extra>"))
    f.update_xaxes(tickformat=".0%", title="Predicted")
    f.update_yaxes(tickformat=".0%", title="Actual")
    col.markdown(f"**{title}**")
    col.plotly_chart(ui.style_fig(f, 300), width="stretch")

st.header("9 · Known limitations")
st.markdown("""
- **Rookies and players with no touches** in their team's last 4 games aren't modeled until they get usage.
- **Backtest assumes you know who's active** (it scores players who took a snap). In real use, a questionable
  player's uncertainty adds error that the backtest doesn't see.
- **Historical sportsbook prop odds aren't freely available**, so the model is tested against outcomes, not against
  the books. Edges vs. books should be tracked over time before trusting them.
- **Not modeled (yet):** weather, snap and route participation, depth-chart changes announced mid-week, and
  play-calling changes after a coordinator swap.
""")
