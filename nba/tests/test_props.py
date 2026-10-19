"""Player features (leakage), joint simulation, pushes, calibration and expected-out handling."""

import numpy as np
import pandas as pd

from nbabet.models import player_features as pf
from nbabet.models import props
from nbabet.models import props_pipeline as pp


def box(n_games=30, seed=1):
    """Two teams, five players each, one game a day; the two teams play each other."""
    rng = np.random.default_rng(seed)
    rows, t0 = [], pd.Timestamp("2025-10-22 23:30", tz="UTC")
    pos = ["PG", "SG", "SF", "PF", "C"]
    for g in range(n_games):
        tip = t0 + pd.Timedelta(days=g)
        gk = f"{tip:%Y-%m-%d}_AAA_BBB"
        for team, opp, home in (("AAA", "BBB", False), ("BBB", "AAA", True)):
            for i in range(5):
                m = float(rng.uniform(20, 36))
                rows.append({
                    "player_key": f"{team}{i}", "player_name": f"Player {team}{i}", "season": "2025-26",
                    "team": team, "opp": opp, "home": home, "game_key": gk, "tip": tip, "minutes": m,
                    "pts": float(rng.poisson(0.5 * m)), "reb": float(rng.poisson(0.2 * m)),
                    "ast": float(rng.poisson(0.15 * m)), "starter": i < 5, "position": pos[i],
                })  # fmt: skip
    return pd.DataFrame(rows)


FEATS = ["min_l3", "min_l10", "min_season", "start_l10", "rest", "pts_l10", "pts_season", "pts_career", "pts_pos",
         "reb_l3", "ast_season"]  # fmt: skip


def test_player_features_ignore_the_game_itself_and_later_games():
    b = box()
    f = pf.player_frame(b)
    cut = b["tip"].sort_values().unique()[20]
    changed = b.copy()
    later = changed["tip"] >= cut
    changed.loc[later, ["minutes", "pts", "reb", "ast"]] *= 3  # rewrite this game and everything after
    g = pf.player_frame(changed)
    key = ["game_key", "player_key"]
    a = f.set_index(key).sort_index()
    c = g.set_index(key).sort_index()
    at_cut = a.index.get_level_values(0) == f"{pd.Timestamp(cut):%Y-%m-%d}_AAA_BBB"
    np.testing.assert_allclose(a.loc[at_cut, FEATS].to_numpy(float), c.loc[at_cut, FEATS].to_numpy(float))
    oa, oc = pf.opponent_allowed(f), pf.opponent_allowed(g)
    m = oa.merge(oc, on=["game_key", "opp", "pos"], suffixes=("", "_x"))
    m = m[m["game_key"] <= f"{pd.Timestamp(cut):%Y-%m-%d}_AAA_BBB"]
    np.testing.assert_allclose(m["opp_pts_factor"].to_numpy(float), m["opp_pts_factor_x"].to_numpy(float))


def test_position_prior_excludes_games_at_the_same_tip():
    b = box(n_games=3)
    f = pf.player_frame(b)
    first = f[f["tip"] == f["tip"].min()]
    assert first["pts_pos"].isna().all()  # nothing tipped before the first games
    second = f[f["tip"] == sorted(f["tip"].unique())[1]]
    g1 = b[b["tip"] == b["tip"].min()]
    exp = g1[g1["position"].isin(["PG", "SG"])]
    want = exp["pts"].sum() / exp["minutes"].sum()
    np.testing.assert_allclose(second.loc[second["pos"] == "G", "pts_pos"], want)


def test_upcoming_rows_get_features_from_history_only():
    b = box(n_games=12)
    last_tip = b["tip"].max()
    up = b[b["tip"] == last_tip].copy()
    up["tip"] = last_tip + pd.Timedelta(days=1)
    up["game_key"] = "next"
    up[["minutes", "pts", "reb", "ast"]] = np.nan
    up["starter"] = np.nan
    up["upcoming"] = True
    f = pf.player_frame(pd.concat([b, up], ignore_index=True))
    row = f[(f["game_key"] == "next") & (f["player_key"] == "AAA0")].iloc[0]
    hist = b[b["player_key"] == "AAA0"].sort_values("tip")
    np.testing.assert_allclose(row["min_l3"], hist["minutes"].tail(3).mean())
    np.testing.assert_allclose(row["pts_season"], hist["pts"].sum() / hist["minutes"].sum())
    assert np.isnan(row["minutes"])


def test_simulated_combos_are_sums_of_the_same_draws():
    m = props.PropsModel(nb_k={"pts": 10.0, "reb": 30.0, "ast": 20.0}, game_sd=0.1)
    row = pd.Series({"mu_min": 32.0, "sd_min": 4.0, "rate_pts": 0.7, "rate_reb": 0.25, "rate_ast": 0.2})
    d = m.simulate(row, n=5000, seed=3)
    np.testing.assert_array_equal(d["pra"], d["pts"] + d["reb"] + d["ast"])
    np.testing.assert_array_equal(d["ra"], d["reb"] + d["ast"])
    assert abs(d["pts"].mean() - 0.7 * 32) < 1.0
    assert np.corrcoef(d["pts"], d["reb"])[0, 1] > 0  # shared minutes


def test_p_over_counts_pushes_on_whole_lines():
    draws = np.array([3, 4, 4, 5, 6])
    assert props.p_over(draws, 4.0) == (0.4, 0.4, 0.19999999999999996)
    o, push, u = props.p_over(draws, 4.5)
    assert push == 0 and o == 0.4 and abs(u - 0.6) < 1e-12


def test_calibrator_uses_both_inputs_and_falls_back_to_market():
    rng = np.random.default_rng(0)
    n = 6000
    p_mkt = rng.uniform(0.3, 0.7, n)
    signal = rng.normal(0, 0.4, n)
    true = 1 / (1 + np.exp(-(pp.logit(p_mkt) + signal)))
    p_model = 1 / (1 + np.exp(-(pp.logit(p_mkt) + signal + rng.normal(0, 0.4, n))))
    y = (rng.uniform(size=n) < true).astype(float)
    e = pd.DataFrame({"stat": "ast", "p_model": p_model, "p_market": p_mkt, "y": y})
    c = pp.Calibrator().fit(e)
    a, b_model, b_mkt = c.coefs["ast"]
    assert b_model > 0.2 and b_mkt > 0.2
    np.testing.assert_allclose(c.predict(["pts"], [0.9], [0.55]), [0.55], atol=1e-6)  # no fit for pts: market


def test_expected_out_becomes_missing_minutes_for_his_team(tmp_path):
    b = box(n_games=12)
    games = pd.DataFrame({"game_key": ["next"], "home": ["BBB"], "away": ["AAA"]})
    path = tmp_path / "expected_out.csv"
    path.write_text("player,team\nPlayer AAA0,\n")
    out = pp.load_expected_out(path)
    m = pp.expected_missing(b, games, out)
    assert list(m["team"]) == ["AAA"]
    np.testing.assert_allclose(m["missing_min"].iloc[0], b[b["player_key"] == "AAA0"]["minutes"].tail(10).mean())
    assert m["missing_starters"].iloc[0] == 1
    assert pp.load_expected_out(tmp_path / "none.csv").empty


def test_graded_lines_devig_the_consensus_pair_at_its_own_line():
    from nbabet import db

    con = db.connect(":memory:")
    ev = "E1"
    gk = "2026-03-01_AAA_BBB"
    tip = pd.Timestamp("2026-03-01 23:30", tz="UTC")
    db.upsert(con, "events", [{"event_id": ev, "game_key": gk, "starts_at": tip, "status": "final"}])
    db.upsert(con, "players", [{"sgo_player_id": "JOHN_DOE_1_NBA", "name": "John Doe", "nba_player_id": 7}])
    db.upsert(con, "player_game_stats", [{"source": "espn", "game_key": gk, "player_ref": "7",
                                          "player_name": "John Doe"}])  # fmt: skip
    cl = []
    for side, odds, fair in (("over", -150.0, 112.0), ("under", 120.0, -112.0)):
        oid = f"assists-JOHN_DOE_1_NBA-game-ou-{side}"
        base = {"event_id": ev, "odd_id": oid, "stat_id": "assists", "entity": "JOHN_DOE_1_NBA", "period": "game",
                "bet_type": "ou", "side": side}  # fmt: skip
        cl += [{**base, "bookmaker": "consensus", "close_odds": odds, "close_line": 3.5},
               {**base, "bookmaker": "consensus_fair", "close_odds": fair, "close_line": 4.5}]  # fmt: skip
    db.upsert(con, "closing_lines", cl)
    db.upsert(con, "results", [{"event_id": ev, "odd_id": "assists-JOHN_DOE_1_NBA-game-ou-over", "stat_id": "assists",
                                "entity": "JOHN_DOE_1_NBA", "period": "game", "bet_type": "ou", "side": "over",
                                "score": 4.0, "close_line": 3.5, "outcome_at_close": "win"}])  # fmt: skip
    g = pp.graded_lines(con)
    assert len(g) == 1 and g["line"].iloc[0] == 3.5 and g["y"].iloc[0] == 1.0 and g["player_key"].iloc[0] == "7"
    # the fair odds (+112 at 4.5) belong to another line; the market chance at 3.5 comes from -150 / +120
    np.testing.assert_allclose(g["p_market"].iloc[0], (0.6 / (0.6 + 1 / 2.2)), rtol=1e-6)
