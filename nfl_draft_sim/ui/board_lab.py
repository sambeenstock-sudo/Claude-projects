"""Big Board Lab: import boards, weight sources, build your own board, edit bios/injuries."""
from __future__ import annotations

import json
import re

import pandas as pd
import streamlit as st

from sim import data_sources as ds

from . import common


def _save_and_reload(msg: str) -> None:
    common.refresh_data()
    st.session_state.lab_flash = msg
    st.rerun()


def render(world) -> None:
    st.header("🧪 Big Board Lab")
    msg = st.session_state.pop("lab_flash", None)
    if msg:
        st.success(msg)
    st.caption("The draft uses a weighted average of every board in `data/boards/`. Importing several analysts' "
               "boards gives a real consensus, and gives each player a rank range that CPU teams disagree within. "
               "Changes apply to the next draft you start.")

    tabs = st.tabs(["📊 Consensus", "📥 Import a board", "⚖️ Sources & weights", "✏️ My board", "🩹 Bios & injuries"])
    with tabs[0]:
        _consensus(world)
    with tabs[1]:
        _import()
    with tabs[2]:
        _sources()
    with tabs[3]:
        _my_board(world)
    with tabs[4]:
        _bios(world)


def _consensus(world) -> None:
    b = world.board
    real = b[~b["filler"]]
    c1, c2, c3 = st.columns(3)
    c1.metric("Real prospects", len(real))
    c2.metric("Placeholders", int(b["filler"].sum()))
    c3.metric("Sources", len(list(ds.BOARDS.glob("*.csv"))))
    show = b[["rank", "logo", "name", "pos", "school", "avg_rank", "n_boards", "best", "worst", "height", "weight",
              "injury_note"]]
    st.dataframe(show, hide_index=True, width="stretch", height=600, column_config={
        "logo": st.column_config.ImageColumn(" ", width="small"),
        "avg_rank": st.column_config.NumberColumn("Avg", format="%.1f"),
        "n_boards": "Boards", "best": st.column_config.NumberColumn("Best", format="%d"),
        "worst": st.column_config.NumberColumn("Worst", format="%d"), "injury_note": "Injury"})


def _import() -> None:
    st.markdown("Copy a big board from any site (ESPN, PFF, The Athletic, NFL Mock Draft Database, Tankathon…) "
                "and paste it below. One player per line works best, e.g. `1. Jeremiah Smith, WR, Ohio State`. "
                "Table rows copied from a web page also work.")
    name = st.text_input("Source name", placeholder="e.g. kiper_nov or pff_week10")
    text = st.text_area("Paste board", height=260)
    up = st.file_uploader("…or upload a CSV with columns rank,name,pos,school", type="csv")
    df = None
    if up is not None:
        df = pd.read_csv(up)
        missing = {"rank", "name", "pos", "school"} - set(df.columns)
        if missing:
            st.error(f"CSV is missing columns: {', '.join(sorted(missing))}")
            df = None
    elif text.strip():
        df = ds.parse_board_text(text)
    if df is not None:
        if df.empty:
            st.warning("Couldn't find any players. Each line needs a name and a position (QB, WR, EDGE, …).")
            return
        st.success(f"Parsed {len(df)} players. Check the preview before saving.")
        st.dataframe(df, hide_index=True, height=300, width="stretch")
        slug = re.sub(r"[^a-z0-9_]+", "_", (name or "").lower()).strip("_")
        if st.button("💾 Save as a source", type="primary", disabled=not slug):
            df[["rank", "name", "pos", "school"]].to_csv(ds.BOARDS / f"{slug}.csv", index=False)
            _save_and_reload(f"Saved {len(df)} players as '{slug}'. The consensus has been rebuilt.")
        if not slug:
            st.caption("Give the source a name to save it.")


def _sources() -> None:
    weights = ds.load_board_weights()
    files = sorted(ds.BOARDS.glob("*.csv"))
    st.markdown("Weight sources you trust more (e.g. 2 for a recent board from a respected analyst, 0.5 for a stale "
                "one). Players missing from a shorter board are treated as ranked just past its end, never better "
                "than their average elsewhere.")
    new = {}
    for f in files:
        n = len(pd.read_csv(f))
        c1, c2, c3 = st.columns([4, 2, 1])
        c1.markdown(f"**{f.stem}** · {n} players")
        new[f.stem] = c2.number_input("Weight", 0.0, 10.0, float(weights.get(f.stem, 1.0)), 0.25,
                                      key=f"w_{f.stem}", label_visibility="collapsed")
        if f.stem != "seed_consensus" and c3.button("🗑️", key=f"del_{f.stem}", help="Remove this source"):
            f.unlink()
            _save_and_reload(f"Removed '{f.stem}'.")
    if st.button("Save weights", type="primary"):
        (ds.BOARDS / "weights.json").write_text(json.dumps(new, indent=2))
        _save_and_reload("Weights saved. The consensus has been rebuilt.")


def _my_board(world) -> None:
    path = ds.BOARDS / "my_board.csv"
    st.markdown("Your own rankings, saved as the source `my_board`. Edit ranks, add missing players with the ➕ row, "
                "or delete rows. Give it a high weight in *Sources & weights* to make the draft follow your board.")
    if path.exists():
        base = pd.read_csv(path)
    else:
        base = world.board[~world.board["filler"]][["rank", "name", "pos", "school"]].head(150).copy()
    edited = st.data_editor(base, num_rows="dynamic", hide_index=True, width="stretch", height=500,
                            column_config={"rank": st.column_config.NumberColumn("Rank", min_value=1, step=1),
                                           "pos": st.column_config.SelectboxColumn(
                                               "Pos", options=["QB", "RB", "WR", "TE", "OT", "IOL", "EDGE", "IDL",
                                                               "LB", "CB", "S", "K", "P"])})
    if st.button("💾 Save my board", type="primary"):
        out = edited.dropna(subset=["name", "pos"]).copy()
        out["school"] = out["school"].fillna("Unknown")
        out = out.sort_values("rank", na_position="last").reset_index(drop=True)
        out["rank"] = range(1, len(out) + 1)
        out.to_csv(path, index=False)
        _save_and_reload(f"Saved your board ({len(out)} players).")


def _bios(world) -> None:
    path = ds.DATA / "prospect_bios.csv"
    st.markdown("Hand-maintained heights/weights and injury notes. These always win over the live ESPN roster data. "
                "Severity sets how far an injured player slides on CPU boards: **major** (~30% lower plus more "
                "team-to-team variance), **moderate** (slight), **minor** (cosmetic).")
    bios = pd.read_csv(path, dtype=str).fillna("")
    names = world.board[~world.board["filler"]]["name"].tolist()
    edited = st.data_editor(bios, num_rows="dynamic", hide_index=True, width="stretch", height=420,
                            column_config={
                                "name": st.column_config.SelectboxColumn("Player", options=sorted(set(names) | set(bios["name"]))),
                                "injury_severity": st.column_config.SelectboxColumn(
                                    "Severity", options=["", "minor", "moderate", "major"]),
                                "injury_note": st.column_config.TextColumn("Injury note", width="large")})
    if st.button("💾 Save bios", type="primary"):
        edited.fillna("").to_csv(path, index=False)
        _save_and_reload("Bios saved.")
