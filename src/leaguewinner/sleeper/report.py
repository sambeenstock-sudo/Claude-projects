"""Render the league advice as a self-contained, phone-friendly HTML page."""
from __future__ import annotations

from html import escape

import pandas as pd

from leaguewinner.sleeper.league import League

CSS = """
/* Layout: one narrow reading column; summary first (your team), then actions (trades, waivers),
   then the league table. Scoreboard-style condensed headings over a quiet body face. */
:root {
  --bg: #f6f7f4; --surface: #ffffff; --fg: #17201b; --muted: #5d6a62; --line: #dde3dc;
  --accent: #1f6f4a; --accent-soft: #e3f0e8;
  --good: #1f7a4d; --warn: #9a6a00; --cool: #3c5a8a;
  --good-bg: #e2f2e9; --warn-bg: #f7eccd; --cool-bg: #e3e9f4;
  --bad: #b23b2a;
  --display: "Barlow Condensed", "Arial Narrow", system-ui, sans-serif;
  --body: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #111613; --surface: #182019; --fg: #e7ece8; --muted: #9aa79f; --line: #2a352d;
  --accent: #6fcf9a; --accent-soft: #1d3326;
  --good: #7fd6a3; --warn: #e3b75a; --cool: #9db7e6;
  --good-bg: #1c3427; --warn-bg: #3a2f14; --cool-bg: #1e2a40; --bad: #f08a78; color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #111613; --surface: #182019; --fg: #e7ece8; --muted: #9aa79f; --line: #2a352d;
  --accent: #6fcf9a; --accent-soft: #1d3326;
  --good: #7fd6a3; --warn: #e3b75a; --cool: #9db7e6;
  --good-bg: #1c3427; --warn-bg: #3a2f14; --cool-bg: #1e2a40; --bad: #f08a78; color-scheme: dark }
body { background: var(--bg); color: var(--fg); font-family: var(--body); font-size: 15px; line-height: 1.5;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }
main { max-width: 760px; margin: 0 auto; padding-block: 24px 48px; display: grid; gap: 32px; }
h1, h2, h3 { font-family: var(--display); font-weight: 700; letter-spacing: .01em; text-wrap: balance; margin: 0; }
h1 { font-size: 2.1rem; line-height: 1.05; }
h2 { font-size: 1.5rem; text-transform: uppercase; letter-spacing: .04em; }
h3 { font-size: 1.15rem; }
p { margin: 0; }
.sub { color: var(--muted); }
.eyebrow { font-size: .75rem; text-transform: uppercase; letter-spacing: .08em; color: var(--muted); font-weight: 600; }
section { display: grid; gap: 12px; min-width: 0; }
.alert { background: var(--warn-bg); color: var(--fg); border-left: 4px solid var(--warn); padding: 10px 12px; border-radius: 6px; }
.pill { display: inline-block; font-size: .72rem; font-weight: 700; text-transform: uppercase; letter-spacing: .06em;
  padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
.contender { background: var(--good-bg); color: var(--good); }
.middle { background: var(--warn-bg); color: var(--warn); }
.rebuilder { background: var(--cool-bg); color: var(--cool); }
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
.stat { background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; }
.stat b { display: block; font-family: var(--display); font-size: 1.6rem; line-height: 1.1; font-variant-numeric: tabular-nums; }
.bars { display: grid; gap: 6px; }
.bar { display: grid; grid-template-columns: 2.5rem 1fr 3.5rem; align-items: center; gap: 8px; font-variant-numeric: tabular-nums; }
.track { position: relative; height: 10px; background: var(--line); border-radius: 5px; }
.track span { position: absolute; top: 0; bottom: 0; border-radius: 5px; }
.track .mid { position: absolute; left: 50%; top: -3px; bottom: -3px; width: 2px; background: var(--muted); }
.neg { color: var(--bad); } .pos { color: var(--good); }
.trades { display: grid; gap: 10px; }
.trade { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; display: grid; gap: 8px; }
.trade header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px; justify-content: space-between; }
.swap { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.swap div { min-width: 0; }
.swap .lbl { font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; color: var(--muted); font-weight: 700; }
.swap .get .lbl { color: var(--accent); }
.why { font-size: .88rem; color: var(--muted); }
.num { font-variant-numeric: tabular-nums; }
.tablewrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); }
table { border-collapse: collapse; width: 100%; font-size: .88rem; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--line); white-space: nowrap; }
th { font-size: .72rem; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); font-weight: 700; }
tr:last-child td { border-bottom: 0; }
tr.me td { background: var(--accent-soft); }
td.r, th.r { text-align: right; }
ul.notes { margin: 0; padding-left: 1.1rem; color: var(--muted); font-size: .85rem; display: grid; gap: 4px; }
@media (max-width: 480px) { .swap { grid-template-columns: 1fr; } h1 { font-size: 1.8rem; } }
"""


def _pill(status: str) -> str:
    return f'<span class="pill {escape(status)}">{escape(status)}</span>'


def _fmt(v: float) -> str:
    return f"{v:,.0f}"


def _bar(label: str, frac: float) -> str:
    """Diverging bar around the league average (frac = -0.5..+0.5 clipped)."""
    f = max(-0.5, min(0.5, frac))
    left = 50 if f >= 0 else 50 + f * 100
    width = abs(f) * 100
    color = "var(--good)" if f >= 0 else "var(--bad)"
    cls = "pos" if f >= 0 else "neg"
    return (f'<div class="bar"><b>{label}</b><div class="track"><span style="left:{left:.1f}%;'
            f'width:{width:.1f}%;background:{color}"></span><i class="mid"></i></div>'
            f'<span class="{cls}" style="text-align:right">{frac:+.0%}</span></div>')


def render(lg: League, my_rid: int, trades: pd.DataFrame, waivers: pd.DataFrame,
           drops: pd.DataFrame, max_trades: int = 8, max_waivers: int = 8) -> str:
    t = lg.teams
    me = t.loc[my_rid]
    roster = lg.roster(my_rid)
    picks = lg.picks[lg.picks["owner"] == my_rid].sort_values("dyn_value", ascending=False)
    deadline_note = ""
    if lg.week >= lg.trade_deadline:
        deadline_note = (f'<p class="alert"><b>Trade deadline: week {lg.trade_deadline}.</b> It is week '
                         f'{lg.week}, so check in Sleeper whether trades are still open. If they have '
                         f'closed, treat these as offseason targets.</p>')

    status_line = {
        "rebuilder": "You can't realistically make the playoffs, so the advice favors future value: "
                     "sell veterans who help contenders now, for younger players and picks. Your side "
                     "of every trade is valued two seasons out, with age curves and injury history, "
                     "and no idea makes your roster older or adds an injured veteran.",
        "contender": "You're in the playoff hunt, so the advice favors points over the rest of the season.",
        "middle": "You're on the bubble; the advice balances points now with future value.",
    }[me["status"]]

    top = roster.nlargest(6, "dyn_value")
    top_html = ", ".join(f"{escape(r.name)} ({r.pos})" for r in top.itertuples())
    pick_html = ", ".join(escape(x) for x in picks.head(6)["label"])

    trade_cards = []
    for r in trades.head(max_trades).itertuples():
        trade_cards.append(f"""
<article class="trade">
  <header><h3>{escape(r.partner)}</h3>{_pill(r.partner_status)}</header>
  <div class="swap">
    <div class="give"><div class="lbl">You give</div>{escape(r.give)}<div class="sub num">value {_fmt(r.give_raw)}</div></div>
    <div class="get"><div class="lbl">You get</div>{escape(r.get)}<div class="sub num">value {_fmt(r.get_raw)}</div></div>
  </div>
  <p class="why">{escape(r.why[0].upper() + r.why[1:])}.</p>
</article>""")
    trades_html = "".join(trade_cards) or '<p class="sub">No trades found that help both sides and are within 15% on value.</p>'

    w_rows = "".join(
        f"<tr><td>{escape(r.add)}</td><td>{r.pos}</td><td>{escape(str(r.team))}</td>"
        f"<td class='r'>{'' if pd.isna(r.age) else int(r.age)}</td><td class='r'>{_fmt(r.dyn_value)}</td>"
        f"<td class='r'>{r.proj_ppg:.1f}</td><td>{escape(r.injury if isinstance(r.injury, str) else '')}</td>"
        f"<td class='r'>{_fmt(r.trending_adds) if r.trending_adds else ''}</td><td>{escape(r.drop)}</td></tr>"
        for r in waivers.head(max_waivers).itertuples())

    d_rows = "".join(
        f"<tr><td>{escape(r.player)}</td><td>{r.pos}</td><td class='r'>{_fmt(r.dyn_value)}</td>"
        f"<td class='r'>{r.ros_points:.0f}</td></tr>" for r in drops.itertuples())

    order = t.sort_values(["wins", "points_for"], ascending=False)
    ros_rank = t["ros_lineup"].rank(ascending=False, method="min").astype(int)
    l_rows = "".join(
        f"<tr class='{'me' if rid == my_rid else ''}'><td>{escape(r.team_name)}</td>"
        f"<td class='r'>{r.wins}-{r.losses}</td><td>{_pill(r.status)}</td>"
        f"<td class='r'>{ros_rank[rid]}</td><td class='r'>{r.dyn_rank}</td>"
        f"<td class='r'>{r.avg_age_top10:.1f}</td>"
        f"<td>{'/'.join(p for p in ('QB', 'RB', 'WR', 'TE') if r[f'{p}_need'] < -0.1) or '—'}</td>"
        f"<td>{'/'.join(p for p in ('QB', 'RB', 'WR', 'TE') if r[f'{p}_need'] > 0.1) or '—'}</td></tr>"
        for rid, r in order.iterrows())

    bars = "".join(_bar(p, me[f"{p}_need"]) for p in ("QB", "RB", "WR", "TE"))
    notes = "".join(f"<li>{escape(n)}</li>" for n in lg.notes + [
        "Dynasty values: DynastyProcess / FantasyPros consensus "
        + ("superflex/2-QB" if lg.superflex else "1-QB") + " values, refreshed weekly.",
        "Rest-of-season points: this season's stats under your league's scoring, weighted toward the "
        "last 3 games, adjusted for injury designations and bye weeks.",
        "When you're rebuilding, trades offer only healthy veterans (26+ or about to lose value to age) "
        "and ask contenders only for bench players, taxi players and draft picks, never a current "
        "starter or one of their top QBs.",
        "Trades must help both teams by their own goals (contenders want points now, rebuilders want "
        "future value) and be within 15% on consensus value. They're starting points for an offer, "
        "not predictions of what a manager will accept.",
        "Rebuild lens (your side when rebuilding): value two seasons out. Running backs lose about 12% "
        "a year after 25, wide receivers and tight ends about 8% after 27-28, and quarterbacks 5% after 30 "
        "(faster after 34). Each game missed over the last two seasons costs 2% (up to 30%), and current "
        "IR costs 12%.",
        "Kickers and defenses aren't evaluated.",
    ])

    return f"""<title>{escape(lg.name)}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;600;700&display=swap">
<style>{CSS}</style>
<main>
<header style="display:grid;gap:6px">
  <p class="eyebrow">Dynasty league report · {lg.season} week {lg.week}</p>
  <h1>{escape(lg.name)}</h1>
  <p class="sub">{lg.n_teams} teams · {'2 QB' if lg.superflex else '1 QB'} · {escape(me['team_name'])} ({escape(me['manager'])})</p>
</header>
{deadline_note}
<section>
  <h2>Your team</h2>
  <div class="stats">
    <div class="stat"><span class="eyebrow">Record</span><b>{me['wins']}-{me['losses']}</b></div>
    <div class="stat"><span class="eyebrow">Status</span><b style="font-size:1.1rem;padding-top:6px">{_pill(me['status'])}</b></div>
    <div class="stat"><span class="eyebrow">Dynasty value rank</span><b>{me['dyn_rank']} of {lg.n_teams}</b></div>
    <div class="stat"><span class="eyebrow">Rest-of-season lineup</span><b>{ros_rank[my_rid]} of {lg.n_teams}</b></div>
  </div>
  <p>{status_line}</p>
  <div class="bars" aria-label="Starters' projected points per game vs league average">
    <p class="eyebrow">Starters vs league average (projected points per game)</p>
    {bars}
  </div>
  <p><b>Most valuable players:</b> {top_html}</p>
  <p><b>Top picks owned:</b> {pick_html}</p>\n  <p class="sub">You own {int((picks["round"] == 1).sum())} first-round and {int((picks["round"] == 2).sum())} second-round picks from 2027-2029.</p>
</section>
<section>
  <h2>{'Sell your veterans' if me['status'] == 'rebuilder' else 'Trade ideas'}</h2>
  <p class="sub">{'Veterans who help a contender now, for picks and young players. Partners never give up a current starter or one of their top QBs. ' if me['status'] == 'rebuilder' else ''}Ranked by how much they help you. Ages follow each name; "value" is the consensus dynasty value the other manager will see.</p>
  <div class="trades">{trades_html}</div>
</section>
<section>
  <h2>Waiver adds</h2>
  <p class="sub">Free agents that improve your team most after dropping the suggested player. "Adds" is how many Sleeper users added him in the last 48 hours.</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Player</th><th>Pos</th><th>Team</th><th class="r">Age</th><th class="r">Value</th><th class="r">Proj pts/g</th><th>Injury</th><th class="r">Adds</th><th>Drop</th></tr></thead>
    <tbody>{w_rows or '<tr><td colspan="9">No free agent improves your team right now.</td></tr>'}</tbody>
  </table></div>
  <p class="eyebrow">Your easiest drops</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Player</th><th>Pos</th><th class="r">Value</th><th class="r">ROS pts</th></tr></thead>
    <tbody>{d_rows}</tbody>
  </table></div>
</section>
<section>
  <h2>League</h2>
  <div class="tablewrap"><table>
    <thead><tr><th>Team</th><th class="r">W-L</th><th>Status</th><th class="r">ROS rank</th><th class="r">Dynasty rank</th><th class="r">Core age</th><th>Weak at</th><th>Strong at</th></tr></thead>
    <tbody>{l_rows}</tbody>
  </table></div>
  <p class="sub">ROS rank: projected starting-lineup points for the rest of the season. Core age: average age of each team's 10 most valuable players.</p>
</section>
<section>
  <h2>How this works</h2>
  <ul class="notes">{notes}</ul>
</section>
</main>
"""
