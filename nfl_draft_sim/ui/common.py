"""Shared UI helpers: cached data, styling, logos, banners, pick cards, navigation."""
from __future__ import annotations

import html

import streamlit as st

from sim.world import World, load_world

POS_COLORS = {"QB": "#E03A3E", "RB": "#F28C28", "WR": "#F5C518", "TE": "#9BC53D", "OT": "#2EC4B6",
              "IOL": "#3A86FF", "EDGE": "#B5179E", "IDL": "#7209B7", "LB": "#4361EE", "CB": "#06D6A0",
              "S": "#118AB2", "K": "#8D99AE", "P": "#8D99AE"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Inter:wght@400;600;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
h1, h2, h3, h4 { font-family: 'Oswald', sans-serif !important; letter-spacing: .5px; text-transform: uppercase; }
[data-testid="stSidebar"] { background: linear-gradient(180deg,#121a2e 0%,#0b0f1a 100%); }
div[data-testid="stMetric"] { background:#171e30; border:1px solid #26304a; border-radius:12px; padding:10px 14px; }

/* ---------- hero ---------- */
.hero { position:relative; overflow:hidden; border-radius:18px; padding:30px 34px; margin-bottom:18px;
  background: linear-gradient(120deg,#0b2265,#a71930,#013369,#d50a0a); background-size:300% 300%;
  animation: shimmer 14s ease infinite; box-shadow: 0 10px 30px rgba(0,0,0,.35); }
.hero h1 { color:#fff; margin:0; font-size:2.6rem; line-height:1.05; }
.hero p { color:rgba(255,255,255,.85); margin:.4rem 0 0 0; font-size:1.05rem; }
.hero img { position:absolute; right:30px; top:50%; transform:translateY(-50%); height:120px; opacity:.95;
  filter: drop-shadow(0 6px 14px rgba(0,0,0,.4)); }
@keyframes shimmer { 0%{background-position:0% 50%} 50%{background-position:100% 50%} 100%{background-position:0% 50%} }

/* ---------- on-the-clock banner ---------- */
.otc { display:flex; align-items:center; gap:22px; border-radius:16px; padding:16px 24px; margin-bottom:12px;
  color:#fff; box-shadow:0 8px 24px rgba(0,0,0,.35); animation: fadein .45s ease; }
.otc img { height:86px; width:86px; object-fit:contain; filter: drop-shadow(0 4px 10px rgba(0,0,0,.45));
  background: rgba(255,255,255,.12); border-radius:50%; padding:6px; }
.otc .sub { font-size:.9rem; opacity:.9; letter-spacing:.4px; }
.otc .title { font-family:'Oswald',sans-serif; font-size:2.1rem; font-weight:700; line-height:1.1; }
.otc .badge { margin-left:auto; font-family:'Oswald',sans-serif; font-weight:700; letter-spacing:1px;
  padding:8px 16px; border-radius:999px; background:rgba(255,255,255,.95); color:#111; white-space:nowrap; }
.otc .badge.live { background:#E03A3E; color:#fff; animation: pulse 1.6s infinite; }
@keyframes pulse { 0%{box-shadow:0 0 0 0 rgba(224,58,62,.75)} 70%{box-shadow:0 0 0 16px rgba(224,58,62,0)}
  100%{box-shadow:0 0 0 0 rgba(224,58,62,0)} }
@keyframes fadein { from{opacity:0; transform:translateY(-6px)} to{opacity:1; transform:none} }

/* ---------- pick ticker ---------- */
.ticker { display:flex; gap:10px; overflow-x:auto; padding:4px 2px 10px 2px; margin-bottom:6px; }
.ticker::-webkit-scrollbar { height:6px; } .ticker::-webkit-scrollbar-thumb { background:#2a3550; border-radius:3px; }
.pc { flex:0 0 auto; min-width:210px; background:#171e30; border:1px solid #26304a; border-left:5px solid var(--tc);
  border-radius:12px; padding:8px 12px; display:flex; gap:10px; align-items:center; transition: transform .15s; }
.pc:hover { transform: translateY(-3px); }
.pc.new { animation: slidein .5s ease; }
.pc .num { font-family:'Oswald',sans-serif; font-size:1.25rem; color:#9aa6c4; min-width:34px; }
.pc img.t { height:30px; width:30px; object-fit:contain; }
.pc .nm { font-weight:700; font-size:.92rem; color:#fff; line-height:1.1; }
.pc .meta { font-size:.75rem; color:#9aa6c4; display:flex; align-items:center; gap:5px; margin-top:2px; }
.pc .meta img { height:16px; width:16px; object-fit:contain; }
.pc.you { box-shadow: 0 0 0 2px #F5C518 inset; }
@keyframes slidein { from{opacity:0; transform:translateX(-24px)} to{opacity:1; transform:none} }

/* ---------- big "pick is in" card ---------- */
.big { display:flex; align-items:center; gap:22px; border-radius:18px; padding:18px 24px; margin:8px 0 14px 0;
  color:#fff; animation: pop .45s cubic-bezier(.2,1.4,.4,1); box-shadow:0 10px 28px rgba(0,0,0,.4); }
.big .k { font-family:'Oswald',sans-serif; letter-spacing:2px; font-size:.85rem; opacity:.85; }
.big .nm { font-family:'Oswald',sans-serif; font-size:2.2rem; font-weight:700; line-height:1.05; }
.big .meta { display:flex; align-items:center; gap:8px; font-size:1rem; opacity:.95; margin-top:4px; }
.big img.t { height:78px; width:78px; object-fit:contain; filter: drop-shadow(0 4px 10px rgba(0,0,0,.45)); }
.big img.s { height:58px; width:58px; object-fit:contain; margin-left:auto; background:rgba(255,255,255,.9);
  border-radius:12px; padding:6px; }
@keyframes pop { from{opacity:0; transform:scale(.92)} to{opacity:1; transform:none} }

.chip { display:inline-block; padding:1px 8px; border-radius:999px; font-size:.75rem; font-weight:800;
  color:#111; background:var(--pc); }
.offer { border-radius:14px; padding:14px 18px; background:#171e30; border:1px solid #2a3550;
  border-left:6px solid var(--tc); margin-bottom:8px; animation: fadein .4s ease; }
.offer .hd { display:flex; align-items:center; gap:12px; font-weight:800; font-size:1.05rem; color:#fff; }
.offer .hd img { height:40px; width:40px; object-fit:contain; }
.offer .ring { margin-left:auto; font-size:1.4rem; animation: ring 1.2s ease-in-out infinite; }
@keyframes ring { 0%,100%{transform:rotate(0)} 10%,30%{transform:rotate(-14deg)} 20%,40%{transform:rotate(14deg)} 50%{transform:rotate(0)} }
.logostrip { display:grid; grid-template-columns: repeat(16, 1fr); gap:6px; margin:6px 0 14px 0; }
.logostrip div { background:#171e30; border:1px solid #26304a; border-radius:10px; padding:6px 2px 4px 2px;
  text-align:center; font-size:.7rem; color:#9aa6c4; transition: transform .15s; }
.logostrip div:hover { transform: translateY(-3px) scale(1.05); }
.logostrip div.mine { border-color:#F5C518; box-shadow:0 0 0 1px #F5C518 inset; }
.logostrip img { height:30px; width:30px; object-fit:contain; display:block; margin:0 auto 2px auto; }
.grade { font-family:'Oswald',sans-serif; font-weight:700; font-size:3.2rem; line-height:1; padding:10px 22px;
  border-radius:16px; background:#fff; display:inline-block; animation: pop .6s cubic-bezier(.2,1.4,.4,1); }
.prospect { display:flex; gap:20px; align-items:flex-start; background:#171e30; border:1px solid #2a3550;
  border-radius:16px; padding:16px 20px; margin:6px 0 10px 0; animation: fadein .35s ease; }
.prospect img.s { height:84px; width:84px; object-fit:contain; background:rgba(255,255,255,.92); border-radius:14px; padding:8px; }
.prospect .nm { font-family:'Oswald',sans-serif; font-size:1.9rem; font-weight:700; color:#fff; line-height:1.05; }
.prospect .sub { color:#9aa6c4; margin-top:2px; display:flex; gap:8px; align-items:center; }
.prospect .stats { display:flex; gap:10px; margin-top:10px; flex-wrap:wrap; }
.prospect .stat { background:#0f1524; border:1px solid #26304a; border-radius:10px; padding:6px 12px; min-width:74px; }
.prospect .stat b { display:block; font-size:1.15rem; color:#fff; } .prospect .stat span { font-size:.72rem; color:#8a96b4; text-transform:uppercase; letter-spacing:.5px; }
.inj { margin-top:10px; border-radius:10px; padding:8px 12px; font-size:.9rem; }
.inj.major { background:rgba(224,58,62,.18); border:1px solid #E03A3E; color:#ffb3b5; }
.inj.moderate { background:rgba(245,166,35,.15); border:1px solid #F5A623; color:#ffd89a; }
.inj.minor { background:rgba(245,197,24,.10); border:1px solid #8a7a2a; color:#f3e3a0; }
.inj.none { background:rgba(6,214,160,.08); border:1px solid #1f6b58; color:#9fe8cf; }
.clock { display:flex; align-items:center; gap:16px; background:#171e30; border:1px solid #2a3550;
  border-radius:14px; padding:10px 18px; margin-bottom:10px; }
.clock .t { font-family:'Oswald',sans-serif; font-size:2rem; font-weight:700; color:#fff; min-width:120px; }
.clock .bar { flex:1; height:10px; background:#0f1524; border-radius:6px; overflow:hidden; }
.clock .bar div { height:100%; background:linear-gradient(90deg,#06D6A0,#F5C518); transition:width 1s linear; }
.clock .l { color:#8a96b4; font-size:.8rem; }
.clock.low .bar div { background:#F5A623; } .clock.low .t { color:#F5C518; }
.clock.urgent { border-color:#E03A3E; animation: pulse 1s infinite; } .clock.urgent .t { color:#ff6b6e; }
.clock.urgent .bar div { background:#E03A3E; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


@st.cache_data(ttl=6 * 3600, show_spinner="Loading live NFL data (standings, rosters, snaps)…")
def _cached_world(refresh: bool) -> World:
    return load_world(refresh=refresh)


@st.cache_data(ttl=6 * 3600, show_spinner="Simulating the rest of the season 4,000 times…")
def get_projection(games, meta):
    from sim.projection import project_season
    return project_season(games, meta)


ORDER_MODES = {
    "current": "Current standings (as of today, NFL tiebreakers)",
    "projected": "Projected final order (most likely, from 4,000 season sims)",
    "simulated": "Simulate the rest of the season (one random outcome)",
    "current_playoffs": "Current standings, playoff teams moved to 19–32",
}


def draft_order_for(world: World, mode: str, seed: int = 2027) -> list[str]:
    if mode in ("projected", "simulated"):
        proj = get_projection(world.games, world.meta)
        return proj.expected_order() if mode == "projected" else proj.simulated_order(seed)
    order, _ = world.standings().draft_order(mode == "current_playoffs")
    return order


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


# ------------------------------------------------------------------------------------------- team helpers
def _meta(world: World):
    return world.meta.set_index("team")


def team_label(world: World, t: str) -> str:
    return f"{t} — {_meta(world).at[t, 'name']}"


def colors(world: World, t: str) -> tuple[str, str]:
    m = _meta(world)
    return m.at[t, "primary"], m.at[t, "secondary"]


def team_logo(world: World, t: str) -> str:
    return str(_meta(world).at[t, "logo"])


def _bg(world: World, t: str) -> str:
    p, s = colors(world, t)
    return f"linear-gradient(110deg, {p} 0%, {p} 55%, {s} 140%)"


def esc(x) -> str:
    return html.escape(str(x))


def pos_chip(pos: str) -> str:
    return f'<span class="chip" style="--pc:{POS_COLORS.get(pos, "#8D99AE")}">{esc(pos)}</span>'


def _img(url, cls: str = "") -> str:
    if not url or str(url) == "nan":
        return ""
    return f'<img class="{cls}" src="{esc(url)}" loading="lazy" onerror="this.style.display=\'none\'">'


# ------------------------------------------------------------------------------------------- components
def hero(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="hero"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p>'
                f'{_img("https://a.espncdn.com/i/teamlogos/leagues/500/nfl.png")}</div>', unsafe_allow_html=True)


def banner(world: World, t: str, title: str, subtitle: str = "", badge: str = "", live: bool = False) -> None:
    b = f'<div class="badge {"live" if live else ""}">{esc(badge)}</div>' if badge else ""
    st.markdown(
        f'<div class="otc" style="background:{_bg(world, t)}">{_img(team_logo(world, t))}'
        f'<div><div class="sub">{esc(subtitle)}</div><div class="title">{esc(title)}</div></div>{b}</div>',
        unsafe_allow_html=True)


def pick_card_html(world: World, sel, logo: str | None, new: bool = False) -> str:
    p, _ = colors(world, sel.team)
    cls = "pc" + (" new" if new else "") + (" you" if sel.by_user else "")
    return (f'<div class="{cls}" style="--tc:{p}"><div class="num">{sel.overall}</div>'
            f'{_img(team_logo(world, sel.team), "t")}<div><div class="nm">{esc(sel.name)}</div>'
            f'<div class="meta">{pos_chip(sel.pos)}{_img(logo)}{esc(sel.school)}</div></div></div>')


def ticker(world: World, e, n: int = 12) -> None:
    sels = list(reversed(e.selections[-n:]))
    if not sels:
        return
    cards = "".join(pick_card_html(world, s, e.board.at[s.pid, "logo"], new=(i == 0)) for i, s in enumerate(sels))
    st.markdown(f'<div class="ticker">{cards}</div>', unsafe_allow_html=True)


def big_pick_html(world: World, sel, logo: str | None) -> str:
    return (f'<div class="big" style="background:{_bg(world, sel.team)}">{_img(team_logo(world, sel.team), "t")}'
            f'<div><div class="k">THE PICK IS IN · ROUND {sel.round} · #{sel.overall}</div>'
            f'<div class="nm">{esc(sel.name)}</div><div class="meta">{pos_chip(sel.pos)} {esc(sel.school)}'
            f' · board #{sel.rank}</div></div>{_img(logo, "s")}</div>')


INJURY_ICON = {"major": "🚑", "moderate": "🩹", "minor": "⚠️"}


def projected_round(rank: int) -> str:
    for cut, label in ((12, "Top 12"), (32, "Round 1"), (64, "Round 2"), (100, "Round 3"), (180, "Day 3 (R4–5)")):
        if rank <= cut:
            return label
    return "Day 3 (R6–7)"


def prospect_card_html(row) -> str:
    def val(c):
        v = row.get(c, "") if hasattr(row, "get") else ""
        return "" if v is None or str(v) in ("nan", "None") else str(v)
    ht, wt, cls = val("height"), val("weight"), val("class_year")
    n = int(row.get("n_boards", 1) or 1)
    rng = (f"range #{int(row['best'])}–#{int(row['worst'])} across {n} boards" if n > 1
           else "1 board (add more in Big Board Lab)")
    stats = "".join(f'<div class="stat"><b>{esc(v or "—")}</b><span>{k}</span></div>' for k, v in (
        ("Height", ht), ("Weight", f"{wt} lbs" if wt else ""), ("Class", cls),
        ("Consensus", f"#{int(row['rank'])}"), ("Projection", projected_round(int(row["rank"])))))
    sev, note = val("injury_severity"), val("injury_note")
    if note:
        inj = f'<div class="inj {esc(sev or "moderate")}">{INJURY_ICON.get(sev, "🩹")} <b>Injury:</b> {esc(note)}</div>'
    else:
        inj = '<div class="inj none">✅ No injuries reported in our sources</div>'
    filler = ('<div class="inj minor">Placeholder prospect (no real player data). Import more boards to replace '
              'these.</div>') if bool(row.get("filler", False)) else ""
    return (f'<div class="prospect">{_img(row.get("logo"), "s")}<div style="flex:1"><div class="nm">{esc(row["name"])}</div>'
            f'<div class="sub">{pos_chip(row["pos"])} {esc(row["school"])} · {esc(rng)}</div>'
            f'<div class="stats">{stats}</div>{inj}{filler}</div></div>')


def logo_strip(world: World, teams: list[str], mine: set[str] | None = None, labels: list[str] | None = None) -> None:
    mine = mine or set()
    cells = "".join(
        f'<div class="{"mine" if t in mine else ""}" title="{esc(team_label(world, t))}">{_img(team_logo(world, t))}'
        f'{esc(labels[i] if labels else t)}</div>' for i, t in enumerate(teams))
    st.markdown(f'<div class="logostrip">{cells}</div>', unsafe_allow_html=True)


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
            st.markdown(f'<div style="display:flex;align-items:center;gap:10px">{_img(team_logo(w, p.owner))}'
                        f'<div><b>On the clock</b><br>{esc(p.owner)} · #{p.overall}</div></div>'
                        .replace("<img ", '<img style="height:36px;width:36px" '), unsafe_allow_html=True)
            st.progress(e.idx / len(e.order), text=f"Pick {e.idx + 1} of {len(e.order)}")
