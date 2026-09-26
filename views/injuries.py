import pandas as pd
import streamlit as st

from nfl_elo import ui
from nfl_elo.data.espn import TEAM_NAMES
from nfl_elo.model.injuries import injury_penalties, load_overrides, save_overrides

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)

st.title("🩹 Injuries & missing key players")
auto, src = ui.get_auto_injuries(season)
injuries, _ = ui.get_injuries(season)
keys = ui.get_keys(season, week)
totals, detail = injury_penalties(injuries, keys, cfg)

st.caption(f"Automatic source: **{src}**. A player counts as *key* when he has played ≥ "
           f"{cfg.key_snap_share:.0%} of snaps in at least half of his team's last 4 games. "
           "QBs are valued separately from their EPA (see the breakdown on This Week).")

teams = sorted(TEAM_NAMES.values())
tab1, tab2, tab3 = st.tabs(["Elo impact by team", "Full injury list", "Manual overrides"])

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
