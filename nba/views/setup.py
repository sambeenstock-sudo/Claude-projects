"""API key, first-time setup, model refits and data status."""

import json

import streamlit as st

from nbabet import db, ops
from nbabet.web import common as w

st.title("Setup & data")
s = w.cfg()
c = w.con()

st.subheader("1 · SportsGameOdds key")
if w.has_key():
    u = w.api_usage("key")
    st.success(
        "Key saved."
        + (
            f" {u['left']:,} of {u['month_cap']:,} objects left this month."
            if u
            else " (Couldn't reach the API to check usage. Is api.sportsgameodds.com blocked on this network?)"
        ),
        icon=":material/key:",
    )
with st.form("key"):
    key = st.text_input(
        "API key",
        type="password",
        placeholder="paste your key",
        help="Stored only in nba/.env on this computer (never committed)",
    )
    if st.form_submit_button("Save key") and key.strip():
        w.save_key(key)
        w.clear_caches()
        st.rerun()

st.subheader("2 · Data and models")
counts = db.counts(c)
ready = ops.models_ready(s)
if ops.needs_setup(c):
    st.markdown(
        "The database is empty. **Set up** loads the history that ships with the app (box scores since 2015 "
        "and Jan–Jun 2026 odds; no API objects) and trains both models. Takes about 5 minutes."
    )
else:
    st.markdown(
        f"{counts['team_game_stats'] // 2:,} games · {counts['player_game_stats']:,} player box scores · "
        f"{counts['closing_lines']:,} closing prices · models: "
        + ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in ready.items())
    )
if st.button(
    "Set up" if ops.needs_setup(c) else "Re-load seed data and retrain", type="primary", icon=":material/rocket_launch:"
):
    with st.status("Setting up…", expanded=True) as box:
        st.write("Loading seed data…")
        seed = ops.import_seed(c)
        missing = [t for t, v in seed.items() if not isinstance(v, dict)]
        if missing:
            st.error(f"Seed files missing in {ops.SEED_DIR}: {', '.join(missing)}")
        elif all(v["added"] == 0 for v in seed.values()):
            st.write("Seed data was already loaded:")
        st.dataframe(
            [
                {"table": t, "rows added": v["added"], "rows in database": v["total"]}
                for t, v in seed.items()
                if isinstance(v, dict)
            ],
            hide_index=True,
        )
        ops.import_seed_models(s)
        st.write("Loading this season's schedule…")
        try:
            st.write(ops.sync_schedule(s, c, refresh=True))
        except Exception as e:
            st.warning(f"Couldn't download the schedule ({e}); Update everything retries it.")
        st.write("Training the team model…")
        st.write(ops.train_team(s, c))
        st.write("Training the props model (a couple of minutes)…")
        r = ops.train_props(s, c)
        st.write({k: v for k, v in r.items() if not isinstance(v, dict)})
        box.update(label="Setup done", state="complete")
    w.clear_caches()

st.subheader("3 · Maintenance")
a, b, d = st.columns(3)
if a.button("Retrain models", icon=":material/model_training:", help="Every few weeks in season (~3 minutes)"):
    with st.spinner("Training…"):
        st.write(ops.train_team(s, c))
        st.write({k: v for k, v in ops.train_props(s, c).items() if not isinstance(v, dict)})
    w.clear_caches()
if b.button("Refresh box scores", icon=":material/sync:", help="ESPN box scores for this season (free)"):
    with st.spinner("Downloading…"):
        try:
            st.write(ops.sync_stats(s, c, [ops.current_season()], source="espn", refresh=True))
        except Exception as e:
            st.warning(f"ESPN file not available yet ({e}); SportsGameOdds results fill in meanwhile.")
        st.write(db.fill_box_from_sgo(c))
    w.clear_caches()
if d.button("Check API usage", icon=":material/data_usage:"):
    w.api_usage.clear()
    st.write(w.api_usage("key"))

with st.expander("Table counts and usage log"):
    st.json(counts)
    if s.usage_log.exists():
        rows = [json.loads(x) for x in s.usage_log.read_text().splitlines()[-30:]]
        st.dataframe(rows, width="stretch")
st.caption(f"Data folder: {s.data_dir}")
