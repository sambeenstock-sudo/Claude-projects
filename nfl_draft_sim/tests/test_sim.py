"""Unit tests for standings/tiebreakers, picks, trades, engine flow and grading.

Synthetic fixtures keep these tests independent of live data; one integration
test uses the cached nflverse snapshot in data/cache/ when present.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sim import data_sources as ds  # noqa: E402
from sim.engine import DraftEngine, Settings  # noqa: E402
from sim.grading import letter, pick_score, team_report  # noqa: E402
from sim.picks import build_picks  # noqa: E402
from sim.standings import Standings  # noqa: E402
from sim.trade_ai import TradeProposal  # noqa: E402
from sim.trade_value import pick_value, value_to_pick  # noqa: E402

META = ds.load_team_meta()
TEAMS = list(META["team"])


def _game(week, away, as_, home, hs):
    return {"game_id": f"{week}{away}{home}", "season": 2026, "week": week, "gameday": "", "away_team": away,
            "away_score": as_, "home_team": home, "home_score": hs}


def _base_games():
    """Every team plays one filler game vs. a fixed partner so all have records."""
    rows = []
    for i in range(0, 32, 2):
        rows.append(_game(1, TEAMS[i], 10, TEAMS[i + 1], 20))
    return rows


# ------------------------------------------------------------------------------------------------ standings
def test_division_tiebreak_head_to_head():
    # BUF and MIA (AFC East) both 1-1; MIA beat BUF head-to-head -> MIA ranks higher.
    rows = [_game(1, "BUF", 10, "MIA", 20), _game(2, "BUF", 30, "LV", 0), _game(2, "MIA", 0, "KC", 30)]
    s = Standings(pd.DataFrame(rows), META)
    assert s.pct("BUF") == s.pct("MIA") == 0.5
    assert s.div_order["AFC East"].index("MIA") < s.div_order["AFC East"].index("BUF")


def test_draft_order_worst_first_and_sos_tiebreak():
    rows = _base_games()
    s = Standings(pd.DataFrame(rows), META)
    order, expl = s.draft_order()
    # All home teams won; all away teams (losers) pick before all winners.
    losers = {TEAMS[i] for i in range(0, 32, 2)}
    assert set(order[:16]) == losers
    # Within the tied losers, lower SOS picks first.
    sos = [s.sos(t) for t in order[:16]]
    assert sos == sorted(sos)


def test_three_way_wildcard_sweep_rule():
    # NE beat NYJ and MIA; no other games among them -> NE wins on head-to-head sweep.
    rows = [_game(1, "NYJ", 0, "NE", 7), _game(2, "MIA", 0, "NE", 7), _game(3, "NE", 0, "BUF", 7),
            _game(1, "MIA", 7, "LV", 0), _game(2, "NYJ", 7, "KC", 0), _game(3, "NYJ", 7, "DEN", 0),
            _game(3, "MIA", 7, "LAC", 0)]
    s = Standings(pd.DataFrame(rows), META)
    best, reason = s.pick_best(["NE", "NYJ", "MIA"], "wildcard")
    assert best == "NE" and reason == "head-to-head"


def test_live_snapshot_standings_if_cached():
    if not (ds.CACHE / "games.csv").exists():
        pytest.skip("no cached games")
    games, _ = ds.load_games(refresh=False)
    s = Standings(games, META)
    order, _ = s.draft_order()
    assert len(order) == 32 and len(set(order)) == 32
    pcts = [s.pct(t) for t in order]
    assert pcts == sorted(pcts)
    seeds = s.table().groupby("conference")["seed"].apply(sorted)
    assert all(list(v) == list(range(1, 17)) for v in seeds)


# ------------------------------------------------------------------------------------------------ picks
def test_build_picks_trades_and_comp():
    order = TEAMS[:]  # ARI picks 1st ...
    trades = pd.DataFrame([
        {"year": 2027, "round": 1, "original_team": "ATL", "new_owner": "BAL", "condition": "", "note": ""},
        {"year": 2027, "round": 1, "original_team": "ARI", "new_owner": "CAR", "condition": "earlier_of:ARI;BUF",
         "note": ""},
        {"year": 2028, "round": 2, "original_team": "CHI", "new_owner": "DAL", "condition": "", "note": ""},
    ])
    comp = pd.DataFrame([{"team": "SEA", "round": 3, "note": ""}])
    picks = build_picks(order, trades, comp)
    cur = [p for p in picks if p.year == 2027]
    assert len(cur) == 7 * 32 + 1
    assert [p.overall for p in cur] == list(range(1, len(cur) + 1))
    by = {(p.round, p.original, p.comp): p for p in cur}
    assert by[(1, "ATL", False)].owner == "BAL"
    assert by[(1, "ARI", False)].owner == "CAR"     # ARI #1 is earlier than BUF #4
    assert by[(1, "BUF", False)].owner == "BUF"
    assert by[(3, "SEA", True)].overall == 3 * 32 + 1  # comp pick at end of round 3
    fut = [p for p in picks if p.year == 2028 and p.round == 2 and p.original == "CHI"]
    assert fut[0].owner == "DAL"


def test_pick_chart_monotonic_and_inverse():
    for chart in ("market", "analytics"):
        vals = [pick_value(p, chart) for p in range(1, 263)]
        assert all(a >= b for a, b in zip(vals, vals[1:]))
        assert value_to_pick(pick_value(40, chart), chart) == 40


def test_market_chart_matches_real_trade_ups():
    """Recent real trade-ups land within ~10-20% of the market chart (QB deals at the high end)."""
    from sim.trade_value import future_pick_value as fv
    m = "market"
    deals = [  # (value received by team moving up, value it paid)
        (pick_value(10, m), pick_value(12, m) + pick_value(84, m)),                       # 2021 PHI 12->10
        (pick_value(3, m), pick_value(12, m) + pick_value(102, m) + fv(1, 16, 1, m) + fv(1, 16, 2, m)),  # 2021 SF
        (pick_value(3, m) + pick_value(105, m),
         pick_value(12, m) + pick_value(33, m) + fv(1, 16, 1, m) + fv(3, 16, 1, m)),       # 2023 HOU 12->3
        (pick_value(11, m), pick_value(16, m) + pick_value(98, m) + pick_value(120, m)),  # 2022 NO 16->11
    ]
    for got, paid in deals:
        assert 0.85 <= paid / got <= 1.25
    # The flatter analytics chart would call the 2022 NO deal a big overpay by the team moving up.
    a = "analytics"
    assert (pick_value(16, a) + pick_value(98, a) + pick_value(120, a)) / pick_value(11, a) > 1.25


# ------------------------------------------------------------------------------------------------ engine
def _tiny_engine(user=("NYJ",), rounds=2, difficulty=0.5):
    board = pd.DataFrame({"rank": range(1, 121), "name": [f"P{i}" for i in range(1, 121)],
                          "pos": (["QB", "EDGE", "WR", "OT", "CB", "IDL", "S", "LB", "RB", "TE", "IOL", "CB"] * 10),
                          "school": ["State"] * 120, "n_boards": 1})
    board["pid"] = board["rank"].map(lambda r: f"P{r:03d}")
    rows = []
    for t in TEAMS:
        for g, n in (("QB", 2), ("RB", 2), ("WR", 4), ("TE", 2), ("OT", 3), ("IOL", 4), ("EDGE", 3), ("IDL", 3),
                     ("LB", 3), ("CB", 4), ("S", 3)):
            for k in range(n):
                rows.append({"gsis_id": f"{t}{g}{k}", "name": f"{t} {g}{k}", "team": t, "group": g,
                             "depth": k + 1, "age": 27.0, "years_exp": 4, "college": "U", "draft_number": 50,
                             "rookie_deal": False, "expiring": False, "rating": 75.0 - 5 * k,
                             "headshot_url": None, "pid": f"N{t}{g}{k}", "drafted_2027": False})
    rosters = pd.DataFrame(rows)
    rosters.loc[(rosters.group == "QB") & (rosters.depth == 1), "rating"] = 90.0   # league has good starters
    rosters.loc[(rosters.team == "NYJ") & (rosters.group == "QB"), "rating"] = 55.0  # NYJ needs a QB
    picks = build_picks(TEAMS, pd.DataFrame(columns=["year", "round", "original_team", "new_owner", "condition"]),
                        pd.DataFrame(columns=["team", "round"]))
    return DraftEngine(board, rosters, picks, META, ds.load_positional_value(), list(user),
                       Settings(rounds=rounds, difficulty=difficulty, randomness=0.0, seed=1))


def test_engine_full_flow_no_duplicates():
    e = _tiny_engine(user=())
    e.sim_to_user()
    assert e.is_complete()
    assert len(e.selections) == 64
    assert len({s.pid for s in e.selections}) == 64


def test_engine_pauses_for_user_and_user_pick():
    e = _tiny_engine()
    e.sim_to_user()
    assert e.is_user_turn() and e.current_pick().owner == "NYJ"
    pid = e.available_board().iloc[0]["pid"]
    sel = e.make_pick(pid, by_user=True)
    assert sel.team == "NYJ" and pid not in e.available
    with pytest.raises(ValueError):
        e.make_pick(pid, by_user=True) if e.is_user_turn() else e.make_pick(pid, by_user=False)


def test_need_drives_cpu_qb_pick():
    e = _tiny_engine(user=())
    e.sim_to_user()
    nyj = [s for s in e.selections if s.team == "NYJ"]
    assert nyj[0].pos == "QB"


def test_trade_fair_vs_lopsided():
    e = _tiny_engine(difficulty=0.4)
    my = next(p for p in e.team_picks("NYJ") if p.year == 2027 and p.round == 1)
    theirs = next(p for p in e.team_picks("CHI") if p.year == 2027 and p.round == 1)  # CHI picks 6th
    # Lopsided: my mid first for a top-6 pick -> rejected
    v = e.evaluate(TradeProposal("NYJ", "CHI", [my.pid], [theirs.pid]))
    assert not v.accepted
    # Overpay: add future firsts and seconds -> accepted and ownership swaps
    extra = [p.pid for p in e.team_picks("NYJ") if p.round <= 2 and p.pid != my.pid]
    v = e.propose(TradeProposal("NYJ", "CHI", [my.pid] + extra, [theirs.pid]))
    assert v.accepted
    assert e.pick_by_id[theirs.pid].owner == "NYJ" and e.pick_by_id[my.pid].owner == "CHI"
    assert len(e.trades) == 1


def test_trade_player_moves_roster_and_needs():
    e = _tiny_engine()
    pid = "NARIEDGE0"
    before = e.needs.need("NYJ", "EDGE")
    give = [p.pid for p in e.team_picks("NYJ") if p.year == 2027 and p.round == 1]
    v = e.propose(TradeProposal("NYJ", "ARI", give, [pid]))
    assert v.accepted
    assert e.player(pid)["team"] == "NYJ"
    assert e.needs.need("NYJ", "EDGE") <= before


def test_trade_validation_rejects_foreign_assets():
    e = _tiny_engine()
    foreign = next(p for p in e.team_picks("ARI"))
    with pytest.raises(ValueError):
        e.evaluate(TradeProposal("NYJ", "BUF", [foreign.pid], []))


def test_offers_are_valid_when_on_clock():
    e = _tiny_engine()
    e.sim_to_user()
    for o in e.current_offers():
        assert o.user_gives == [e.current_pick().pid]
        assert all(e.asset_owner(a) == o.cpu_team for a in o.cpu_gives)
        got = sum(e.asset_value(a) for a in o.cpu_gives)
        mine = e.current_pick().value(e.s.chart)
        assert 1.0 <= got / mine <= 1.4  # real trade-ups pay a modest premium over the market chart


# ------------------------------------------------------------------------------------------------ grading
def test_grading_scale():
    assert letter(99) == "A+" and letter(10) == "F"
    assert pick_score(30, 5, 0.8) > pick_score(5, 30, 0.2)


def test_team_report_and_card():
    from sim.summary_card import render_card
    e = _tiny_engine()
    while not e.is_complete():
        e.sim_to_user()
        if e.is_user_turn():
            e.auto_pick_for_user()
    rep = team_report(e, "NYJ")
    assert len(rep.picks) == 2 and rep.grade
    png = render_card(rep, "New York Jets", "#125740", "#FFFFFF")
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_combine_boards_average():
    a = pd.DataFrame({"rank": [1, 2, 3], "name": ["A", "B", "C"], "pos": ["QB"] * 3, "school": ["X"] * 3})
    b = pd.DataFrame({"rank": [1, 2], "name": ["B", "A"], "pos": ["QB"] * 2, "school": ["X"] * 2})
    c = ds.combine_boards({"a": a, "b": b}, missing_penalty=10)
    assert list(c["name"][:2]) in (["A", "B"], ["B", "A"])
    assert c.set_index("name").at["C", "avg_rank"] == (3 + 12) / 2


def test_card_with_logos_and_without():
    from PIL import Image

    from sim.summary_card import render_card
    e = _tiny_engine()
    while not e.is_complete():
        e.sim_to_user()
        if e.is_user_turn():
            e.auto_pick_for_user()
    rep = team_report(e, "NYJ")
    calls = []

    def fake_fetch(url, size):
        calls.append(url)
        return Image.new("RGBA", (size, size), (255, 0, 0, 255)) if url else None

    png = render_card(rep, "New York Jets", "#125740", "#FFFFFF", team_logo="team.png",
                      school_logos={"State": "school.png"}, fetch=fake_fetch)
    assert png[:4] == b"\x89PNG" and "team.png" in calls and "school.png" in calls
    # unreachable logos must not break the card
    png = render_card(rep, "New York Jets", "#125740", "#FFFFFF", team_logo="x", fetch=lambda u, s: None)
    assert png[:4] == b"\x89PNG"


# ------------------------------------------------------------------------------------------------ board / bios / QB
def test_parse_board_text_formats():
    text = """1. Jeremiah Smith, WR, Ohio State
2 Colin Simmons EDGE Texas
#3 Leonard Moore | CB | Notre Dame
4)\tDrew Mestemaker\tQB\tOklahoma State
Random heading
5. Darian Mensah QB, Miami (FL)
6. Will Echoles DT Ole Miss"""
    df = ds.parse_board_text(text)
    assert list(df["name"]) == ["Jeremiah Smith", "Colin Simmons", "Leonard Moore", "Drew Mestemaker",
                                "Darian Mensah", "Will Echoles"]
    assert list(df["pos"]) == ["WR", "EDGE", "CB", "QB", "QB", "IDL"]
    assert df.set_index("name").at["Darian Mensah", "school"] == "Miami"


def test_partial_board_does_not_promote_uncovered_players():
    full = pd.DataFrame({"rank": range(1, 61), "name": [f"P{i}" for i in range(1, 61)], "pos": "WR",
                         "school": "X"})
    top25 = full.head(25).copy()
    c = ds.combine_boards({"full": full, "top25": top25}).set_index("name")
    # P60 isn't on the top-25 list; he must not be pulled up toward 25+penalty.
    assert c.at["P60", "avg_rank"] >= 60
    assert list(c.sort_values("rank").index[:30]) == [f"P{i}" for i in range(1, 31)]


def test_board_weights_and_range():
    a = pd.DataFrame({"rank": [1, 2], "name": ["A", "B"], "pos": "QB", "school": "X"})
    b = pd.DataFrame({"rank": [1, 2], "name": ["B", "A"], "pos": "QB", "school": "X"})
    c = ds.combine_boards({"a": a, "b": b}, weights={"a": 3.0}).set_index("name")
    assert c.at["A", "rank"] == 1 and c.at["A", "best"] == 1 and c.at["A", "worst"] == 2


def test_qb_situations_cap_need_for_young_and_franchise_qbs():
    from sim.needs import NeedsModel
    e = _tiny_engine()
    r = e.rosters.reset_index(drop=True)
    # CAR: young QB drafted #1 two years ago, but rated low -> still capped.
    car = (r.team == "CAR") & (r.group == "QB") & (r.depth == 1)
    r.loc[car, ["rating", "draft_number", "years_exp"]] = [70.0, 1, 2]
    # PIT: poor QB with no investment -> open, high need.
    r.loc[(r.team == "PIT") & (r.group == "QB"), "rating"] = 55.0
    n = NeedsModel(r)
    assert n.qb_status["CAR"][0] == "young" and n.need("CAR", "QB") <= 0.12
    assert n.qb_status["PIT"][0] == "open" and n.need("PIT", "QB") > 0.9
    ov = pd.DataFrame([{"team": "CAR", "status": "open", "note": "benched"}])
    assert NeedsModel(r, ov).need("CAR", "QB") > 0.9


def test_parse_espn_roster_grouped_and_injury():
    from sim.bios import parse_espn_roster
    payload = {"athletes": [{"position": "offense", "items": [
        {"fullName": "Charlie Becker", "height": 76.0, "weight": 208.0, "experience": {"displayValue": "Junior"},
         "injuries": []},
        {"fullName": "Trevor Goosby", "height": 79, "weight": 312,
         "injuries": [{"status": "Out", "details": {"type": "Knee"}, "shortComment": "out for season"}]}]}]}
    rows = {r["name"]: r for r in parse_espn_roster(payload, "Indiana")}
    assert rows["Charlie Becker"]["height"] == "6-4" and rows["Charlie Becker"]["weight"] == 208
    assert rows["Charlie Becker"]["class_year"] == "Junior"
    assert rows["Trevor Goosby"]["injury_note"].startswith("Out") and rows["Trevor Goosby"]["injury_severity"] == "major"


def test_injured_players_slide_on_cpu_boards():
    e = _tiny_engine(user=())
    pid = e.board.index[4]
    e.board["injury_severity"] = ""
    e.board.loc[pid, "injury_severity"] = "major"
    e.team_ranks = e._team_boards()
    import numpy as np
    perceived = np.mean([e.team_ranks[t][pid] for t in e.team_ranks])
    assert perceived > e.board.at[pid, "rank"] * 1.15


# ------------------------------------------------------------------------------------------------ projection
def _season_games():
    """Each team plays 4 games; first two weeks are final, last two remain with spreads."""
    rows = []
    for wk in range(1, 5):
        for i in range(0, 32, 2):
            a, h = TEAMS[(i + wk) % 32], TEAMS[(i + wk + 1) % 32]
            if a == h:
                continue
            g = _game(wk, a, None, h, None) if wk > 2 else _game(wk, a, 10, h, 20 if i % 4 else 3)
            g["location"] = "Home"
            g["spread_line"] = 3.0 if wk > 2 else 1.0 + (i % 5)
            rows.append(g)
    return pd.DataFrame(rows)


def test_projection_probabilities_are_consistent():
    from sim.projection import project_season
    p = project_season(_season_games(), META, n_sims=400, seed=1)
    probs = p.pick_probs.to_numpy()
    assert abs(probs.sum(axis=0) - 1).max() < 1e-9      # each pick goes to exactly one team
    assert abs(probs.sum(axis=1) - 1).max() < 1e-9      # each team gets exactly one pick
    assert abs(p.playoff_prob.sum() - 14) < 1e-9        # 14 playoff teams every season
    order = p.expected_order()
    assert sorted(order) == sorted(TEAMS)
    assert p.simulated_order(5) == p.simulated_order(5)


def test_power_ratings_recover_spreads():
    from sim.projection import power_ratings
    true = {t: (i % 7) - 3.0 for i, t in enumerate(TEAMS)}
    rows = []
    for i in range(400):
        h, a = TEAMS[i % 32], TEAMS[(i * 7 + 3) % 32]
        if h == a:
            continue
        rows.append({"home_team": h, "away_team": a, "spread_line": true[h] - true[a] + 1.5, "location": "Home",
                     "home_score": None, "away_score": None})
    r, hfa = power_ratings(pd.DataFrame(rows), TEAMS, ridge=0.01)
    assert abs(hfa - 1.5) < 0.1
    centered = pd.Series(true) - pd.Series(true).mean()
    assert (r - centered).abs().max() < 0.2


# ------------------------------------------------------------------------------------------------ board import
def test_extract_board_from_html_table_and_cards():
    html = """<script>x</script><table><tr><th>Rk</th><th>Player</th><th>School</th><th>Pos</th><th>Ht</th></tr>
    <tr><td>1</td><td>Jeremiah Smith</td><td>Ohio State</td><td>WR</td><td>6-4</td><td>222</td></tr>
    <tr><td>2</td><td>Colin Simmons</td><td>Texas</td><td>EDGE</td><td>6'3"</td><td>246 lbs</td></tr></table>"""
    df = ds.extract_board_from_lines(ds.html_to_lines(html))
    assert list(df["name"]) == ["Jeremiah Smith", "Colin Simmons"]
    assert list(df["height"]) == ["6-4", "6-3"] and list(df["weight"]) == ["222", "246"]
    cards = "".join(f"<div><div>{i}</div><div>{n}</div><div>{p} | {s}</div></div>" for i, n, p, s in
                    [(1, "Jeremiah Smith", "WR", "Ohio State"), (2, "Colin Simmons", "EDGE", "Texas"),
                     (3, "Leonard Moore", "CB", "Notre Dame")])
    df = ds.extract_board_from_lines(ds.html_to_lines(cards))
    assert list(df["name"]) == ["Jeremiah Smith", "Colin Simmons", "Leonard Moore"]
    assert list(df["pos"]) == ["WR", "EDGE", "CB"]


# ------------------------------------------------------------------------------------------------ trades
def test_cpu_to_cpu_trades_are_valid_and_occasional():
    e = _tiny_engine(user=())
    e.s.randomness = 0.35
    e.sim_to_user()
    assert len({s.pid for s in e.selections}) == len(e.selections) == len(e.order)
    for t in e.trades:
        assert t.initiated_by == "cpu-cpu" and t.b_value >= t.a_value  # the team moving up pays
    assert len(e.trades) <= 10


def test_no_cpu_trades_when_disabled():
    e = _tiny_engine(user=())
    e.s.cpu_trades = False
    e.sim_to_user()
    assert e.trades == []


def test_counter_offer_is_acceptable():
    e = _tiny_engine(difficulty=0.4)
    mine = next(p for p in e.team_picks("NYJ") if p.year == 2027 and p.round == 2)
    theirs = next(p for p in e.team_picks("JAX") if p.year == 2027 and p.round == 1)  # #15
    v = e.propose(TradeProposal("NYJ", "JAX", [mine.pid], [theirs.pid]))
    assert not v.accepted and v.counter is not None
    assert set(v.counter.user_gives) > {mine.pid}
    assert e.evaluate(v.counter).accepted


def test_what_it_takes_and_shop():
    e = _tiny_engine(difficulty=0.4)
    theirs = next(p for p in e.team_picks("DAL") if p.year == 2027 and p.round == 1)  # #9
    prop = e.what_it_takes("NYJ", theirs.pid)
    assert prop is not None and e.evaluate(prop).accepted
    mine = next(p for p in e.team_picks("NYJ") if p.year == 2027 and p.round == 1)
    offers = e.shop_pick("NYJ", mine.pid)
    assert offers and len({o.proposal.cpu_team for o in offers}) == len(offers)
    for o in offers:
        assert all(e.asset_owner(a) == o.proposal.cpu_team for a in o.proposal.cpu_gives)
        if not o.motivated:
            assert e.evaluate(o.proposal).accepted


def test_rating_overrides_and_expiring_match_suffixes():
    from sim.players import build_rosters
    roster = pd.DataFrame([
        {"team": "ATL", "position": "SS", "depth_chart_position": "SS", "status": "ACT", "full_name": "Jessie Bates",
         "birth_date": "1997-02-26", "college": "Wake Forest", "gsis_id": "g1", "pfr_id": "p1", "years_exp": 8,
         "entry_year": 2018, "rookie_year": 2018, "draft_club": "CIN", "draft_number": 54, "headshot_url": None},
        {"team": "DET", "position": "T", "depth_chart_position": "RT", "status": "ACT", "full_name": "Penei Sewell",
         "birth_date": "2000-10-09", "college": "Oregon", "gsis_id": "g2", "pfr_id": "p2", "years_exp": 5,
         "entry_year": 2021, "rookie_year": 2021, "draft_club": "DET", "draft_number": 7, "headshot_url": None}])
    depth = pd.DataFrame(columns=["gsis_id", "pos_grp", "pos_abb", "pos_rank"])
    expiring = pd.DataFrame({"player": ["Jessie Bates III"]})
    ov = pd.DataFrame({"player": ["Penei Sewell"], "rating": [95]})
    r = build_rosters(roster, depth, expiring, overrides=ov).set_index("name")
    assert bool(r.at["Jessie Bates", "expiring"])
    assert r.at["Penei Sewell", "rating"] == 95 and r.at["Penei Sewell", "rated_by"] == "override"
