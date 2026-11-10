"""Shared UI helpers: cached data, team badges, navigation."""
from __future__ import annotations

import streamlit as st

from sim.world import World, load_world


@st.cache_data(ttl=6 * 3600, show_spinner="Loading live NFL data (standings, rosters, snaps)…")
def _cached_world(refresh: bool) -> World:
    return load_world(refresh=refresh)


def get_world() -> World:
    try:
        return _cached_world(True)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Couldn't load data: {exc}")
        st.stop()


def refresh_data() -> None:
    _cached_world.clear()


def engine():
    return st.session_state.get("engine")


def goto(page: str) -> None:
    # The nav radio owns st.session_state.page, so stage the target and apply it before the radio renders.
    st.session_state.nav_target = page
    st.rerun()


def team_label(world: World, t: str) -> str:
    return f"{t} — {world.meta.set_index('team').at[t, 'name']}"


def colors(world: World, t: str) -> tuple[str, str]:
    m = world.meta.set_index("team")
    return m.at[t, "primary"], m.at[t, "secondary"]


def banner(world: World, t: str, title: str, subtitle: str = "") -> None:
    p, s = colors(world, t)
    st.markdown(
        f"""<div style="background:{p};border-bottom:6px solid {s};border-radius:10px;padding:14px 20px;
        margin-bottom:12px;color:white"><div style="font-size:0.9rem;opacity:.85">{subtitle}</div>
        <div style="font-size:1.7rem;font-weight:700">{title}</div></div>""",
        unsafe_allow_html=True)


def sidebar_status() -> None:
    try:
        w = _cached_world(True)
    except Exception:  # noqa: BLE001
        return
    live = all(v == "live" for v in w.status.values())
    st.caption(("🟢 Live data" if live else "🟡 Using cached data") + " · nflverse")
    with st.expander("Data sources"):
        for k, v in w.status.items():
            st.write(f"- {k}: **{v}**")
        st.write(f"- big board: {len(w.board)} prospects")
        if st.button("Refresh live data"):
            refresh_data()
            st.rerun()
    e = engine()
    if e is not None:
        st.divider()
        if e.is_complete():
            st.success("Draft complete")
        else:
            p = e.current_pick()
            st.write(f"**On the clock:** {p.owner} (#{p.overall})")
            st.progress(e.idx / len(e.order), text=f"Pick {e.idx + 1} of {len(e.order)}")
