import pandas as pd
import streamlit as st

from nfl_elo import ui
from nfl_elo.data.espn import TEAM_NAMES
from nfl_elo.model.injuries import injury_penalties, load_overrides, save_overrides

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)

ui.page_header(f"Injuries · Week {week}", "Who's out, what it costs each team, and who picks up the slack.",
               how=f"""
A player counts as **key** when he has played ≥ {cfg.key_snap_share:.0%} of snaps in at least half of his team's last 4
games. Penalties are Elo points by position (capped per unit), × status (Out 1.0, Doubtful 0.75, Questionable 0.25).
QBs are valued separately from their EPA (see the breakdown on This week).

**Who picks up the slack** compares the stat model's projections with and without the injury report: an injured
player's share of carries and targets goes to his teammates (same position first for carries).
""")
auto, src = ui.get_auto_injuries(season)
injuries, _ = ui.get_injuries(season)
keys = ui.get_keys(season, week)
totals, detail = injury_penalties(injuries, keys, cfg)

st.caption(f"Automatic source: **{src}**, plus your overrides.")

teams = sorted(TEAM_NAMES.values())
tab0, tab1, tab2, tab3 = st.tabs(["Impact summary", "Elo impact by team", "Full injury list", "Manual overrides"])

with tab0:
    @st.cache_data(ttl=1800, show_spinner="Comparing projections with and without the injury report…", max_entries=4)
    def _absorb(season, week, version, n_inj):
        from nfl_elo.yards import service as ys
        from nfl_elo.yards import ui as yui
        fit, frames = yui.get_model()
        sch = ui.get_schedule()
        with_inj = ys.week_yards(fit, frames, sch, season, week, injuries)
        without = ys.week_yards(fit, frames, sch, season, week, None)
        if with_inj.empty or without.empty:
            return pd.DataFrame()
        cols = ["player_id", "player", "team", "pos_group", "exp_rush", "exp_rec", "exp_recs"]
        m = without[cols].merge(with_inj[cols], on=["player_id", "player", "team", "pos_group"], how="left",
                                suffixes=("_base", "_inj"))
        m["out"] = m["exp_rush_inj"].isna()
        for c in ("exp_rush", "exp_rec", "exp_recs"):
            m[f"{c}_inj"] = m[f"{c}_inj"].fillna(0.0)
        m["gain_yds"] = (m["exp_rush_inj"] + m["exp_rec_inj"]) - (m["exp_rush_base"] + m["exp_rec_base"])
        return m

    try:
        ab = _absorb(season, week, ui.data_version(ui.get_schedule()), len(injuries))
    except Exception as e:
        ab = pd.DataFrame()
        st.caption(f"Couldn't compute volume changes ({type(e).__name__}).")
    teams_hit = sorted(set(totals) | (set(ab.loc[ab["out"], "team"]) if len(ab) else set()),
                       key=lambda t: -totals.get(t, 0))
    if not teams_hit:
        st.info("No key players currently listed as Out / Doubtful / Questionable.")
    for i in range(0, len(teams_hit), 2):
        cols = st.columns(2)
        for c, team in zip(cols, teams_hit[i:i + 2]):
            with c.container(border=True):
                pen = totals.get(team, 0.0)
                who = detail[detail["team"] == team] if len(detail) else pd.DataFrame()
                st.markdown(f'<div style="border-left:4px solid {ui.team_color(team)}; padding-left:8px">'
                            f'<b>{team}</b> {ui.chip(f"−{pen:.0f} Elo ≈ −{pen / 25:.1f} pts", "bad" if pen >= 15 else "warn")}'
                            "</div>", unsafe_allow_html=True)
                if len(who):
                    st.markdown(" ".join(f"{p} ({pos}) {ui.status_chip(s)}" for p, pos, s in
                                         zip(who["player"].head(6), who["pos"].head(6), who["status"].head(6))),
                                unsafe_allow_html=True)
                if len(ab):
                    g = ab[(ab["team"] == team) & ~ab["out"] & (ab["gain_yds"] > 2)].sort_values("gain_yds",
                                                                                                ascending=False)
                    if len(g):
                        st.caption("Picks up the slack: " + ", ".join(
                            f"**{r.player}** +{r.gain_yds:.0f} yds" + (f", +{r.exp_recs_inj - r.exp_recs_base:.1f} rec"
                                                                         if r.exp_recs_inj - r.exp_recs_base > 0.2 else "")
                            for r in g.head(4).itertuples()))

with tab1:
    if not totals:
        st.info("No key players currently listed as Out / Doubtful / Questionable.")
    else:
        t = pd.DataFrame({"team": list(totals), "penalty": list(totals.values())}).sort_values("penalty", ascending=False)
        t["points"] = t["penalty"] / 25
        st.dataframe(t, hide_index=True, width="stretch", column_config={
            "team": "Team",
            "penalty": st.column_config.ProgressColumn("Non-QB Elo penalty", format="%.1f", min_value=0,
                                                       max_value=cfg.non_qb_injury_cap),
            "points": st.column_config.NumberColumn("≈ points", format="%.1f"),
        })
        st.markdown("**Per-player detail** (after status multiplier, before unit caps)")
        st.dataframe(detail, hide_index=True, width="stretch", column_config={
            "share": st.column_config.NumberColumn("Snap share", format="percent"),
            "mult": st.column_config.NumberColumn("Status mult", format="%.2f"),
            "elo_penalty": st.column_config.NumberColumn("Elo", format="%.1f"),
        })

with tab2:
    team_filter = st.multiselect("Filter teams", teams)
    view = injuries if not team_filter else injuries[injuries["team"].isin(team_filter)]
    view = view.merge(keys[["team", "name_key", "share"]], on=["team", "name_key"], how="left")
    st.dataframe(view.drop(columns=["name_key"]).sort_values(["team", "share"], ascending=[True, False]),
                 hide_index=True, width="stretch",
                 column_config={"share": st.column_config.NumberColumn("Snap share", format="percent")})

with tab3:
    st.markdown("Add a player the feeds missed, change a status, or set **Active** to ignore an "
                "automatic entry. Overrides are saved to `data/overrides.json`.")
    ov = pd.DataFrame(load_overrides(), columns=["team", "player", "position", "status", "detail"])
    edited = st.data_editor(
        ov, num_rows="dynamic", width="stretch", key="ov_editor",
        column_config={
            "team": st.column_config.SelectboxColumn("Team", options=teams, required=True),
            "player": st.column_config.TextColumn("Player", required=True),
            "position": st.column_config.SelectboxColumn(
                "Position", options=sorted(cfg.position_weights) + ["QB"]),
            "status": st.column_config.SelectboxColumn(
                "Status", options=["Out", "Doubtful", "Questionable", "Active"], required=True),
            "detail": "Note",
        },
    )
    if st.button("Save overrides", type="primary"):
        rows = edited.dropna(subset=["team", "player", "status"]).to_dict("records")
        save_overrides(rows)
        st.cache_data.clear()
        st.success(f"Saved {len(rows)} override(s).")
        st.rerun()
    st.caption("Tip: a manually added player without snap data is treated as a full-time starter. "
               "Marking a team's listed starting QB Out charges his value vs. a replacement-level backup.")
